# utils/mock_uart.py

import json
import logging
from typing import Dict, Any, Optional, List
from PyQt5.QtCore import QObject, pyqtSignal, QTimer
from datetime import datetime
from .base_uart import BaseUart


class MockUart(BaseUart):
    """Mock UART implementation for testing and simulation."""
    
    def __init__(self):
        super().__init__("/dev/tty",115200)
        self._data_buffer: List[bytes] = []
        self._event_queue: List[Dict[str, Any]] = []

    def open(self) -> None:
        """Open mock UART connection."""
        if self._is_open:
            self.logger.warning("Mock UART connection already open")
            return
        
        self._is_open = True
        self.logger.info("Opened mock UART connection")
    
    def close(self) -> None:
        """Close mock UART connection."""
        self._is_open = False
        self._data_buffer.clear()
        self._event_queue.clear()
        self.logger.info("Closed mock UART connection")
    
    def send(self, data: bytes) -> None:
        """Send data to mock UART (just log it)."""
        if not self._is_open:
            raise RuntimeError("Mock UART connection not open")
        
        self.logger.info(f"Mock UART sent: {data}")
        
        # Echo back for testing purposes
        self._data_buffer.append(b"ACK: " + data)
    
    def receive(self) -> Optional[bytes]:
        """Receive data from mock UART buffer."""
        if not self._is_open:
            raise RuntimeError("Mock UART connection not open")
        
        if self._data_buffer:
            data = self._data_buffer.pop(0)
            self.logger.debug(f"Mock UART received: {data}")
            return data
        
        return None
    
    def simulate_event(self, event: Dict[str, Any]) -> None:
        """Inject a fake event for testing."""
        if not self._is_open:
            self.logger.warning("Cannot simulate event - Mock UART not open")
            return
        
        # Convert event to JSON bytes and add to buffer
        event_json = json.dumps(event).encode('utf-8')
        self._data_buffer.append(event_json)
        self.logger.info(f"Mock UART simulated event: {event}")


class MockUARTQObject(QObject):
    """PyQt5 wrapper for MockUart with signal support."""
    
    # Signal emitted when a mock UART event is generated
    uartEventReceived = pyqtSignal(dict)
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.mock_uart = MockUart()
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
        self.mock_uart_qobject = MockUARTQObject(parent=self)
        self.mock_uart_qobject.uartEventReceived.connect(self.uartEventReceived.emit)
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
            lambda: self.mock_uart_qobject.emit_valid_add(
                barcode=random.choice(self.test_barcodes),
                quantity=random.randint(1, 3)
            ),
            lambda: self.mock_uart_qobject.emit_valid_remove(
                barcode=random.choice(self.test_barcodes),
                quantity=1
            ),
            lambda: self.mock_uart_qobject.emit_add_with_scan_required(
                quantity=random.randint(1, 2)
            ),
            lambda: self.mock_uart_qobject.emit_invalid(),
        ]
        
        # Weighted selection (more valid events than invalid)
        weights = [0.4, 0.3, 0.2, 0.1]
        scenario = random.choices(scenarios, weights=weights)[0]
        scenario()
