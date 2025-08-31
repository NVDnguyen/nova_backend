# utils/camera_auto.py
# Module to automatically trigger camera based on GPIO input.

import RPi.GPIO as GPIO
from PyQt5.QtCore import QTimer

class CameraAuto:
    def __init__(self, camera_callback, gpio_pin=17, interval=500):
        """
        camera_callback: hàm để bật camera (giống như button click)
        gpio_pin: chân GPIO để đọc tín hiệu HIGH/LOW
        interval: thời gian check lại (ms)
        """
        self.camera_callback = camera_callback
        self.gpio_pin = gpio_pin

        # Setup GPIO
        GPIO.setmode(GPIO.BCM)
        GPIO.setup(self.gpio_pin, GPIO.IN, pull_up_down=GPIO.PUD_DOWN)

        # Setup Timer 
        self.timer = QTimer()
        self.timer.timeout.connect(self.check_gpio)
        self.timer.start(interval)  

    def check_gpio(self):
        if GPIO.input(self.gpio_pin) == GPIO.HIGH:
            print("GPIO HIGH -> Turn on camera")
            self.camera_callback() 
