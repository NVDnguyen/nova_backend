# config/settings.py
from pathlib import Path
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    API_BASE_URL: str = "http://127.0.0.1:5001"
    API_AWS_BASE_URL: str = "http://3.89.133.123:5001"
    SERIAL_PORT: str = "/dev/ttyUSB0"  # Update to your serial port
    SERIAL_BAUDRATE: int = 115200
    CAMERA_TRIGGER_PIN: int = 17  # GPIO pin to trigger camera
    ANCHORS: list = [  # Add anchor positions to settings
        (0, 630),
        (5000, 5300),
        (5100, 0),
        (0, 5392)
    ]

    class Config:
        env_file = Path(__file__).parent.parent / ".env"

settings = Settings()