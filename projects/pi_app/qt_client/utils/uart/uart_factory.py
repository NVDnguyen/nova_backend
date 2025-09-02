"""
UART Factory for creating appropriate UART instances based on configuration.
"""

import logging
from typing import Union
from .base_uart import BaseUart
from .real_uart import RealUart
from .mock_uart import MockUart
from config.settings import settings


class UartFactory:
    """Factory class for creating UART instances."""
    
    @staticmethod
    def create_uart() -> BaseUart:
        """Create appropriate UART instance based on settings."""
        logger = logging.getLogger(__name__)
        
        if settings.MODE == "dev":
            logger.info("Creating MockUart for development mode")
            return MockUart()
        elif settings.MODE == "prod":
            logger.info(f"Creating RealUart for production mode: {settings.SERIAL_PORT}")
            return RealUart(
                port=settings.SERIAL_PORT,
                baudrate=settings.SERIAL_BAUDRATE
            )
        else:
            logger.warning(f"Unknown mode '{settings.MODE}', defaulting to MockUart")
            return MockUart()
    
    @staticmethod
    def create_uart_with_params(port: str = None, baudrate: int = None) -> BaseUart:
        """Create UART instance with specific parameters."""
        logger = logging.getLogger(__name__)
        
        if port is None or port == "mock":
            logger.info("Creating MockUart (no port specified or mock port)")
            return MockUart()
        else:
            logger.info(f"Creating RealUart with port: {port}")
            return RealUart(
                port=port,
                baudrate=baudrate or settings.SERIAL_BAUDRATE
            )
