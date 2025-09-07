from PyQt5.QtWidgets import QWidget, QVBoxLayout, QLabel, QPushButton, QHBoxLayout, QSizePolicy
from PyQt5.QtCore import pyqtSignal, Qt, QTimer, QRect, QThread
from PyQt5.QtGui import QImage, QPixmap
import cv2
from pyzbar import pyzbar
import subprocess

class CameraWorker(QThread):
    """Background camera capture thread.

    Emits numpy frames (BGR) via frame_ready, and emits an error string via error.
    """

    frame_ready = pyqtSignal(object)
    error = pyqtSignal(str)

    def __init__(self, device=0, backend=None, parent=None):
        super().__init__(parent)
        self.device = device
        self.backend = backend
        self._running = False
        self._cap = None

    def run(self):
        try:
            # allow an optional backend hint like cv2.CAP_DSHOW or cv2.CAP_AVFOUNDATION
            if self.backend is not None:
                self._cap = cv2.VideoCapture(self.device, self.backend)
            else:
                self._cap = cv2.VideoCapture(self.device)

            if not self._cap or not self._cap.isOpened():
                self.error.emit("Cannot open camera")
                return

            self._running = True
            while self._running:
                ret, frame = self._cap.read()
                if not ret or frame is None:
                    # temporary failure: sleep a bit and continue
                    self.msleep(50)
                    continue
                # emit the raw BGR frame
                self.frame_ready.emit(frame)
                # throttle the capture rate to avoid flooding signals (approx ~30fps)
                self.msleep(30)
        except Exception as e:
            self.error.emit(f"Camera error: {e}")
        finally:
            try:
                if self._cap:
                    self._cap.release()
            except Exception:
                pass
            self._cap = None

    def stop(self):
        self._running = False
        # wait briefly for the thread to finish; don't block indefinitely
        self.wait(1000)


