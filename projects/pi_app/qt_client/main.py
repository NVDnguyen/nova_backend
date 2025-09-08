# main.py
# Virtual Keyboard Integration for QLineEdit
import os
import sys
from PyQt5.QtWidgets import QLineEdit, QApplication, QMainWindow
from PyQt5.QtCore import Qt, QProcess, QProcessEnvironment, QEvent, QTimer
from PyQt5.QtGui import QGuiApplication
os.environ["QT_IM_MODULE"] = "qtvirtualkeyboard"
def _has_qt_virtual_keyboard() -> bool:
    if os.environ.get("QT_IM_MODULE", "").lower() == "qtvirtualkeyboard":
        return True
    if sys.platform == "darwin":
        return True
    return False

from widgets.keyboard import get_keyboard,_AlphaNeumericVirtualKeyboard
OldQLineEdit=QLineEdit
class VirtualKeyboardLineEdit(OldQLineEdit):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._keyboard_process = None
        self.setAttribute(Qt.WA_InputMethodEnabled, True)
        self._use_qt_vk = _has_qt_virtual_keyboard()
        self._custom_keyboard = get_keyboard(source=self)
        self._custom_keyboard.setWindowFlags(Qt.Popup | Qt.FramelessWindowHint)
        self._custom_keyboard.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self._keyboard_showing = False  # Track if keyboard is being shown
    def focusInEvent(self, a0):
        super().focusInEvent(a0)
        print("focused")
    def mousePressEvent(self, event: QEvent):
        super().mousePressEvent(event)
        print("clicked")
        print(not self._keyboard_showing)
        print(self._custom_keyboard.isHidden)
        print(not self._custom_keyboard.hasFocus())
        if not self._keyboard_showing or self._custom_keyboard.isHidden or not self._custom_keyboard.hasFocus():
            self._keyboard_showing = True
            self._custom_keyboard.display(source=self)
            self._custom_keyboard.raise_()
            self._custom_keyboard.show()

    def focusOutEvent(self, event: QEvent):
        super().focusOutEvent(event)
        # Option A: try immediate query (often works)
        # new = QApplication.focusWidget()
        # print("focusOutEvent immediate -> new focus:", new)
        # super().focusOutEvent(event)
        # Only hide keyboard if we're not currently showing it
        # This prevents the keyboard from closing when it gains focus
        if self._custom_keyboard.hasFocus() or self.hasFocus():
            return
        if self._custom_keyboard and not self._keyboard_showing:
            self.closeKeyboard()
        # Reset the flag after a short delay to allow keyboard to be closed normally
        if self._keyboard_showing:
            QTimer.singleShot(100, lambda: setattr(self, '_keyboard_showing', False))

    def closeKeyboard(self):
        """Method to manually close the keyboard"""
        if self._custom_keyboard:
            self._custom_keyboard.hide()
            self._keyboard_showing = False
         
from PyQt5 import QtWidgets
QtWidgets.QLineEdit = VirtualKeyboardLineEdit
# main.py
# The main application logic (activity).

import sys
import time
import json     # For formatting data for POST requests
from decimal import Decimal # For precise financial calculations
import requests # For making HTTP requests to the backend
import signal
from contextlib import contextmanager
import logging
import subprocess

from PyQt5.QtWidgets import QApplication, QMainWindow, QLabel, QSplashScreen,  QStackedWidget, QWidget, QVBoxLayout, QPushButton, QMessageBox, QInputDialog, QDialog, QSizePolicy, QHBoxLayout, QProgressBar
from PyQt5.QtCore import pyqtSlot, Qt, QTimer, QThreadPool
from PyQt5.QtGui import QPixmap, QFont, QPainter, QLinearGradient, QColor
# Import the UI definition and stylesheet
from utils.api_client import ApiClient
from utils.load_motion_reader import LoadMotionReader
from config.settings import settings
from config.stylesheet import STYLESHEET
from screens.home_screen import HomeScreen
from screens.auth_screen import AuthScreen
from screens.cart_screen import CartScreen
from screens.map_screen import MapScreen
from screens.camera_scan_screen import CameraScanScreen
from widgets.product_widget import ProductWidget
from widgets.toast_widget import show_info_toast, show_success_toast, show_warning_toast, show_error_toast
from utils.event_controller import EventController
from PyQt5.QtCore import pyqtSignal
from utils.product import Product
from widgets.blocked_dialog import BlockedDialog

