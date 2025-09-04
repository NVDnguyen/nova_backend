# screens/thanks.py
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QLabel, QPushButton, QScrollArea, QFrame, QHBoxLayout,
    QLineEdit, QFormLayout, QMessageBox
)
from PyQt5.QtGui import QMovie
from PyQt5.QtCore import Qt, QSize, pyqtSignal
import datetime
import smtplib
from email.message import EmailMessage

class ThankYouScreen(QWidget):
    go_home = pyqtSignal()  

    def __init__(self, bill: dict, parent=None):
        super().__init__(parent)
        self.bill = bill
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignTop)

        # GIF thank you
        gif_label = QLabel()
        gif_label.setAlignment(Qt.AlignCenter)
        movie = QMovie("assets/thank_you.gif")
        movie.setScaledSize(QSize(300, 150))
        gif_label.setMovie(movie)
        movie.start()
        layout.addWidget(gif_label)

        # Title
        title = QLabel("Payment Successful 🎉")
        title.setAlignment(Qt.AlignCenter)
        title.setStyleSheet("font-size: 20px; font-weight: bold;")
        layout.addWidget(title)

        # Bill container
        bill_area = QScrollArea()
        bill_area.setWidgetResizable(True)
        bill_container = QFrame()
        bill_layout = QVBoxLayout(bill_container)

        # Add date/time
        now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        date_label = QLabel(f"Date: {now}")
        date_label.setStyleSheet("font-size: 14px; font-weight: bold;")
        bill_layout.addWidget(date_label)

        # Add each item
        items = self.bill.get("items", [])
        for idx, item in enumerate(items, 1):
            item_label = QLabel(
                f"{idx}. {item.get('name')} - {item.get('subtitle','')} | "
                f"Qty: {item.get('quantity')} | Price: {item.get('price'):.2f} {item.get('currency','VND')}"
            )
            item_label.setStyleSheet("font-size: 13px;")
            bill_layout.addWidget(item_label)

        # Subtotal, shipping, total
        subtotal_label = QLabel(f"Subtotal: {self.bill.get('subtotal',0):.2f}")
        shipping_label = QLabel(f"Shipping: {self.bill.get('shipping_cost',0):.2f}")
        total_label = QLabel(f"Total: {self.bill.get('total_cost',0):.2f}")
        for lbl in (subtotal_label, shipping_label, total_label):
            lbl.setStyleSheet("font-size: 14px; font-weight: bold;")
            bill_layout.addWidget(lbl)

        bill_area.setWidget(bill_container)
        layout.addWidget(bill_area, stretch=1)

        # Email input + Buttons
        email_layout = QHBoxLayout()
        self.email_input = QLineEdit()
        self.email_input.setPlaceholderText("Enter your email to receive the bill")
        self.send_email_btn = QPushButton("Send bill to email")
        self.home_btn = QPushButton("Home")
        email_layout.addWidget(self.email_input, stretch=2)
        email_layout.addWidget(self.send_email_btn)
        email_layout.addWidget(self.home_btn)
        layout.addLayout(email_layout)

        # Instruction
        instruction = QLabel(
            "Please proceed to the exit gate.\n"
            "Stand straight to scan the QR code of your cart\n"
            "for 2-step verification before leaving the supermarket."
        )
        instruction.setAlignment(Qt.AlignCenter)
        instruction.setStyleSheet("font-size: 13px; color: gray; margin-top: 15px;")
        layout.addWidget(instruction)

        # Connections
        self.home_btn.clicked.connect(self.go_home.emit)
        self.send_email_btn.clicked.connect(self.send_bill_email)

    def send_bill_email(self):
        recipient = self.email_input.text().strip()
        if not recipient:
            QMessageBox.warning(self, "Error", "Please enter a valid email")
            return

        try:
            msg = EmailMessage()
            msg['Subject'] = "Your Purchase Bill"
            msg['From'] = "store@example.com"   # replace with real sender
            msg['To'] = recipient

            # Compose bill content
            content = f"Thank you for your purchase!\n\nDate: {datetime.datetime.now()}\n\n"
            for idx, item in enumerate(self.bill.get("items", []), 1):
                content += (
                    f"{idx}. {item.get('name')} - {item.get('subtitle','')} | "
                    f"Qty: {item.get('quantity')} | Price: {item.get('price'):.2f} {item.get('currency','VND')}\n"
                )
            content += f"\nSubtotal: {self.bill.get('subtotal',0):.2f}"
            content += f"\nShipping: {self.bill.get('shipping_cost',0):.2f}"
            content += f"\nTotal: {self.bill.get('total_cost',0):.2f}"

            msg.set_content(content)

            # --- SMTP sending (example using Gmail, adjust as needed) ---
            with smtplib.SMTP_SSL('smtp.gmail.com', 465) as smtp:
                smtp.login("your_email@gmail.com", "app_password")  # replace with real credentials
                smtp.send_message(msg)

            QMessageBox.information(self, "Success", f"Bill sent to {recipient}!")
            self.email_input.clear()
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to send email:\n{e}")
