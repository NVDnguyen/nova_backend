# utils/serial_controller.py

# import time
# import serial
# from PyQt5.QtCore import QThread, pyqtSignal

# class SerialReaderThread(QThread):
#     """
#     A QThread to read from the serial port continuously.
#     Emits a signal with the data read.
#     """
#     new_data_received = pyqtSignal(str)
#     error_occurred = pyqtSignal(str)
#     finished_signal = pyqtSignal()

#     def __init__(self, port, baudrate, timeout=1):
#         super().__init__()
#         self.port = port
#         self.baudrate = baudrate
#         self.timeout = timeout
#         self.running = True
#         self.ser = None

#     def run(self):
#         while self.running:
#             try:
#                 self.ser = serial.Serial(self.port, self.baudrate, timeout=self.timeout)
#                 self.new_data_received.emit(f"Successfully connected to {self.port}\n")
#                 while self.running:
#                     if self.ser.in_waiting > 0:
#                         line = self.ser.readline().decode('utf-8', errors='replace').rstrip()
#                         self.new_data_received.emit(line + "\n")
#                     time.sleep(0.1) # Small delay to prevent high CPU usage
#             except serial.SerialException as e:
#                 self.error_occurred.emit(f"Serial Error: {e}\n")
#                 time.sleep(3)  # Delay 3 seconds after error before retrying
#             finally:
#                 if self.ser and self.ser.is_open:
#                     self.ser.close()
#                     self.new_data_received.emit(f"Serial port {self.port} closed.\n")
#         self.finished_signal.emit()

#     def stop(self):
#         self.running = False

# class SerialWriterThread(QThread):
#     """
#     A QThread to write data to the serial port.
#     Emits signals for success or error.
#     """
#     write_success = pyqtSignal(str)
#     error_occurred = pyqtSignal(str)
#     finished_signal = pyqtSignal()

#     def __init__(self, port, baudrate, timeout=1):
#         super().__init__()
#         self.port = port
#         self.baudrate = baudrate
#         self.timeout = timeout
#         self.ser = None
#         self.data_queue = []
#         self.running = True

#     def run(self):
#         try:
#             self.ser = serial.Serial(self.port, self.baudrate, timeout=self.timeout)
#             while self.running:
#                 if self.data_queue:
#                     data = self.data_queue.pop(0)
#                     try:
#                         self.ser.write(data.encode('utf-8'))
#                         self.write_success.emit(f"Sent: {data}")
#                     except serial.SerialException as e:
#                         self.error_occurred.emit(f"Write Error: {e}")
#                 time.sleep(0.05)
#         except serial.SerialException as e:
#             self.error_occurred.emit(f"Serial Error: {e}")
#         finally:
#             if self.ser and self.ser.is_open:
#                 self.ser.close()
#             self.finished_signal.emit()

#     def send(self, data):
#         self.data_queue.append(data)

#     def stop(self):
#         self.running = False
# utils/serial_controller.py

import time
import serial
from PyQt5.QtCore import QThread, pyqtSignal
import serial
import struct

