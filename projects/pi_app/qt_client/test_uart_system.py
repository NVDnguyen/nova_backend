#!/usr/bin/env python3
"""
Test script for UART transaction pipeline
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import QTimer
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)

# Import our main application
from main import ShoppingCartApp
from config.settings import settings

def test_uart_simulation():
    """Test the UART simulation functionality."""
    app = QApplication(sys.argv)
    
    # Create main window
    window = ShoppingCartApp()
    window.show()
    
    print(f"Application started in {settings.MODE} mode")
    print("UART System Test:")
    print("- If in dev mode, you should see a 'Simulate UART Event' button on the home screen")
    print("- Try clicking it to test the UART event pipeline")
    print("- Test the flow: UART Event -> Scan -> Quantity -> Cart Operation")
    
    # Auto-close after 30 seconds for automated testing
    timer = QTimer()
    timer.setSingleShot(True)
    timer.timeout.connect(app.quit)
    timer.start(30000)  # 30 seconds
    
    return app.exec_()

if __name__ == "__main__":
    test_uart_simulation()
