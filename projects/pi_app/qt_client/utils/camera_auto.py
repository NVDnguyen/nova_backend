# utils/camera_auto.py
# Module to automatically trigger camera based on GPIO input.

import RPi.GPIO as GPIO
from PyQt5.QtCore import QTimer

class CameraAuto:
    def __init__(self, camera_callback, gpio_pin=23, interval=500):
        self.camera_callback = camera_callback
        self.gpio_pin = gpio_pin

        # Setup GPIO
        GPIO.setmode(GPIO.BCM)
        GPIO.setup(self.gpio_pin, GPIO.IN, pull_up_down=GPIO.PUD_DOWN)

        # Setup Timer 
        self.timer = QTimer()
        self.timer.timeout.connect(self.check_gpio)
        self.timer.start(interval)  
        set_camera_focus()
        
    def is_gpio_high(self) -> bool:
        return GPIO.input(self.gpio_pin) == GPIO.LOW
    
    def check_gpio(self):
        if self.is_gpio_high():
            # print("GPIO HIGH -> Turn on camera")
            self.camera_callback() 

import subprocess

def set_camera_focus():
    try:
        # Disable continuous autofocus
        subprocess.run(
            ["v4l2-ctl", "-d", "/dev/video0", "-c", "focus_automatic_continuous=0"],
            check=True
        )
        
        # Set manual focus to 200
        subprocess.run(
            ["v4l2-ctl", "-d", "/dev/video0", "-c", "focus_absolute=200"],
            check=True
        )
        
        print("✅ Camera focus set successfully.")
        
    except subprocess.CalledProcessError as e:
        print(f"❌ Command failed: {e}")
        
        
def camera_action():
    print("📸 Camera callback executed!")
    
if __name__ == "__main__":
    import sys
    from PyQt5.QtWidgets import QApplication

    app = QApplication(sys.argv)
    camera_auto = CameraAuto(camera_callback=camera_action, gpio_pin=23, interval=500)
    sys.exit(app.exec_())