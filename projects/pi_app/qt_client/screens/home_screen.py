# screens/home_screen_v1.py
# Defines the UI for the home screen without serial communication features.

from PyQt5.QtWidgets import QWidget, QVBoxLayout, QLabel, QPushButton, QHBoxLayout, QBoxLayout, QScrollArea
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QPixmap

class HomeScreen(QWidget):
    def __init__(self):
        super().__init__()
        self._init_scrollable_ui()

    def _init_scrollable_ui(self):
        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        content = QWidget()
        self._init_ui(content)
        scroll.setWidget(content)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(scroll)
        self.setLayout(layout)

    def _init_ui(self, parent):
        layout = QVBoxLayout(parent)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(10)       
     
        # --- Image ---
        image_label = QLabel()
        image_label.setAlignment(Qt.AlignCenter)
        from utils.asset_manager import AssetManager
        welcome_path = AssetManager.get_image_path(category = "branding",name = "welcome")
        pixmap = QPixmap(welcome_path) 
        image_label.setPixmap(pixmap.scaledToWidth(420, Qt.SmoothTransformation))
        layout.addWidget(image_label)

        layout.addStretch()

        # --- Action Buttons ---
        self.action_buttons_layout = QBoxLayout(QBoxLayout.LeftToRight)
        self.view_cart_button = QPushButton("View Cart")
        self.view_cart_button.setObjectName("checkout_button")
        self.view_cart_button.setMinimumHeight(44)
        self.view_cart_button.setStyleSheet("font-size: 15px; min-width: 120px;")
        self.action_buttons_layout.addWidget(self.view_cart_button)

        self.map_button = QPushButton("Product Map")
        self.map_button.setObjectName("checkout_button")
        self.map_button.setMinimumHeight(44)
        self.map_button.setStyleSheet("font-size: 15px; min-width: 120px;")
        self.action_buttons_layout.addWidget(self.map_button)
        layout.addLayout(self.action_buttons_layout)

        self.login_button = QPushButton("Logout")
        self.login_button.setObjectName("link_button")
        self.login_button.setMinimumHeight(36)
        self.login_button.setStyleSheet("font-size: 14px;")
        layout.addWidget(self.login_button, alignment=Qt.AlignCenter)

        parent.setLayout(layout)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        is_narrow = self.width() < 400
        current_direction = self.action_buttons_layout.direction()
        if is_narrow and current_direction != QBoxLayout.TopToBottom:
            self.action_buttons_layout.setDirection(QBoxLayout.TopToBottom)
            self.action_buttons_layout.setSpacing(8)
        elif not is_narrow and current_direction != QBoxLayout.LeftToRight:
            self.action_buttons_layout.setDirection(QBoxLayout.LeftToRight)
            self.action_buttons_layout.setSpacing(4)

    def set_map_button_callback(self, callback):
        self.map_button.clicked.connect(callback)

    def set_view_cart_callback(self, callback):
        self.view_cart_button.clicked.connect(callback)

    def set_login_button_callback(self, callback):
        self.login_button.clicked.connect(callback)
        
        
    def append_serial_output(self, text):
        print("Append serial output called - but no serial output area in this version.")

    def set_serial_output(self, text):
        print("Set serial output called - but no serial output area in this version.")

    def clear_serial_output(self):
        print("Clear serial output called - but no serial output area in this version.")

    def _emit_serial_message(self):
        print("Emit serial message called - but no serial input in this version.")