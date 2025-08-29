# utils/uart_listener.py

import json
import logging
from typing import Dict, Any
from PyQt5.QtCore import QThread, pyqtSignal, QMutex, QMutexLocker


class UARTListener(QThread):
    """
    UART Listener thread that reads from UART and emits events.
    
    This thread handles the low-level UART communication and emits
    parsed events as dictionaries. It does not contain business logic.
    """
    
    # Signals
    uartEventReceived = pyqtSignal(dict)  # Emitted when a valid UART message is received
    connectionStatusChanged = pyqtSignal(bool)  # Emitted when connection status changes
    errorOccurred = pyqtSignal(str)  # Emitted when an error occurs
    
    def __init__(self, port: str = None, baudrate: int = 9600, parent=None):
        super().__init__(parent)
        self.port = port
        self.baudrate = baudrate
        self.logger = logging.getLogger(__name__)
        self._running = False
        self._mutex = QMutex()
        
        # Mock mode for testing
        self._mock_mode = port is None or port == "mock"
        
    def run(self):
        """Main thread execution loop."""
        with QMutexLocker(self._mutex):
            self._running = True
        
        try:
            if self._mock_mode:
                self._run_mock_mode()
            else:
                self._run_real_uart()
        except Exception as e:
            self.logger.error(f"UART listener error: {e}")
            self.errorOccurred.emit(f"UART listener error: {e}")
        finally:
            with QMutexLocker(self._mutex):
                self._running = False
            self.connectionStatusChanged.emit(False)
    
    def _run_mock_mode(self):
        """Run in mock mode for testing without real UART hardware."""
        self.logger.info("UART Listener running in mock mode")
        self.connectionStatusChanged.emit(True)
        
        # In mock mode, we just keep the thread alive
        # Mock events will be injected via inject_mock_event()
        while self._is_running():
            self.msleep(100)  # Sleep 100ms
    
    def _run_real_uart(self):
        """Run with real UART hardware."""
        import serial
        import time
        
        self.logger.info(f"UART Listener connecting to {self.port} at {self.baudrate} baud")
        
        while self._is_running():
            try:
                with serial.Serial(self.port, self.baudrate, timeout=1) as ser:
                    self.connectionStatusChanged.emit(True)
                    self.logger.info(f"Connected to UART port {self.port}")
                    
                    while self._is_running():
                        try:
                            if ser.in_waiting > 0:
                                line = ser.readline().decode('utf-8', errors='replace').strip()
                                if line:
                                    self._process_uart_line(line)
                        except serial.SerialTimeoutException:
                            continue  # Timeout is expected, continue reading
                        except Exception as e:
                            self.logger.warning(f"Error reading from UART: {e}")
                            break
                            
            except serial.SerialException as e:
                self.connectionStatusChanged.emit(False)
                self.logger.error(f"Serial port error: {e}")
                self.errorOccurred.emit(f"Serial port error: {e}")
                
                # Wait before retrying
                retry_delay = 3000  # 3 seconds
                self.logger.info(f"Retrying connection in {retry_delay/1000} seconds...")
                self.msleep(retry_delay)
    
    def _process_uart_line(self, line: str):
        """Process a line received from UART."""
        try:
            # Try to parse as JSON first
            try:
                data = json.loads(line)
                if isinstance(data, dict):
                    self.logger.debug(f"Received UART JSON: {data}")
                    self.uartEventReceived.emit(data)
                    return
            except json.JSONDecodeError:
                pass
            
            # If not JSON, try to parse as key-value pairs or structured data
            # This is where you'd add parsing logic for your specific UART protocol
            parsed_data = self._parse_uart_protocol(line)
            if parsed_data:
                self.logger.debug(f"Received UART data: {parsed_data}")
                self.uartEventReceived.emit(parsed_data)
            else:
                self.logger.warning(f"Could not parse UART line: {line}")
                
        except Exception as e:
            self.logger.error(f"Error processing UART line '{line}': {e}")
    
    def _parse_uart_protocol(self, line: str) -> Dict[str, Any]:
        """
        Parse UART protocol specific to your hardware.
        
        Override this method to implement your specific UART message format.
        Example formats:
        - "ACTION:add,BARCODE:1234567890,QTY:1"
        - "W:123.45,S:1,T:1640995200"  # Weight, State, Timestamp
        """
        # Example implementation for weight scale protocol
        try:
            if ',' in line:
                parts = line.split(',')
                data = {}
                
                for part in parts:
                    if ':' in part:
                        key, value = part.split(':', 1)
                        
                        # Convert known numeric fields
                        if key.upper() in ['W', 'WEIGHT', 'QTY', 'QUANTITY', 'S', 'STATE']:
                            try:
                                data[key.lower()] = float(value) if '.' in value else int(value)
                            except ValueError:
                                data[key.lower()] = value
                        else:
                            data[key.lower()] = value
                
                # Convert to standard format if this looks like a weight scale message
                if 'w' in data or 'weight' in data:
                    weight = data.get('w', data.get('weight', 0))
                    state = data.get('s', data.get('state', 0))
                    
                    # Determine action based on weight/state
                    action = None
                    if state == 1 and weight > 0:
                        action = "add"
                    elif state == 2 and weight > 0:
                        action = "remove"
                    
                    if action:
                        return {
                            "action": action,
                            "quantity": 1,  # Default quantity
                            "source": "uart",
                            "weight": weight,
                            "state": state
                        }
                
                return data if data else None
                
        except Exception as e:
            self.logger.error(f"Error parsing UART protocol: {e}")
            return None
        
        return None
    
    def _is_running(self) -> bool:
        """Thread-safe check if the listener is running."""
        with QMutexLocker(self._mutex):
            return self._running
    
    def stop(self):
        """Stop the UART listener."""
        self.logger.info("Stopping UART listener")
        with QMutexLocker(self._mutex):
            self._running = False
    
    def inject_mock_event(self, event_data: Dict[str, Any]):
        """Inject a mock event (for testing purposes)."""
        if self._mock_mode and self._is_running():
            self.logger.debug(f"Injecting mock UART event: {event_data}")
            self.uartEventReceived.emit(event_data)
        else:
            self.logger.warning("Cannot inject mock event: not in mock mode or not running")


class UARTWriter:
    """
    UART Writer for sending commands to the hardware.
    
    This is a simple synchronous writer. For more complex scenarios,
    you might want to implement this as a separate thread.
    """
    
    def __init__(self, port: str = None, baudrate: int = 9600):
        self.port = port
        self.baudrate = baudrate
        self.logger = logging.getLogger(__name__)
        self._mock_mode = port is None or port == "mock"
    
    def send_command(self, command: str) -> bool:
        """Send a command to the UART device."""
        if self._mock_mode:
            self.logger.info(f"Mock UART send: {command}")
            return True
        
        try:
            import serial
            with serial.Serial(self.port, self.baudrate, timeout=1) as ser:
                ser.write(command.encode('utf-8'))
                ser.write(b'\n')  # Add newline
                self.logger.debug(f"Sent UART command: {command}")
                return True
        except Exception as e:
            self.logger.error(f"Error sending UART command: {e}")
            return False
