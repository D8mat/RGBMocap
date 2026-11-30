"""Select one shared MAMMA identity with a box in each camera."""
import copy
from threading import Condition
import cv2
from PySide6.QtCore import Qt, QRectF, QPointF, QThread, Signal
from PySide6.QtGui import QImage, QPainter, QColor, QPen
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel,
    QComboBox, QSpinBox, QPushButton, QWidget, QDialogButtonBox)
from .mamma_selection import validate_selection, selected_people
from .result_artifacts import file_stat


class FrameReader(QThread):
    ready = Signal(int, object, object)
    failed = Signal(int, str)

    def __init__(self, parent):
        super().__init__(parent)
        self.condition = Condition()
        self.pending = None
        self.stopping = False

    def request(self, token, entry, time):
        with self.condition:
            self.pending = (token, copy.deepcopy(entry), time)
            self.condition.notify()

    def stop(self):
        with self.condition:
            self.stopping = True
            self.pending = None
            self.condition.notify()

    def run(self):
        while True:
            with self.condition:
                while self.pending is None and not self.stopping:
                    self.condition.wait()
                if self.stopping:
                    return
                token, entry, time = self.pending
                self.pending = None
            cap = None
            try:
                stamp = file_stat(entry['path'])
                cap = cv2.VideoCapture(entry['path'], cv2.CAP_FFMPEG,
                    [cv2.CAP_PROP_N_THREADS, 1, cv2.CAP_PROP_OPEN_TIMEOUT_MSEC, 1500,
                     cv2.CAP_PROP_READ_TIMEOUT_MSEC, 1500])
                cap.set(cv2.CAP_PROP_POS_FRAMES, round(time * entry['metadata']['fps']))
                ok, frame = cap.read()
                if not ok:
                    raise ValueError('Cannot read selection frame: ' + entry['id'])
                if file_stat(entry['path']) != stamp:
                    raise ValueError('Source video changed while reading the selection frame.')
                h, w = frame.shape[:2]
                scale = min(1., 1280 / w, 800 / h)
                frame = cv2.resize(frame, (max(1, round(w * scale)), max(1, round(h * scale))))
                frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                image = QImage(frame.data, frame.shape[1], frame.shape[0], frame.strides[0],
                               QImage.Format_RGB888).copy()
                self.ready.emit(token, image, stamp)
            except Exception as error:
                self.failed.emit(token, str(error))
            finally:
                if cap is not None:
                    cap.release()


class PersonCanvas(QWidget):
    selected = Signal(list)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.image = QImage()
        self.box = None
        self.anchor = None
        self.setMinimumSize(320, 200)
        self.setAccessibleName('Drag a box around the same person in every camera')

    def image_rect(self):
        if self.image.isNull():
            return QRectF()
        scale = min(self.width() / self.image.width(), self.height() / self.image.height())
        w, h = self.image.width() * scale, self.image.height() * scale
        return QRectF((self.width() - w) / 2, (self.height() - h) / 2, w, h)

    def normalized(self, point):
        rect = self.image_rect()
        return QPointF(min(1., max(0., (point.x() - rect.x()) / rect.width())),
                       min(1., max(0., (point.y() - rect.y()) / rect.height())))

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor('#181818'))
        rect = self.image_rect()
        if rect.isEmpty():
            return
        painter.drawImage(rect, self.image)
        if self.box:
            x1, y1, x2, y2 = self.box
            target = QRectF(rect.x() + x1 * rect.width(), rect.y() + y1 * rect.height(),
                            (x2 - x1) * rect.width(), (y2 - y1) * rect.height())
            painter.setPen(QPen(QColor('#55e699'), 2))
            painter.drawRect(target)
            painter.drawText(target.topLeft() + QPointF(4, 18), 'Selected person')

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton and self.image_rect().contains(event.position()):
            self.anchor = self.normalized(event.position())

    def mouseMoveEvent(self, event):
        if self.anchor is not None:
            point = self.normalized(event.position())
            self.box = [min(self.anchor.x(), point.x()), min(self.anchor.y(), point.y()),
                        max(self.anchor.x(), point.x()), max(self.anchor.y(), point.y())]
            self.update()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton and self.anchor is not None:
            self.mouseMoveEvent(event)
            self.anchor = None
            if self.box[2] - self.box[0] >= .005 and self.box[3] - self.box[1] >= .005:
                self.selected.emit(self.box[:])
            else:
                self.box = None
            self.update()


