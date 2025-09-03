# screens/quantity_dialog.py

from PyQt5.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel, 
                           QPushButton, QSpinBox, QDialogButtonBox, QSizePolicy, QFrame)
from PyQt5.QtCore import pyqtSignal, Qt
from PyQt5.QtGui import QFont, QPixmap
from typing import Dict, Any, Optional
import requests


class QuantityDialog(QDialog):
    """
    Dialog for quantity input with validation and product information display.
    
    Provides:
    - Product information display (name, price, image)
    - Numeric input with validation (integer > 0)
    - Stepper controls for easy adjustment
    - Confirm/Cancel buttons
    - Clear visual feedback
    """
    
    # Signals
    quantityConfirmed = pyqtSignal(int)  # Emitted when user confirms quantity
    quantityCancelled = pyqtSignal()     # Emitted when user cancels
    
    def __init__(self, barcode: str = "", default_quantity: int = 1, product_info: Optional[Dict[str, Any]] = None, parent=None):
        super().__init__(parent)
        self.barcode = barcode
        self.default_quantity = max(1, default_quantity)
        self.product_info = product_info or {}
        
        self.setWindowTitle("Enter Quantity")
        self.setModal(True)
        
        # Make dialog stay on top and be prominent
        self.setWindowFlags(Qt.Dialog | Qt.WindowStaysOnTopHint)
        
        self.init_ui()
        self.setup_connections()
        
        # Focus on the spin box
        self.quantity_spinbox.setFocus()
        self.quantity_spinbox.selectAll()
    
    def init_ui(self):
        """Initialize the user interface."""
        layout = QVBoxLayout(self)
        layout.setSpacing(15)
        layout.setContentsMargins(20, 20, 20, 20)
        
        # Title
        title_label = QLabel("Enter Quantity")
        title_font = QFont()
        title_font.setPointSize(16)
        title_font.setBold(True)
        title_label.setFont(title_font)
        title_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(title_label)
        
        # Product information section
        if self.product_info:
            product_frame = self._create_product_info_frame()
            layout.addWidget(product_frame)
        elif self.barcode:
            # Fallback: just show barcode if no product info
            barcode_label = QLabel(f"Product Barcode: {self.barcode}")
            barcode_label.setAlignment(Qt.AlignCenter)
            barcode_label.setStyleSheet("color: #666; font-size: 12px; padding: 5px;")
            layout.addWidget(barcode_label)
        
        # Quantity input section
        quantity_layout = QVBoxLayout()
        
        # Label
        quantity_label = QLabel("Quantity:")
        quantity_label.setAlignment(Qt.AlignCenter)
        quantity_layout.addWidget(quantity_label)
        
        # Spinbox with custom styling
        spinbox_layout = QHBoxLayout()
        spinbox_layout.addStretch()
        
        self.quantity_spinbox = QSpinBox()
        self.quantity_spinbox.setMinimum(1)
        self.quantity_spinbox.setMaximum(999)
        self.quantity_spinbox.setValue(self.default_quantity)
        self.quantity_spinbox.setSingleStep(1)
        
        # Style the spinbox
        self.quantity_spinbox.setStyleSheet("""
            QSpinBox {
                font-size: 18px;
                padding: 8px;
                border: 2px solid #ccc;
                border-radius: 5px;
                min-width: 80px;
                text-align: center;
            }
            QSpinBox:focus {
                border-color: #4CAF50;
            }
            QSpinBox::up-button, QSpinBox::down-button {
                width: 20px;
                height: 20px;
            }
        """)
        
        spinbox_layout.addWidget(self.quantity_spinbox)
        spinbox_layout.addStretch()
        quantity_layout.addLayout(spinbox_layout)
        
        layout.addLayout(quantity_layout)
        
        # Quick quantity buttons
        quick_layout = QHBoxLayout()
        quick_layout.setSpacing(10)
        
        quick_label = QLabel("Quick select:")
        quick_label.setStyleSheet("font-size: 11px; color: #666;")
        quick_layout.addWidget(quick_label)
        
        for qty in [1, 2, 3, 5, 10]:
            btn = QPushButton(str(qty))
            btn.setMaximumWidth(40)
            btn.setStyleSheet("""
                QPushButton {
                    font-size: 12px;
                    padding: 5px;
                    border: 1px solid #ccc;
                    border-radius: 3px;
                    background: #f9f9f9;
                }
                QPushButton:hover {
                    background: #e9e9e9;
                }
                QPushButton:pressed {
                    background: #d9d9d9;
                }
            """)
            btn.clicked.connect(lambda checked, q=qty: self.quantity_spinbox.setValue(q))
            quick_layout.addWidget(btn)
        
        quick_layout.addStretch()
        layout.addLayout(quick_layout)
        
        # Spacer
        layout.addStretch()
        
        # Button box
        button_box = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        
        # Style buttons
        ok_button = button_box.button(QDialogButtonBox.Ok)
        cancel_button = button_box.button(QDialogButtonBox.Cancel)
        
        ok_button.setText("Confirm")
        ok_button.setStyleSheet("""
            QPushButton {
                background-color: #4CAF50;
                color: white;
                font-size: 14px;
                font-weight: bold;
                padding: 10px 20px;
                border: none;
                border-radius: 5px;
                min-width: 80px;
            }
            QPushButton:hover {
                background-color: #45a049;
            }
            QPushButton:pressed {
                background-color: #3d8b40;
            }
        """)
        
        cancel_button.setText("Cancel")
        cancel_button.setStyleSheet("""
            QPushButton {
                background-color: #f44336;
                color: white;
                font-size: 14px;
                padding: 10px 20px;
                border: none;
                border-radius: 5px;
                min-width: 80px;
            }
            QPushButton:hover {
                background-color: #da190b;
            }
            QPushButton:pressed {
                background-color: #c7190b;
            }
        """)
        
        layout.addWidget(button_box)
        
        # Store reference to button box
        self.button_box = button_box
    
    def _create_product_info_frame(self) -> QFrame:
        """Create a frame displaying product information."""
        frame = QFrame()
        frame.setFrameStyle(QFrame.StyledPanel)
        frame.setStyleSheet("""
            QFrame {
                background-color: #f8f9fa;
                border: 1px solid #dee2e6;
                border-radius: 8px;
                padding: 10px;
            }
        """)
        
        layout = QHBoxLayout(frame)
        layout.setContentsMargins(15, 15, 15, 15)
        layout.setSpacing(15)
        
        # Product image (if available)
        if self.product_info.get('product_img_url'):
            image_label = self._create_product_image_label()
            if image_label:
                layout.addWidget(image_label)
        
        # Product details
        details_layout = QVBoxLayout()
        
        # Product name
        if self.product_info.get('name'):
            name_label = QLabel(self.product_info['name'])
            name_font = QFont()
            name_font.setPointSize(14)
            name_font.setBold(True)
            name_label.setFont(name_font)
            name_label.setWordWrap(True)
            details_layout.addWidget(name_label)
        
        # Product subtitle
        if self.product_info.get('subtitle'):
            subtitle_label = QLabel(self.product_info['subtitle'])
            subtitle_label.setStyleSheet("color: #666; font-size: 12px;")
            subtitle_label.setWordWrap(True)
            details_layout.addWidget(subtitle_label)
        
        # Price information
        if self.product_info.get('price') is not None:
            price = self.product_info['price']
            currency = self.product_info.get('currency', 'VND')
            unit = self.product_info.get('unit', 'each')
            
            if currency == 'VND':
                price_text = f"{price:,.0f} {currency}"
            else:
                price_text = f"{price:.2f} {currency}"
                
            if unit != 'each':
                price_text += f" per {unit}"
                
            price_label = QLabel(price_text)
            price_font = QFont()
            price_font.setPointSize(12)
            price_font.setBold(True)
            price_label.setFont(price_font)
            price_label.setStyleSheet("color: #2e7d32;")
            details_layout.addWidget(price_label)
        
        # Barcode
        if self.product_info.get('barcode'):
            barcode_label = QLabel(f"Barcode: {self.product_info['barcode']}")
            barcode_label.setStyleSheet("color: #666; font-size: 10px;")
            details_layout.addWidget(barcode_label)
        
        # Stock information (if available)
        if self.product_info.get('quantity') is not None:
            stock = self.product_info['quantity']
            stock_label = QLabel(f"In stock: {stock}")
            stock_label.setStyleSheet("color: #666; font-size: 10px;")
            details_layout.addWidget(stock_label)
        
        details_layout.addStretch()
        layout.addLayout(details_layout)
        
        return frame
    
    def _create_product_image_label(self) -> Optional[QLabel]:
        """Create a label with the product image."""
        image_url = self.product_info.get('product_img_url')
        if not image_url:
            return None
        
        try:
            # Create placeholder label
            image_label = QLabel()
            image_label.setFixedSize(80, 80)
            image_label.setStyleSheet("""
                QLabel {
                    border: 1px solid #ddd;
                    border-radius: 4px;
                    background-color: white;
                }
            """)
            image_label.setAlignment(Qt.AlignCenter)
            image_label.setText("Loading...")
            
            # Try to load the image (simplified - in production you'd want async loading)
            if image_url.startswith(('http://', 'https://')):
                try:
                    response = requests.get(image_url, timeout=2)
                    if response.status_code == 200:
                        pixmap = QPixmap()
                        if pixmap.loadFromData(response.content):
                            # Scale the image to fit the label
                            scaled_pixmap = pixmap.scaled(
                                image_label.size(), 
                                Qt.KeepAspectRatio, 
                                Qt.SmoothTransformation
                            )
                            image_label.setPixmap(scaled_pixmap)
                            image_label.setText("")  # Clear loading text
                        else:
                            image_label.setText("No Image")
                    else:
                        image_label.setText("No Image")
                except:
                    image_label.setText("No Image")
            else:
                # Local file path
                pixmap = QPixmap(image_url)
                if not pixmap.isNull():
                    scaled_pixmap = pixmap.scaled(
                        image_label.size(), 
                        Qt.KeepAspectRatio, 
                        Qt.SmoothTransformation
                    )
                    image_label.setPixmap(scaled_pixmap)
                    image_label.setText("")
                else:
                    image_label.setText("No Image")
            
            return image_label
            
        except Exception:
            return None
    
    def setup_connections(self):
        """Setup signal connections."""
        self.button_box.accepted.connect(self._on_confirm)
        self.button_box.rejected.connect(self._on_cancel)
        
        # Allow Enter key to confirm
        self.quantity_spinbox.editingFinished.connect(self._on_editing_finished)
    
    def _on_confirm(self):
        """Handle confirm button click."""
        quantity = self.quantity_spinbox.value()
        if quantity > 0:
            self.quantityConfirmed.emit(quantity)
            self.accept()
        else:
            # This shouldn't happen due to spinbox minimum, but just in case
            self.quantity_spinbox.setFocus()
    
    def _on_cancel(self):
        """Handle cancel button click."""
        self.quantityCancelled.emit()
        self.reject()
    
    def _on_editing_finished(self):
        """Handle when editing is finished (e.g., Enter key pressed)."""
        # This could auto-confirm on Enter, but let's keep it simple
        pass
    
    def keyPressEvent(self, event):
        """Handle key press events."""
        # Allow Escape to cancel
        if event.key() == Qt.Key_Escape:
            self._on_cancel()
        # Allow Enter/Return to confirm
        elif event.key() in (Qt.Key_Enter, Qt.Key_Return):
            self._on_confirm()
        else:
            super().keyPressEvent(event)
    
    def showEvent(self, event):
        """Handle show event."""
        super().showEvent(event)
        # Ensure the spinbox has focus and text is selected
        self.quantity_spinbox.setFocus()
        self.quantity_spinbox.selectAll()


class SimpleQuantityDialog:
    """
    Simple utility class for showing quantity dialogs.
    """
    
    @staticmethod
    def get_quantity(barcode: str = "", default_quantity: int = 1, product_info: Optional[Dict[str, Any]] = None, parent=None) -> tuple[bool, int]:
        """
        Show a quantity dialog and return the result.
        
        Args:
            barcode: The barcode being processed
            default_quantity: Default quantity value
            product_info: Product information dictionary
            parent: Parent widget
            
        Returns:
            tuple: (confirmed: bool, quantity: int)
        """
        dialog = QuantityDialog(barcode, default_quantity, product_info, parent)
        result = dialog.exec_()
        
        if result == QDialog.Accepted:
            return True, dialog.quantity_spinbox.value()
        else:
            return False, 0
