# utils/cart_service.py

import json
import logging
from typing import Dict, Any, Optional
from PyQt5.QtCore import QObject, pyqtSignal, QThread, QTimer
from PyQt5.QtNetwork import QNetworkAccessManager, QNetworkRequest, QNetworkReply
from PyQt5.QtCore import QUrl
import requests
from datetime import datetime


class CartOperationWorker(QThread):
    """Worker thread for cart operations to avoid blocking the UI."""
    
    # Signals
    operationSuccess = pyqtSignal(dict)  # Response data
    operationFailed = pyqtSignal(str)    # Error message
    
    def __init__(self, api_base_url: str, action: str, barcode: str, quantity: int, auth_token: str = None):
        super().__init__()
        self.api_base_url = api_base_url
        self.action = action
        self.barcode = barcode
        self.quantity = quantity
        self.auth_token = auth_token
        self.logger = logging.getLogger(__name__)
    
    def run(self):
        """Execute the cart operation in background thread."""
        try:
            url = f"{self.api_base_url}/api/cart/op"
            
            headers = {
                "Content-Type": "application/json"
            }
            
            if self.auth_token:
                headers["Authorization"] = f"Bearer {self.auth_token}"
            
            data = {
                "action": self.action,
                "barcode": self.barcode,
                "quantity": self.quantity
            }
            
            self.logger.debug(f"Making cart operation request: {data}")
            
            response = requests.post(
                url,
                json=data,
                headers=headers,
                timeout=10
            )
            
            if response.status_code == 200:
                result = response.json()
                self.logger.info(f"Cart operation successful: {result}")
                self.operationSuccess.emit(result)
            else:
                error_msg = f"HTTP {response.status_code}"
                try:
                    error_data = response.json()
                    if "detail" in error_data:
                        error_msg = error_data["detail"]
                    elif "message" in error_data:
                        error_msg = error_data["message"]
                except:
                    error_msg = f"HTTP {response.status_code}: {response.text}"
                
                self.logger.error(f"Cart operation failed: {error_msg}")
                self.operationFailed.emit(error_msg)
                
        except requests.exceptions.Timeout:
            error_msg = "Request timeout. Please check your connection."
            self.logger.error(error_msg)
            self.operationFailed.emit(error_msg)
        except requests.exceptions.ConnectionError:
            error_msg = "Connection error. Please check the server is running."
            self.logger.error(error_msg)
            self.operationFailed.emit(error_msg)
        except Exception as e:
            error_msg = f"Unexpected error: {str(e)}"
            self.logger.error(f"Cart operation error: {e}")
            self.operationFailed.emit(error_msg)


class CartService(QObject):
    """
    Service for handling cart operations with the backend API.
    
    Provides non-blocking cart operations using worker threads.
    Handles authentication, error recovery, and retries.
    """
    
    # Signals
    operationSuccess = pyqtSignal(str, str, int, dict)  # action, barcode, quantity, response
    operationFailed = pyqtSignal(str, str, int, str)    # action, barcode, quantity, error
    
    def __init__(self, api_base_url: str, parent=None):
        super().__init__(parent)
        self.api_base_url = api_base_url.rstrip('/')
        self.auth_token = None
        self.logger = logging.getLogger(__name__)
        
        # Track active workers to prevent memory leaks
        self._active_workers = []
    
    def set_auth_token(self, token: str):
        """Set the authentication token for API requests."""
        self.auth_token = token
        self.logger.debug("Auth token updated")
    
    def add_item(self, barcode: str, quantity: int = 1):
        """Add item to cart."""
        self._execute_operation("add", barcode, quantity)
    
    def remove_item(self, barcode: str, quantity: int = 1):
        """Remove item from cart."""
        self._execute_operation("remove", barcode, quantity)
    
    def _execute_operation(self, action: str, barcode: str, quantity: int):
        """Execute a cart operation in a background thread."""
        self.logger.info(f"Starting cart operation: {action} {quantity}x {barcode}")
        
        # Create worker thread
        worker = CartOperationWorker(
            api_base_url=self.api_base_url,
            action=action,
            barcode=barcode,
            quantity=quantity,
            auth_token=self.auth_token
        )
        
        # Connect worker signals
        worker.operationSuccess.connect(
            lambda result: self._on_operation_success(action, barcode, quantity, result)
        )
        worker.operationFailed.connect(
            lambda error: self._on_operation_failed(action, barcode, quantity, error)
        )
        worker.finished.connect(lambda: self._cleanup_worker(worker))
        
        # Track worker and start
        self._active_workers.append(worker)
        worker.start()
    
    def _on_operation_success(self, action: str, barcode: str, quantity: int, result: dict):
        """Handle successful cart operation."""
        self.logger.info(f"Cart operation successful: {action} {quantity}x {barcode}")
        self.operationSuccess.emit(action, barcode, quantity, result)
    
    def _on_operation_failed(self, action: str, barcode: str, quantity: int, error: str):
        """Handle failed cart operation."""
        self.logger.error(f"Cart operation failed: {action} {quantity}x {barcode} - {error}")
        self.operationFailed.emit(action, barcode, quantity, error)
    
    def _cleanup_worker(self, worker):
        """Clean up finished worker thread."""
        if worker in self._active_workers:
            self._active_workers.remove(worker)
        worker.deleteLater()
    
    def get_active_operations_count(self) -> int:
        """Get the number of active operations."""
        return len(self._active_workers)
    
    def cancel_all_operations(self):
        """Cancel all pending operations (on app shutdown)."""
        for worker in self._active_workers:
            if worker.isRunning():
                worker.terminate()
                worker.wait(1000)
        self._active_workers.clear()


