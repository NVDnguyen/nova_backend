# widgets/toast_widget.py

from PyQt5.QtWidgets import QWidget, QLabel, QVBoxLayout, QGraphicsOpacityEffect
from PyQt5.QtCore import QTimer, QPropertyAnimation, QRect, Qt, pyqtSignal
from PyQt5.QtGui import QFont


class ToastWidget(QWidget):
    """
    Non-blocking toast notification widget.
    
    Shows temporary messages that fade in/out automatically.
    Multiple toasts can be stacked vertically.
    """
    
    # Signal emitted when toast is closed
    closed = pyqtSignal()
    
    def __init__(self, message: str, duration: int = 3000, parent=None):
        super().__init__(parent)
        self.message = message
        self.duration = duration
        self.is_closing = False
        
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Tool | Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        # self.setFixedHeight(60)
        
        self.init_ui()
        self.setup_animations()
        
        # Auto-close timer
        self.close_timer = QTimer()
        self.close_timer.setSingleShot(True)
        self.close_timer.timeout.connect(self.start_close_animation)
    
    def init_ui(self):
        """Initialize the toast UI."""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        
        # Create the label
        self.label = QLabel(self.message)
        self.label.setWordWrap(True)
        self.label.setAlignment(Qt.AlignCenter)
        
        # Style the toast
        self.label.setStyleSheet("""
            QLabel {
                background-color: rgba(50, 50, 50, 220);
                color: white;
                border: 1px solid rgba(255, 255, 255, 100);
                border-radius: 20px;
                padding: 10px 20px;
                font-size: 14px;
                font-weight: bold;
            }
        """)
        
        layout.addWidget(self.label)
    
    def setup_animations(self):
        """Setup fade in/out animations."""
        # Opacity effect
        self.opacity_effect = QGraphicsOpacityEffect()
        self.setGraphicsEffect(self.opacity_effect)
        
        # Fade in animation
        self.fade_in = QPropertyAnimation(self.opacity_effect, b"opacity")
        self.fade_in.setDuration(300)
        self.fade_in.setStartValue(0.0)
        self.fade_in.setEndValue(1.0)
        
        # Fade out animation
        self.fade_out = QPropertyAnimation(self.opacity_effect, b"opacity")
        self.fade_out.setDuration(300)
        self.fade_out.setStartValue(1.0)
        self.fade_out.setEndValue(0.0)
        self.fade_out.finished.connect(self.close)
    
    def show_toast(self):
        """Show the toast with fade in animation."""
        self.show()
        self.fade_in.start()
        
        # Start close timer after fade in
        self.close_timer.start(self.duration)
    
    def start_close_animation(self):
        """Start the close animation."""
        if not self.is_closing:
            self.is_closing = True
            self.close_timer.stop()
            self.fade_out.start()
    
    def close(self):
        """Close the toast and emit signal."""
        super().close()
        self.closed.emit()
    
    def mousePressEvent(self, event):
        """Allow manual close by clicking."""
        self.start_close_animation()


class ToastManager(QWidget):
    """
    Manager for showing multiple toast notifications.
    
    Handles positioning and stacking of multiple toasts.
    """
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.active_toasts = []
        self.toast_spacing = 10
        self.margin = 20
        
        # Position relative to parent
        if parent:
            self.setParent(parent)
        
        # Make manager invisible but functional
        self.setWindowFlags(Qt.Widget)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setStyleSheet("background: transparent;")
    
    def show_toast(self, message: str, duration: int = 3000, toast_type: str = "info"):
        """
        Show a new toast notification.
        
        Args:
            message: The message to display
            duration: Duration in milliseconds
            toast_type: Type of toast (info, success, warning, error)
        """
        # Create toast
        toast = ToastWidget(message, duration, self.parent())
        
        # Apply type-specific styling
        self._apply_toast_style(toast, toast_type)
        
        # Connect close signal
        toast.closed.connect(lambda: self._on_toast_closed(toast))
        
        # Add to active toasts
        self.active_toasts.append(toast)
        
        # Position and show
        self._position_toast(toast)
        toast.show_toast()
    
    def _apply_toast_style(self, toast: ToastWidget, toast_type: str):
        """Apply type-specific styling to toast."""
        styles = {
            "info": "background-color: rgba(52, 152, 219, 220);",
            "success": "background-color: rgba(76, 175, 80, 220);",
            "warning": "background-color: rgba(255, 152, 0, 220);",
            "error": "background-color: rgba(244, 67, 54, 220);",
        }
        
        base_style = """
            QLabel {
                %s
                color: white;
                border: 1px solid rgba(255, 255, 255, 100);
                border-radius: 20px;
                padding: 10px 20px;
                font-size: 14px;
                font-weight: bold;
            }
        """ % styles.get(toast_type, styles["info"])
        
        toast.label.setStyleSheet(base_style)
    
    def _position_toast(self, toast: ToastWidget):
        """Position a toast in the stack."""
        if not self.parent():
            return
        
        parent_rect = self.parent().rect()
        toast_width = min(400, parent_rect.width() - 2 * self.margin)
        
        # Calculate position
        x = (parent_rect.width() - toast_width) // 2
        y = self.margin
        
        # Stack below existing toasts
        for existing_toast in self.active_toasts[:-1]:  # Exclude current toast
            if existing_toast.isVisible():
                y += existing_toast.height() + self.toast_spacing
        
        toast.setFixedWidth(toast_width)
        toast.move(x, y)
    
    def _on_toast_closed(self, toast: ToastWidget):
        """Handle toast closure."""
        if toast in self.active_toasts:
            self.active_toasts.remove(toast)
        
        # Reposition remaining toasts
        self._reposition_toasts()
        
        # Clean up
        toast.deleteLater()
    
    def _reposition_toasts(self):
        """Reposition all active toasts after one is removed."""
        y = self.margin
        for toast in self.active_toasts:
            if toast.isVisible():
                current_x = toast.x()
                toast.move(current_x, y)
                y += toast.height() + self.toast_spacing
    
    def clear_all_toasts(self):
        """Clear all active toasts."""
        for toast in self.active_toasts.copy():
            toast.start_close_animation()
    
    def resizeEvent(self, event):
        """Handle parent resize by repositioning toasts."""
        super().resizeEvent(event)
        self._reposition_toasts()


# Convenience functions for showing different types of toasts
def show_info_toast(parent, message: str, duration: int = 3000):
    """Show an info toast."""
    if not hasattr(parent, '_toast_manager'):
        parent._toast_manager = ToastManager(parent)
    parent._toast_manager.show_toast(message, duration, "info")

def show_success_toast(parent, message: str, duration: int = 3000):
    """Show a success toast."""
    if not hasattr(parent, '_toast_manager'):
        parent._toast_manager = ToastManager(parent)
    parent._toast_manager.show_toast(message, duration, "success")

def show_warning_toast(parent, message: str, duration: int = 3000):
    """Show a warning toast."""
    if not hasattr(parent, '_toast_manager'):
        parent._toast_manager = ToastManager(parent)
    parent._toast_manager.show_toast(message, duration, "warning")

def show_error_toast(parent, message: str, duration: int = 4000):
    """Show an error toast."""
    if not hasattr(parent, '_toast_manager'):
        parent._toast_manager = ToastManager(parent)
    parent._toast_manager.show_toast(message, duration, "error")
