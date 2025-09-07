from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QApplication, QSplashScreen
from PyQt5.QtGui import QPixmap

def splash_screen_init(self):
    screen = QApplication.primaryScreen()
    if not screen:
        print("Error: No primary screen detected")
        self.splash = None
        return

    screen_geom = screen.availableGeometry()
    splash_pix = QPixmap(screen_geom.size())
    splash_pix.fill(Qt.transparent)  

    self.splash = QSplashScreen(splash_pix)
    self.splash.setWindowFlags(Qt.WindowStaysOnTopHint | Qt.FramelessWindowHint)
    self.splash.showFullScreen()  
    QApplication.processEvents()
