"""
Real UART implementation using pyserial for hardware communication.
"""

import serial
import logging
import time
from typing import Dict, Any, Optional
from .base_uart import BaseUart


class RealUart(BaseUart):
    """Real UART implementation using pyserial."""
    
    def __init__(self, port: str, baudrate: int = 115200, timeout: float = 1.0):
        super().__init__()
        self.port = port
        self.baudrate = baudrate
        self.timeout = timeout
        self._serial_connection: Optional[serial.Serial] = None
    
    def open(self) -> None:
        """Open serial port connection."""
        try:
            if self._is_open:
                self.logger.warning("UART connection already open")
                return
            
            self._serial_connection = serial.Serial(
                port=self.port,
                baudrate=self.baudrate,
                timeout=self.timeout,
                bytesize=serial.EIGHTBITS,
                parity=serial.PARITY_NONE,
                stopbits=serial.STOPBITS_ONE
            )
            
            # Wait a moment for the connection to stabilize
            time.sleep(0.1)
            
            self._is_open = True
            self.logger.info(f"Opened UART connection: {self.port} @ {self.baudrate}")
            
        except serial.SerialException as e:
            self.logger.error(f"Failed to open UART connection: {e}")
            raise
        except Exception as e:
            self.logger.error(f"Unexpected error opening UART: {e}")
            raise
    
    def close(self) -> None:
        """Close serial port connection."""
        try:
            if not self._is_open or not self._serial_connection:
                return
            
            self._serial_connection.close()
            self._serial_connection = None
            self._is_open = False
            self.logger.info("Closed UART connection")
            
        except Exception as e:
            self.logger.error(f"Error closing UART connection: {e}")
    
    def send(self, data: bytes) -> None:
        """Send raw data over UART."""
        if not self._is_open or not self._serial_connection:
            raise RuntimeError("UART connection not open")
        
        try:
            bytes_written = self._serial_connection.write(data)
            self._serial_connection.flush()  # Ensure data is sent immediately
            self.logger.debug(f"Sent {bytes_written} bytes: {data}")
            
        except serial.SerialException as e:
            self.logger.error(f"Failed to send data: {e}")
            raise
        except Exception as e:
            self.logger.error(f"Unexpected error sending data: {e}")
            raise
    
    def receive(self) -> Optional[bytes]:
        """Receive raw data from UART."""
        if not self._is_open or not self._serial_connection:
            raise RuntimeError("UART connection not open")
        
        try:
            # Check if data is available
            if self._serial_connection.in_waiting == 0:
                return None
            
            # Read available data (up to buffer size)
            data = self._serial_connection.read(self._serial_connection.in_waiting)
            
            if data:
                self.logger.debug(f"Received {len(data)} bytes: {data}")
                return data
            
            return None
            
        except serial.SerialException as e:
            self.logger.error(f"Failed to receive data: {e}")
            raise
        except Exception as e:
            self.logger.error(f"Unexpected error receiving data: {e}")
            raise
    
    def receive_line(self, encoding: str = 'utf-8') -> Optional[str]:
        """Receive a line of text from UART (convenience method)."""
        if not self._is_open or not self._serial_connection:
            raise RuntimeError("UART connection not open")
        
        try:
            line = self._serial_connection.readline()
            if line:
                decoded = line.decode(encoding).strip()
                self.logger.debug(f"Received line: {decoded}")
                return decoded
            return None
            
        except UnicodeDecodeError as e:
            self.logger.error(f"Failed to decode received data: {e}")
            return None
        except serial.SerialException as e:
            self.logger.error(f"Failed to receive line: {e}")
            raise
        except Exception as e:
            self.logger.error(f"Unexpected error receiving line: {e}")
            raise
    
    def simulate_event(self, event: Dict[str, Any]) -> None:
        """No-op for real UART - cannot simulate events."""
        self.logger.warning("simulate_event() called on real UART - ignoring")
    
    def flush_input(self) -> None:
        """Flush input buffer."""
        if self._is_open and self._serial_connection:
            self._serial_connection.reset_input_buffer()
    
    def flush_output(self) -> None:
        """Flush output buffer."""
        if self._is_open and self._serial_connection:
            self._serial_connection.reset_output_buffer()
    
    def __enter__(self):
        """Context manager entry."""
        self.open()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        self.close()
