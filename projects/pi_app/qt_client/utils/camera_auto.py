# utils/camera_auto.py
# Module to automatically trigger camera based on GPIO input.

try:
    import RPi.GPIO as GPIO
    GPIO_AVAILABLE = True
except ImportError:
    GPIO_AVAILABLE = False

from PyQt5.QtCore import QTimer

class CameraAuto:
    def __init__(self, camera_callback, gpio_pin=23, interval=500):
        self.camera_callback = camera_callback
        self.gpio_pin = gpio_pin

        if GPIO_AVAILABLE:
            # Setup GPIO
            GPIO.setmode(GPIO.BCM)
            GPIO.setup(self.gpio_pin, GPIO.IN, pull_up_down=GPIO.PUD_DOWN)

        # Setup Timer 
        self.timer = QTimer()
        self.timer.timeout.connect(self.check_gpio)
        self.timer.start(interval)  
        
    def is_gpio_high(self) -> bool:
        if GPIO_AVAILABLE:
            return GPIO.input(self.gpio_pin) == GPIO.LOW
        else:
            # Always return True for mock
            return True
    
    def check_gpio(self):
        if self.is_gpio_high():
            # print("GPIO HIGH -> Turn on camera")
            self.camera_callback() 

# Mock CameraAuto if GPIO is not available
if not GPIO_AVAILABLE:
    class CameraAuto:
        def __init__(self, camera_callback, gpio_pin=23, interval=500):
            self.camera_callback = camera_callback
            self.gpio_pin = gpio_pin
            self.timer = QTimer()
            self.timer.timeout.connect(self.check_gpio)
            self.timer.start(interval)

        def is_gpio_high(self) -> bool:
            # Always return True for mock
            return False

        def check_gpio(self) -> None:
            if self.is_gpio_high():
                self.camera_callback()


if __name__ == "__main__":
    import sys
    from PyQt5.QtWidgets import QApplication
    def camera_action():
        print("📸 Camera callback executed!")
    app = QApplication(sys.argv)
    camera_auto = CameraAuto(camera_callback=camera_action, gpio_pin=23, interval=500)
    sys.exit(app.exec_())