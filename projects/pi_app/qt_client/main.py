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

from PyQt5.QtWidgets import QApplication, QMainWindow, QLabel, QStackedWidget, QWidget, QVBoxLayout, QPushButton, QMessageBox, QInputDialog, QDialog, QSizePolicy, QHBoxLayout, QProgressBar
from PyQt5.QtCore import pyqtSlot, Qt, QTimer

# Import the UI definition and stylesheet
from utils.api_client import ApiClient
from utils.serial_controller import SerialReaderThread, SerialWriterThread
from config.settings import settings
from config.stylesheet import STYLESHEET
from screens.home_screen import HomeScreen
from screens.auth_screen import AuthScreen
from screens.cart_screen import CartScreen
from screens.map_screen import MapScreen
from screens.camera_scan_screen import CameraScanScreen
from screens.quantity_dialog import QuantityDialog
from widgets.toast_widget import ToastManager, show_info_toast, show_success_toast, show_warning_toast, show_error_toast
from utils.event_controller import EventController
from utils.uart_listener import UARTListener
from utils.cart_service import CartService, MockCartService
from widgets.product_widget import ProductWidget

class ShoppingCartApp(QMainWindow):

    def __init__(self):
        super().__init__()
        self.api_client = ApiClient(base_url=settings.API_BASE_URL, parent=self)

        # --- Data Model ---
        # This will be populated from the backend API
        self.products_in_cart = []

        # --- UI Setup ---
        self.setWindowTitle("Smart Cart")
        screen = QtWidgets.QApplication.primaryScreen()
        screen_geom = screen.availableGeometry()
        self.setGeometry(screen_geom.height()//50, 0, screen_geom.width(), screen_geom.height()//10) # Adjusted height slightly for potential home screen content
        self.setMinimumSize(400, 300)  # Ensure window is resizable

        # Create a container widget and layout for headline + stacked widget
        container = QWidget()
        layout = QVBoxLayout(container)
        pad = screen_geom.height()//50
        layout.setContentsMargins(pad, pad, pad, pad)
        layout.setSpacing(0)

        self.headline_label = QLabel("Smart Cart By Nova")
        self.headline_label.setAlignment(Qt.AlignCenter)
        self.headline_label.setStyleSheet("font-size: 32px; font-weight: bold; padding: 16px; background: #f5f5f5;")
        layout.addWidget(self.headline_label)

        self.stacked_widget = QStackedWidget()
        layout.addWidget(self.stacked_widget)

        self.setCentralWidget(container)

        # Create Home Screen Page FIRST, as it contains the serial output widget
        self.home_screen = HomeScreen()
        self.stacked_widget.addWidget(self.home_screen)
        
        # Create Cart Screen Page
        self.cart_screen_page = CartScreen()
        self.stacked_widget.addWidget(self.cart_screen_page)

        # Create Authentication Screen (handles card, email/pass, register)
        self.auth_screen = AuthScreen(parent=self)
        self.stacked_widget.addWidget(self.auth_screen)

        # Create Map Screen (for product search on map)
        self.map_screen = MapScreen(api_base_url=settings.API_BASE_URL, return_home_callback=lambda : self.stacked_widget.setCurrentWidget(self.home_screen))
        self.stacked_widget.addWidget(self.map_screen)

        # Create Camera Scan Screen
        self.camera_scan_screen = CameraScanScreen()
        self.stacked_widget.addWidget(self.camera_scan_screen)

        # Initialize Toast Manager
        self.toast_manager = ToastManager(self)

        # Initialize UART Event Controller
        self.event_controller = EventController()
        self.event_controller.openScanScreen.connect(self._open_scan_screen)
        self.event_controller.quantityRequested.connect(self._open_quantity_dialog)
        self.event_controller.navigateToCart.connect(self._navigate_to_cart)
        self.event_controller.showToast.connect(lambda msg: show_info_toast(self, msg))
        self.event_controller.showErrorDialog.connect(self._show_error_dialog)
        self.event_controller.cartOperationRequested.connect(self._execute_cart_operation)

        # Initialize Cart Service
        # Use mock service for now - switch to real service when backend is ready
        self.cart_service = MockCartService()
        self.cart_service.operationSuccess.connect(self._on_cart_operation_success)
        self.cart_service.operationFailed.connect(self._on_cart_operation_failed)

        # Initialize UART Listener
        self.uart_listener = UARTListener(port="mock")  # Use mock mode
        self.uart_listener.uartEventReceived.connect(self.event_controller.on_uart_event)
        self.uart_listener.connectionStatusChanged.connect(self._on_uart_connection_changed)
        self.uart_listener.errorOccurred.connect(lambda error: show_error_toast(self, f"UART Error: {error}"))
        self.uart_listener.start()

        # Connect Camera Scan Screen signals
        self.camera_scan_screen.barcode_scanned.connect(self.event_controller.on_barcode_scanned)
        self.camera_scan_screen.scan_failed.connect(self.event_controller.on_scan_failed)
        self.camera_scan_screen.back_requested.connect(self._on_scan_back_requested)
        self.camera_scan_screen.manual_entry_requested.connect(self._on_manual_entry_requested)

        # Connect Home Screen UART simulation button
        self.home_screen.uart_simulate_button.clicked.connect(self._show_uart_simulation_menu)

        # Fetch data after UI elements are initialized
        self.fetch_products_from_api()

        # --- Connect Signals to Slots (Event Handling) ---
        self.cart_screen_page.set_continue_shopping_callback(self.show_home_screen)
        self.home_screen.set_map_button_callback(self.show_map_screen)
        self.home_screen.set_view_cart_callback(lambda: self.show_cart_screen(self.products_in_cart))
        self.home_screen.set_login_button_callback(self._on_login_button_clicked)
        self.cart_screen_page.set_checkout_callback(self.handle_checkout_initiation)
        self.cart_screen_page.quantity_changed.connect(self.handle_quantity_changed)
        self.cart_screen_page.product_removed.connect(self.handle_product_removed)
        self.cart_screen_page.barcode_added.connect(self.handle_barcode_scanned)
        self.cart_screen_page.set_camera_scan_callback(self.open_camera_scan_screen)

        # --- ApiClient Signal Handlers ---
        # Connect all relevant ApiClient signals to ShoppingCartApp slots for robust error handling and feedback
        self.api_client.login_success.connect(self.on_login_success)
        self.api_client.login_failure.connect(self.on_login_failure)
        self.api_client.logout_success.connect(self.on_logout_success)
        self.api_client.api_error.connect(self.on_api_error)
        self.api_client.token_refresh_needed.connect(self.on_token_refresh_needed)
        self.api_client.tokens_set.connect(self.on_tokens_set)

        # Connect AuthScreen signals to main window slots
        self.auth_screen.login_success.connect(self.on_login_success)
        self.auth_screen.login_failure.connect(self.on_login_failure)
        self.auth_screen.logout_success.connect(self.on_logout_success)
        self.auth_screen.api_error.connect(self.on_api_error)
        self.auth_screen.token_refresh_needed.connect(self.on_token_refresh_needed)

        self.auth_screen.card_login_attempt.connect(lambda *args, **kwargs: self._on_login_attempt('card', *args, **kwargs))
        self.auth_screen.email_login_attempt.connect(lambda *args, **kwargs: self._on_login_attempt('email', *args, **kwargs))
        self.auth_screen.guest_login_attempt.connect(lambda *args, **kwargs: self._on_login_attempt('guest', *args, **kwargs))
        self.auth_screen.register_attempt.connect(lambda *args, **kwargs: self._on_login_attempt('register', *args, **kwargs))

        # Connect the new tokens_set signal from ApiClient
        self.api_client.tokens_set.connect(self.on_tokens_set)

        # We will connect product widget signals when they are created

        # --- Setup and Start Serial Threads ---
        self.serial_thread = SerialReaderThread(
            port=settings.SERIAL_PORT,
            baudrate=settings.SERIAL_BAUDRATE
        )
        self.serial_thread.new_data_received.connect(self.append_serial_output)
        self.serial_thread.error_occurred.connect(self.append_serial_output) # Also display errors
        self.serial_thread.finished_signal.connect(self.on_serial_thread_finished)
        self.serial_thread.start()

        self.serial_writer = SerialWriterThread(
            port=settings.SERIAL_PORT,
            baudrate=settings.SERIAL_BAUDRATE
        )
        self.serial_writer.write_success.connect(lambda msg: self.append_serial_output(f"[WRITE SUCCESS] {msg}\n"))
        self.serial_writer.error_occurred.connect(lambda msg: self.append_serial_output(f"[WRITE ERROR] {msg}\n"))
        self.serial_writer.start()
        self.home_screen.send_serial_message.connect(self.serial_writer.send)

        # Start on login screen initially
        self.show_login_screen() # Always start at login

        # Remove the demo map_btn and container (no longer needed)
        self.showFullScreen()  # Automatically start in full screen mode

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
    @pyqtSlot(str, str, str)
    def on_login_success(self, identity, role, message):
        self.hide_loading_screen()
        self.append_serial_output(f"{message} Identity: {identity}, Role: {role}.\n")
        self.auth_screen.clear_inputs()
        self.fetch_products_from_api()  # Refresh products after login
        self.show_home_screen()

    @pyqtSlot(str)
    def on_login_failure(self, error_message):
        logging.warning(f"on_login_failure called with error_message: {error_message}")
        self.hide_loading_screen()
        self.append_serial_output(f"Authentication failed: {error_message}\n")
        self.show_error_dialog(
            "Login failed. Please check your credentials, card, or network connection and try again.",
            title="Login Failed",
            show_details=True,
            details=str(error_message)
        )

    @pyqtSlot()
    def on_logout_success(self):
        self.append_serial_output("Logged out successfully.\n")
        QMessageBox.information(self, "Logout", "You have been logged out.")
        self.show_login_screen()

    @pyqtSlot(str)
    def on_api_error(self, error_message):
        self.append_serial_output(f"API Error: {error_message}\n")
        self.show_error_dialog(
            "A server or network error occurred. Please try again.",
            title="API Error",
            show_details=True,
            details=str(error_message)
        )

    @pyqtSlot()
    def on_token_refresh_needed(self):
        self.append_serial_output("Access token expired. Attempting to refresh...\n")

    def on_tokens_set(self, identity, role):
        # Move to home screen when tokens are set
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
                # Fill the cart with one of each product
                self.products_in_cart = [dict(p, quantity=1) for p in products]
                print(self.products_in_cart)
                print("Successfully fetched products from API and filled cart.")
        except Exception as e:
            # Show error, but continue with empty/offline data
            print(f"Error fetching products from API: {e}. Using offline data.")
            self.products_in_cart = []
        self.cart_screen_page.set_cart_products(self.products_in_cart)

    def populate_cart(self):
        """Create and add product widgets to the cart layout."""
        # Use the method from CartScreen to clear the layout
        self.cart_screen_page.clear_products_layout()
                 
        for product_data in self.products_in_cart:
            product_widget = ProductWidget(product_data)
            
            # Connect the buttons of this specific widget to handlers
            product_widget.plus_button.clicked.connect(lambda _, p=product_data: self.change_quantity(p['id'], 1))
            product_widget.minus_button.clicked.connect(lambda _, p=product_data: self.change_quantity(p['id'], -1))
            product_widget.remove_button.clicked.connect(lambda _, p=product_data: self.remove_product(p['id']))
            
            self.cart_screen_page.products_layout.addWidget(product_widget)
    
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
        # Recalculate totals using Decimal for precision, as done in update_totals
        subtotal_decimal = Decimal(0)
        for p in self.products_in_cart:
            subtotal_decimal += Decimal(str(p['price'])) * Decimal(p['quantity'])
        shipping_cost_float = self.cart_screen_page.shipping_combo.currentData()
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
        print(f"Sending to backend: {json.dumps(payload, indent=2)}")
        self.append_serial_output("Sending checkout request to server...\n")
        with self.api_call_feedback(
            loading_message="Processing checkout...",
            error_message="Could not initiate checkout. Please try again.",
            error_title="Checkout Failed"
        ):
            response = self.api_client.post("/api/orders/checkout", json_data=payload)
            response_data = response.json()
            print(f"Backend response: {response_data}")
            self.append_serial_output(f"Checkout initiated! Order ID: {response_data.get('order_id')}.\n")
            self.show_qr_payment_dialog(response_data.get('order_id'), response_data.get('qr_svg'))

    def show_login_screen(self):
        self.auth_screen.set_default_screen() # Reset to card login
        self.stacked_widget.setCurrentWidget(self.auth_screen)
        self.setWindowTitle("Login / Register - Shopping Application")

    def show_qr_payment_dialog(self, order_id, qr_svg_string):
        """Displays the QR payment dialog, which handles its own polling."""
        from screens.qr_payment_dialog import QRPaymentDialog
        self.qr_dialog = QRPaymentDialog(order_id, qr_svg_string, self.api_client, self)
        
        self.qr_dialog.exec_() # Show as modal dialog

    def show_cart_screen(self, products):
        self.cart_screen_page.set_cart_products(products)
        self.stacked_widget.setCurrentWidget(self.cart_screen_page)
        self.setWindowTitle("Your Cart - Shopping Application")

    def show_home_screen(self):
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
        self._previous_screen = self.stacked_widget.currentWidget()
        self.camera_screen = CameraScanScreen(self)
        self.camera_screen.barcode_scanned.connect(self.handle_barcode_scanned)
        self.camera_screen.back_requested.connect(self._on_camera_scan_back)
        self.stacked_widget.addWidget(self.camera_screen)
        self.stacked_widget.setCurrentWidget(self.camera_screen)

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

    def handle_barcode_scanned(self, barcode):
        """Handle barcode scanned from CartScreen, fetch product, and add to cart with API context manager."""
        if not barcode:
            return
        try:
            with self.api_call_feedback(
                loading_message=f"Looking up barcode {barcode}...",
                error_message="Could not fetch product for barcode. Please try again.",
                error_title="Barcode Lookup Failed"
            ):
                resp = self.api_client.get(f"/api/products/barcode/{barcode}")
                if resp.status_code != 200:
                    self.append_serial_output(f"Barcode {barcode} not found.\n")
                    return
                product = resp.json()
                # Check if already in cart
                for p in self.products_in_cart:
                    if p['id'] == product['id']:
                        p['quantity'] += 1
                        break
                else:
                    product['quantity'] = 1
                    self.products_in_cart.append(product)
                self.cart_screen_page.set_cart_products(self.products_in_cart)
                self.update_totals()
        except Exception as e:
            self.append_serial_output(f"Error fetching product: {e}\n")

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

    # === UART Cart Operation Methods ===

    def _open_scan_screen(self):
        """Open the barcode scanning screen."""
        self.stacked_widget.setCurrentWidget(self.camera_scan_screen)

    def _open_quantity_dialog(self, barcode: str, default_quantity: int):
        """Open the quantity input dialog."""
        dialog = QuantityDialog(barcode, default_quantity, self)
        dialog.quantityConfirmed.connect(self.event_controller.on_quantity_confirmed)
        dialog.quantityCancelled.connect(self.event_controller.on_quantity_cancelled)
        dialog.exec_()

    def _navigate_to_cart(self):
        """Navigate to the cart screen."""
        self.show_cart_screen(self.products_in_cart)

    def _show_error_dialog(self, message: str):
        """Show an error dialog."""
        QMessageBox.critical(self, "Operation Failed", message)

    def _execute_cart_operation(self, action: str, barcode: str, quantity: int):
        """Execute a cart operation via the cart service."""
        if action == "add":
            self.cart_service.add_item(barcode, quantity)
        elif action == "remove":
            self.cart_service.remove_item(barcode, quantity)

    def _on_cart_operation_success(self, action: str, barcode: str, quantity: int, result: dict):
        """Handle successful cart operation."""
        message = result.get("message", f"Cart updated: {action} {quantity}x {barcode}")
        total_items = result.get("cart_total_items", 0)
        
        self.event_controller.on_cart_operation_success(message, total_items)
        
        # Update local cart state if using real backend
        # For now with mock service, we'll just show success
        show_success_toast(self, message)

    def _on_cart_operation_failed(self, action: str, barcode: str, quantity: int, error: str):
        """Handle failed cart operation."""
        self.event_controller.on_cart_operation_failed(error)

    def _on_scan_back_requested(self):
        """Handle back button from scan screen."""
        # Cancel the current transaction and return to home
        self.event_controller.cancel_current_transaction()
        self.stacked_widget.setCurrentWidget(self.home_screen)

    def _on_manual_entry_requested(self):
        """Handle manual barcode entry request."""
        text, ok = QInputDialog.getText(self, 'Manual Barcode Entry', 'Enter barcode:')
        if ok and text.strip():
            self.event_controller.on_manual_barcode_entered(text.strip())

    def _on_uart_connection_changed(self, connected: bool):
        """Handle UART connection status changes."""
        status = "Connected" if connected else "Disconnected"
        self.append_serial_output(f"UART Status: {status}\n")

    def _show_uart_simulation_menu(self):
        """Show the UART simulation menu."""
        from PyQt5.QtWidgets import QMenu, QAction
        
        menu = QMenu(self)
        
        # Add item actions
        add_with_barcode = QAction("Add Item (with barcode)", self)
        add_with_barcode.triggered.connect(lambda: self._simulate_uart_event("add", True))
        menu.addAction(add_with_barcode)
        
        add_scan_required = QAction("Add Item (scan required)", self)
        add_scan_required.triggered.connect(lambda: self._simulate_uart_event("add", False))
        menu.addAction(add_scan_required)
        
        menu.addSeparator()
        
        # Remove item actions
        remove_with_barcode = QAction("Remove Item (with barcode)", self)
        remove_with_barcode.triggered.connect(lambda: self._simulate_uart_event("remove", True))
        menu.addAction(remove_with_barcode)
        
        remove_scan_required = QAction("Remove Item (scan required)", self)
        remove_scan_required.triggered.connect(lambda: self._simulate_uart_event("remove", False))
        menu.addAction(remove_scan_required)
        
        menu.addSeparator()
        
        # Invalid event
        invalid_event = QAction("Invalid Event", self)
        invalid_event.triggered.connect(lambda: self._simulate_uart_event("invalid", False))
        menu.addAction(invalid_event)
        
        # Show menu at button position
        button = self.home_screen.uart_simulate_button
        menu.exec_(button.mapToGlobal(button.rect().bottomLeft()))

    def _simulate_uart_event(self, action: str, include_barcode: bool):
        """Simulate a UART event."""
        mock_uart = self.event_controller.get_mock_uart()
        
        if action == "add":
            if include_barcode:
                mock_uart.emit_valid_add("1234567890123", 1)
            else:
                mock_uart.emit_add_with_scan_required(1)
        elif action == "remove":
            if include_barcode:
                mock_uart.emit_valid_remove("1234567890123", 1)
            else:
                mock_uart.emit_remove_with_scan_required(1)
        elif action == "invalid":
            mock_uart.emit_invalid()

    def closeEvent(self, event):
        """Handle application close event."""
        # Stop UART listener
        if hasattr(self, 'uart_listener'):
            self.uart_listener.stop()
            self.uart_listener.wait(1000)
        
        # Cancel cart operations
        if hasattr(self, 'cart_service'):
            self.cart_service.cancel_all_operations()
        
        # Stop serial threads
        if hasattr(self, 'serial_thread'):
            self.serial_thread.stop()
        if hasattr(self, 'serial_writer'):
            self.serial_writer.stop()
        
        super().closeEvent(event)
from PyQt5.QtCore import QElapsedTimer
from PyQt5.QtWidgets import QApplication, QPushButton

class MyApplication(QApplication):

    t = QElapsedTimer()

    def notify(self, receiver, event):
        self.t.start()
        ret = QApplication.notify(self, receiver, event)
        if(self.t.elapsed() > 10):
            print(f"processing event type {event.type()} for object {receiver.objectName()} " 
                  f"took {self.t.elapsed()}ms")
        return ret
if __name__ == "__main__":
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    app = MyApplication(sys.argv)
    app.setStyleSheet(STYLESHEET) # Apply the global stylesheet
    
    window = ShoppingCartApp()
    window.show()
    
    sys.exit(app.exec_())