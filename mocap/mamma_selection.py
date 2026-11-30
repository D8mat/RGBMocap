"""Explicit, portable single-person prompts for synchronized MAMMA cameras."""
from contextlib import contextmanager
import copy
import math
from pathlib import Path


def selected_people(value):
    if value is None:
        return []
    if isinstance(value, dict) and value.get('version') == 2:
        people = value.get('people')
        if not isinstance(people, list) or not 1 <= len(people) <= 8:
            raise ValueError('Select one to eight people.')
        return people
    return [value]


def validate_selection(value, entries=None, start=None, end=None, check_sources=False):
    if value is None:
        return None
    if isinstance(value, dict) and value.get('version') == 2:
        people = selected_people(value)
        if any(not isinstance(person, dict) or person.get('version') != 1 for person in people):
            raise ValueError('Invalid person prompt.')
        return dict(version=2, people=[validate_selection(person, entries, start, end, check_sources)
                                       for person in people])
    if not isinstance(value, dict) or value.get('version') != 1:
        raise ValueError('Invalid MAMMA person selection version.')
    cameras = value.get('cameras')
    if not isinstance(cameras, dict) or not cameras:
        raise ValueError('Select the same person in every camera.')
    if entries is not None and set(cameras) != {e['id'] for e in entries}:
        raise ValueError('Camera inputs changed. Select the person again in every camera.')
    for name, row in cameras.items():
        if not isinstance(name, str) or not isinstance(row, dict):
            raise ValueError('Invalid MAMMA camera selection.')
        time = row.get('time')
        box = row.get('box')
        stamp = row.get('source_stat')
        if (isinstance(time, bool) or not isinstance(time, (int, float))
                or not math.isfinite(time) or time < 0):
            raise ValueError('Invalid person selection time.')
        if (not isinstance(box, list) or len(box) != 4
                or any(isinstance(x, bool) or not isinstance(x, (int, float))
                       or not math.isfinite(x) or not 0 <= x <= 1 for x in box)
                or box[2] - box[0] < .005 or box[3] - box[1] < .005):
            raise ValueError('Draw a box around the person, at least 0.5% of the image in each dimension.')
        if (not isinstance(stamp, list) or len(stamp) != 2
                or any(type(x) is not int or x < 0 for x in stamp)):
            raise ValueError('Invalid person selection source stamp.')
        if start is not None and end is not None:
            frame = round((time - start) * 30)
            if not start <= time < end or not 0 <= frame < round((end - start) * 30):
                raise ValueError(f'{name}: selection is outside the current trim. Select a visible frame again.')
    if check_sources:
        from .result_artifacts import file_stat
        for entry in entries:
            if file_stat(entry['path']) != cameras[entry['id']]['source_stat']:
                raise ValueError(entry['id'] + ': source video changed. Select the person again.')
    return copy.deepcopy(value)


@contextmanager
def selected_person_prompts(pipeline_type, selection, start, progress):
    """Inject user boxes with the same object ID into each view, then restore hooks."""
    if selection is None:
        yield
        return
    import numpy as np
    original_first = pipeline_type.process_first_video_auto
    original_new = pipeline_type.process_new_video

    def process(self, frames, output_path):
        rows = [person['cameras'][frames.cam_name] for person in selected_people(selection)]
        ids = list(range(len(rows)))
        Path(output_path).mkdir(parents=True, exist_ok=True)
        source = self._current_sam_video_source
        state, runtime_dir = self._init_state_with_fallback(
            video_dir=source, frame_names=frames.frame_names,
            output_path=output_path, context_name=frames.cam_name)
        segments = None
        try:
            self.predictor.reset_state(state)
            w, h = state['video_width'], state['video_height']
            for obj_id, row in enumerate(rows):
                frame = round((row['time'] - start) * 30)
                if not 0 <= frame < len(frames):
                    raise ValueError('Person prompt is outside the prepared camera video.')
                box = np.asarray(row['box'], dtype=np.float32) * [w, h, w, h]
                self.predictor.add_new_points_or_box(
                    inference_state=state, frame_idx=frame, obj_id=obj_id, box=box.astype(np.float32))
            progress('progress', current=0, total=len(frames),
                     message='Track selected person: ' + frames.cam_name)
            segments = self.run_propagation(state)
            masks = self.save_images_from_video(state, segments, ids, output_path)
            if not masks or any(not masks.get(i, {}).get('frame') for i in ids):
                raise ValueError(frames.cam_name + ': selected person produced no usable masks. Adjust the box or frame.')
            return masks
        finally:
            if segments is not None and hasattr(segments, 'close'):
                segments.close()
            self._cleanup_sanitized_video_dir(runtime_dir, source)

    def first(self, frames, frame_id, output_path, expected_subjects=None):
        return process(self, frames, output_path)

    def other(self, frames, mask_data, output_path, source_cam_data=None,
              target_cam_data=None, expected_subjects=None):
        return process(self, frames, output_path)

    pipeline_type.process_first_video_auto = first
    pipeline_type.process_new_video = other
    try:
        yield
    finally:
        pipeline_type.process_first_video_auto = original_first
        pipeline_type.process_new_video = original_new
