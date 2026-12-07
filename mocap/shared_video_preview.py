"""GUI-thread leases over bounded, shared source-frame decoders.

Only identical files and decode settings share work. Timeline offsets stay in
VideoView: requests here always refer to native source frame indices.
"""
import os
from pathlib import Path
from PySide6.QtCore import QObject, QTimer, Signal
from .video_preview import PreviewDecoder

_POOL = {}


class _Worker(PreviewDecoder):
    def __init__(self, **options):
        super().__init__(**options)
        self.targets = {}

    def request_for(self, client, index):
        with self.condition:
            index = max(0, int(index))
            if self.length:index = min(index, self.length-1)
            self.targets[client] = index
            self.condition.notify()
            return self.cache.get(index)

    def release(self, client):
        with self.condition:
            self.targets.pop(client, None)
            self.condition.notify()

    def _indices(self):
        return list(dict.fromkeys(min(i, self.length-1) if self.length else i
                                  for i in self.targets.values()))

    def _next_wanted(self):
        indices = self._indices()
        # Serve every visible requested frame before bounded read-ahead.
        for step in range(max(1, (self.capacity-len(indices))//max(1,len(indices)))):
            for index in indices:
                wanted = index+step
                if wanted < self.length and wanted not in self.cache:return wanted
        return None

    def _obsolete(self, generation, wanted=None):
        with self.condition:
            if self.stopping or generation != self.generation:return True
            if wanted is None:return False
            indices=self._indices()
            ahead=max(1,(self.capacity-len(indices))//max(1,len(indices)))
            return not any(i <= wanted < i+ahead for i in indices)

    def _notify_frame(self, index):
        return index in self._indices()

    def _eviction_key(self):
        requested=set(self._indices())
        return next((k for k in self.cache if k not in requested), next(iter(self.cache)))


class _Entry(QObject):
    def __init__(self, key, path, options):
        super().__init__()
        self.key=key;self.clients=set();self.metadata=None;self.error=None
        self.worker=_Worker(**options)
        self.worker.opened.connect(self.opened)
        self.worker.available.connect(self.available)
        self.worker.failed.connect(self.failed)
        self.worker.change_source(path)

    def opened(self, generation, metadata):
        self.metadata=metadata
        for client in tuple(self.clients):client.opened.emit(client.generation,dict(metadata))

    def available(self, generation, index):
        for client in tuple(self.clients):
            if client.target == index:client.available.emit(client.generation,index)

    def failed(self, generation, message):
        self.error=message
        for client in tuple(self.clients):client.failed.emit(client.generation,message)

    def replay(self, client, generation):
        if client.entry is not self or client.generation != generation:return
        if self.metadata is not None:client.opened.emit(generation,dict(self.metadata))
        if self.error is not None:client.failed.emit(generation,self.error)

    def remove(self, client):
        self.clients.discard(client);self.worker.release(client)
        if self.clients:return
        entries=_POOL.get(self.key,[])
        if self in entries:entries.remove(self)
        if not entries:_POOL.pop(self.key,None)
        self.worker.stop();self.worker.wait();self.worker.deleteLater();self.deleteLater()


class SharedPreviewDecoder(QObject):
    available=Signal(int,int)
    opened=Signal(int,object)
    failed=Signal(int,str)

    def __init__(self, path=None, parent=None, budget_bytes=64*1024**2,
                 max_size=(1280,720), decoder_threads=2):
        super().__init__(parent)
        self.options=dict(budget_bytes=budget_bytes,max_size=tuple(max_size),decoder_threads=decoder_threads)
        self.budget=budget_bytes;self.entry=None;self.generation=0;self.path=None;self.target=0
        if path is not None:self.change_source(path)

    def start(self):pass  # Worker starts after the source has been selected.
    def wait(self):return True  # stop() releases only this view's lease.

    @property
    def length(self):return self.entry.worker.length if self.entry else 0
    @property
    def seek_count(self):return self.entry.worker.seek_count if self.entry else 0
    @property
    def decoded_count(self):return self.entry.worker.decoded_count if self.entry else 0

    def stop(self):
        entry,self.entry=self.entry,None
        if entry is not None:entry.remove(self)

    def change_source(self, path):
        self.stop();self.generation+=1;self.path=str(path);self.target=0
        resolved=Path(path).resolve()
        try:
            stat=resolved.stat();stamp=(stat.st_size,stat.st_mtime_ns)
        except OSError:stamp=None
        key=(os.path.normcase(str(resolved)),stamp,self.options['max_size'],self.budget,self.options['decoder_threads'])
        entries=_POOL.setdefault(key,[])
        # Four independently seeking clients fit even the smallest cache.
        entry=next((e for e in entries if e.error is None and len(e.clients)<4),None)
        if entry is None:
            entry=_Entry(key,str(resolved),self.options);entries.append(entry)
        self.entry=entry;entry.clients.add(self);entry.worker.request_for(self,0)
        if not entry.worker.isRunning():entry.worker.start()
        generation=self.generation
        QTimer.singleShot(0,lambda:entry.replay(self,generation))
        return generation

    def request(self, index):
        self.target=max(0,int(index))
        if self.length:self.target=min(self.target,self.length-1)
        return self.entry.worker.request_for(self,self.target) if self.entry else None

    def image(self, index):
        return self.entry.worker.image(index) if self.entry else None
