# util/api_worker.py
# Worker thread to handle API requests without blocking the main UI thread.

from PyQt5.QtCore import QObject, pyqtSignal

class ApiWorker(QObject):
    # Signals for different API operations
    products_fetched = pyqtSignal(list)  # Emits list of products
    barcode_fetched = pyqtSignal(dict)   # Emits product data for barcode
    checkout_completed = pyqtSignal(dict)  # Emits checkout response
    login_success = pyqtSignal(str, str, str)  # identity, role, message
    login_failure = pyqtSignal(str)  # error_message
    logout_success = pyqtSignal()
    api_error = pyqtSignal(str)  # error_message
    token_refresh_needed = pyqtSignal()
    tokens_set = pyqtSignal(str, str)  # identity, role

    def __init__(self, api_client):
        super().__init__()
        self.api_client = api_client

    def fetch_products(self):
        try:
            response = self.api_client.get("/api/products")
            products = response.json()
            self.products_fetched.emit(products)
        except Exception as e:
            self.api_error.emit(str(e))

    def fetch_barcode(self, barcode):
        try:
            response = self.api_client.get(f"/api/products/barcode/{barcode}")
            if response.status_code == 200:
                product = response.json()
                self.barcode_fetched.emit(product)
            else:
                self.api_error.emit(f"Barcode {barcode} not found")
        except Exception as e:
            self.api_error.emit(str(e))

    def initiate_checkout(self, payload):
        try:
            response = self.api_client.post("/api/orders/checkout", json_data=payload)
            response_data = response.json()
            self.checkout_completed.emit(response_data)
        except Exception as e:
            self.api_error.emit(str(e))

    def perform_login(self, login_type, *args, **kwargs):
        try:
            if login_type == 'card':
                self.api_client.card_login(*args, **kwargs)
            elif login_type == 'email':
                self.api_client.login(*args, **kwargs)
            elif login_type == 'guest':
                self.api_client.guest_login(*args, **kwargs)
            elif login_type == 'register':
                self.api_client.register(*args, **kwargs)
            else:
                self.api_error.emit(f"Unknown login type: {login_type}")
        except Exception as e:
            self.api_error.emit(str(e))