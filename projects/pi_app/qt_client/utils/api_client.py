# utils/api_client.py

import requests
import jwt # PyJWT
from PyQt5.QtCore import QObject, pyqtSignal, QTimer
import logging
from utils.product import Product
logging.basicConfig(level=logging.INFO, format='[%(asctime)s] %(levelname)s: %(message)s')
class ApiResponse:
    """Wrapper để offline response giống requests.Response"""
    def __init__(self, data, status_code=200):
        self._data = data
        self.status_code = status_code

    def json(self):
        return self._data
class ApiClient(QObject):
    # Signals for communication with the main application
    login_success = pyqtSignal(str, str, str, str) # identity, role, session_id, message
    login_failure = pyqtSignal(str) # error_message
    logout_success = pyqtSignal()
    api_error = pyqtSignal(str) # general API error message
    token_refresh_needed = pyqtSignal() # Signal to trigger refresh
    tokens_set = pyqtSignal(str, str, str)  # identity, role, session_id

    def __init__(self, base_url, parent=None):
        super().__init__(parent)
        self.base_url = base_url
        self.access_token = None
        self.refresh_token = None
        self.current_user_identity = None
        self.current_user_role = None
        self.current_session_id = None
        data_json = [
            {
                "id": 1,
                "name": "Lay stax original yellow 150g",
                "subtitle": "",
                "price": 10,
                "currency": "VND",
                "quantity": 1,
                "unit": "150",
                "product_img_url": "https://via.placeholder.com/80/cccccc/000000?Text=Product",
                "barcode": "8850718820634"
            },
            {
                "id": 2,
                "name": "swing red bo bit tet 55g",
                "subtitle": "",
                "price": 10,
                "currency": "VND",
                "quantity": 1,
                "unit": "55",
                "product_img_url": "https://via.placeholder.com/80/cccccc/000000?Text=Product",
                "barcode": "8936036021660"
            },
            {
                "id": 3,
                "name": "haohao  chua cay hop 67g",
                "subtitle": "",
                "price": 10,
                "currency": "VND",
                "quantity": 1,
                "unit": "67",
                "product_img_url": "https://via.placeholder.com/80/cccccc/000000?Text=Product",
                "barcode": "8934563651138"
            },
            {
                "id": 4,
                "name": "lau thai tom hop 67g",
                "subtitle": "",
                "price": 10,
                "currency": "VND",
                "quantity": 1,
                "unit": "67",
                "product_img_url": "https://via.placeholder.com/80/cccccc/000000?Text=Product",
                "barcode": "8934563619138"
            },
            {
                "id": 5,
                "name": "nuoc khoang thien nhien vivan 500ml",
                "subtitle": "",
                "price": 10,
                "currency": "VND",
                "quantity": 1,
                "unit": "500",
                "product_img_url": "https://via.placeholder.com/80/cccccc/000000?Text=Product",
                "barcode": "8936136163185"
            }
        ]
    
        # Timer for proactive token refreshing
        self.token_refresh_timer = QTimer(self)
        self.token_refresh_timer.timeout.connect(self._refresh_access_token_internal)
        self.products = [Product(d) for d in data_json]


    def _set_tokens(self, access_token, refresh_token):
        logging.info(f"Setting tokens. Access: {'set' if access_token else 'cleared'}, Refresh: {'set' if refresh_token else 'cleared'}.")
        self.access_token = access_token
        self.refresh_token = refresh_token
        
        if access_token:
            # Decode access token to get identity, role, and session_id
            # IMPORTANT: On client-side, only decode for claims, do NOT verify signature
            # Signature verification happens on the server.
            decoded_token = jwt.decode(self.access_token, options={"verify_signature": False})
            self.current_user_identity = decoded_token.get("sub")
            self.current_user_role = decoded_token.get("role")
            self.current_session_id = decoded_token.get("session_id")
            self.tokens_set.emit(self.current_user_identity, self.current_user_role, self.current_session_id)
            
            # Start refresh timer (e.g., 1 minute before access token expires)
            # This assumes access tokens expire in 15 minutes (900 seconds)
            # Adjust based on actual JWT_ACCESS_TOKEN_EXPIRES from backend config
            self.token_refresh_timer.start(14 * 60 * 1000) # 14 minutes
        else:
            self.current_user_identity = None
            self.current_user_role = None
            self.current_session_id = None
            self.token_refresh_timer.stop()

    def _request(self, method, endpoint, json_data=None, headers=None, timeout=5, retry_on_refresh=True, explicit=True):
        logging.info(f"API request: {method} {endpoint} (retry_on_refresh={retry_on_refresh})")
        full_url = f"{self.base_url}{endpoint}"
        
        if headers is None:
            headers = {}
        if self.access_token:
            headers["Authorization"] = f"Bearer {self.access_token}"

        try:
            response = requests.request(method, full_url, json=json_data, headers=headers, timeout=timeout)
            response.raise_for_status() # Raises HTTPError for bad responses (4xx or 5xx)
            return response
        except requests.exceptions.HTTPError as e:
            if e.response.status_code == 401 and retry_on_refresh and self.refresh_token:
                # Access token expired, try to refresh
                if explicit:
                    self.token_refresh_needed.emit() # Signal to main app that refresh is happening
                if self._refresh_access_token_internal():
                    # Retry the original request with the new token
                    headers["Authorization"] = f"Bearer {self.access_token}"
                    response = requests.request(method, full_url, json=json_data, headers=headers, timeout=timeout)
                    response.raise_for_status()
                    return response
                else:
                    if explicit:
                        self.api_error.emit("Failed to refresh token. Please log in again.")
                    self.logout()
                    raise e # Re-raise to propagate error
            if explicit:
                self.api_error.emit(f"API Error ({e.response.status_code}): {e.response.text}")
            raise e # Re-raise other HTTP errors
        except requests.exceptions.RequestException as e:
            if explicit:
                self.api_error.emit(f"Network Error: {e}")
            raise e # Re-raise network errors

    def get(self, endpoint, headers=None, timeout=5, retry_on_refresh=True, **kwargs):
        
        logging.info(f"GET {endpoint}")

        # --- Offline barcode check ---
        if endpoint.startswith("/api/products/barcode/"):
            barcode = endpoint.split("/")[-1]
            for product in self.products:
                if product.get_barcode() == barcode:
                    logging.info(f"Product found offline: {barcode}")
                    data = {
                        "id": product.get_id(),
                        "name": product.get_name(),
                        "subtitle": product.get_subtitle(),
                        "price": product.get_price(),
                        "currency": product.get_currency(),
                        "quantity": product.get_quantity(),
                        "unit": product.get_unit(),
                        "product_img_url": product.get_product_img_url(),
                        "barcode": product.get_barcode()
                    }
                    return ApiResponse(data, status_code=200)
        
            logging.info(f"Product not found offline: {barcode}")
            return ApiResponse(None, status_code=404)

        # --- Online request bình thường ---
        return self._request("GET", endpoint, headers=headers, timeout=timeout, retry_on_refresh=retry_on_refresh, **kwargs)

    def post(self, endpoint, json_data=None, headers=None, timeout=5, retry_on_refresh=True, **kwargs):
        logging.info(f"POST {endpoint}")
        return self._request("POST", endpoint, json_data=json_data, headers=headers, timeout=timeout, retry_on_refresh=retry_on_refresh, **kwargs)

    def put(self, endpoint, json_data=None, headers=None, timeout=5, retry_on_refresh=True, **kwargs):
        logging.info(f"PUT {endpoint}")
        return self._request("PUT", endpoint, json_data=json_data, headers=headers, timeout=timeout, retry_on_refresh=retry_on_refresh, **kwargs)

    def delete(self, endpoint, headers=None, timeout=5, retry_on_refresh=True, **kwargs):
        logging.info(f"DELETE {endpoint}")
        return self._request("DELETE", endpoint, headers=headers, timeout=timeout, retry_on_refresh=retry_on_refresh, **kwargs)

    # Authentication methods
    def login(self, email, password):
        logging.info(f"Attempting login for {email}")
        try:
            response = requests.post(f"{self.base_url}/api/auth/login", json={"email": email, "password": password}, timeout=5)
            response.raise_for_status()
            data = response.json()
            self._set_tokens(data.get("access_token"), data.get("refresh_token"))
            self.login_success.emit(self.current_user_identity, self.current_user_role, self.current_session_id, "Login successful.")
        except requests.exceptions.RequestException as e:
            self.login_failure.emit(f"Login failed: {e}")

    def register(self, email, password):
        logging.info(f"Attempting registration for {email}")
        try:
            response = requests.post(f"{self.base_url}/api/auth/register", json={"email": email, "password": password}, timeout=5)
            response.raise_for_status()
            self.login_success.emit(None, None, None, f"Registration successful for {email}. Please log in.") # No tokens on register
        except requests.exceptions.RequestException as e:
            self.login_failure.emit(f"Registration failed: {e}")

    def card_login(self, card_id):
        logging.info(f"Attempting card login for card_id: {card_id}")
        try:
            response = requests.post(f"{self.base_url}/api/auth/card_login", json={"card_id": card_id}, timeout=5)
            response.raise_for_status()
            data = response.json()
            self._set_tokens(data.get("access_token"), data.get("refresh_token"))
            self.login_success.emit(self.current_user_identity, self.current_user_role, self.current_session_id, "Card login successful.")
        except requests.exceptions.RequestException as e:
            self.login_failure.emit(f"Card login failed: {e}")

    def guest_login(self):
        logging.info("Attempting guest login")
        """Logs in as a temporary guest user."""
        try:
            response = requests.post(f"{self.base_url}/api/auth/guest_login", timeout=5)
            response.raise_for_status()
            data = response.json()
            self._set_tokens(data.get("access_token"), data.get("refresh_token"))
            self.login_success.emit(self.current_user_identity, self.current_user_role, self.current_session_id, "Logged in as guest.")
        except requests.exceptions.RequestException as e:
            self.login_failure.emit(f"Guest login failed: {e}")

    def _refresh_access_token_internal(self):
        logging.info("Refreshing access token")
        """Internal method to refresh access token. Returns True on success, False otherwise."""
        if not self.refresh_token:
            return False
        try:
            response = requests.post(f"{self.base_url}/api/auth/refresh", headers={"Authorization": f"Bearer {self.refresh_token}"}, timeout=5)
            response.raise_for_status()
            data = response.json()
            self._set_tokens(data.get("access_token"), self.refresh_token) # Refresh token remains the same
            return True
        except requests.exceptions.RequestException as e:
            self.api_error.emit(f"Failed to refresh token: {e}")
            self.logout()
            return False

    def logout(self):
        logging.info("Logging out user")
        """Clears tokens and logs out the user."""
        
        # Call backend logout endpoint if we have a session
        if self.current_session_id:
            try:
                response = requests.post(f"{self.base_url}/api/auth/logout", 
                                      headers={"Authorization": f"Bearer {self.access_token}"}, 
                                      timeout=5)
                logging.info(f"Backend logout response: {response.status_code}")
            except requests.exceptions.RequestException as e:
                logging.warning(f"Failed to logout on backend: {e}")
        
        self._set_tokens(None, None)
        self.logout_success.emit()