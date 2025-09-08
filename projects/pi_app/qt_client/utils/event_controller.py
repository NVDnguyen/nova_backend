# utils/event_controller.py

import logging
from typing import Optional, Dict, Any
from datetime import datetime
from PyQt5.QtCore import QObject, pyqtSignal, QTimer, QThread, pyqtSlot
from pydantic import BaseModel, Field, ValidationError
from typing import Literal
import requests
from widgets.toast_widget import ToastWidget


class UARTCartEvent(BaseModel):
    """Pydantic model for UART cart events with strict validation."""
    action: Literal["add", "remove"]
    barcode: Optional[str] = Field(None, description="If not provided, scanning is required")
    quantity: int = Field(..., gt=0)
    source: Literal["uart", "ui"] = "uart"
    ts: Optional[datetime] = None


class CartOperationWorker(QThread):
    """Worker thread for non-blocking cart operations."""
    
    operationCompleted = pyqtSignal(bool, str, int)  # success, message, total_items
    
    def __init__(self, api_client, action: str, barcode: str, quantity: int):
        super().__init__()
        self.api_client = api_client
        self.action = action
        self.barcode = barcode
        self.quantity = quantity
        self.logger = logging.getLogger(__name__)
    
    def run(self):
        """Execute cart operation in background thread."""
        try:
            self.logger.info(f"Executing cart operation: {self.action} {self.quantity}x {self.barcode}")
            
            # Prepare request data
            request_data = {
                "action": self.action,
                "barcode": self.barcode,
                "quantity": self.quantity
            }
            
            # Include session_id if available from API client
            if hasattr(self.api_client, 'current_session_id') and self.api_client.current_session_id:
                request_data["session_id"] = self.api_client.current_session_id
            
            # Make API call
            response = self.api_client.post("/api/cart/op", json=request_data,explicit=False)
            response.raise_for_status()
            
            result = response.json()
            
            if result.get("success", False):
                self.operationCompleted.emit(
                    True, 
                    result.get("message", "Operation successful"),
                    result.get("cart_total_items", 0)
                )
            else:
                self.operationCompleted.emit(
                    False,
                    result.get("message", "Unknown error"),
                    0
                )
                
        except requests.exceptions.HTTPError as e:
            print(e)
            if e.response.status_code == 404:
                self.operationCompleted.emit(False, "Product not found", 0)
            elif e.response.status_code == 400:
                try:
                    error_detail = e.response.json().get("detail", "Invalid request")
                    self.operationCompleted.emit(False, error_detail, 0)
                except:
                    self.operationCompleted.emit(False, "Invalid request", 0)
            else:
                self.operationCompleted.emit(False, f"Server error: {e.response.status_code}", 0)
        except requests.exceptions.ConnectionError:
            self.operationCompleted.emit(False, "Unable to connect to server", 0)
        except requests.exceptions.Timeout:
            self.operationCompleted.emit(False, "Request timed out", 0)
        except Exception as e:
            self.logger.error(f"Unexpected error in cart operation: {e}")
            self.operationCompleted.emit(False, "Unexpected error occurred", 0)


