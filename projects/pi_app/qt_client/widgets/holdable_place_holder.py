# widgets/holdable_place_holder.py
from PyQt5.QtWidgets import QLabel, QSizePolicy
from PyQt5.QtCore import Qt, QSize, QTimer
from PyQt5.QtGui import QMovie

from PyQt5.QtWidgets import QLabel, QSizePolicy
from PyQt5.QtCore import Qt, QSize, QTimer
from PyQt5.QtGui import QMovie

class HoldablePlaceholder(QLabel):
    def __init__(self, gif_path, height=50, callback=None, parent=None):
        super().__init__(parent)
        self.setFixedHeight(height)
        self.setAlignment(Qt.AlignCenter)
        self.setStyleSheet("border-radius: 8px; background: black;")
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

        self._callback = callback
        self._hold_timer = QTimer(self)
        self._hold_timer.setSingleShot(True)
        self._hold_timer.timeout.connect(self._trigger_callback)

        # Load GIF
        self._movie = QMovie(gif_path)
        self.setMovie(self._movie)
        self._movie.start()

    def resizeEvent(self, event):
        self._movie.setScaledSize(QSize(self.width(), self.height()))
        super().resizeEvent(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._hold_timer.start(800)
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):
        if self._hold_timer.isActive():
            self._hold_timer.stop()
        super().mouseReleaseEvent(event)

    def _trigger_callback(self):
        if callable(self._callback):
            self._callback()

