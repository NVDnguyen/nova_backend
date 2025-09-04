# test_load_motion.py
import sys
import os
from PyQt5.QtWidgets import QApplication
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from utils.load_motion_reader import LoadMotionReader
import sys

app = QApplication(sys.argv)

reader_thread = LoadMotionReader(port='/dev/ttyUSB0', baudrate=115200, log_file="/home/pi/icc-25-nova/projects/pi_app/qt_client/data/loadcell-log.txt")

def print_data(data):
    print(f"[DATA] {data}")

def print_error(msg):
    print(f"[ERROR] {msg}")

def state_changed(state,weight):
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