class EventController(QObject):
    """
    Central controller for processing UART events and coordinating the cart operation flow.
    
    This controller:
    1. Validates UART events with Pydantic
    2. Coordinates the scan -> quantity -> backend operation flow
    3. Emits UI signals for each step
    4. Handles errors and cancellations
    """
    
    # UI Control Signals
    openScanScreen = pyqtSignal()  # Open barcode scanning screen
    openQuantityDialog = pyqtSignal(int)  # Open quantity dialog with default value
    navigateToCart = pyqtSignal()  # Navigate to cart screen
    showToast = pyqtSignal(str)  # Show non-blocking toast message
    showErrorDialog = pyqtSignal(str)  # Show modal error dialog
    
    # Process Flow Signals
    scanRequested = pyqtSignal()  # Internal signal for scan start
    quantityRequested = pyqtSignal(str, int, dict)  # barcode, default_quantity, product_info
    cartOperationRequested = pyqtSignal(str, str, int)  # action, barcode, quantity
    
    # State Signals
    transactionStarted = pyqtSignal(dict)  # Event data
    transactionCompleted = pyqtSignal(bool, str)  # success, message
    transactionCancelled = pyqtSignal(str)  # reason
    
    def __init__(self, api_client, parent=None):
        super().__init__(parent)
        self.logger = logging.getLogger(__name__)
        self.api_client = api_client
        
        # Current transaction state
        self._current_event: Optional[UARTCartEvent] = None
        self._current_barcode: Optional[str] = None
        self._current_product_info: Optional[Dict[str, Any]] = None
        self._transaction_active = False
        
        # Worker thread for cart operations
        self._cart_worker: Optional[CartOperationWorker] = None
        
        # Debouncing timer to prevent duplicate events
        self._debounce_timer = QTimer()
        self._debounce_timer.setSingleShot(True)
        self._debounce_timer.timeout.connect(self._process_debounced_event)
        self._pending_event = None
        
        # Event deduplication
        self._last_event_hash = None
        
        # Connect internal signals
        self.cartOperationRequested.connect(self._execute_cart_operation)
        
    def on_uart_event(self, payload: Dict[str, Any]):
        """
        Handle incoming UART event with validation and flow coordination.
        
        Args:
            payload: Raw UART event data as dictionary
        """
        try:
            # 1. Validate event with Pydantic
            try:
                event = UARTCartEvent.model_validate(payload)
            except ValidationError as e:
                self.logger.warning(f"Invalid UART event payload: {e}")
                self.showToast.emit("Invalid UART event. Ignored.")
                return
            
            # 2. Check for duplicate events
            event_hash = self._hash_event(event)
            if event_hash == self._last_event_hash:
                self.logger.debug("Duplicate UART event ignored")
                return
            
            # 3. Check if transaction is already active
            if self._transaction_active:
                self.logger.info("Transaction already active, ignoring new UART event")
                self.showToast.emit("Transaction in progress. Please wait.")
                return
            
            # 4. Debounce rapid events
            self._pending_event = event
            self._debounce_timer.start(200)  # 200ms debounce
            
        except Exception as e:
            self.logger.error(f"Error processing UART event: {e}")
            self.showToast.emit("Error processing UART event.")
    
    def _process_debounced_event(self):
        """Process the debounced UART event."""
        if self._pending_event is None:
            return
        
        event = self._pending_event
        self._pending_event = None
        
        # Update event hash
        self._last_event_hash = self._hash_event(event)
        
        # Start transaction
        self._start_transaction(event)
    
    def _hash_event(self, event: UARTCartEvent) -> str:
        """Create a hash of the event for deduplication."""
        return f"{event.action}:{event.barcode}:{event.quantity}:{event.source}"
    
    def _start_transaction(self, event: UARTCartEvent):
        """Start a new cart operation transaction."""
        if not event.barcode:
            self.logger.info("No barcode provided, opening scan screen")
            self._current_event = event
            self._transaction_active = True
            self.transactionStarted.emit(event.model_dump())
            self.openScanScreen.emit()
            return
            
        self.logger.info(f"Starting transaction for event: {event}")
        
        # Store event first
        self._current_event = event
        self._current_barcode = event.barcode
        self._transaction_active = True
        self.transactionStarted.emit(event.model_dump())
        
        # Lookup product information
        self._lookup_product_info(event.barcode)
    
    def _lookup_product_info(self, barcode: str):
        """Lookup product information by barcode."""
        try:
            self.logger.info(f"Looking up product info for barcode: {barcode}")
            response = self.api_client.get(f"/api/products/barcode/{barcode}", explicit=False)
            response.raise_for_status()
            
            product_info = response.json()
            self._current_product_info = product_info
            self.logger.info(f"Product found: {product_info.get('name', 'Unknown')}")
            
            # Proceed to quantity with product info
            self._proceed_to_quantity_with_product_info(barcode, product_info)
            
        except requests.exceptions.HTTPError as e:
            if e.response.status_code == 404:
                self.logger.warning(f"Product not found for barcode: {barcode}")
                self._cancel_transaction(f"Product not found for barcode: {barcode}")
            else:
                self.logger.error(f"HTTP error looking up product: {e}")
                self._cancel_transaction(f"Error looking up product: {e.response.status_code}")
        except Exception as e:
            self.logger.error(f"Error looking up product: {e}")
            self._cancel_transaction(f"Error looking up product: {str(e)}")
    
    def _proceed_to_quantity_with_product_info(self, barcode: str, product_info: Dict[str, Any]):
        """Proceed to quantity input with product information."""
        if not self._current_event:
            self._cancel_transaction("No active event")
            return
        
        self.logger.info(f"Proceeding to quantity input for barcode: {barcode}")
        default_quantity = self._current_event.quantity
        self.quantityRequested.emit(barcode, default_quantity, product_info)

 
    def on_barcode_scanned(self, barcode: str):
        """Handle successful barcode scan."""
        if not self._transaction_active:
            self.logger.warning("Received barcode scan but no transaction active")
            # Start a new transaction for UI-initiated scan
            self._start_transaction(
                UARTCartEvent(action='add', barcode=barcode, quantity=1, source='ui', ts=datetime.now())
            )
            return
            
        if not barcode or not barcode.strip():
            self.logger.warning("Empty barcode received")
            self.showToast.emit("Invalid barcode scanned.")
            self._cancel_transaction("Invalid barcode")
            return

        self._current_barcode = barcode.strip()
        self.logger.info(f"Barcode scanned: {self._current_barcode}")
        
        # Update current event with scanned barcode if it was missing
        if not self._current_event.barcode:
            self._current_event = UARTCartEvent(
                action=self._current_event.action,
                barcode=barcode.strip(),
                quantity=self._current_event.quantity,
                source=self._current_event.source,
                ts=self._current_event.ts
            )
        
        # Lookup product info and proceed to quantity
        self._lookup_product_info(self._current_barcode)


    def on_scan_failed(self):
        """Handle scan failure or timeout."""
        if not self._transaction_active:
            return
        
        self.logger.info("Barcode scan failed, offering manual entry")
        # The UI should handle offering manual barcode entry
        # For now, we'll cancel the transaction
        self._cancel_transaction("Barcode scan failed")
    
    def on_manual_barcode_entered(self, barcode: str):
        """Handle manually entered barcode."""
        if not self._transaction_active:
            self.logger.warning("Received manual barcode but no transaction active")
            return
        
        if not barcode or not barcode.strip():
            self._cancel_transaction("No barcode provided")
            return
        
        self.logger.info(f"Manual barcode entered: {barcode}")
        self._current_barcode = barcode.strip()
        
        # Update current event with entered barcode if it was missing
        if not self._current_event.barcode:
            self._current_event = UARTCartEvent(
                action=self._current_event.action,
                barcode=barcode.strip(),
                quantity=self._current_event.quantity,
                source=self._current_event.source,
                ts=self._current_event.ts
            )
        
        # Lookup product info and proceed to quantity
        self._lookup_product_info(self._current_barcode)
    
    def _proceed_to_quantity(self, barcode: str):
        """Proceed to quantity input step (legacy method for compatibility)."""
        if not self._current_event:
            self._cancel_transaction("No active event")
            return
        
        self.logger.info(f"Proceeding to quantity input for barcode: {barcode}")
        default_quantity = self._current_event.quantity
        
        # If we don't have product info, emit with empty dict
        product_info = self._current_product_info or {}
        self.quantityRequested.emit(barcode, default_quantity, product_info)
    
    def on_quantity_confirmed(self, quantity: int):
        """Handle confirmed quantity input."""
        if not self._transaction_active or not self._current_event or not self._current_barcode:
            self.logger.warning("Received quantity confirmation but invalid transaction state")
            return
        
        if quantity <= 0:
            self.showToast.emit("Invalid quantity.")
            return
        
        self.logger.info(f"Quantity confirmed: {quantity}")
        
        # Proceed to cart operation
        self.cartOperationRequested.emit(
            self._current_event.action,
            self._current_barcode,
            quantity
        )
    
    def on_quantity_cancelled(self):
        """Handle cancelled quantity input."""
        self._cancel_transaction("Quantity input cancelled by user")
    
    @pyqtSlot(str, str, int)
    def _execute_cart_operation(self, action: str, barcode: str, quantity: int):
        """Execute cart operation in background thread."""
        if self._cart_worker and self._cart_worker.isRunning():
            self.logger.warning("Cart operation already in progress")
            return
        
        self.logger.info(f"Starting cart operation: {action} {quantity}x {barcode}")
        
        # Create and start worker thread
        self._cart_worker = CartOperationWorker(self.api_client, action, barcode, quantity)
        self._cart_worker.operationCompleted.connect(self._handle_cart_operation_result)
        self._cart_worker.start()
        
        # Show progress feedback
        self.showToast.emit(f"Processing {action} operation...")
    
    @pyqtSlot(bool, str, int)
    def _handle_cart_operation_result(self, success: bool, message: str, total_items: int):
        """Handle cart operation result from worker thread."""
        if success:
            self.on_cart_operation_success(message, total_items)
        else:
            self.on_cart_operation_failed(message)
        
        # Clean up worker
        if self._cart_worker:
            self._cart_worker.deleteLater()
            self._cart_worker = None

    def on_cart_operation_success(self, message: str, total_items: int):
        """Handle successful cart operation."""
        if not self._transaction_active:
            return
        
        self.logger.info(f"Cart operation successful: {message}")
        
        # Complete transaction
        self._complete_transaction(True, message)
        
        # Navigate back to cart
        self.navigateToCart.emit()
        self.showToast.emit("Cart updated successfully.")
    
    def on_cart_operation_failed(self, error_message: str):
        """Handle failed cart operation."""
        if not self._transaction_active:
            return
        
        self.logger.error(f"Cart operation failed: {error_message}")
        
        # Complete transaction with failure
        self._complete_transaction(False, error_message)
        
        # Show error dialog
        self.showErrorDialog.emit(f"Cart operation failed: {error_message}")
    
    def _complete_transaction(self, success: bool, message: str):
        """Complete the current transaction."""
        if not self._transaction_active:
            return
        
        self.logger.info(f"Transaction completed. Success: {success}, Message: {message}")
        
        self._transaction_active = False
        self._current_event = None
        self._current_barcode = None
        self._current_product_info = None
        
        self.transactionCompleted.emit(success, message)
    
    def _cancel_transaction(self, reason: str):
        """Cancel the current transaction."""
        if not self._transaction_active:
            return
        
        self.logger.info(f"Transaction cancelled: {reason}")
        
        self._transaction_active = False
        self._current_event = None
        self._current_barcode = None
        self._current_product_info = None
        
        self.transactionCancelled.emit(reason)
        self.showToast.emit(f"Transaction cancelled: {reason}")
    
    def cancel_current_transaction(self):
        """Manually cancel the current transaction (called from UI)."""
        self._cancel_transaction("Cancelled by user")
    
    def is_transaction_active(self) -> bool:
        """Check if a transaction is currently active."""
        return self._transaction_active
    
    def get_current_event(self) -> Optional[Dict[str, Any]]:
        """Get the current active event data."""
        if self._current_event:
            return self._current_event.model_dump()
        return None
    
    def get_current_product_info(self) -> Optional[Dict[str, Any]]:
        """Get the current product information."""
        return self._current_product_info
    
    def get_test_barcode(self) -> str:
        """Get a valid barcode for testing purposes."""
        try:
            # Try to get a product list and return the first barcode
            response = self.api_client.get("/api/products", explicit=False)
            if response.status_code == 200:
                products = response.json()
                if products and len(products) > 0:
                    for product in products:
                        if product.get('barcode'):
                            return product['barcode']
            # Fallback to a common test barcode
            return "8850718820634"
        except Exception:
            # If API call fails, return a default test barcode
            return "8850718820634"