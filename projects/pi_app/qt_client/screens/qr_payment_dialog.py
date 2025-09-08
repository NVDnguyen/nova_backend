from PyQt5.QtWidgets import QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QWidget
from PyQt5.QtGui import QPixmap, QGuiApplication
from PyQt5.QtCore import Qt, pyqtSignal, QTimer
from PyQt5.QtWidgets import QMessageBox # Added for displaying messages
from widgets.toast_widget import show_success_toast, show_error_toast
from typing import Dict, Any, Callable

class QRPaymentDialog(QDialog):
    payment_confirmed = pyqtSignal(str)

    def __init__(self, order_id: str, qr_svg_string: str, api_client, parent=None):
        super().__init__(parent)
        self.order_id = order_id
        self.qr_svg_string = qr_svg_string
        self.api_client = api_client
        self.setWindowTitle("Complete Your Payment")
        self.setModal(True)
        self.setMinimumSize(300, 400)
        self.resize(320, 450)
        self.setWindowFlags(self.windowFlags() | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground, True)

        self.polling_timer = QTimer(self)
        self.polling_timer.setInterval(3000)
        self.polling_timer.timeout.connect(self._check_payment_status)

        self.init_ui()
        self.center()
        self.start_polling()
    def init_ui(self):
        container = QWidget(self)
        container.setObjectName("container")
        container.setStyleSheet(
            """
            QWidget#container {
                background-color: rgba(0, 0, 0, 220);
                border-radius: 14px;
            }
            """
        )

        container_layout = QVBoxLayout(container)
        container_layout.setContentsMargins(24, 24, 24, 24) 
        container_layout.setSpacing(16)

        # Central content group
        central_widget = QWidget()
        central_layout = QVBoxLayout(central_widget)
        central_layout.setContentsMargins(0, 0, 0, 0)
        central_layout.setSpacing(16)

        # Title
        title_label = QLabel("Scan to Pay")
        title_label.setAlignment(Qt.AlignCenter)
        title_label.setStyleSheet(
            """
            font-size: 18px;
            font-weight: 600;
            color: #ffffff;
            """
        )
        central_layout.addWidget(title_label)

        # QR Code
        self.qr_label = QLabel()
        self.qr_label.setAlignment(Qt.AlignCenter)
        self.qr_label.setFixedSize(200, 200)  # cố định, dễ cân đối
        self.qr_label.setStyleSheet(
            """
            background-color: #ffffff;
            border-radius: 12px;
            """
        )
        self.display_qr_svg(self.qr_svg_string)
        central_layout.addWidget(self.qr_label, 0, Qt.AlignHCenter)

        # Status
        self.status_label = QLabel("Waiting for payment...")
        self.status_label.setAlignment(Qt.AlignCenter)
        self.status_label.setStyleSheet(
            """
            font-size: 14px;
            color: #00bfff;
            margin-top: 8px;
            """
        )
        central_layout.addWidget(self.status_label)

        # Button mock
        self.mock_confirm_button = QPushButton("Simulate Payment Success")
        self.mock_confirm_button.setFixedHeight(40)
        self.mock_confirm_button.setStyleSheet(
            """
            QPushButton {
                font-size: 15px;
                font-weight: 500;
                color: #ffffff;
                background-color: #3498db;
                border: none;
                border-radius: 8px;
                padding: 6px 12px;
            }
            QPushButton:hover { background-color: #2980b9; }
            QPushButton:pressed { background-color: #1f618d; }
            """
        )
        self.mock_confirm_button.clicked.connect(self._on_mock_confirm_clicked)
        central_layout.addWidget(self.mock_confirm_button)

        # Add stretches around central content for vertical centering
        container_layout.addStretch(1)
        container_layout.addWidget(central_widget)
        container_layout.addStretch(1)

        # Layout chính của QDialog
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.addWidget(container)

    def center(self):
        qr = self.frameGeometry()
        cp = QGuiApplication.primaryScreen().availableGeometry().center()
        qr.moveCenter(cp)
        self.move(qr.topLeft())

    def display_qr_svg(self, svg_string: str):
        # QPixmap can load SVG directly from bytes
        pixmap = QPixmap()
        pixmap.loadFromData(svg_string.encode('utf-8'), "SVG")
        # Responsive: scale to label size
        self.qr_label.setPixmap(pixmap.scaled(self.qr_label.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation))

    def resizeEvent(self, event):
        # Ensure QR code scales with dialog
        if hasattr(self, 'qr_label') and hasattr(self, 'qr_svg_string'):
            self.display_qr_svg(self.qr_svg_string)
        super().resizeEvent(event)

    def update_status(self, status_text: str, style_color: str = "#3498db"):
        self.status_label.setText(status_text)
        self.status_label.setStyleSheet(f"font-weight: bold; color: {style_color};")

    def start_polling(self):
        """Starts the timer to poll for payment status."""
        if not self.polling_timer.isActive():
            print(f"Starting payment status polling for order {self.order_id}...")
            self._check_payment_status() # Check immediately on start
            self.polling_timer.start()

    def stop_polling(self):
        """Stops the polling timer."""
        if self.polling_timer.isActive():
            print("Stopping payment status polling.")
            self.polling_timer.stop()

    def _check_payment_status(self):
        """Method called by the timer to check the order status via API."""
        print(f"Checking status for order {self.order_id}...")
        try:
            response = self.api_client.get(f"/api/orders/{self.order_id}/status", retry_on_refresh=False)
            status_data = response.json()
            current_status = status_data.get("status")
            self.update_status(f"Status: {current_status.upper()}")

            if current_status == "paid":
                self.update_status("Payment Received! Processing order...", "#28a745")
                
            elif current_status == "completed":
                self.stop_polling()
                self.update_status("Order Completed!", "#28a745")
                QMessageBox.information(self, "Order Complete", "Your order has been successfully processed!")
                self.payment_confirmed.emit(self.order_id)
                self.accept() 
            
                
            elif current_status == "failed":
                self.stop_polling()
                self.update_status("Payment Failed!", "#dc3545")
                QMessageBox.critical(self, "Payment Failed", "Your payment could not be processed.")
                self.reject() # Close dialog
                show_error_toast(self,"Payment failed. Please try again.")

        except Exception as e:
            print(f"Error checking payment status: {e}")
            # We'll let the timer continue retrying in case of transient network errors.

    def _on_mock_confirm_clicked(self):
        self.mock_confirm_button.setEnabled(False) # Prevent multiple clicks
        self.payment_confirmed.emit(self.order_id)  
        self.accept() 

    def closeEvent(self, event):
        """Ensure the timer is stopped when the dialog is closed."""
        self.stop_polling()
        super().closeEvent(event)