class ShoppingCartApp(QMainWindow):
    serial_state_changed = pyqtSignal(int, float, float)  # weight, last_stable_weight, state
    def __init__(self):
        super().__init__()          
        steps = [
            "Init API client",
            "Setup UI",
            "Create Home Screen",
            "Create Cart Screen",
            "Create Auth Screen",
            "Create Map Screen",
            "Fetch products",
            "Connect signals",
            "Setup serial threads",
            "Finalize"
        ]
    
        total = len(steps)

        def print_progress(step_idx, step_name):
            percent = int((step_idx / total) * 100)
            bar_length = 40
            filled = int(bar_length * percent // 100)
            bar = "#" * filled + "-" * (bar_length - filled)
            sys.stdout.write(f"\rInit progress: [{bar}] {percent}% - {step_name}")
            sys.stdout.flush()
            time.sleep(0.05)  

        # 1. Init API client
        print_progress(1, steps[0])
        self.api_client = ApiClient(base_url=settings.API_BASE_URL, parent=self)
        

        # 2. Setup UI
        print_progress(2, steps[1])
        self.setWindowTitle("Smart Cart")
        screen = QtWidgets.QApplication.primaryScreen()
        screen_geom = screen.availableGeometry()
        self.setGeometry(screen_geom.x(), screen_geom.y(), screen_geom.width(), screen_geom.height())
        self.setMinimumSize(400, 300)
        container = QWidget()
        layout = QVBoxLayout(container)
        pad = screen_geom.height()//50
        layout.setContentsMargins(pad, pad, pad, pad)
        layout.setSpacing(0)
     
        
        from widgets.holdable_place_holder import HoldablePlaceholder 
        from utils.asset_manager import AssetManager 
        self.headline_placeholder = HoldablePlaceholder(
            gif_path=AssetManager.get_gif_path("ads", "ads4"),
            height=60
        )
        layout.addWidget(self.headline_placeholder)
        
        
        self.stacked_widget = QStackedWidget()
        layout.addWidget(self.stacked_widget)
        self.setCentralWidget(container)
        

        # 3. Create Home Screen
        print_progress(3, steps[2])
        self.home_screen = HomeScreen()
        self.stacked_widget.addWidget(self.home_screen)
        

        # 4. Create Cart Screen
        print_progress(4, steps[3])
        self.cart_screen_page = CartScreen()
        self.stacked_widget.addWidget(self.cart_screen_page)

        # 5. Create Auth Screen
        print_progress(5, steps[4])
        self.auth_screen = AuthScreen(parent=self)
        self.stacked_widget.addWidget(self.auth_screen)
        

        # 6. Create Map Screen
        print_progress(6, steps[5])
        self.map_screen = MapScreen(api_base_url=settings.API_BASE_URL,
                                    return_home_callback=lambda : self.stacked_widget.setCurrentWidget(self.home_screen))
        self.stacked_widget.addWidget(self.map_screen)
        

        # 7. Fetch data
        print_progress(7, steps[6])
        self.products_in_cart = []

        # 8. Connect signals
        print_progress(8, steps[7])
        self.camera_screen = None
        self.cart_screen_page.set_cart_products([])
        self.cart_screen_page.set_continue_shopping_callback(self.show_home_screen)
        self.home_screen.set_map_button_callback(self.show_map_screen)
        self.home_screen.set_view_cart_callback(lambda: self.show_cart_screen(self.products_in_cart))
        self.home_screen.set_login_button_callback(self._on_login_button_clicked)
        self.cart_screen_page.set_checkout_callback(self.handle_checkout_initiation)
        self.cart_screen_page.set_refresh_callback(self.handle_refresh_data)
        self.cart_screen_page.quantity_changed.connect(self.handle_quantity_changed_from_button)
        self.cart_screen_page.product_removed.connect(self.handle_product_removed)
        self.cart_screen_page.barcode_added.connect(self.handle_barcode_scanned)
        self.cart_screen_page.set_camera_scan_callback(self.open_camera_scan_screen)

        self.api_client.login_success.connect(self.on_login_success)
        self.api_client.login_failure.connect(self.on_login_failure)
        self.api_client.logout_success.connect(self.on_logout_success)
        self.api_client.api_error.connect(self.on_api_error)
        self.api_client.token_refresh_needed.connect(self.on_token_refresh_needed)
        self.api_client.tokens_set.connect(self.on_tokens_set)

        self.auth_screen.login_success.connect(self.on_login_success)
        self.auth_screen.login_failure.connect(self.on_login_failure)
        self.auth_screen.logout_success.connect(self.on_logout_success)
        self.auth_screen.api_error.connect(self.on_api_error)
        self.auth_screen.token_refresh_needed.connect(self.on_token_refresh_needed)
        self.auth_screen.card_login_attempt.connect(lambda *args, **kwargs: self._on_login_attempt('card', *args, **kwargs))
        self.auth_screen.email_login_attempt.connect(lambda *args, **kwargs: self._on_login_attempt('email', *args, **kwargs))
        self.auth_screen.guest_login_attempt.connect(lambda *args, **kwargs: self._on_login_attempt('guest', *args, **kwargs))
        self.auth_screen.register_attempt.connect(lambda *args, **kwargs: self._on_login_attempt('register', *args, **kwargs))
        # scan barcode 
        self.last_scan_time = 0
        self.scan_cooldown_ms = 1500
        #
        self.is_request_in_progress = False
        self.last_scanned_barcode = None
        self.remove_signal = False    
        self.weight = 0.0
        self.product_scanned = None
        self.blocked_weight_before_add = 0.0
        self.in_button_minus_time = False
        # 9. Setup serial threads
        print_progress(9, steps[8])

        self.serial_state_changed.connect(self._handle_serial_state_change_gui)
        self.serial_thread = LoadMotionReader(port=settings.SERIAL_PORT,log_file=settings.PATH_LOADCELL_LOG_FILE,backend_url=settings.API_BASE_URL)
        self.serial_thread.register_state_callback(self._on_serial_state_change)
        self.serial_thread.start()     
        
        
        # 10. Finalize
        print_progress(10, steps[9])
        self.show_login_screen()
        self.showFullScreen()
        
        print("\nInitialization completed successfully.")

    
    
    def _on_login_button_clicked(self):
        """Handles the click on the Login/Register button on the home screen."""
        # If already logged in, offer logout or card login
        if self.api_client.current_user_identity:
            reply = QMessageBox.question(self, 'Logged In', 
                                         f"You are logged in as {self.api_client.current_user_identity}.\nDo you want to log out?",
                                         QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if reply == QMessageBox.Yes:
                self.api_client.logout()
        else:
            # If not logged in, switch to the auth screen
            self.show_login_screen()

    def show_loading_screen(self, message="Loading..."):
        """Show a semi-transparent loading overlay with a message."""
        if hasattr(self, '_loading_overlay') and self._loading_overlay:
            return  # Already showing
        overlay = QWidget(self)
        overlay.setGeometry(self.rect())
        overlay.setStyleSheet("background: rgba(0,0,0,0.5);")
        overlay.setAttribute(Qt.WA_TransparentForMouseEvents, False)
        overlay.setAttribute(Qt.WA_DeleteOnClose)
        layout = QVBoxLayout(overlay)
        layout.setAlignment(Qt.AlignCenter)
        label = QLabel(message)
        label.setStyleSheet("color: white; font-size: 28px; padding: 32px;")
        label.setAlignment(Qt.AlignCenter)
        layout.addWidget(label)
        overlay.show()
        self._loading_overlay = overlay

    def hide_loading_screen(self):
        if hasattr(self, '_loading_overlay') and self._loading_overlay:
            self._loading_overlay.close()
            self._loading_overlay = None

    # --- ApiClient Signal Handlers ---
    @pyqtSlot(str, str, str, str)
    def on_login_success(self, identity, role, session_id, message):
        self.hide_loading_screen()
        print(f"{message} Identity: {identity}, Role: {role}, Session: {session_id}.\n")
        
        # Update motion logging service with session_id
        if hasattr(self, 'serial_thread') and self.serial_thread:
            self.serial_thread.set_session_id(session_id)
            
        self.auth_screen.clear_inputs()
        #QTimer.singleShot(100, self.fetch_products_from_api) # Refresh products after login
        self.show_home_screen()

    @pyqtSlot(str)
    def on_login_failure(self, error_message):
        logging.warning(f"on_login_failure called with error_message: {error_message}")
        self.hide_loading_screen()
        print(f"Authentication failed: {error_message}\n")
        self.show_error_dialog(
            "Login failed. Please check your credentials, card, or network connection and try again.",
            title="Login Failed",
            show_details=True,
            details=str(error_message)
        )

    @pyqtSlot()
    def on_logout_success(self):
        print("Logged out successfully.\n")
        QMessageBox.information(self, "Logout", "You have been logged out.")
        self.show_login_screen()

    @pyqtSlot(str)
    def on_api_error(self, error_message):
        print(f"API Error: {error_message}\n")
        self.show_error_dialog(
            "A server or network error occurred. Please try again.",
            title="API Error",
            show_details=True,
            details=str(error_message)
        )

    @pyqtSlot()
    def on_token_refresh_needed(self):
        print("Access token expired. Attempting to refresh...\n")

    def on_tokens_set(self, identity, role, session_id):
        # Move to home screen when tokens are set
        print(f"Tokens set for {identity} with session {session_id}")
        
        # Update motion logging service with session_id
        if hasattr(self, 'serial_thread') and self.serial_thread:
            self.serial_thread.set_session_id(session_id)
            
        self.show_home_screen()

    @contextmanager
    def api_call_feedback(self, loading_message="Loading...", error_message="An error occurred.", error_title="Error"):
        self.show_loading_screen(loading_message)
        try:
            yield
        except Exception as e:
            self.show_error_dialog(error_message, title=error_title, show_details=True, details=str(e))
            raise
        finally:
            self.hide_loading_screen()

    def fetch_products_from_api(self):
        """Fetches the initial product list from the backend API. Always allows GUI to load. Fills the cart with one of each product (quantity=1)."""
        try:
            with self.api_call_feedback(
                loading_message="Fetching products...",
                error_message="Could not connect to the backend server. Please check your network connection or try again later. Offline data will be used if available.",
                error_title="Connection Error"
            ):
                response = self.api_client.get("/api/products")
                products = response.json()

                total = len(products)
                self.products_in_cart = []

                for i, p in enumerate(products, start=1):
                    time.sleep(0.05)
                    self.products_in_cart.append(dict(p, quantity=1))

                    percent = int((i / total) * 100)
                    bar_length = 50
                    filled_length = int(bar_length * percent // 100)
                    bar = "#" * filled_length + "-" * (bar_length - filled_length)

                    sys.stdout.write(f"\rFetching products: [{bar}] {percent}%")
                    sys.stdout.flush()                    
                print("\nSuccessfully fetched products from API and filled cart.")
        except Exception as e:
            print(f"Error fetching products from API: {e}. Using offline data.")
            self.products_in_cart = []

        self.cart_screen_page.set_cart_products(self.products_in_cart)

    def handle_quantity_changed_from_button(self, product_id, change):
        if change > 0:
            self.handle_quantity_changed(product_id,change)
        else:
            
            product_change = None
            for product in self.products_in_cart:
                if product['id'] == product_id:
                    product_change = product
            if product_change is not None:        
                self.block_ui = True
                self.in_button_minus_time = True
                self.product_scanned = product_change
                self.cart_screen_page.set_cart_status(f"Scan to remove {product_change['name']}")
                self.blocked_weight_before_add = self.weight - float(product_change['unit'])

                # Show custom modal dialog
                self.block_dialog = BlockedDialog(
                    message=f"Please remove 1 {product_change['name']} from cart !",
                    size = 'small'
                )
                # self.block_dialog.accepted.connect(
                #     lambda: self.handle_quantity_changed(product_id, -1)
                # )
                print(f"Please remove 1 {product_change['name']}, m = {self.blocked_weight_before_add}")
                self.block_dialog.exec_()       
        
        
    def update_totals(self):
        """Recalculate and display all totals."""
        # Use Decimal for precise calculations to avoid floating point errors
        subtotal_decimal = Decimal(0)
        for p in self.products_in_cart:
            # Ensure price is treated as Decimal for calculation
            subtotal_decimal += Decimal(str(p['price'])) * Decimal(p['quantity'])
        
        shipping_cost_decimal = Decimal(0)

        total_cost_decimal = subtotal_decimal + shipping_cost_decimal
        
        # Convert back to float for display and payload, but the calculation was precise
        subtotal = float(subtotal_decimal)
        total_cost = float(total_cost_decimal)
        item_count = sum(p['quantity'] for p in self.products_in_cart)
        self.cart_screen_page.item_count_label.setText(f"{item_count} Items")
        self.cart_screen_page.subtotal_label.setText(f"£{subtotal:.2f}")
        self.cart_screen_page.total_cost_label.setText(f"£{total_cost:.2f}")
        
        # Also update the items count in the summary panel
        # Access the label directly via the attribute set in ui.py
        if hasattr(self.cart_screen_page, 'summary_items_header_label') and self.cart_screen_page.summary_items_header_label:
            self.cart_screen_page.summary_items_header_label.setText(f"ITEMS {item_count}")
        else:
            print("Warning: summary_items_header_label not found in UI. Summary item count might not update.")

    def handle_checkout_initiation(self):
        """Gathers cart data and sends it to the backend checkout endpoint."""
        print("Checkout button clicked. Preparing data...")
        from utils.checkout_worker import CheckoutWorker
        from widgets.loading_dialog import LoadingDialog
        # Recalculate totals using Decimal for precision, as done in update_totals
        subtotal_decimal = Decimal(0)
        for p in self.products_in_cart:
            subtotal_decimal += Decimal(str(p['price'])) * Decimal(p['quantity'])
        shipping_cost_float = 0
        shipping_cost_decimal = Decimal(str(shipping_cost_float)) if shipping_cost_float is not None else Decimal(0)
        total_cost_decimal = subtotal_decimal + shipping_cost_decimal
        subtotal_for_payload = float(subtotal_decimal)
        shipping_cost_for_payload = float(shipping_cost_decimal)
        total_cost_for_payload = float(total_cost_decimal)
        payload = {
            "items": self.products_in_cart,
            "shipping_cost": shipping_cost_for_payload,
            "subtotal": subtotal_for_payload,
            "total_cost": total_cost_for_payload,
        }
        
        # Add session_id if available
        if hasattr(self.api_client, 'current_session_id') and self.api_client.current_session_id:
            payload["session_id"] = self.api_client.current_session_id
            
        print(f"Sending to backend: {json.dumps(payload, indent=2)}")
        loading_dialog = LoadingDialog("Please wait, processing your order...")
        loading_dialog.show()

        # --- run checkout in thread ---
        worker = CheckoutWorker(self.api_client, payload)
        worker.signals.finished.connect(lambda data: self._on_checkout_success(data,payload,loading_dialog))
        worker.signals.error.connect(lambda msg: self._on_checkout_error(msg, loading_dialog))

        QThreadPool.globalInstance().start(worker)
    
    def _on_checkout_success(self, data,bill,loading_dialog):
        from screens.qr_payment_dialog import QRPaymentDialog
        loading_dialog.close()
        order_id = data.get('order_id')
        qr_svg = data.get('qr_svg')
        qr_dialog = QRPaymentDialog(order_id, qr_svg,self.api_client,parent=self)
        result = qr_dialog.exec_()     
        if result == QDialog.Accepted:
            self.handle_product_clear()
            from utils.ble_trigger import trigger_checkout
            trigger_checkout(error_count=0)
            show_success_toast(self, "Payment successful!") 
            self.show_home_screen()
         

    def _show_thankyou(self, bill):
        from screens.thanks_screen import ThankYouScreen
        self.thankyou_screen = ThankYouScreen(bill=bill, parent=self)
        self.thankyou_screen.go_home.connect(self.show_home_screen)
        self.thankyou_screen.show()
        
    def _on_checkout_error(self, message, loading_dialog):
        loading_dialog.close()
        QMessageBox.critical(self, "Checkout Failed", f"Could not complete checkout:\n{message}")
        
        
    def show_login_screen(self):
        self.auth_screen.set_default_screen() # Reset to card login
        self.stacked_widget.setCurrentWidget(self.auth_screen)
        self.setWindowTitle("Login / Register - Shopping Application")

    def show_qr_payment_dialog(self, order_id, qr_svg_string):
        """Displays the QR payment dialog, which handles its own polling."""
        from screens.qr_payment_dialog import QRPaymentDialog
        self.qr_dialog = QRPaymentDialog(order_id, qr_svg_string,self.api_client, self)
        
        self.qr_dialog.exec_() # Show as modal dialog

    def show_cart_screen(self, products):
        print("Switching to cart screen.")
        self.cart_screen_page.set_cart_products(products)
        self.stacked_widget.setCurrentWidget(self.cart_screen_page)
        self.setWindowTitle("Your Cart - Shopping Application")

    def show_home_screen(self):
        print("Switching to home screen.")
        self.stacked_widget.setCurrentWidget(self.home_screen)
        self.setWindowTitle("Home - Shopping Application")

    def show_map_screen(self):
        self.map_screen.set_api_base_url(settings.API_BASE_URL)        
        try:
            self.stacked_widget.setCurrentWidget(self.map_screen)
        except Exception as e:
            import traceback
            print(traceback.format_exc())
          
        
    def open_camera_scan_screen(self):
        has_camera = getattr(self, "camera_screen", None) is not None
        on_camera_screen = has_camera and (self.stacked_widget.currentWidget() == self.camera_screen)

        has_product = self.product_scanned is not None
        removing = getattr(self, "remove_signal", False)       
        in_minus_time = getattr(self, "in_button_minus_time", False)  
        on_cart_screen = self.stacked_widget.currentWidget() == self.cart_screen_page
        
        valid_condition = (
            (not has_product and not removing and not in_minus_time)   # case 1
            or (has_product and removing and in_minus_time)            # case 2
            or (not has_product and removing and not in_minus_time)    # case 3
        )
        print(f"[{valid_condition}] on_cart_screen={on_cart_screen}, "
            f"on_camera_screen={on_camera_screen}, "
            f"has_product={has_product}, "
            f"removing={removing}, "
            f"in_minus_time={in_minus_time}")
        
        if on_camera_screen:
            if not valid_condition:
                self.show_cart_screen(self.products_in_cart)
            return

        
        if on_cart_screen and valid_condition:
            self._previous_screen = self.stacked_widget.currentWidget()
            if not has_camera:
                self.camera_screen = CameraScanScreen(self)
                self.camera_screen.set_camera_focus()
                self.camera_screen.barcode_scanned.connect(self.handle_barcode_scanned)
                self.camera_screen.back_requested.connect(self._on_camera_scan_back)
                self.stacked_widget.addWidget(self.camera_screen)
                self.show_cart_screen(self.products_in_cart)
                

            self.stacked_widget.setCurrentWidget(self.camera_screen)
        else:
            if not on_cart_screen:
                msg = "Please open cart screen to auto-scan barcode"
            elif has_product and not removing and not in_minus_time:
                msg = "Please place each item in the cart first"            
            else:
                msg = "Please follow the correct procedure"

            show_error_toast(self, msg)
            



    def _on_camera_scan_back(self):
        if hasattr(self, '_previous_screen') and self._previous_screen:
            self.stacked_widget.setCurrentWidget(self._previous_screen)
            self.stacked_widget.removeWidget(self.camera_screen)
            del self.camera_screen

    @pyqtSlot(str)
    def append_serial_output(self, text):
        """Appends text to the serial output QTextEdit on the home screen."""
        self.home_screen.append_serial_output(text)


    def on_serial_thread_finished(self):
        print("Serial reader thread has finished.")

    def closeEvent(self, event):
        """Ensure the serial thread is stopped cleanly when the application closes."""
        print("Closing application, stopping serial thread...")
        import RPi.GPIO as GPIO
        GPIO.cleanup()
        self.serial_thread.stop()
        self.serial_thread.wait() # Wait for the thread to finish
        super().closeEvent(event)

    def show_error_dialog(self, message, title="Error", show_details=False, details=None):
        """Show a touch-friendly error dialog with dynamic layout for small monitors. Optionally show details in an expandable section."""
        dialog = QDialog(self)
        dialog.setWindowTitle(title)
        dialog.setModal(True)
        dialog.setMinimumSize(320, 180)
        dialog.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        layout = QVBoxLayout(dialog)
        label = QLabel(message)
        label.setWordWrap(True)
        label.setAlignment(Qt.AlignCenter)
        label.setStyleSheet("font-size: 20px; padding: 16px;")
        layout.addWidget(label)

        # Add details section if requested
        if show_details and details:
            from PyQt5.QtWidgets import QTextEdit, QToolButton, QHBoxLayout
            details_button = QToolButton()
            details_button.setText("Show Details")
            details_button.setCheckable(True)
            details_button.setStyleSheet("font-size: 16px; margin: 8px;")
            details_text = QTextEdit()
            details_text.setReadOnly(True)
            details_text.setText(details)
            details_text.setVisible(False)
            details_text.setMinimumHeight(80)
            details_text.setStyleSheet("font-size: 14px; background: #f0f0f0;")
            def toggle_details():
                if details_button.isChecked():
                    details_button.setText("Hide Details")
                    details_text.setVisible(True)
                else:
                    details_button.setText("Show Details")
                    details_text.setVisible(False)
            details_button.toggled.connect(toggle_details)
            # Center the details button
            button_layout = QHBoxLayout()
            button_layout.addStretch(1)
            button_layout.addWidget(details_button)
            button_layout.addStretch(1)
            layout.addLayout(button_layout)
            layout.addWidget(details_text)

        btn = QPushButton("OK")
        btn.setMinimumHeight(48)
        btn.setStyleSheet("font-size: 22px; padding: 12px 0;")
        btn.clicked.connect(dialog.accept)
        layout.addWidget(btn)
        dialog.setLayout(layout)
        dialog.exec_()

    def _on_login_attempt(self, login_type, *args, **kwargs):
        """Show loading screen and forward login attempt to the correct ApiClient method, with error handling."""
        logging.info(f"Login attempt started. Type: {login_type}")
        with self.api_call_feedback(
            loading_message="Logging in...",
            error_message="Login failed. Please check your credentials, card, or network connection and try again.",
            error_title="Login Failed"
        ):
            if login_type == 'card':
                logging.info("Card login attempt.")
                self.api_client.card_login(*args, **kwargs)
            elif login_type == 'email':
                logging.info("Email login attempt.")
                self.api_client.login(*args, **kwargs)
            elif login_type == 'guest':
                logging.info("Guest login attempt.")
                self.api_client.guest_login(*args, **kwargs)
            elif login_type == 'register':
                logging.info("Register attempt.")
                self.api_client.register(*args, **kwargs)
            else:
                logging.warning(f"Unknown login attempt type: {login_type}")
        logging.info(f"Login attempt exited. Type: {login_type}")
    
    def _on_serial_state_change(self, state: int, weight: float, last_stable_weight: float):
        self.serial_state_changed.emit(state, weight, last_stable_weight)
    
    # pending_state,
    # temp_last_weight,
    # current_stable_weight
    
    @pyqtSlot(int, float, float)
    def _handle_serial_state_change_gui(self, state: int, current_stable_weight: float, last_stable_weight: float):
        """
        Handle state changes from the serial thread with anti-cheat logic:
        - state: 0=nothing,1=add,2=remove
        - weight: current weight
        - last_stable_weight: weight when state was last 0
        """
        if self.product_scanned is not None:
            print(f"_handle_serial_state_change_gui {self.product_scanned['name']} : {state}")
        else:
            print(f"_handle_serial_state_change_gui = None: {state}")

        # If UI is blocked, only allow remove when weight close to blocked_weight_before_add
        if getattr(self, 'block_ui', False):
            if state == 2 and self.in_button_minus_time and abs(current_stable_weight - self.blocked_weight_before_add) < 50.0:  # ±50g
                self.remove_signal = True   
                
            elif state == 2 and abs(current_stable_weight - self.blocked_weight_before_add) < 50.0:  # ±50g
                print("------------- Unlock ----------")
                self.block_ui = False
                self.product_scanned = None
                if hasattr(self, 'block_dialog') and self.block_dialog is not None:
                    self.block_dialog.accept()  # close the dialog
                    self.block_dialog = None                
            else:
                print(f"-- current = {current_stable_weight} | blocked = {self.blocked_weight_before_add}")
            
            return    

        if state == 1 and self.product_scanned is not None:  # normal add
            show_info_toast(self, f"++ Added to cart: {self.product_scanned['name']}")
            found = False
            for p in self.products_in_cart:
                if p['id'] == self.product_scanned['id']:
                    p['quantity'] += 1
                    found = True
                    break
                
            if not found:
                self.product_scanned['quantity'] = 1            
                self.products_in_cart.append(self.product_scanned)              
                
            self.cart_screen_page.set_cart_products(self.products_in_cart)                
            self.update_totals()
            self.product_scanned = None  
            self.cart_screen_page.set_cart_status("")

        elif state == 2:  # normal remove
            self.blocked_weight_before_add = current_stable_weight - last_stable_weight
            self.remove_signal = True
            show_info_toast(self, f"User removed from cart")

        elif state == 1 and self.product_scanned is None:  # add without scanning barcode
            self.block_ui = True
            self.blocked_weight_before_add = last_stable_weight
            # Show custom modal dialog
            self.block_dialog = BlockedDialog(message="Warning! Unscanned product detected!",on_close=lambda: setattr(self, "block_ui", False))
            self.block_dialog.exec_() 
            
        
        self.weight = current_stable_weight
            
        
    def handle_barcode_scanned(self, barcode):
        from PyQt5.QtCore import QDateTime
        self.show_cart_screen(self.products_in_cart)
        """Handle barcode scanned from CartScreen, fetch product, and add to cart with API context manager."""
        if not barcode or self.is_request_in_progress:
            return
        
        now = QDateTime.currentMSecsSinceEpoch()
        if barcode == self.last_scanned_barcode and (now - self.last_scan_time) < self.scan_cooldown_ms:
            return

        self.last_scanned_barcode = barcode
        self.last_scan_time = now
        self.is_request_in_progress = True

        try:
            with self.api_call_feedback(
                loading_message=f"Looking up barcode {barcode}...",
                error_message="Could not fetch product for barcode. Please try again.",
                error_title="Barcode Lookup Failed"
            ):
                resp = self.api_client.get(f"/api/products/barcode/{barcode}")
                if resp.status_code != 200:
                    show_error_toast(self, f"Product not found for barcode: {barcode}")
                    return

                product = resp.json()
                self.product_scanned = product
                if not hasattr(self, 'product_tmp') or not isinstance(self.product_tmp, QLabel):
                    self.cart_screen_page.set_cart_status(self.product_scanned['name'])
                if self.remove_signal:
                    # check weight
                    
                    show_info_toast(self, f"-- Removed from cart: {self.product_scanned['name']}")
                    self.handle_quantity_changed(self.product_scanned['id'],-1)             
                    self.product_scanned = None
                    if not hasattr(self, 'product_tmp') or not isinstance(self.product_tmp, QLabel):
                        self.cart_screen_page.set_cart_status("")
                    if self.in_button_minus_time:
                        self.in_button_minus_time = False
                        self.block_ui = False
                        if hasattr(self, 'block_dialog') and self.block_dialog is not None:
                            self.block_dialog.accept()  # close the dialog
                            self.block_dialog = None     
                                            
                    self.remove_signal = False
   
                
                # show success toast
                show_success_toast(self, f"Scanned: {product['name']}")
               

        except Exception as e:
            print(f"Error fetching product: {e}\n")
        finally:
            self.is_request_in_progress = False


    def handle_quantity_changed(self, product_id, change):
        """Handle quantity change signal from CartScreen."""
        for product in self.products_in_cart:
            if product['id'] == product_id:
                if product['quantity'] + change > 0:
                    product['quantity'] += change
                elif product['quantity'] + change == 0:
                    self.products_in_cart = [p for p in self.products_in_cart if p['id'] != product_id]
                break
        self.cart_screen_page.set_cart_products(self.products_in_cart)
        self.update_totals()

    def handle_product_removed(self, product_id):
        """Handle product removed signal from CartScreen."""
        self.products_in_cart = [p for p in self.products_in_cart if p['id'] != product_id]
        self.cart_screen_page.set_cart_products(self.products_in_cart)
        self.update_totals()
        
    def handle_product_clear(self):
        self.products_in_cart = []
        self.cart_screen_page.set_cart_products(self.products_in_cart)
        self.update_totals()
        
    def handle_refresh_data(self):
        print("--------------- Refresh ---------------")
        # self.products_in_cart = []
        self.is_request_in_progress = False
        self.last_scanned_barcode = None
        self.remove_signal = False     
        # 9. Setup serial threads
        self.weight = 0.0
        self.product_scanned = None
        self.blocked_weight_before_add = 0.0
        self.cart_screen_page.set_cart_status("")
        # self.cart_screen_page.set_cart_products(self.products_in_cart)
        # self.update_totals()
        
    
    
from PyQt5.QtCore import QElapsedTimer
from PyQt5.QtWidgets import QApplication, QPushButton

class MyApplication(QApplication):

    t = QElapsedTimer()

    def notify(self, receiver, event):
        self.t.start()
        ret = QApplication.notify(self, receiver, event)
        # if(self.t.elapsed() > 10):
            # print(f"processing event type {event.type()} for object {receiver.objectName()} " 
            #       f"took {self.t.elapsed()}ms")
        return ret
if __name__ == "__main__":
     # Set up signal handling to allow Ctrl+C to terminate the app
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    app = MyApplication(sys.argv)
    app.setStyleSheet(STYLESHEET['global']) 
    # splash_screen
    splash_pix = QPixmap(400, 300)   
    splash_pix.fill(Qt.transparent) 
    splash = QSplashScreen(splash_pix)
    splash.setFont(QFont("Arial", 20))
    splash.show()
    splash.showMessage("Starting Smart Cart...", Qt.AlignCenter | Qt.AlignBottom, Qt.white)
    app.processEvents()
    # Initialize and show the main window
    window = ShoppingCartApp()
    window.show()
    
    sys.exit(app.exec_())