import os,sys,time,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import numpy as np
import cv2
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
from PySide6.QtWidgets import QApplication
from mocap.shared_video_preview import SharedPreviewDecoder,_POOL
from mocap.viewer import VideoView
APP=QApplication.instance() or QApplication([])
def until(check,seconds=8):
 end=time.monotonic()+seconds
 while time.monotonic()<end:
  APP.processEvents()
  if check():return
  time.sleep(.005)
 raise AssertionError('Timed out waiting for preview')
class SharedTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.views=[];self.decoders=[]
  self.path=self.root/'video.avi'
  writer=cv2.VideoWriter(str(self.path),cv2.VideoWriter_fourcc(*'MJPG'),30,(160,96));assert writer.isOpened()
  for i in range(60):writer.write(np.full((96,160,3),i*4,dtype=np.uint8))
  writer.release()
 def tearDown(self):
  for v in self.views:v.shutdown();v.close()
  for d in self.decoders:d.stop()
  APP.processEvents();self.assertFalse(_POOL);self.tmp.cleanup()
 def view(self,**kw):
  v=VideoView();self.views.append(v);v.open(self.path,**kw);return v
 def decoder(self,**kw):
  d=SharedPreviewDecoder(**kw);self.decoders.append(d);d.change_source(self.path);return d
 def test_three_views_share_decode_and_close_independently(self):
  original=cv2.VideoCapture
  with patch('mocap.video_preview.cv2.VideoCapture',wraps=original) as opened:
   views=[self.view() for _ in range(3)]
   until(lambda:all(v.native_fps and v.frame is not None for v in views))
   self.assertEqual(opened.call_count,1)
   self.assertIs(views[0].decoder.entry,views[2].decoder.entry)
   for n in (10,30,4,50):
    for v in views:v.seek(n)
    until(lambda:all(v.index==n for v in views))
    self.assertEqual(len({v.frame.cacheKey() for v in views}),1)
    self.assertAlmostEqual(views[0].frame.pixelColor(10,10).red(),n*4,delta=3)
   views[0].shutdown();views[1].seek(20);until(lambda:views[1].index==20)
   self.assertEqual(opened.call_count,1)
   print('Measured: three VideoViews use one VideoCapture and the same cached QImage per frame')
 def test_different_offsets_and_independent_seeks(self):
  a=self.view(timeline_fps=30,timeline_start=0);b=self.view(timeline_fps=30,timeline_start=20)
  until(lambda:a.native_fps and b.native_fps)
  a.seek(5);b.seek(5)
  until(lambda:a.index==5 and b.index==5)
  self.assertIs(a.decoder.entry,b.decoder.entry)
  self.assertAlmostEqual(a.frame.pixelColor(10,10).red(),20,delta=3)
  self.assertAlmostEqual(b.frame.pixelColor(10,10).red(),100,delta=3)
  a.seek(40);b.seek(0);until(lambda:a.index==40 and b.index==0)
  self.assertAlmostEqual(a.frame.pixelColor(10,10).red(),160,delta=3)
  self.assertAlmostEqual(b.frame.pixelColor(10,10).red(),80,delta=3)
 def test_quality_and_file_replacement_are_isolated(self):
  a=self.decoder();b=self.decoder(max_size=(80,48));self.assertIsNot(a.entry,b.entry)
  until(lambda:a.image(0) is not None and b.image(0) is not None)
  self.assertEqual(b.image(0).width(),80)
  stat=self.path.stat();os.utime(self.path,ns=(stat.st_atime_ns,stat.st_mtime_ns+10000000))
  c=self.decoder();self.assertIsNot(c.entry,a.entry)
 def test_switch_generation_rejects_stale_events(self):
  a=self.view();b=self.view();until(lambda:a.native_fps and b.native_fps)
  old=a.decoder.entry
  other=self.root/'other.avi';other.write_bytes(self.path.read_bytes())
  a.seek(55);a.open(other);until(lambda:a.native_fps and a.frame is not None)
  self.assertIsNot(a.decoder.entry,old);self.assertIs(b.decoder.entry,old)
  self.assertEqual(a.index,0);b.seek(12);until(lambda:b.index==12)
 def test_four_distant_requests_fit_bounded_cache(self):
  ds=[self.decoder(budget_bytes=160*96*3*4) for _ in range(4)]
  until(lambda:all(d.length for d in ds))
  for d,index in zip(ds,(3,18,35,55)):d.request(index)
  until(lambda:all(d.image(i) is not None for d,i in zip(ds,(3,18,35,55))))
  worker=ds[0].entry.worker
  with worker.condition:self.assertLessEqual(len(worker.cache),worker.capacity)
 def test_late_join_receives_metadata(self):
  a=self.view();until(lambda:a.native_fps and a.frame is not None)
  b=self.view();until(lambda:b.native_fps and b.frame is not None)
  self.assertEqual(b.native_timing,a.native_timing);self.assertIs(a.decoder.entry,b.decoder.entry)
if __name__=='__main__':unittest.main(verbosity=2)