class CameraScanScreen(QWidget):
    barcode_scanned = pyqtSignal(str)
    back_requested = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.cap = None            # kept for compatibility but not used directly by threaded worker
        self.timer = None         # kept if you want timers for UI tasks
        self.last_barcode = None  # Track last scanned barcode
        self._cam_worker = None
        self.init_ui()
        self._last_scan_time = 0
        self._scan_cooldown_ms = 800


    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.camera_frame = QLabel()
        self.camera_frame.setAlignment(Qt.AlignCenter)
        self.camera_frame.setStyleSheet("background: #000;")
        self.camera_frame.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        layout.addWidget(self.camera_frame)

        self._overlay = QWidget(self)
        self._overlay.setAttribute(Qt.WA_StyledBackground, True)
        self._overlay.setStyleSheet("background: transparent;")
        self._overlay.setAttribute(Qt.WA_TransparentForMouseEvents, False)

        ol_layout = QVBoxLayout(self._overlay)
        ol_layout.setContentsMargins(12, 12, 12, 12)
        ol_layout.setSpacing(0)

        top_row = QHBoxLayout()
        top_row.setContentsMargins(0, 0, 0, 0)
        top_row.setSpacing(0)

        self.back_button = QPushButton("← Back")
        self.back_button.setMinimumSize(64, 64)
        self.back_button.setMaximumSize(128, 128)
        self.back_button.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        self.back_button.setStyleSheet(
            "font-size: 10px;"
            "border-radius: 10px;"
            "border: 1.5px solid #bbb;"
            "background: rgba(245,246,250,0.96);"
            "padding: 0px;"
            "margin: 0px;"
        )
        self.back_button.setObjectName("link_button")
        self.back_button.clicked.connect(self._on_back_clicked)
        top_row.addWidget(self.back_button, 0, Qt.AlignLeft | Qt.AlignTop)
        top_row.addStretch()
        ol_layout.addLayout(top_row)

        # Create invisible hit area widget
        self._back_hit = QPushButton(self._overlay)
        self._back_hit.setStyleSheet("background: transparent; border: none;")
        self._back_hit.setAttribute(Qt.WA_TransparentForMouseEvents, False)
        self._back_hit.clicked.connect(self._on_back_clicked)  # Connect to back signal

        ol_layout.addStretch()

        self.info_label = QLabel("Align the barcode with your camera.")
        self.info_label.setAlignment(Qt.AlignCenter)
        self.info_label.setStyleSheet(
            "color: white; background: rgba(0,0,0,0.45); border-radius: 12px;"
            "border: none; padding: 10px 18px; font-size: 18px;"
        )
        self.info_label.setMinimumHeight(36)
        bottom_row = QHBoxLayout()
        bottom_row.addStretch()
        bottom_row.addWidget(self.info_label, 0, Qt.AlignHCenter | Qt.AlignBottom)
        bottom_row.addStretch()
        ol_layout.addLayout(bottom_row)

        self._overlay.raise_()
        self._overlay.show()

    # ---- Threaded capture integration ----
    def showEvent(self, event):
        super().showEvent(event)
        self.start_camera()
        self._update_overlay_positions()
           
    def start_camera(self, device=0, backend=None):
        """Start the threaded camera worker. device and backend are forwarded to CameraWorker."""
        # stop existing worker if any
        if getattr(self, "_cam_worker", None):
            try:
                self._cam_worker.stop()
            except Exception:
                pass
            self._cam_worker = None

        self._cam_worker = CameraWorker(device=device, backend=backend)
        self._cam_worker.frame_ready.connect(self._on_frame_from_worker)
        self._cam_worker.error.connect(self._on_camera_error)
        self._cam_worker.start()

    def _on_frame_from_worker(self, frame):
        """Handle incoming BGR frames from the worker (runs in GUI thread via signal)."""
        try:
            import time
            barcodes = pyzbar.decode(frame)
            current_time = int(time.time() * 1000) 
            for barcode in barcodes:
                barcode_data = barcode.data.decode("utf-8")
                (x, y, w, h) = barcode.rect
                cv2.rectangle(frame, (x, y), (x + w, y + h), (0, 255, 0), 2)
                cv2.putText(frame, barcode_data, (x, y - 10),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 255, 0), 2)
                
                # chỉ emit barcode nếu đã qua cooldown
                if barcode_data != self.last_barcode and \
                (current_time - self._last_scan_time) > self._scan_cooldown_ms:
                    self.last_barcode = barcode_data
                    self._last_scan_time = current_time
                    self.barcode_scanned.emit(barcode_data)

            # convert frame to QPixmap
            rgb_image = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            h, w, ch = rgb_image.shape
            bytes_per_line = ch * w
            qt_image = QImage(rgb_image.data, w, h, bytes_per_line, QImage.Format_RGB888)
            scaled_pixmap = QPixmap.fromImage(qt_image).scaled(
                self.camera_frame.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation
            )
            self.camera_frame.setPixmap(scaled_pixmap)
        except Exception as e:
            self._on_camera_error(f"Frame handling error: {e}")
    def set_camera_focus(self):
        try:
            # Disable continuous autofocus
            subprocess.run(
                ["v4l2-ctl", "-d", "/dev/video0", "-c", "focus_automatic_continuous=0"],
                check=True
            )
            
            # Set manual focus to 200
            subprocess.run(
                ["v4l2-ctl", "-d", "/dev/video0", "-c", "focus_absolute=200"],
                check=True
            )
            
            # print("✅ Camera focus set successfully.")
            
        except subprocess.CalledProcessError as e:
            print(f"❌ Command failed: {e}") 
    def _on_camera_error(self, message):
        # stop worker and show overlay message
        try:
            if getattr(self, "_cam_worker", None):
                self._cam_worker.stop()
        except Exception:
            pass
        self._cam_worker = None
        self.info_label.setText(message)
        self.info_label.adjustSize()
        self._update_overlay_positions()

    def _on_back_clicked(self):
        self.back_requested.emit()
        print("camera back")

    def stop_camera(self):
        if getattr(self, "_cam_worker", None):
            try:
                self._cam_worker.stop()
            except Exception:
                pass
            self._cam_worker = None
        # keep compatibility: clear camera_frame like before
        self.camera_frame.clear()
        self.last_barcode = None  # Reset last barcode

    def hideEvent(self, a0):
        super().hideEvent(a0)
        self.stop_camera()

    def closeEvent(self, event):
        super().closeEvent(event)
        self.stop_camera()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "_overlay"):
            self._overlay.setGeometry(QRect(0, 0, self.width(), self.height()))
        self._update_overlay_positions()
        # Dynamically scale font size based on window height
        font_size = max(15, min(22, int(self.height() * 0.045)))
        self.info_label.setStyleSheet(
            f"color: white; background: rgba(0,0,0,0.45); border-radius: 12px; border: none; padding: 10px 18px; font-size: {font_size}px;"
        )
        self.info_label.adjustSize()

    def _update_overlay_positions(self):
        # Back button: always top-left, with margin
        margin = max(10, int(self.height() * 0.025))
        # Visual button size (allow larger values; min 64, max 256)
        btn_size = max(64, min(int(self.height() * 0.12), 256))
        self.back_button.setFixedSize(btn_size, btn_size)
        self.back_button.move(margin, margin)

        # Create a larger, invisible hit area around the visual button so taps on the
        # surrounding background still trigger the button. Adjust `pad` to taste.
        pad = max(24, int(btn_size * 0.6))
        btn_geo = self.back_button.geometry()
        hit_geo = QRect(btn_geo.x() - pad, btn_geo.y() - pad,
                        btn_geo.width() + pad * 2, btn_geo.height() + pad * 2)
        # ensure the invisible hit widget exists (created in init_ui)
        if hasattr(self, '_back_hit'):
            self._back_hit.setGeometry(hit_geo)
            # keep hit area below the visual button but above other overlay contents
            self._back_hit.raise_()
            self.back_button.raise_()

        # Info label: centered horizontally, near bottom
        info_size = self.info_label.size()
        x = max(0, (self.width() - info_size.width()) // 2)
        y = self.height() - info_size.height() - margin * 2
        y = max(margin, y)
        self.info_label.move(x, y)

    def show_info_text(self, text):
        """Show custom text in the info label, overwriting its current value."""
        self.info_label.setText(text)
        self.info_label.adjustSize()
        self._update_overlay_positions()
        
