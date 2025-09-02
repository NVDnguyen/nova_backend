import serial
import time

def read_serial(port='/dev/ttyUSB0', baudrate=115200):
    try:
        ser = serial.Serial(port, baudrate, timeout=1)
        print(f"[INFO] Opened {port} at {baudrate} baud.")
    except serial.SerialException as e:
        print(f"[ERROR] Cannot open {port}: {e}")
        return

    try:
        while True:
            # Đọc từng byte
            if ser.in_waiting:
                data = ser.read(ser.in_waiting)
                print(f"[DATA] {data.hex()}")  # in ra dạng hex
            time.sleep(0.01)  # tránh chiếm CPU quá nhiều
    except KeyboardInterrupt:
        print("\n[INFO] Stopped by user.")
    finally:
        ser.close()
        print(f"[INFO] Closed {port}.")

if __name__ == "__main__":
    read_serial('/dev/ttyUSB0', 115200)
