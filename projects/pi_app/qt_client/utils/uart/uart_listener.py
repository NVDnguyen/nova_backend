# utils/uart_listener.py

import json
import logging
import time
from typing import Dict, Any, Optional
from PyQt5.QtCore import QThread, pyqtSignal, QMutex, QMutexLocker, QTimer
from .uart_factory import UartFactory
from .base_uart import BaseUart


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
    
    def __init__(self, uart_instance: BaseUart = None, parent=None):
        super().__init__(parent)
        self.logger = logging.getLogger(__name__)
        self._running = False
        self._mutex = QMutex()
        
        # Use provided UART instance or create one via factory
        self.uart = uart_instance or UartFactory.create_uart()
        
        # For mock UART, we need a timer to periodically check for simulated events
        self._mock_timer = QTimer()
        self._mock_timer.timeout.connect(self._check_mock_events)
        
    def set_uart_instance(self, uart_instance: BaseUart):
        """Set a new UART instance (useful for testing)."""
        with QMutexLocker(self._mutex):
            if self._running:
                self.logger.warning("Cannot change UART instance while running")
                return
            
            if self.uart and self.uart.is_open:
                self.uart.close()
            
            self.uart = uart_instance
    
    def run(self):
        """Main thread execution loop."""
        with QMutexLocker(self._mutex):
            self._running = True
        
        try:
            # Open UART connection
            self.uart.open()
            self.connectionStatusChanged.emit(True)
            
            # Start appropriate read loop
            if hasattr(self.uart, 'mock_uart'):  # MockUart instance
                self._run_mock_mode()
            else:  # RealUart instance
                self._run_real_uart()
                
        except Exception as e:
            self.logger.error(f"UART listener error: {e}")
            self.errorOccurred.emit(f"UART listener error: {e}")
        finally:
            self._cleanup()
    
    def stop(self):
        """Stop the UART listener thread."""
        with QMutexLocker(self._mutex):
            self._running = False
        
        # Stop mock timer if running
        if self._mock_timer.isActive():
            self._mock_timer.stop()
    
    def _cleanup(self):
        """Clean up resources."""
        with QMutexLocker(self._mutex):
            self._running = False
        
        if self._mock_timer.isActive():
            self._mock_timer.stop()
        
        if self.uart and self.uart.is_open:
            self.uart.close()
        
        self.connectionStatusChanged.emit(False)
    
    def _run_mock_mode(self):
        """Run in mock mode - periodically check for simulated events."""
        self.logger.info("UART listener running in mock mode")
        
        # Start timer to check for mock events every 100ms
        self._mock_timer.start(100)
        
        # Keep thread alive while running
        while self._is_running():
            self.msleep(100)  # Sleep for 100ms
    
    def _run_real_uart(self):
        """Run in real UART mode - continuously read from serial port."""
        self.logger.info("UART listener running in real UART mode")
        
        buffer = b""
        
        while self._is_running():
            try:
                # Read data from UART
                data = self.uart.receive()
                
                if data:
                    buffer += data
                    
                    # Process complete messages (assuming line-based protocol)
                    while b'\n' in buffer:
                        line, buffer = buffer.split(b'\n', 1)
                        self._process_uart_line(line.decode('utf-8').strip())
                else:
                    # No data available, sleep briefly to avoid busy waiting
                    self.msleep(10)
                    
            except Exception as e:
                self.logger.error(f"Error reading from UART: {e}")
                self.errorOccurred.emit(f"Error reading from UART: {e}")
                break
    
    def _check_mock_events(self):
        """Check for mock UART events (called by timer)."""
        if not self._is_running():
            return
        
        try:
            # Check if there's any data in the mock UART buffer
            data = self.uart.receive()
            
            if data:
                # Decode and process the mock event
                try:
                    event_str = data.decode('utf-8')
                    event = json.loads(event_str)
                    self.logger.debug(f"Mock UART received event: {event}")
                    self.uartEventReceived.emit(event)
                except (json.JSONDecodeError, UnicodeDecodeError) as e:
                    self.logger.error(f"Failed to parse mock UART event: {e}")
                    
        except Exception as e:
            self.logger.error(f"Error checking mock events: {e}")
    
    def _process_uart_line(self, line: str):
        """Process a line of UART data."""
        if not line:
            return
        
        try:
            # Try to parse as JSON
            event = json.loads(line)
            self.logger.debug(f"UART received event: {event}")
            self.uartEventReceived.emit(event)
            
        except json.JSONDecodeError as e:
            self.logger.warning(f"Failed to parse UART line as JSON: {line} - {e}")
            # Could emit raw data or handle non-JSON protocols here
        except Exception as e:
            self.logger.error(f"Error processing UART line: {e}")
    
    def _is_running(self) -> bool:
        """Check if the thread should continue running."""
        with QMutexLocker(self._mutex):
            return self._running
    
    def simulate_event(self, event: Dict[str, Any]):
        """Simulate an event (for mock UART only)."""
        if hasattr(self.uart, 'simulate_event'):
            self.uart.simulate_event(event)
        else:
            self.logger.warning("simulate_event called on non-mock UART")
    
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
        
        self.logger.info(f"UART Listener connecting to {self.uart.port} at {self.uart.baudrate} baud")
        
        while self._is_running():
            try:
                with serial.Serial(self.uart.port, self.uart.baudrate, timeout=1) as ser:
                    self.connectionStatusChanged.emit(True)
                    self.logger.info(f"Connected to UART port {self.uart.port}")
                    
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
        self.uart.port = port
        self.uart.baudrate = baudrate
        self.logger = logging.getLogger(__name__)
        self._mock_mode = port is None or port == "mock"
    
    def send_command(self, command: str) -> bool:
        """Send a command to the UART device."""
        if self._mock_mode:
            self.logger.info(f"Mock UART send: {command}")
            return True
        
        try:
            import serial
            with serial.Serial(self.uart.port, self.uart.baudrate, timeout=1) as ser:
                ser.write(command.encode('utf-8'))
                ser.write(b'\n')  # Add newline
                self.logger.debug(f"Sent UART command: {command}")
                return True
        except Exception as e:
            self.logger.error(f"Error sending UART command: {e}")
            return False
