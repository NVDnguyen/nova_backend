# utils/load_motion_reader.py

import os
import time
import json
from collections import deque
from PyQt5.QtCore import QThread, pyqtSignal
from utils.serial_controller import SILABSUARTReader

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
                 max_log_size=100*1024, queue_size=10, parent=None):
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
        self._last_state = None
        self._state_callback = None

    def register_state_callback(self, callback):
        """
        callback: function(state: int)
        """
        self._state_callback = callback

    def run(self):
        try:
            self.reader.open_serial()
            print(f"[INFO] Serial port {self.port} opened at {self.baudrate} baud.")
            
            while self._running:
                try:
                    packet = self.reader.read_uart()
                    if packet:
                        # Push to queue
                        self.queue.append(packet)

                        # Emit signal
                        self.new_data.emit(packet)

                        # Check state change
                        state = packet.get("state")
                        weight = packet.get("weight", 0)
                        if state is not None and state != self._last_state:
                            self._last_state = state
                            if self._state_callback:
                                self._state_callback(state,weight)

                        # Log to file nếu log_file được bật
                        if self.log_file:
                            self._log_to_file(packet)
                        
                    time.sleep(0.01)
                except Exception as e:
                    self.error.emit(str(e))
                    time.sleep(1)
        except Exception as e:
            self.error.emit(f"Serial init error: {e}")
        finally:
            self.reader.close_serial()
            print("[INFO] Serial port closed.")

    def stop(self):
        self._running = False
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


# Test main
if __name__ == "__main__":
    from PyQt5.QtWidgets import QApplication
    import sys

    app = QApplication(sys.argv)
    
    reader_thread = LoadMotionReader(port='/dev/ttyUSB0', baudrate=115200, log_file=None)
    
    def print_data(data):
        print(f"[DATA] {data}")
    
    def print_error(msg):
        print(f"[ERROR] {msg}")

    def state_changed(state):
        print(f"[STATE CHANGED] New state = {state}")
    
    reader_thread.new_data.connect(print_data)
    reader_thread.error.connect(print_error)
    reader_thread.register_state_callback(state_changed)
    reader_thread.start()
    
    try:
        sys.exit(app.exec_())
    except KeyboardInterrupt:
        print("[INFO] Stopping thread...")
        reader_thread.stop()
