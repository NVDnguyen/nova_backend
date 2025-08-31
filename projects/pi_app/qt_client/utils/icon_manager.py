# utils/icon_manager.py
import os
from PyQt5.QtGui import QIcon

class IconManager:
    BASE_PATH = os.path.join(os.path.dirname(__file__), "..", "screens", "assets", "icons")

    @staticmethod
    def get(category: str, name: str) -> QIcon:
        """
        Load icon theo category và name.
        Example: IconManager.get("navigation", "back")
        """
        path = os.path.join(IconManager.BASE_PATH, category, f"{name}.png")
        return QIcon(path)
    @staticmethod
    def to_string(category: str, name: str) -> str:
        return os.path.join(IconManager.BASE_PATH, category, f"{name}.png")