class MockCartService(CartService):
    """
    Mock cart service for testing without a real backend.
    
    Simulates API responses with realistic delays and occasional failures.
    """
    
    def __init__(self, parent=None):
        super().__init__("http://mock", parent)
        self._mock_inventory = {
            "1234567890123": {"name": "Test Product 1", "stock": 10},
            "9876543210987": {"name": "Test Product 2", "stock": 5},
            "1111222233334": {"name": "Test Product 3", "stock": 20},
            "5555666677778": {"name": "Test Product 4", "stock": 3},
        }
        self._mock_cart = {}
        self._mock_response_delay = 500  # ms
    
    def _execute_operation(self, action: str, barcode: str, quantity: int):
        """Execute mock operation with simulated delay."""
        self.logger.info(f"Mock cart operation: {action} {quantity}x {barcode}")
        
        # Use a timer to simulate network delay
        timer = QTimer()
        timer.setSingleShot(True)
        timer.timeout.connect(lambda: self._process_mock_operation(action, barcode, quantity))
        timer.start(self._mock_response_delay)
        
        # Keep reference to timer to prevent garbage collection
        self._timer = timer
    
    def _process_mock_operation(self, action: str, barcode: str, quantity: int):
        """Process the mock operation after delay."""
        try:
            # Check if product exists
            if barcode not in self._mock_inventory:
                self._on_operation_failed(
                    action, barcode, quantity, 
                    f"Unknown barcode: {barcode}"
                )
                return
            
            product = self._mock_inventory[barcode]
            
            if action == "add":
                # Check stock
                if product["stock"] < quantity:
                    self._on_operation_failed(
                        action, barcode, quantity,
                        f"Insufficient stock. Available: {product['stock']}, Requested: {quantity}"
                    )
                    return
                
                # Add to cart
                if barcode in self._mock_cart:
                    self._mock_cart[barcode] += quantity
                else:
                    self._mock_cart[barcode] = quantity
                
                # Reduce stock
                product["stock"] -= quantity
                
            elif action == "remove":
                # Check cart quantity
                cart_quantity = self._mock_cart.get(barcode, 0)
                if cart_quantity < quantity:
                    self._on_operation_failed(
                        action, barcode, quantity,
                        f"Not enough items in cart. Available: {cart_quantity}, Requested: {quantity}"
                    )
                    return
                
                # Remove from cart
                self._mock_cart[barcode] -= quantity
                if self._mock_cart[barcode] == 0:
                    del self._mock_cart[barcode]
                
                # Restore stock
                product["stock"] += quantity
            
            # Calculate total items in cart
            total_items = sum(self._mock_cart.values())
            
            # Success response
            result = {
                "success": True,
                "message": f"Cart updated: {action} {quantity}x {product['name']}",
                "cart_total_items": total_items
            }
            
            self._on_operation_success(action, barcode, quantity, result)
            
        except Exception as e:
            self._on_operation_failed(
                action, barcode, quantity,
                f"Mock service error: {str(e)}"
            )
    
    def get_mock_cart_state(self) -> Dict[str, int]:
        """Get current mock cart state for debugging."""
        return self._mock_cart.copy()
    
    def get_mock_inventory(self) -> Dict[str, Dict[str, Any]]:
        """Get current mock inventory for debugging."""
        return self._mock_inventory.copy()