class SILABSUARTReader:
    # CRC16 table matching EFR32MG26 implementation
    _CRC16_TABLE = [
        0x0000, 0xCC01, 0xD801, 0x1400, 0xF001, 0x3C00, 0x2800, 0xE401,
        0xA001, 0x6C00, 0x7800, 0xB401, 0x5000, 0x9C01, 0x8801, 0x4400
    ]

    # RX states for packet processing
    _RX_STATE_WAIT_HEADER = 0
    _RX_STATE_WAIT_LENGTH = 1
    _RX_STATE_RECEIVING = 2

    # Expected data size: 1 byte (state) + 4 bytes (float weight)
    _DATA_SIZE = 5

    def __init__(self, serial_port='/dev/serial0', baud_rate=115200):
        """Initialize the UART reader for EFR32MG26."""
        self.serial_port = serial_port
        self.baud_rate = baud_rate
        self.ser = None
        self.rx_state = self._RX_STATE_WAIT_HEADER
        self.rx_buffer = bytearray()
        self.expected_len = 0

    def calculate_crc16(self, data):
        """Calculate CRC16 for the given data."""
        crc = 0xFFFF
        polynomial = 0xA001  # Đa thức phản chiếu của 0x8005

        for byte in data:
            crc ^= byte
            for _ in range(8):
                if crc & 0x0001:  # Nếu bit cuối cùng là 1
                    crc = (crc >> 1) ^ polynomial
                else:
                    crc >>= 1
        return crc

    def open_serial(self):
        """Open the serial port."""
        try:
            self.ser = serial.Serial(
                port=self.serial_port,
                baudrate=self.baud_rate,
                parity=serial.PARITY_NONE,
                stopbits=serial.STOPBITS_ONE,
                bytesize=serial.EIGHTBITS,
                timeout=1
            )
            print(f"Opened serial port {self.serial_port} at {self.baud_rate} baud")
        except serial.SerialException as e:
            print(f"Failed to open serial port: {e}")
            raise

    def close_serial(self):
        """Close the serial port."""
        if self.ser and self.ser.is_open:
            self.ser.close()
            print("Closed serial port")

    def process_packet(self, payload):
        """Process a valid packet."""
        if len(payload) == self._DATA_SIZE:
            state, weight = struct.unpack('<Bf', bytes(payload))
            #print(f"Received valid packet: state={state}, weight={weight}")
            print(f"Received valid packet: state={state}, weight={weight}")
            
            self.rx_state = self._RX_STATE_WAIT_HEADER
            return {'state': state, 'weight': weight}
        else:
            print(f"Unexpected payload length: {len(payload)}")
            return None

    def read_uart(self):
        """Read and process UART data."""
        if not self.ser or not self.ser.is_open:
            raise RuntimeError("Serial port is not open")

        if self.ser.in_waiting > 0:
            byte = self.ser.read(1)[0]

            if self.rx_state == self._RX_STATE_WAIT_HEADER:
                if byte == 0xFE:
                    self.rx_buffer = bytearray([byte])
                    self.rx_state = self._RX_STATE_WAIT_LENGTH
                else:
                    print(f"Invalid header: {hex(byte)}")

            elif self.rx_state == self._RX_STATE_WAIT_LENGTH:
                self.expected_len = byte
                self.rx_buffer.append(byte)
                if self.expected_len > 100 - 4:
                    print("Length too large, resetting...")
                    self.rx_state = self._RX_STATE_WAIT_HEADER
                    self.rx_buffer = bytearray()
                else:
                    self.rx_state = self._RX_STATE_RECEIVING

            elif self.rx_state == self._RX_STATE_RECEIVING:
                self.rx_buffer.append(byte)
                if len(self.rx_buffer) == self.expected_len + 4:
                    payload = self.rx_buffer[2:2 + self.expected_len]
                    crc_received = (self.rx_buffer[-2] << 8) | self.rx_buffer[-1]
                    crc_calculated = self.calculate_crc16(payload)

                    if crc_received == crc_calculated:
                        return self.process_packet(payload)
                    else:
                        print(f"CRC error: received={hex(crc_received)}, calculated={hex(crc_calculated)}")

                    self.rx_state = self._RX_STATE_WAIT_HEADER
                    self.rx_buffer = bytearray()
        return None


class SerialReaderThread(QThread):
    """
    A QThread to read from the serial port continuously.
    Emits a signal with the data read.
    """
    new_data_received = pyqtSignal(str)
    error_occurred = pyqtSignal(str)
    finished_signal = pyqtSignal()

    def __init__(self, port, baudrate, parent=None):
        super().__init__(parent)
        self.port = port
        self.baudrate = baudrate
        self.serial = SILABSUARTReader(self.port, self.baudrate)
        self._is_running = True

    
    def run(self):
        try:
            self.serial.open_serial()
            self.new_data_received.emit("Cổng serial mở thành công")
            
            while self._is_running:
                try:
                    # LOG data 
                    data = self.serial.read_uart()
                    if data:
                        self.new_data_received.emit(str(data))
                    time.sleep(0.01)  # Trì hoãn nhỏ để tránh sử dụng CPU quá mức
                except Exception as e:
                    self.error_occurred.emit(str(e))
                    time.sleep(1)  # Đợi trước khi thử lại sau khi gặp lỗi
        except Exception as e:
            self.error_occurred.emit(f"Lỗi khởi tạo Serial: {e}")
        finally:
            self.serial.close_serial()
            self.finished_signal.emit()

    def stop(self):
        self._is_running = False
        self.serial.close_serial()
        self.wait(1000)


class SerialWriterThread(QThread):
    write_success = pyqtSignal(str)
    error_occurred = pyqtSignal(str)

    def __init__(self, port, baudrate, parent=None):
        super().__init__(parent)
        self.port = port
        self.baudrate = baudrate
        self.serial = None
        self._is_running = True
        self._message_queue = []

    def run(self):
        try:
            self.serial = serial.Serial(
                port=self.port,
                baudrate=self.baudrate,
                timeout=0.1
            )
            while self._is_running:
                if self._message_queue:
                    msg = self._message_queue.pop(0)
                    try:
                        self.serial.write(msg.encode())
                        self.write_success.emit(msg)
                    except Exception as e:
                        self.error_occurred.emit(str(e))
                self.msleep(50)
        except Exception as e:
            self.error_occurred.emit(f"Serial init error: {e}")

    def send(self, message):
        self._message_queue.append(message)

    def stop(self):
        self._is_running = False
        if self.serial and self.serial.is_open:
            self.serial.close()
        self.wait(1000)