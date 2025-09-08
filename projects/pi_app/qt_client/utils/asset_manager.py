# utils/icon_manager.py

import os
from PyQt5.QtGui import QIcon, QPixmap, QMovie

class AssetManager:
    BASE_PATH = os.path.join(os.path.dirname(__file__), "..", "assets")

    @staticmethod
    def _build_path(*parts: str) -> str:
        return os.path.join(AssetManager.BASE_PATH, *parts)

    # --- Icon ---
    @staticmethod
    def get_icon(category: str, name: str) -> QIcon:
        path = AssetManager._build_path("icons", category, f"{name}.png")
        return QIcon(path)

    @staticmethod
    def get_icon_path(category: str, name: str) -> str:
        return AssetManager._build_path("icons", category, f"{name}.png")

    # --- Image ---
    @staticmethod
    def get_pixmap(category: str, name: str, ext="png") -> QPixmap:
        path = AssetManager._build_path("images", category, f"{name}.{ext}")
        return QPixmap(path)

    @staticmethod
    def get_image_path(category: str, name: str, ext="png") -> str:
        return AssetManager._build_path("images", category, f"{name}.{ext}")

    # --- Gif ---
    @staticmethod
    def get_gif(category: str, name: str) -> QMovie:
        """
        Load QMovie cho GIF động.
        Example: AssetManager.get_gif("ads", "banner1")
        """
        path = AssetManager._build_path("media", category, f"{name}.gif")
        return QMovie(path)

    @staticmethod
    def get_gif_path(category: str, name: str) -> str:
        return AssetManager._build_path("media", category, f"{name}.gif")

    # --- Video ---
    @staticmethod
    def get_media_path(category: str, name: str, ext="mp4") -> str:
        return AssetManager._build_path("media", category, f"{name}.{ext}")


print(AssetManager.get_image_path(category = "branding",name = "logo",ext="jpg"))