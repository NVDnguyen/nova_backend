"""
Abstract base class for UART implementations.
Provides a common interface for both real and mock UART devices.
"""

from abc import ABC, abstractmethod
import logging
from typing import Dict, Any, Optional


class BaseUart(ABC):
    """Abstract base class for UART implementations."""
    
    def __init__(self,port,baudrate):
        self.logger = logging.getLogger(self.__class__.__name__)
        self._is_open = False
        self.port = str(port)
        self.baudrate = int(baudrate)
    @property
    def is_open(self) -> bool:
        """Check if UART connection is open."""
        return self._is_open
    
    @abstractmethod
    def open(self) -> None:
        """Open UART connection (real or mock)."""
        pass
    
    @abstractmethod
    def close(self) -> None:
        """Close UART connection cleanly."""
        pass
    
    @abstractmethod
    def send(self, data: bytes) -> None:
        """Send raw data over UART."""
        pass
    
    @abstractmethod
    def receive(self) -> Optional[bytes]:
        """Receive raw data from UART (blocking or non-blocking)."""
        pass
    
    @abstractmethod
    def simulate_event(self, event: Dict[str, Any]) -> None:
        """Optional: For MockUart only, inject a fake event for testing."""
        pass
