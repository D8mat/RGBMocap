"""Run with the installed GUI runtime: selection contracts and real Qt interaction."""
import copy
import json
from pathlib import Path
import tempfile
import time
import unittest
from types import SimpleNamespace
import cv2
import numpy as np
from PySide6.QtWidgets import QApplication, QDialogButtonBox
from PySide6.QtCore import Qt, QPoint
from PySide6.QtTest import QTest
from mocap.mamma_selection import validate_selection, selected_person_prompts
from mocap.mamma_selection_ui import PersonSelectionDialog
from mocap.result_artifacts import file_stat


class SelectionTests(unittest.TestCase):
    def setUp(self):
        self.selection = dict(version=1, cameras={name: dict(time=1., box=[.1,.2,.6,.9],
            source_stat=[10,20]) for name in ('a','b')})
        self.entries = [dict(id=name) for name in ('a','b')]

    def test_round_trip_and_detached_copy(self):
        result = validate_selection(json.loads(json.dumps(self.selection)), self.entries, 0, 2)
        result['cameras']['a']['box'][0] = .3
        self.assertEqual(self.selection['cameras']['a']['box'][0], .1)
        self.assertIsNone(validate_selection(None, self.entries, 0, 2, True))

    def test_invalid_inputs(self):
        for change in (lambda x: x.update(version=2),
                       lambda x: x['cameras'].pop('b'),
                       lambda x: x['cameras']['a'].update(time=float('nan')),
                       lambda x: x['cameras']['a'].update(box=[0,0,0,1]),
                       lambda x: x['cameras']['a'].update(box=[0,0,1,2]),
                       lambda x: x['cameras']['a'].update(source_stat=[1])):
            value = copy.deepcopy(self.selection)
            change(value)
            with self.assertRaises(ValueError):
                validate_selection(value, self.entries, 0, 2)
        with self.assertRaises(ValueError):
            validate_selection(self.selection, self.entries, 1.1, 2)
        with self.assertRaises(ValueError):
            validate_selection(self.selection, self.entries, 0, 1)

    def test_changed_source_and_portable_copy(self):
        import shutil
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp)/'video'
            source.write_bytes(b'original')
            row = dict(time=1., box=[.1,.2,.6,.9], source_stat=file_stat(source))
            selection = dict(version=1, cameras=dict(a=row))
            copied = Path(tmp)/'copy'
            shutil.copy2(source,copied)
            validate_selection(selection,[dict(id='a',path=str(copied))],0,2,True)
            copied.write_bytes(b'changed source')
            with self.assertRaises(ValueError):
                validate_selection(selection,[dict(id='a',path=str(copied))],0,2,True)

    def test_scoped_prompts_and_failure_cleanup(self):
        calls = []
        class Pipeline:
            def process_first_video_auto(self, *args, **kwargs): return 'auto'
            def process_new_video(self, *args, **kwargs): return 'new'
            def _init_state_with_fallback(self, **kwargs):
                return dict(video_width=200,video_height=100), 'temp'
            def _cleanup_sanitized_video_dir(self, *args): calls.append('cleanup')
            def run_propagation(self, state):
                if self.fail: raise RuntimeError('test failure')
                return {}
            def save_images_from_video(self, state, segments, ids, output):
                self.test_ids = ids
                return {0:dict(frame=[0])}
        class Frames:
            frame_names = ['0']*60
            def __init__(self, name): self.cam_name = name
            def __len__(self): return 60
        pipeline = Pipeline()
        pipeline._current_sam_video_source = 'source'
        pipeline.predictor = SimpleNamespace(reset_state=lambda state: None,
            add_new_points_or_box=lambda **kwargs: calls.append(kwargs))
        pipeline.fail = False
        first, other = Pipeline.process_first_video_auto, Pipeline.process_new_video
        with tempfile.TemporaryDirectory() as tmp:
            with selected_person_prompts(Pipeline,self.selection,.5,lambda *a,**k:None):
                pipeline.process_first_video_auto(Frames('a'),0,tmp)
                pipeline.process_new_video(Frames('b'),{},tmp)
                pipeline.fail = True
                with self.assertRaises(RuntimeError):
                    pipeline.process_new_video(Frames('b'),{},tmp)
            self.assertIs(Pipeline.process_first_video_auto,first)
            self.assertIs(Pipeline.process_new_video,other)
        prompts = [item for item in calls if isinstance(item,dict)]
        self.assertEqual([p['obj_id'] for p in prompts],[0,0,0])
        self.assertEqual([p['frame_idx'] for p in prompts],[15,15,15])
        np.testing.assert_allclose(prompts[0]['box'],[20,20,120,90])
        self.assertEqual(calls.count('cleanup'),3)
        self.assertEqual(pipeline.test_ids,[0])
        with selected_person_prompts(Pipeline,None,0,None):
            self.assertEqual(pipeline.process_first_video_auto(),'auto')

    def test_dialog_real_decode_draw_restore_cancel(self):
        app = QApplication.instance() or QApplication([])
        def wait_loaded(dialog):
            deadline = time.monotonic()+8
            while dialog.loading and time.monotonic()<deadline:
                app.processEvents()
                QTest.qWait(10)
            self.assertFalse(dialog.loading)
            self.assertFalse(dialog.canvas.image.isNull(),dialog.note.text())
        with tempfile.TemporaryDirectory() as tmp:
            entries=[]
            for name in ('a','b'):
                path=Path(tmp)/(name+'.mp4')
                writer=cv2.VideoWriter(str(path),cv2.VideoWriter_fourcc(*'mp4v'),30,(320,240))
                self.assertTrue(writer.isOpened())
                for frame in range(60):
                    image=np.full((240,320,3),45,np.uint8)
                    cv2.rectangle(image,(100,30),(180,220),(70,180,220),-1)
                    writer.write(image)
                writer.release()
                entries.append(dict(id=name,path=str(path),metadata=dict(fps=30)))
            dialog=PersonSelectionDialog(None,entries,0,2)
            dialog.show()
            try:
                for camera in range(2):
                    dialog.camera.setCurrentIndex(camera)
                    wait_loaded(dialog)
                    rect=dialog.canvas.image_rect()
                    a=QPoint(round(rect.x()+.3*rect.width()),round(rect.y()+.1*rect.height()))
                    b=QPoint(round(rect.x()+.6*rect.width()),round(rect.y()+.95*rect.height()))
                    QTest.mousePress(dialog.canvas,Qt.LeftButton,pos=a)
                    QTest.mouseMove(dialog.canvas,b)
                    QTest.mouseRelease(dialog.canvas,Qt.LeftButton,pos=b)
                    self.assertIn(entries[camera]['id'],dialog.rows)
                dialog.count.setValue(2)
                dialog.person.setCurrentIndex(1)
                self.assertFalse(dialog.buttons.button(QDialogButtonBox.Save).isEnabled())
                for camera in range(2):
                    dialog.camera.setCurrentIndex(camera)
                    wait_loaded(dialog)
                    dialog.select_box([.05,.1,.25,.9])
                self.assertEqual(len(dialog.selection()['people']),2)
                self.assertTrue(dialog.buttons.button(QDialogButtonBox.Save).isEnabled())
                dialog.person.setCurrentIndex(0)
                wait_loaded(dialog)
                self.assertGreater(dialog.canvas.box[0],.25)
                dialog.count.setValue(1)
                wait_loaded(dialog)
                self.assertTrue(dialog.buttons.button(QDialogButtonBox.Save).isEnabled())
                # An old reader response must never replace the active camera.
                image=dialog.canvas.image
                dialog.frame_failed(dialog.token-1,'stale error')
                self.assertNotEqual(dialog.note.text(),'stale error')
                screenshot=Path(__file__).resolve().parent/'mamma_selection_test.png'
                if 'mamma_person_selection' in str(screenshot):
                    dialog.grab().save(str(screenshot))
                dialog.save()
                self.assertFalse(dialog.reader.isRunning())
                saved=copy.deepcopy(dialog.result_selection)
                self.assertEqual(set(saved['cameras']),{'a','b'})
            finally:
                dialog.reject()
            restored=PersonSelectionDialog(None,entries,0,2,saved)
            try:
                wait_loaded(restored)
                self.assertIsNotNone(restored.canvas.box)
                restored.clear_camera()
                self.assertFalse(restored.buttons.button(QDialogButtonBox.Save).isEnabled())
                self.assertEqual(len(saved['cameras']),2)
            finally:
                restored.reject()
            self.assertFalse(restored.reader.isRunning())

    def test_workspace_settings_roundtrip(self):
        from PySide6.QtWidgets import QWidget,QStackedWidget
        from mocap.mamma_ui import MammaWorkspace
        app=QApplication.instance() or QApplication([])
        class Workspace(QWidget,MammaWorkspace):
            def __init__(self):
                super().__init__()
                self.busy=self.contact_saving=False
                self.init_mamma()
                self.model_pages=QStackedWidget(self)
                self.build_mamma_settings()
        workspace=Workspace()
        workspace.mamma_people.setValue(4)
        options=workspace.mamma_options()
        self.assertNotIn('person_selection',options)
        self.assertEqual(options['people'],4)
        options['person_selection']=self.selection
        options['people']=1
        workspace.restore_mamma_options(options)
        self.assertEqual(workspace.mamma_options(),options)
        self.assertFalse(workspace.mamma_people.isEnabled())
        returned=workspace.mamma_options()
        returned['person_selection']['cameras']['a']['box'][0]=.3
        self.assertEqual(workspace.mamma_options()['person_selection']['cameras']['a']['box'][0],.1)
        workspace.clear_mamma_person()
        self.assertNotIn('person_selection',workspace.mamma_options())
        self.assertTrue(workspace.mamma_people.isEnabled())
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            entries=[]
            for name in ('a','b'):
                path=root/(name+'.mp4')
                path.write_bytes(b'fixture')
                entries.append(dict(id=name,path=str(path)))
            workspace.workspace_root=root
            workspace.mamma_inputs=entries
            workspace._mamma_thumbnail_paths=tuple(Path(e['path']) for e in entries)
            workspace.mamma_thumbnail_buttons=[object(),object()]
            workspace.select_mamma_camera=lambda *a,**k:None
            state=dict(pipeline=dict(model='mamma'),start=0,fps=30,mamma_options=workspace.mamma_options())
            saved=dict(mamma_inputs=entries,models=dict(mamma=dict(settings=dict(mamma_options=options))))
            (root/'project.json').write_text(json.dumps(saved),encoding='utf-8')
            workspace.mamma_project_loaded(root,state)
            self.assertEqual(workspace.mamma_options()['person_selection'],self.selection)
            self.assertNotIn('person_selection',workspace._mamma_committed_options)
            # Clearing a saved draft must also override older selected-person motion.
            state['mamma_options']=options
            saved['models']['mamma']['settings']['mamma_options']={'people':3}
            (root/'project.json').write_text(json.dumps(saved),encoding='utf-8')
            workspace.mamma_project_loaded(root,state)
            self.assertNotIn('person_selection',workspace.mamma_options())
            self.assertEqual(workspace.mamma_options()['people'],3)
        workspace.deleteLater()


if __name__ == '__main__':
    unittest.main()
