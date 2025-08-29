# utils/mock_uart.py

import json
import logging
from typing import Dict, Any
from PyQt5.QtCore import QObject, pyqtSignal, QTimer
from datetime import datetime


class MockUART(QObject):
    """Mock UART implementation for testing and simulation."""
    
    # Signal emitted when a mock UART event is generated
    uartEventReceived = pyqtSignal(dict)
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.logger = logging.getLogger(__name__)
    
    def emit_valid_add(self, barcode: str = None, quantity: int = 1):
        """Emit a valid add item event."""
        event = {
            "action": "add",
            "quantity": quantity,
            "source": "ui",
            "ts": datetime.now().isoformat()
        }
        
        if barcode:
            event["barcode"] = barcode
            
        self.logger.info(f"MockUART: Emitting add event: {event}")
        self.uartEventReceived.emit(event)
    
    def emit_valid_remove(self, barcode: str = None, quantity: int = 1):
        """Emit a valid remove item event."""
        event = {
            "action": "remove",
            "quantity": quantity,
            "source": "ui",
            "ts": datetime.now().isoformat()
        }
        
        if barcode:
            event["barcode"] = barcode
            
        self.logger.info(f"MockUART: Emitting remove event: {event}")
        self.uartEventReceived.emit(event)
    
    def emit_invalid(self, payload: Dict[str, Any] = None):
        """Emit an invalid event for testing error handling."""
        if payload is None:
            # Default invalid payload (missing required fields)
            payload = {
                "invalid_field": "test",
                "quantity": -1,  # Invalid quantity
                "ts": datetime.now().isoformat()
            }
        
        self.logger.info(f"MockUART: Emitting invalid event: {payload}")
        self.uartEventReceived.emit(payload)
    
    def emit_add_with_scan_required(self, quantity: int = 1):
        """Emit add event that requires scanning (no barcode provided)."""
        self.emit_valid_add(barcode=None, quantity=quantity)
    
    def emit_remove_with_scan_required(self, quantity: int = 1):
        """Emit remove event that requires scanning (no barcode provided)."""
        self.emit_valid_remove(barcode=None, quantity=quantity)


class MockUARTSimulator(QObject):
    """Simulates realistic UART events over time for testing."""
    
    uartEventReceived = pyqtSignal(dict)
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.mock_uart = MockUART(parent=self)
        self.mock_uart.uartEventReceived.connect(self.uartEventReceived.emit)
        self.timer = QTimer()
        self.timer.timeout.connect(self._generate_random_event)
        self.logger = logging.getLogger(__name__)
        
        # Test scenarios
        self.test_barcodes = [
            "1234567890123",
            "9876543210987", 
            "1111222233334",
            "5555666677778"
        ]
        self.scenario_index = 0
    
    def start_simulation(self, interval_ms: int = 5000):
        """Start generating mock events at regular intervals."""
        self.logger.info(f"Starting UART simulation with {interval_ms}ms interval")
        self.timer.start(interval_ms)
    
    def stop_simulation(self):
        """Stop generating mock events."""
        self.logger.info("Stopping UART simulation")
        self.timer.stop()
    
    def _generate_random_event(self):
        """Generate a random test event."""
        import random
        
        scenarios = [
            lambda: self.mock_uart.emit_valid_add(
                barcode=random.choice(self.test_barcodes),
                quantity=random.randint(1, 3)
            ),
            lambda: self.mock_uart.emit_valid_remove(
                barcode=random.choice(self.test_barcodes),
                quantity=1
            ),
            lambda: self.mock_uart.emit_add_with_scan_required(
                quantity=random.randint(1, 2)
            ),
            lambda: self.mock_uart.emit_invalid(),
        ]
        
        # Weighted selection (more valid events than invalid)
        weights = [0.4, 0.3, 0.2, 0.1]
        scenario = random.choices(scenarios, weights=weights)[0]
        scenario()
