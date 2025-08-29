# utils/event_controller.py

import logging
from typing import Optional, Dict, Any
from datetime import datetime
from PyQt5.QtCore import QObject, pyqtSignal, QTimer
from pydantic import BaseModel, Field, ValidationError
from typing import Literal

# Import our data models
from .mock_uart import MockUART


class UARTCartEvent(BaseModel):
    """Pydantic model for UART cart events with strict validation."""
    action: Literal["add", "remove"]
    barcode: Optional[str] = Field(None, description="If not provided, scanning is required")
    quantity: int = Field(..., gt=0)
    source: Literal["uart", "ui"] = "uart"
    ts: Optional[datetime] = None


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
    quantityRequested = pyqtSignal(str, int)  # barcode, default_quantity
    cartOperationRequested = pyqtSignal(str, str, int)  # action, barcode, quantity
    
    # State Signals
    transactionStarted = pyqtSignal(dict)  # Event data
    transactionCompleted = pyqtSignal(bool, str)  # success, message
    transactionCancelled = pyqtSignal(str)  # reason
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.logger = logging.getLogger(__name__)
        
        # Current transaction state
        self._current_event: Optional[UARTCartEvent] = None
        self._current_barcode: Optional[str] = None
        self._transaction_active = False
        
        # Setup mock UART for simulation
        self.mock_uart = MockUART(parent=self)
        
        # Debouncing timer to prevent duplicate events
        self._debounce_timer = QTimer()
        self._debounce_timer.setSingleShot(True)
        self._debounce_timer.timeout.connect(self._process_debounced_event)
        self._pending_event = None
        
        # Event deduplication
        self._last_event_hash = None
        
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
        self.logger.info(f"Starting transaction for event: {event}")
        
        self._current_event = event
        self._current_barcode = event.barcode
        self._transaction_active = True
        
        self.transactionStarted.emit(event.model_dump())
        
        # Determine next step based on whether barcode is provided
        if event.barcode:
            # Barcode provided, skip scanning and go to quantity
            self._proceed_to_quantity(event.barcode)
        else:
            # No barcode, need to scan
            self.logger.info("No barcode provided, opening scan screen")
            self.openScanScreen.emit()
    
    def on_barcode_scanned(self, barcode: str):
        """Handle successful barcode scan."""
        if not self._transaction_active:
            self.logger.warning("Received barcode scan but no transaction active")
            return
        
        if not barcode or not barcode.strip():
            self.logger.warning("Empty barcode received")
            self.showToast.emit("Invalid barcode scanned.")
            return
        
        self.logger.info(f"Barcode scanned: {barcode}")
        self._current_barcode = barcode.strip()
        self._proceed_to_quantity(self._current_barcode)
    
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
        self._proceed_to_quantity(self._current_barcode)
    
    def _proceed_to_quantity(self, barcode: str):
        """Proceed to quantity input step."""
        if not self._current_event:
            self._cancel_transaction("No active event")
            return
        
        self.logger.info(f"Proceeding to quantity input for barcode: {barcode}")
        default_quantity = self._current_event.quantity
        self.quantityRequested.emit(barcode, default_quantity)
    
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
        
        self.transactionCompleted.emit(success, message)
    
    def _cancel_transaction(self, reason: str):
        """Cancel the current transaction."""
        if not self._transaction_active:
            return
        
        self.logger.info(f"Transaction cancelled: {reason}")
        
        self._transaction_active = False
        self._current_event = None
        self._current_barcode = None
        
        self.transactionCancelled.emit(reason)
        self.showToast.emit(f"Transaction cancelled: {reason}")
    
    def cancel_current_transaction(self):
        """Manually cancel the current transaction (called from UI)."""
        self._cancel_transaction("Cancelled by user")
    
    def get_mock_uart(self) -> MockUART:
        """Get the mock UART instance for simulation."""
        return self.mock_uart
    
    def is_transaction_active(self) -> bool:
        """Check if a transaction is currently active."""
        return self._transaction_active
    
    def get_current_event(self) -> Optional[Dict[str, Any]]:
        """Get the current active event data."""
        if self._current_event:
            return self._current_event.model_dump()
        return None
