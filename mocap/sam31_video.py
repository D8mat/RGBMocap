"""Bounded on-demand frames; preserve the pinned SAM OpenCV preprocessing."""
from collections import OrderedDict
from contextlib import contextmanager
from threading import RLock
from unittest.mock import patch
import operator


class VideoFrames:
    def __init__(self, video_path, image_size, img_mean=(.5, .5, .5),
                 img_std=(.5, .5, .5), offload_video_to_cpu=True,
                 cache_bytes=192 * 1024**2):
        import cv2
        import torch
        self.capture = cv2.VideoCapture(str(video_path))
        if not self.capture.isOpened():
            self.capture.release()
            raise ValueError(f'Could not open SAM video: {video_path}')
        self.video_height = int(self.capture.get(cv2.CAP_PROP_FRAME_HEIGHT))
        self.video_width = int(self.capture.get(cv2.CAP_PROP_FRAME_WIDTH))
        self.count = int(self.capture.get(cv2.CAP_PROP_FRAME_COUNT))
        if min(self.count, self.video_height, self.video_width) < 1:
            self.capture.release()
            raise ValueError('Invalid SAM working video dimensions or frame count.')
        self.size = image_size
        self.capacity = max(1, min(16, cache_bytes // (3 * image_size**2 * 4)))
        self.mean = torch.tensor(img_mean, dtype=torch.float16).view(3, 1, 1)
        self.std = torch.tensor(img_std, dtype=torch.float16).view(3, 1, 1)
        self.device = torch.device('cpu' if offload_video_to_cpu else 'cuda')
        self.dtype = torch.float32
        self.shape = (self.count, 3, image_size, image_size)
        self.cache = OrderedDict()
        self.next_frame = 0
        self.lock = RLock()
        self.closed = False

    def __len__(self):
        return self.count

    def __getitem__(self, index):
        import cv2
        import torch
        if isinstance(index, slice):
            index = list(range(*index.indices(self.count)))
        if isinstance(index, torch.Tensor):
            index = index.detach().cpu().tolist()
        if isinstance(index, (list, tuple)):
            if len(index) > self.capacity:
                raise ValueError('SAM requested an oversized frame batch.')
            if not index:
                return torch.empty((0, *self.shape[1:]), device=self.device)
            return torch.stack([self[i] for i in index])
        index = operator.index(index)
        if index < 0:
            index += self.count
        if not 0 <= index < self.count:
            raise IndexError(index)
        with self.lock:
            if self.closed:
                raise RuntimeError('SAM video reader is closed.')
            if index in self.cache:
                self.cache.move_to_end(index)
                return self.cache[index].to(self.device)
            if index != self.next_frame:
                if not self.capture.set(cv2.CAP_PROP_POS_FRAMES, index):
                    raise RuntimeError(f'Cannot seek SAM frame {index}.')
            ok, frame = self.capture.read()
            if not ok:
                raise RuntimeError(f'Cannot decode SAM frame {index}.')
            self.next_frame = index + 1
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            resized = cv2.resize(rgb, (self.size, self.size), interpolation=cv2.INTER_CUBIC)
            # Match upstream exactly (including its float32 pixel range).
            value = torch.from_numpy(resized).permute(2, 0, 1).float()
            value.sub_(self.mean).div_(self.std)
            while len(self.cache) >= self.capacity:
                self.cache.popitem(last=False)
            self.cache[index] = value
            return value.to(self.device)

    def close(self):
        with self.lock:
            self.closed = True
            self.cache.clear()
            self.capture.release()


@contextmanager
def bounded_video_loading():
    """Patch only this worker's pinned CV2 entry point; always release readers."""
    from sam3.model import io_utils
    readers = []

    def load(video_path, image_size, img_mean=(.5, .5, .5),
             img_std=(.5, .5, .5), offload_video_to_cpu=False):
        reader = VideoFrames(video_path, image_size, img_mean, img_std, offload_video_to_cpu)
        readers.append(reader)
        return reader, reader.video_height, reader.video_width

    try:
        with patch.object(io_utils, 'load_video_frames_from_video_file_using_cv2', load):
            yield
    finally:
        for reader in readers:
            reader.close()
