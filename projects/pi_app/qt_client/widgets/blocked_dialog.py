from PyQt5.QtWidgets import QDialog, QVBoxLayout, QLabel, QPushButton
from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtGui import QFont


class BlockedDialog(QDialog):
    """
    Professional blocked UI dialog for unscanned products.
    - Semi-transparent red background
    - Flashing warning text
    - Modal, with a custom close button (X) to dismiss
    """
    def __init__(
        self,
        parent=None,
        message="Detected unscanned product!\nPlease remove item from cart to continue.",
        size: str = "large",  # "large" (default) or "small"
        on_close=None         # callback 
    ):
        super().__init__(parent)
        self.setWindowTitle("Cart Blocked")
        self.setModal(True)
        self.on_close = on_close   # lưu callback

        self.setStyleSheet("""
            QDialog {
                background-color: rgba(200, 0, 0, 100);  /* semi-transparent red */
                border-radius: 20px;
            }
        """)

        # Size options
        if size == "small":
            font_size = 10
            margins = 15
            button_size = 20
        else:  # large (default)
            font_size = 16
            margins = 40
            button_size = 24

        # Layout
        layout = QVBoxLayout(self)
        layout.setContentsMargins(margins, margins, margins, margins)
        layout.setSpacing(20)
        layout.setAlignment(Qt.AlignCenter)

        # Warning text (no icon)
        self.label = QLabel(message, self)
        self.label.setAlignment(Qt.AlignCenter)
        self.label.setWordWrap(True)
        font = QFont("Arial", font_size, QFont.Bold)
        self.label.setFont(font)
        self.label.setStyleSheet("color: white;")
        layout.addWidget(self.label)

        # Custom invisible close button
        self.close_button = QPushButton(" ", self)
        self.close_button.setFixedSize(button_size, button_size)
        self.close_button.clicked.connect(self._handle_close)

        self.close_button.setStyleSheet("""
            QPushButton {
                background-color: transparent;
                border: none;
            }
        """)

        # Timer for flashing effect
        self._flash_state = True
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._flash_text)
        self.timer.start(600)

        # Auto resize
        self.adjustSize()
        self.setSizePolicy(self.sizePolicy().Preferred, self.sizePolicy().Preferred)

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
        self.adjustSize()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.close_button.move(
            self.width() - self.close_button.width() - 5,
            self.height() - self.close_button.height() - 5
        )

    def _handle_close(self):
        if self.on_close:
            self.on_close()
        self.close()

if __name__ == "__main__":
    import sys
    from PyQt5.QtWidgets import QApplication

    app = QApplication(sys.argv)

    # Test giao diện to (mặc định)
    dialog_large = BlockedDialog(
        message="⚠ Warning!\nUnscanned product detected!\nPlease remove item from cart."
    )
    dialog_large.show()

    # Note: Since dialogs are modal, the second one won't show until the first is closed.
    # For testing both, comment out the first show() or run separately.

    # Test giao diện nhỏ
    # dialog_small = BlockedDialog(
    #     message="⚠ Small warning!\nUnscanned product.",
    #     size="small"
    # )
    # dialog_small.move(500, 200)
    # dialog_small.show()

    sys.exit(app.exec_())