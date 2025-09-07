# utils/ble_trigger.py

import RPi.GPIO as GPIO
from config.settings import settings
# Initialize GPIO
GPIO.setmode(GPIO.BCM)
GPIO.setup(settings.VERIFY_PIN, GPIO.OUT, initial=GPIO.HIGH)
GPIO.setup(settings.TRIGGER_BLE_PIN, GPIO.OUT, initial=GPIO.HIGH)


def trigger_checkout(error_count: int):
    """
    Control GPIO based on verify state.
    Args:
        state (int): 0 or 1
            - 0 => VERIFY_PIN HIGH
            - >0 => VERIFY_PIN LOW
    Whenever this function is called, TRIGGER_PIN goes HIGH.
    """
    # set verify pin
    GPIO.output(settings.VERIFY_PIN, GPIO.LOW if error_count == 0 else GPIO.HIGH)

    # trigger pin always HIGH when called
    GPIO.output(settings.TRIGGER_BLE_PIN, GPIO.LOW)
    print(f"[INFO] BLE trigger pin {settings.TRIGGER_BLE_PIN} set HIGH")


def cleanup():
    """Clean up GPIO when shutting down the app"""
    GPIO.cleanup()