class PersonSelectionDialog(QDialog):
    def __init__(self, parent, entries, start, end, selection=None):
        super().__init__(parent)
        self.setWindowTitle('MAMMA — Select Person')
        self.entries = copy.deepcopy(entries)
        self.start, self.end = start, end
        self.people = [copy.deepcopy(p['cameras']) for p in selected_people(selection)] or [{}]
        self.rows = self.people[0]
        self.token = 0
        self.loading = False
        self.stamp = None
        self.result_selection = None
        layout = QVBoxLayout(self)
        note = QLabel('Keep each person number matched to the same person in every camera. '
                      'Choose a visible frame and draw a box for each person.')
        note.setWordWrap(True)
        layout.addWidget(note)
        bar = QHBoxLayout()
        self.camera = QComboBox()
        for entry in entries:
            self.camera.addItem(entry['id'])
        self.frame = QSpinBox()
        self.frame.setRange(0, max(0, round((end - start) * 30) - 1))
        self.frame.setAccessibleName('Selection frame within the common trim at 30 fps')
        bar.addWidget(QLabel('Camera'))
        bar.addWidget(self.camera, 1)
        bar.addWidget(QLabel('Frame (30 fps)'))
        bar.addWidget(self.frame)
        layout.addLayout(bar)
        people_bar = QHBoxLayout()
        people_bar.addWidget(QLabel('Selected people'))
        self.count = QSpinBox()
        self.count.setRange(1, 8)
        self.count.setValue(len(self.people))
        people_bar.addWidget(self.count)
        self.person = QComboBox()
        people_bar.addWidget(self.person, 1)
        for i in range(len(self.people)):
            self.person.addItem(f'Person {i + 1}')
        layout.addLayout(people_bar)
        self.canvas = PersonCanvas()
        layout.addWidget(self.canvas, 1)
        self.note = QLabel()
        self.note.setWordWrap(True)
        layout.addWidget(self.note)
        buttons = QHBoxLayout()
        clear = QPushButton('Clear This Camera')
        clear.clicked.connect(self.clear_camera)
        buttons.addWidget(clear)
        next_camera = QPushButton('Next Camera')
        next_camera.clicked.connect(lambda: self.camera.setCurrentIndex((self.camera.currentIndex() + 1) % len(entries)))
        buttons.addWidget(next_camera)
        self.buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        self.buttons.accepted.connect(self.save)
        self.buttons.rejected.connect(self.reject)
        buttons.addWidget(self.buttons)
        layout.addLayout(buttons)
        self.reader = FrameReader(self)
        self.reader.ready.connect(self.frame_ready)
        self.reader.failed.connect(self.frame_failed)
        self.reader.start()
        self.camera.currentIndexChanged.connect(self.change_camera)
        self.frame.valueChanged.connect(self.load_frame)
        self.canvas.selected.connect(self.select_box)
        area=self.screen().availableGeometry()
        self.resize(min(1000,area.width()-32),min(720,area.height()-64))
        self.person.currentIndexChanged.connect(self.change_person)
        self.count.valueChanged.connect(self.change_count)
        self.change_camera()

    def change_count(self, count):
        while len(self.people) < count:
            self.people.append({})
        while self.person.count() < count:
            self.person.addItem(f'Person {self.person.count() + 1}')
        while self.person.count() > count:
            self.person.removeItem(self.person.count() - 1)
        self.change_person(self.person.currentIndex())

    def change_person(self, index):
        self.rows = self.people[index]
        self.change_camera()

    def selection(self):
        people = [dict(version=1, cameras=rows) for rows in self.people[:self.count.value()]]
        return people[0] if len(people) == 1 else dict(version=2, people=people)

    def change_camera(self, *_):
        row = self.rows.get(self.entries[self.camera.currentIndex()]['id'])
        frame = round((row['time'] - self.start) * 30) if row else min(30, self.frame.maximum())
        self.frame.blockSignals(True)
        self.frame.setValue(max(0, min(self.frame.maximum(), frame)))
        self.frame.blockSignals(False)
        self.load_frame()

    def load_frame(self, *_):
        self.token += 1
        self.loading = True
        self.canvas.image = QImage()
        self.canvas.box = self.canvas.anchor = None
        self.canvas.update()
        self.note.setText('Loading camera frame…')
        self.buttons.button(QDialogButtonBox.Save).setEnabled(False)
        entry = self.entries[self.camera.currentIndex()]
        self.reader.request(self.token, entry, self.start + self.frame.value() / 30)

    def frame_ready(self, token, image, stamp):
        if token != self.token:
            return
        self.loading = False
        self.stamp = stamp
        self.canvas.image = image
        name = self.entries[self.camera.currentIndex()]['id']
        row = self.rows.get(name)
        if row and row['source_stat'] != stamp:
            self.rows.pop(name)
            row = None
        time = self.start + self.frame.value() / 30
        self.canvas.box = row['box'][:] if row and abs(row['time'] - time) < 1e-6 else None
        self.canvas.update()
        self.refresh()

    def frame_failed(self, token, message):
        if token == self.token:
            self.loading = False
            self.note.setText(message)
            self.buttons.button(QDialogButtonBox.Save).setEnabled(False)

    def select_box(self, box):
        if self.loading or self.canvas.image.isNull():
            return
        name = self.entries[self.camera.currentIndex()]['id']
        self.rows[name] = dict(time=self.start + self.frame.value() / 30,
                               box=box, source_stat=self.stamp[:])
        self.refresh()

    def clear_camera(self):
        self.rows.pop(self.entries[self.camera.currentIndex()]['id'], None)
        self.canvas.box = None
        self.canvas.update()
        self.refresh()

    def refresh(self):
        valid = True
        try:
            validate_selection(self.selection(), self.entries, self.start, self.end)
        except ValueError:
            valid = False
        for index, entry in enumerate(self.entries):
            self.camera.setItemText(index, entry['id'] + (' ✓' if entry['id'] in self.rows else ' — select'))
        name = self.entries[self.camera.currentIndex()]['id']
        row = self.rows.get(name)
        suffix = f" Saved prompt at {row['time']:.3f} s." if row else ' Draw a box around the person.'
        self.note.setText(f'Person {self.person.currentIndex() + 1}: {len(self.rows)}/{len(self.entries)} cameras selected.' + suffix)
        self.buttons.button(QDialogButtonBox.Save).setEnabled(valid and not self.loading and not self.canvas.image.isNull())

    def save(self):
        try:
            self.result_selection = validate_selection(self.selection(),
                self.entries, self.start, self.end, check_sources=True)
        except (OSError, ValueError) as error:
            self.note.setText(str(error))
            return
        self.accept()

    def done(self, result):
        self.token += 1
        self.reader.stop()
        self.reader.wait()
        super().done(result)
