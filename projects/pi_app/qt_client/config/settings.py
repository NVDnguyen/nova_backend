# config/settings.py
from pathlib import Path
from pydantic_settings import BaseSettings
import os
from dotenv import load_dotenv
from typing import Literal
class Settings(BaseSettings):
    API_BASE_URL: str = os.getenv("API_BASE_URL", "http://100.98.21.19:5000")
    WEBCAM_PORT: str = "/dev/video0"  # webcam device
    UWB_PORT: str = "/dev/ttyACM0"  #  UWB device
    SERIAL_PORT: str = "/dev/ttyUSB0"  # xG26 port
    SERIAL_BAUDRATE: int = 115200
    CAMERA_TRIGGER_PIN: int = 23  # GPIO pin to trigger camera
    CAMERA_INTERVAL_MS: int = 1500  # Interval to check GPIO pin
    PATH_LOADCELL_LOG_FILE: str = "/home/pi/icc-25-nova/projects/pi_app/qt_client/data/loadcell-log.txt"  # Path to loadcell log file
    VERIFY_PIN: int = 24  # GPIO pin for verify state
    TRIGGER_BLE_PIN: int = 25  # GPIO pin that always goes HIGH when the
    ANCHORS: list = [  # Add anchor positions to settings
        (0, 630),
        (5000, 5300),
        (5100, 0),
        (0, 5392)
    ]
    MODE:Literal["DEVELOPMENT","PRODUCTION"]="DEVELOPMENT"
    
    # Development mode settings
    ENABLE_MOCK_MOTION_READER: bool = True   # Set to True to use mock motion reader
    MOCK_SERIAL_SIMULATION: bool = True      # Set to True to simulate serial data
    
    class Config:
        env_file = Path(__file__).parent.parent / ".env"

settings = Settings()