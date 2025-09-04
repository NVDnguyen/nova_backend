# widgets/blocked_dialog.py

from PyQt5.QtWidgets import QDialog, QVBoxLayout, QLabel, QHBoxLayout
from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtGui import QFont, QPixmap, QMovie
from utils.asset_manager import AssetManager
class BlockedDialog(QDialog):
    """
    Professional blocked UI dialog for unscanned products.
    - Semi-transparent red background
    - Warning icon
    - Flashing warning text
    - Modal, cannot be closed except programmatically
    """
    def __init__(self, parent=None, message="Detected unscanned product!\nPlease remove item from cart to continue."):
        super().__init__(parent)
        self.setWindowTitle("Cart Blocked")
        self.setModal(True)
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowCloseButtonHint)  # Disable X button
        self.setStyleSheet("""
            QDialog {
                background-color: rgba(200, 0, 0, 100);  /* semi-transparent red */
                border-radius: 20px;
            }
        """)

        # Layout
        layout = QVBoxLayout(self)
        layout.setContentsMargins(30, 30, 30, 30)
        layout.setSpacing(20)
        layout.setAlignment(Qt.AlignCenter)

        # Warning icon (can replace with a local png or gif)
        self.icon_label = QLabel(self)
        pixmap = QPixmap( AssetManager.get_icon_path("wtf", "vecteezy_warning")) 
        self.icon_label.setPixmap(pixmap.scaled(80, 80, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        self.icon_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.icon_label)

        # Flashing warning text
        self.label = QLabel(message, self)
        self.label.setAlignment(Qt.AlignCenter)
        self.label.setWordWrap(True)
        font = QFont("Arial", 15, QFont.Bold)
        self.label.setFont(font)
        self.label.setStyleSheet("color: white;")
        layout.addWidget(self.label)

        # Timer for flashing effect
        self._flash_state = True
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._flash_text)
        self.timer.start(600)  # flash every 0.6 seconds

        layout.addStretch(1)

    def _flash_text(self):
        """Toggle text visibility for flashing effect"""
        if self._flash_state:
            self.label.setStyleSheet("color: rgba(255,255,255,0);")
        else:
            self.label.setStyleSheet("color: white;")
        self._flash_state = not self._flash_state

    def set_message(self, message: str):
        """Update the warning message dynamically"""
        self.label.setText(message)


if __name__ == "__main__":
    import sys
    from PyQt5.QtWidgets import QApplication

    app = QApplication(sys.argv)

    # Tạo dialog test
    dialog = BlockedDialog(message="⚠ Warning! Unscanned product detected!\nPlease remove item from cart.")
    dialog.resize(400, 250) 
    dialog.show()

    sys.exit(app.exec_())
