# utils/load_motion_reader.py

import os
import time
import json
from collections import deque
from PyQt5.QtCore import QThread, pyqtSignal
from utils.serial_controller import SILABSUARTReader
from utils.motion_logging_service import MotionLoggingService
import datetime

class LoadMotionReader(QThread):
    """
    Thread to continuously read loadcell + motion sensor data from a smart cart.
    Emits:
        new_data(dict) - {'state': int, 'weight': float}
            state: 0=nothing,1=add,2=remove
            weight: in grams
        error(str)     - error message
    """
    new_data = pyqtSignal(dict)
    error = pyqtSignal(str)

    def __init__(self, port='/dev/ttyUSB0', baudrate=115200, log_file='cart_sensor.log',
                 max_log_size=100*1024, queue_size=10, backend_url="http://localhost:5000",
                 cart_id=None, session_id=None, parent=None):
        super().__init__(parent)
        self.port = port
        self.baudrate = baudrate
        self.log_file = log_file if log_file else None 
        self.max_log_size = max_log_size
        self.queue_size = queue_size
        self.queue = deque(maxlen=queue_size)
        self._running = True
        self.reader = SILABSUARTReader(serial_port=self.port, baud_rate=self.baudrate)

        # State tracking
        self._state_callback = None
        self.last_stable_weight = 0.0
        
        # Motion logging service
        self.motion_logger = MotionLoggingService(
            backend_url=backend_url,
            cart_id=cart_id,
            session_id=session_id
        )
        self.motion_logger.log_sent.connect(self._on_log_sent)

    def register_state_callback(self, callback):
        """
        callback: function(state: int)
        """
        self._state_callback = callback
    
    def set_session_id(self, session_id: str):
        """Update the session ID for motion logging."""
        self.motion_logger.set_session_id(session_id)
    
    def set_cart_id(self, cart_id: str):
        """Update the cart ID for motion logging."""
        self.motion_logger.set_cart_id(cart_id)
    
    def _on_log_sent(self, success: bool, message: str):
        """Handle motion logging service responses."""
        if not success:
            print(f"[WARNING] Motion logging failed: {message}")

    def run(self):
        try:
            self.reader.open_serial()
            print(f"[INFO] Serial port {self.port} opened at {self.baudrate} baud.")
            
            # Start motion logging service
            self.motion_logger.start_service()

            pending_state = None
            temp_last_weight = None

            while self._running:
                try:
                    packet = self.reader.read_uart()
                    if packet:
                        # Push to queue
                        self.queue.append(packet)

                        # Emit raw data signal
                        self.new_data.emit(packet)

                        state = packet.get("state")
                        weight = packet.get("weight", 0.0)

                        # Log motion data to backend
                        self.motion_logger.log_motion_data(
                            state=state,
                            weight=weight,
                            last_stable_weight=self.last_stable_weight
                        )

                        # Logging to file (existing functionality)
                        if self.log_file:
                            log_packet = dict(packet)
                            log_packet['last_stable_weight'] = self.last_stable_weight
                            log_packet['time'] = datetime.datetime.now().isoformat()
                            self._log_to_file(log_packet)

                        # --- Core logic ---
                        if state in (1, 2):  
                            # start analys add/remove
                            pending_state = state
                            temp_last_weight = self.last_stable_weight

                        elif state == 0 and pending_state:
                            current_stable_weight = weight
                            
                            # Log motion event to backend
                            event_type = "add" if pending_state == 1 else "remove"
                            self.motion_logger.log_motion_event(
                                event_type=event_type,
                                weight_before=temp_last_weight,
                                weight_after=current_stable_weight
                            )
                            
                            if self._state_callback:
                                self._state_callback(
                                    pending_state,
                                    current_stable_weight,
                                    temp_last_weight
                                    
                                )                            
                            self.last_stable_weight = current_stable_weight

                            # reset pending
                            pending_state = None
                            temp_last_weight = None

                    time.sleep(0.01)

                except Exception as e:
                    self.error.emit(str(e))
                    time.sleep(1)

        except Exception as e:
            self.error.emit(f"Serial init error: {e}")
        finally:
            self.reader.close_serial()
            self.motion_logger.stop_service()
            print("[INFO] Serial port closed.")
    def stop(self):
        self._running = False
        self.motion_logger.stop_service()
        self.wait(1000)

    def _log_to_file(self, data):
        """Append data to log file, trim if > max size."""
        if not self.log_file:
            return  # logging disabled

        try:
            log_line = json.dumps(data) + "\n"
            with open(self.log_file, 'a') as f:
                f.write(log_line)

            # Check file size
            if os.path.getsize(self.log_file) > self.max_log_size:
                self._trim_log_file()
        except Exception as e:
            self.error.emit(f"Log error: {e}")

    def _trim_log_file(self):
        """Trim oldest lines to keep file under max size."""
        try:
            with open(self.log_file, 'r') as f:
                lines = f.readlines()
            
            # Keep last half of the lines
            keep_lines = lines[len(lines)//2:]
            
            with open(self.log_file, 'w') as f:
                f.writelines(keep_lines)
            
            print(f"[INFO] Log file trimmed, kept {len(keep_lines)} lines.")
        except Exception as e:
            self.error.emit(f"Trim log error: {e}")

