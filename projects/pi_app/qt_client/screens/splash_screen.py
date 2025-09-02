# screens/splash_screen.py
# Simple loader screen with GIF animation or text

from PyQt5.QtWidgets import QWidget, QVBoxLayout, QLabel
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QMovie

class SplashScreen(QWidget):
    def __init__(self, message="Loading..."):
        super().__init__()
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Dialog)
        self.setAttribute(Qt.WA_TranslucentBackground)

        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignCenter)

        # --- Animated GIF Loader ---
        self.loader_label = QLabel(self)
        self.loader_label.setAlignment(Qt.AlignCenter)

        self.movie = QMovie("/home/pi/icc-25-nova/projects/pi_app/qt_client/assets/img/loader.gif")
        if not self.movie.isValid():
            self.loader_label.setText("⏳")
            self.loader_label.setStyleSheet("font-size: 32px;")
        else:
            self.loader_label.setMovie(self.movie)
            self.movie.start()

        layout.addWidget(self.loader_label)

        # --- Message text ---
        self.text_label = QLabel(message, self)
        self.text_label.setAlignment(Qt.AlignCenter)
        self.text_label.setStyleSheet("font-size: 16px; color: white;")
        layout.addWidget(self.text_label)

        self.setLayout(layout)

    def set_message(self, message: str):
        self.text_label.setText(message)

    def start(self):
        if self.movie and self.movie.isValid():
            self.movie.start()
        self.show()

    def stop(self):
        if self.movie and self.movie.isValid():
            self.movie.stop()
        self.hide()
