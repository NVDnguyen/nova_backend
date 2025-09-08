# screens/cart_screen.py

from PyQt5.QtWidgets import (QWidget, QHBoxLayout, QVBoxLayout, QGridLayout, QLabel, 
                             QPushButton, QFrame, QLineEdit, QComboBox, QSpacerItem, QBoxLayout,
                             QSizePolicy, QScrollArea)
from PyQt5.QtCore import Qt, pyqtSignal, QPropertyAnimation, QPoint, QSize, QObject
from widgets.product_widget import ProductWidget
from PyQt5.QtGui import QIcon
from PyQt5 import QtCore
from utils.asset_manager import AssetManager
from widgets.touchscroll_area import TouchScrollArea
from PyQt5.QtCore import QTimer
from utils.camera_auto import CameraAuto
from config.settings import settings
from utils.load_motion_reader import LoadMotionReader
class CartScreen(QWidget):
    """
    A QWidget representing the entire cart screen, including product list and order summary.
    """
    quantity_changed = pyqtSignal(int, int)  # product_id, change
    product_removed = pyqtSignal(int)        # product_id
    barcode_added = pyqtSignal(str)

    def __init__(self, parent=None, currency="VND"):
        super().__init__(parent)
        self.currency = currency
        self.summary_visible = True  # Track summary panel visibility
        self.is_animating = False   # Track if animation is in progress
        self.init_ui()    
        self.camera_auto = None 
        self.refresh_callback = None
        
       

    
    def init_ui(self):
        self.main_layout = QBoxLayout(QBoxLayout.LeftToRight, self)
        self.main_layout.setContentsMargins(8, 8, 8, 8)
        self.main_layout.setSpacing(10)
        
        self.cart_scroll = TouchScrollArea()
        self.cart_scroll.setWidgetResizable(True)
        # Left Panel: Shopping Cart
        self.cart_panel = self._create_cart_panel()
        self.cart_scroll.setWidget(self.cart_panel)
        self.main_layout.addWidget(self.cart_scroll, 7)

        # Right Panel: Order Summary
        self.summary_panel = self._create_summary_panel()
        self.summary_scroll = QScrollArea()
        self.summary_scroll.setWidgetResizable(True)
        self.summary_scroll.setWidget(self.summary_panel)
        self.main_layout.addWidget(self.summary_scroll, 3)

        # Bubble toggle button
        self.bubble_toggle_btn = QPushButton(self)
        self.bubble_toggle_btn.setIcon(AssetManager.get_icon("navigation", "arrow_right"))
        self.bubble_toggle_btn.setFixedSize(48, 48)
        self.bubble_toggle_btn.setAttribute(Qt.WA_TransparentForMouseEvents, False)
        self.bubble_toggle_btn.setFocusPolicy(Qt.NoFocus)
        self.bubble_toggle_btn.setStyleSheet("""
            QPushButton {
                border-radius: 24px;
                background-color: rgba(0, 0, 0, 80);
                color: white;
            }
            QPushButton:hover {
                background-color: rgba(0, 0, 0, 120);
            }
        """)
        self.bubble_toggle_btn.setCursor(Qt.PointingHandCursor)
        self.bubble_toggle_btn.clicked.connect(self.toggle_summary)
        self.bubble_toggle_btn.raise_()
        
    def _create_cart_panel(self):
        """Creates the left panel for the shopping cart items."""
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(8)

        # --- Top fixed: item count + barcode ---
        top_fixed = QWidget()
        top_fixed_layout = QVBoxLayout(top_fixed)
        top_fixed_layout.setContentsMargins(0, 0, 0, 0)
        top_fixed_layout.setSpacing(8)

        # Item count
        top_row = QHBoxLayout()
        self.item_count_label = QLabel("0 Items")
        self.item_count_label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.item_count_label.setStyleSheet("font-size: 13px; font-weight: bold;")
        top_row.addWidget(self.item_count_label, alignment=Qt.AlignRight)
        top_fixed_layout.addLayout(top_row)

        # Barcode row container
        barcode_widget = QFrame()
        barcode_widget.setFrameShape(QFrame.StyledPanel)
        barcode_widget.setStyleSheet("""
            QFrame {
                background: #f5f5f5;
                border-radius: 8px;
                padding: 8px;
            }
        """)
        barcode_layout = QHBoxLayout(barcode_widget)
        barcode_layout.setContentsMargins(6, 6, 6, 6)
        barcode_layout.setSpacing(12)

        # Back to Home button
        self.continue_shopping_button = QPushButton()
        self.continue_shopping_button.setIcon(AssetManager.get_icon("navigation", "back"))
        self.continue_shopping_button.setMinimumSize(50, 50)
        self.continue_shopping_button.setMaximumSize(50, 50)
        self.continue_shopping_button.setIconSize(QtCore.QSize(28, 28))
        self.continue_shopping_button.setCursor(Qt.PointingHandCursor)
        self.continue_shopping_button.setStyleSheet("border: none;")
        barcode_layout.addWidget(self.continue_shopping_button)

        # Spacer / notify label
        self.notify = QLabel("Pending: Wait scan product!")
        self.notify.setWordWrap(True)
        self.notify.setAlignment(Qt.AlignCenter)
        self.notify.setStyleSheet("""
            QLabel {
                font-size: 14px;
                border: 1px solid #d0d0d0;
                border-radius: 6px;
                padding: 6px 12px;
                background: #ffffff;
            }
            .spending {
                color: #d32f2f;  /* Red highlight */
                font-weight: bold;
            }
        """)
        barcode_layout.addWidget(self.notify, 1)  # Stretch to take center space

        # Scan with Camera button
        self.camera_btn = QPushButton("Scan with Camera")
        self.camera_btn.setObjectName("camera_scan_button")
        self.camera_btn.setMinimumHeight(36)
        self.camera_btn.setStyleSheet("""
            QPushButton {
                font-size: 14px; 
                padding: 6px 12px; 
                border-radius: 6px; 
                background: #eaf6ff; 
                border: 1.5px solid #7bb1e0;
            }
            QPushButton:hover {
                background: #d0ebff;
            }
            QPushButton:pressed {
                background: #a3d8ff;
            }
        """)
        barcode_layout.addWidget(self.camera_btn)

        top_fixed_layout.addWidget(barcode_widget)
        layout.addWidget(top_fixed)

        # --- Scrollable part: headers + products ---
        scroll_content = QWidget()
        scroll_layout = QVBoxLayout(scroll_content)
        scroll_layout.setContentsMargins(0, 0, 0, 0)
        scroll_layout.setSpacing(8)

        # Column headers
        self.column_headers_widget = QWidget()
        columns_layout = QHBoxLayout(self.column_headers_widget)
        columns_layout.setContentsMargins(0, 0, 0, 0)
        columns_layout.setSpacing(2)
        columns_layout.addWidget(QLabel("PRODUCT DETAILS"), 4)
        columns_layout.addStretch(3)
        columns_layout.addWidget(QLabel("QUANTITY"), 2, alignment=Qt.AlignCenter)
        columns_layout.addWidget(QLabel("PRICE"), 2, alignment=Qt.AlignCenter)
        columns_layout.addWidget(QLabel("TOTAL"), 2, alignment=Qt.AlignRight)
        for label in self.column_headers_widget.findChildren(QLabel):
            if not label.objectName():
                label.setObjectName("header_label")
                label.setStyleSheet("font-size: 12px; font-weight: bold;")
        scroll_layout.addWidget(self.column_headers_widget)

        separator = QFrame()
        separator.setFrameShape(QFrame.HLine)
        separator.setObjectName("separator")
        scroll_layout.addWidget(separator)

        # Product list
        self.products_container = QWidget()
        self.products_layout = QVBoxLayout(self.products_container)
        self.products_layout.setContentsMargins(0, 0, 0, 0)
        self.products_layout.setSpacing(8)
        scroll_layout.addWidget(self.products_container)

        # Inner scroll area
        inner_scroll = TouchScrollArea()
        inner_scroll.setWidgetResizable(True)
        inner_scroll.setWidget(scroll_content)
        layout.addWidget(inner_scroll, 1)
        
        return panel

    def set_cart_status(self, msg, highlight_spending=None):
        """Set cart notify message; optional spending amount highlighted in red."""
        if not msg:
            self.notify.setText("Pending: ...")
        else:
            if highlight_spending:
                self.notify.setText(f"Pending: {msg}")
            else:
                self.notify.setText(msg)

        
    def _on_animation_finished(self, hide):
        """Handle animation completion."""
        if hide:
            self.summary_scroll.hide()
        self.summary_visible = not hide
        self.is_animating = False
       
        
    def toggle_summary(self):
        """Toggle the order summary panel with slide animation."""
        if self.is_animating:
            return  

        self.is_animating = True

        if self.summary_visible:
            # --- Hide Summary ---
            start_width = self.summary_scroll.width()
            end_width = 0
            hide = True
            self.bubble_toggle_btn.setIcon(AssetManager.get_icon("navigation", "arrow_left"))
        else:
            # --- Show Summary ---
            start_width = 0
            end_width = 180  
            hide = False
            self.summary_scroll.show()
            self.bubble_toggle_btn.setIcon(AssetManager.get_icon("navigation", "arrow_right"))

        self.anim = QPropertyAnimation(self.summary_scroll, b"minimumWidth")
        self.anim.setDuration(300)
        self.anim.setStartValue(start_width)
        self.anim.setEndValue(end_width)
        self.anim.finished.connect(lambda: self._on_animation_finished(hide))
        self.anim.start()

         
    def _create_summary_panel(self):
        """Creates the right panel for the order summary."""
        panel = QFrame()
        panel.setObjectName("main_frame")
        panel.setMinimumWidth(180)  # Lowered for small screens
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(8)

        # --- Top Row: Title ---
        top_row = QHBoxLayout()
        title = QLabel("Order Summary")
        title.setObjectName("title_label")
        title.setStyleSheet("font-size: 17px; font-weight: bold;")
        top_row.addWidget(title)

        top_row.addStretch()

        layout.addLayout(top_row)

        layout.addSpacing(6)

        separator = QFrame()
        separator.setFrameShape(QFrame.HLine)
        separator.setObjectName("separator")
        layout.addWidget(separator)

        # Subtotal
        subtotal_layout = QHBoxLayout()
        self.summary_items_header_label = QLabel("ITEMS 0")
        self.summary_items_header_label.setStyleSheet("font-size: 13px;")
        subtotal_layout.addWidget(self.summary_items_header_label)
        self.subtotal_label = QLabel(f"{self.currency} 0.00")
        self.subtotal_label.setAlignment(Qt.AlignRight)
        self.subtotal_label.setStyleSheet("font-size: 13px;")
        subtotal_layout.addWidget(self.subtotal_label)
        layout.addLayout(subtotal_layout)

        # Promo Code
        promo_label = QLabel("PROMO CODE")
        promo_label.setStyleSheet("font-size: 12px;")
        layout.addWidget(promo_label)
        self.promo_code_input = QLineEdit()
        self.promo_code_input.setPlaceholderText("Enter your code")
        self.promo_code_input.setMinimumHeight(36)
        self.promo_code_input.setStyleSheet("font-size: 13px;")
        layout.addWidget(self.promo_code_input)
        self.apply_button = QPushButton("APPLY")
        self.apply_button.setObjectName("apply_button")
        self.apply_button.setMinimumHeight(40)
        self.apply_button.setStyleSheet("font-size: 14px;")
        layout.addWidget(self.apply_button)

        layout.addSpacing(6)

        # Total Cost
        total_layout = QHBoxLayout()
        total_label = QLabel("TOTAL COST")
        total_label.setStyleSheet("font-size: 13px;")
        total_layout.addWidget(total_label)
        self.total_cost_label = QLabel(f"{self.currency} 0.00")
        self.total_cost_label.setObjectName("total_cost_label")
        self.total_cost_label.setAlignment(Qt.AlignRight)
        self.total_cost_label.setStyleSheet("font-size: 15px; font-weight: bold;")
        total_layout.addWidget(self.total_cost_label)
        layout.addLayout(total_layout)

        layout.addStretch()

        # Checkout Button
        self.checkout_button = QPushButton("CHECKOUT")
        self.checkout_button.setObjectName("checkout_button")
        self.checkout_button.setMinimumHeight(48)
        self.checkout_button.setStyleSheet("font-size: 16px; min-width: 120px;")
        layout.addWidget(self.checkout_button)

        return panel

    def clear_products_layout(self):
        """Safely removes all product widgets but keep the stretch at the end."""
        if not hasattr(self, "products_layout") or self.products_layout is None:
            print("⚠️ products_layout not ready, skip clearing.")
            return
        try:
            count = self.products_layout.count()
        except RuntimeError:
            print("⚠️ products_layout already deleted, skip clearing.")
            self.products_layout = None
            return

        for i in reversed(range(count)):
            item = self.products_layout.itemAt(i)
            if item is None:
                continue
            widget = item.widget()
            if widget:
                widget.deleteLater()
            self.products_layout.takeAt(i)


    def set_camera_scan_callback(self, callback):
        debounce_timer = QTimer()  
        debounce_timer.setSingleShot(True)
        debounce_timer.setInterval(200)
        """Expose the clicked event for the camera scan button."""
        def debounced_continue():
            if not debounce_timer.isActive():
                debounce_timer.start()
                callback()
        self.camera_btn.clicked.connect(debounced_continue)
        self.camera_auto = CameraAuto(camera_callback=debounced_continue,gpio_pin=settings.CAMERA_TRIGGER_PIN, interval=settings.CAMERA_INTERVAL_MS)
        
    def set_refresh_callback(self, callback):
        """Set callback for refresh button."""
        self.refresh_callback = callback

    def showEvent(self, event):
        super().showEvent(event)

    def set_cart_products(self, products):
        """Set the products in the cart and update the UI safely."""
        if not hasattr(self, "products_layout") or self.products_layout is None:
            print("⚠️ Cannot set products, layout not initialized.")
            return

        # Clear existing products
        self.clear_products_layout()
        self.product_widgets = {}
        # --- Add placeholder at TOP ---
        top_placeholder = self._create_placeholder_widget(
            AssetManager.get_gif_path("ads", "ads3"), height=60
        )
        self.products_layout.addWidget(top_placeholder)
        # Set currency from first product, or default to VND
        if products and 'currency' in products[0]:
            self.currency = products[0]['currency']
        else:
            self.currency = "VND"

        count = 0
        subtotal = 0.0

        for product_data in products:
            product_widget = ProductWidget(product_data)
            from functools import partial
            product_widget.plus_button.clicked.connect(partial(self.change_quantity, product_data['id'], 1))
            product_widget.minus_button.clicked.connect(partial(self.change_quantity, product_data['id'], -1))
            # product_widget.remove_button.clicked.connect(partial(self.remove_product, product_data['id']))
            self.products_layout.addWidget(product_widget)
            self.product_widgets[product_data['id']] = product_widget

            qty = int(product_data.get('quantity', 0))
            price = float(str(product_data.get('price', 0)))
            subtotal += qty * price
            count += qty
        # --- Add placeholder at BOTTOM ---
        bottom_placeholder_cb = self.refresh_callback if callable(self.refresh_callback) else None

        bottom_placeholder = self._create_placeholder_widget(
            AssetManager.get_gif_path("ads", "ads1"), height=50, callback = bottom_placeholder_cb
        )
        self.products_layout.addWidget(bottom_placeholder)   

        
        self.item_count_label.setText(f"{count} Items")
        self.summary_items_header_label.setText(f"ITEMS {count}")
        self.subtotal_label.setText(f"vnd {subtotal:.2f}")
        self.total_cost_label.setText(f"vnd {subtotal:.2f}")

        self.cart_panel.update()
        self.cart_panel.repaint()
        self.update()
        self.repaint()



    def change_quantity(self, product_id, change):
        """Emit a signal to main to change the quantity of a product in the cart."""
        self.quantity_changed.emit(product_id, change)

    def remove_product(self, product_id):
        """Emit a signal to main to remove a product from the cart."""
        self.product_removed.emit(product_id)
        
    def set_checkout_callback(self, callback):
        """Set a callback function for the checkout button."""
        debounce_timer = QTimer()  
        debounce_timer.setSingleShot(True)
        debounce_timer.setInterval(200)
        def debounced_checkout():
            if not debounce_timer.isActive():
                debounce_timer.start()
                callback()
        self.checkout_button.clicked.connect(debounced_checkout)

    def set_continue_shopping_callback(self, callback):
        """Set a callback function for the continue shopping button."""
        debounce_timer = QTimer()  
        debounce_timer.setSingleShot(True)
        debounce_timer.setInterval(200)
        def debounced_continue():
            if not debounce_timer.isActive():
                debounce_timer.start()
                callback()
        self.continue_shopping_button.clicked.connect(debounced_continue)
  

    def _create_placeholder_widget(self, gif_path, height=50, callback=None):
        from widgets.holdable_place_holder import HoldablePlaceholder  
        placeholder = HoldablePlaceholder(gif_path, height=height, callback=callback)

        return placeholder
    
    def resizeEvent(self, event):
        super().resizeEvent(event)
        # Responsive layout
        breakpoint = 750
        is_narrow = self.width() < breakpoint
        current_direction = self.main_layout.direction()

        if is_narrow and current_direction != QBoxLayout.TopToBottom:
            self.main_layout.setDirection(QBoxLayout.TopToBottom)
            self.main_layout.setStretch(0, 0)
            self.main_layout.setStretch(1, 1)
            self.column_headers_widget.hide()
            self.summary_panel.setMinimumWidth(0)
            self.cart_scroll.setMaximumHeight(320)
            self.summary_panel.layout().setSpacing(12)
        elif not is_narrow and current_direction != QBoxLayout.LeftToRight:
            self.main_layout.setDirection(QBoxLayout.LeftToRight)
            self.main_layout.setStretch(0, 7)
            self.main_layout.setStretch(1, 3)
            self.column_headers_widget.show()
            self.summary_panel.setMinimumWidth(180)
            self.cart_scroll.setMaximumHeight(16777215)
            self.summary_panel.layout().setSpacing(8)
        # Position bubble button (bottom-left corner, margin 12px)
        margin = 12
        btn_w = self.bubble_toggle_btn.width()
        btn_h = self.bubble_toggle_btn.height()
        x = margin
        y = self.height() - btn_h - margin
        self.bubble_toggle_btn.move(x, y)




