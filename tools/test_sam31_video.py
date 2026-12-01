from pathlib import Path
import sys,importlib.util,tempfile
r=Path(__file__).resolve().parents[1];sys.path.insert(0,str(r))
from mocap.runtime_registry import activate
activate(r,'exmr')
sys.path.insert(0,str(r/'runtime_sam31'))
import cv2,numpy as np,torch
spec=importlib.util.spec_from_file_location('bounded',r/'mocap/sam31_video.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
from mocap.sam31_engine import windows_builder
windows_builder()
from sam3.model.io_utils import load_video_frames_from_video_file_using_cv2 as original
with tempfile.TemporaryDirectory() as tmp:
 p=Path(tmp)/'test.mp4';out=cv2.VideoWriter(str(p),cv2.VideoWriter_fourcc(*'mp4v'),30,(96,64))
 rng=np.random.default_rng(31)
 for _ in range(65):out.write(rng.integers(0,256,(64,96,3),dtype=np.uint8))
 out.release();ref,h,w=original(str(p),64,offload_video_to_cpu=True)
 lazy=m.VideoFrames(p,64,cache_bytes=3*64*64*4*4)
 for i in list(range(65))+list(range(64,-1,-1))+[0,32,64,6,6]:
  assert torch.equal(lazy[i],ref[i]), i
  assert len(lazy.cache)<=4
 assert torch.equal(lazy[torch.tensor([3,7,9])],ref[[3,7,9]])
 assert torch.equal(lazy[-1],ref[-1]);assert torch.equal(lazy[2:5],ref[2:5])
 lazy.close();assert not lazy.cache and not lazy.capture.isOpened()
 from sam3.model import io_utils
 old=io_utils.load_video_frames_from_video_file_using_cv2
 try:
  with m.bounded_video_loading():
   frames,_,_=io_utils.load_resource_as_video_frames(str(p),64,True)
   assert torch.equal(frames[33],ref[33])
   raise RuntimeError('injected cancellation')
 except RuntimeError:pass
 assert frames.closed and io_utils.load_video_frames_from_video_file_using_cv2 is old
 print('PASS exact upstream pixels: forward, backward, random, batches; bounded cache and cancellation cleanup')
