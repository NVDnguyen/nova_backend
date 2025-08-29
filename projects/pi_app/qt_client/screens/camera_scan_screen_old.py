from PyQt5.QtWidgets import QWidget, QVBoxLayout, QLabel, QPushButton, QHBoxLayout, QSizePolicy
from PyQt5.QtCore import pyqtSignal, Qt, QTimer, QRect, QThread
from PyQt5.QtGui import QImage, QPixmap
import cv2
from pyzbar import pyzbar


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
    scan_failed = pyqtSignal()
    back_requested = pyqtSignal()
    manual_entry_requested = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.cap = None            # kept for compatibility but not used directly by threaded worker
        self.timer = None         # kept if you want timers for UI tasks
        self.last_barcode = None  # Track last scanned barcode
        self._cam_worker = None
        self._scan_timeout_timer = QTimer()
        self._scan_timeout_timer.setSingleShot(True)
        self._scan_timeout_timer.timeout.connect(self._on_scan_timeout)
        self._scanning_active = False
        self.init_ui()

    def init_ui(self):
        # main layout that holds the camera widget only
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # Camera view fills the background
        self.camera_frame = QLabel()
        self.camera_frame.setAlignment(Qt.AlignCenter)
        self.camera_frame.setStyleSheet("background: #000;")
        # use QSizePolicy properly
        self.camera_frame.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        layout.addWidget(self.camera_frame)

        # --- overlay widget (transparent) that sits ABOVE camera_frame ---
        self._overlay = QWidget(self)                 # child of the main widget
        self._overlay.setAttribute(Qt.WA_StyledBackground, True)
        self._overlay.setStyleSheet("background: transparent;")
        # overlay will receive mouse events (so buttons are clickable)
        self._overlay.setAttribute(Qt.WA_TransparentForMouseEvents, False)

        # layout for overlay: top row for buttons, bottom area for the info label
        ol_layout = QVBoxLayout(self._overlay)
        ol_layout.setContentsMargins(12, 12, 12, 12)
        ol_layout.setSpacing(0)

        # top row with buttons
        top_row = QHBoxLayout()
        top_row.setContentsMargins(0, 0, 0, 0)

        # back button
        self.back_button = QPushButton("←")
        self.back_button.setStyleSheet("""
            QPushButton {
                background: rgba(0, 0, 0, 180);
                color: white;
                border: 2px solid rgba(255, 255, 255, 80);
                border-radius: 32px;
                font-size: 24px;
                font-weight: bold;
                text-align: center;
            }
            QPushButton:hover {
                background: rgba(40, 40, 40, 200);
                border-color: rgba(255, 255, 255, 120);
            }
            QPushButton:pressed {
                background: rgba(80, 80, 80, 220);
            }
        """)
        self.back_button.clicked.connect(self.back_requested.emit)
        top_row.addWidget(self.back_button)

        # spacer to push manual entry button to the right
        top_row.addStretch()

        # manual entry button
        self.manual_entry_button = QPushButton("Manual Entry")
        self.manual_entry_button.setStyleSheet("""
            QPushButton {
                background: rgba(52, 152, 219, 180);
                color: white;
                border: 2px solid rgba(255, 255, 255, 80);
                border-radius: 20px;
                font-size: 14px;
                font-weight: bold;
                padding: 8px 16px;
            }
            QPushButton:hover {
                background: rgba(52, 152, 219, 220);
                border-color: rgba(255, 255, 255, 120);
            }
            QPushButton:pressed {
                background: rgba(41, 128, 185, 240);
            }
        """)
        self.manual_entry_button.clicked.connect(self.manual_entry_requested.emit)
        top_row.addWidget(self.manual_entry_button)

        ol_layout.addLayout(top_row)

        # spacer between top and bottom
        ol_layout.addStretch()

        # bottom area for info/status text
        self.info_label = QLabel("Position barcode in camera view")
        self.info_label.setAlignment(Qt.AlignCenter)
        self.info_label.setWordWrap(True)
        self.info_label.setStyleSheet("""
            QLabel {
                background: rgba(0, 0, 0, 160);
                color: white;
                border-radius: 8px;
                padding: 12px;
                font-size: 16px;
                font-weight: bold;
            }
        """)
        ol_layout.addWidget(self.info_label)

        # add retry button (initially hidden)
        self.retry_button = QPushButton("Retry Scan")
        self.retry_button.setStyleSheet("""
            QPushButton {
                background: rgba(76, 175, 80, 180);
                color: white;
                border: 2px solid rgba(255, 255, 255, 80);
                border-radius: 20px;
                font-size: 14px;
                font-weight: bold;
                padding: 10px 20px;
                margin-top: 10px;
            }
            QPushButton:hover {
                background: rgba(76, 175, 80, 220);
                border-color: rgba(255, 255, 255, 120);
            }
            QPushButton:pressed {
                background: rgba(67, 160, 71, 240);
            }
        """)
        self.retry_button.clicked.connect(self.start_scanning)
        self.retry_button.hide()
        ol_layout.addWidget(self.retry_button, alignment=Qt.AlignCenter)

        self._overlay.setLayout(ol_layout)

        # ensure the overlay widget is always visible on top
        self._overlay.show()
        self._overlay.raise_()

    def showEvent(self, event):
        """Start camera and scanning when screen is shown."""
        super().showEvent(event)
        self.start_scanning()

    def hideEvent(self, event):
        """Stop camera when screen is hidden."""
        super().hideEvent(event)
        self.stop_scanning()

    def start_scanning(self):
        """Start camera capture and barcode scanning."""
        if self._scanning_active:
            return

        self._scanning_active = True
        self.retry_button.hide()
        self.info_label.setText("Position barcode in camera view")
        
        # Start scan timeout (30 seconds)
        self._scan_timeout_timer.start(30000)

        try:
            # Stop any existing worker
            if self._cam_worker:
                self._cam_worker.stop()
                self._cam_worker.wait(1000)

            # Create and start camera worker
            # Try different backends for better compatibility
            backends_to_try = [None, cv2.CAP_V4L2, cv2.CAP_GSTREAMER]
            
            for backend in backends_to_try:
                try:
                    self._cam_worker = CameraWorker(device=0, backend=backend, parent=self)
                    break
                except Exception as e:
                    print(f"Failed to initialize camera with backend {backend}: {e}")
                    continue
            
            if not self._cam_worker:
                raise Exception("Could not initialize camera with any backend")

            # Connect signals
            self._cam_worker.frame_ready.connect(self._on_frame_ready)
            self._cam_worker.error.connect(self._on_camera_error)
            
            # Start the worker thread
            self._cam_worker.start()
            
        except Exception as e:
            self._on_camera_error(f"Failed to start camera: {e}")

    def stop_scanning(self):
        """Stop camera capture and scanning."""
        if not self._scanning_active:
            return

        self._scanning_active = False
        self._scan_timeout_timer.stop()

        if self._cam_worker:
            self._cam_worker.stop()
            self._cam_worker.wait(1000)
            self._cam_worker = None

        # Clear camera display
        self.camera_frame.clear()
        self.camera_frame.setText("Camera stopped")

    def _on_frame_ready(self, frame):
        """Handle new camera frame."""
        if not self._scanning_active:
            return

        try:
            # Convert frame to Qt format and display
            height, width, channel = frame.shape
            bytes_per_line = 3 * width
            q_image = QImage(frame.data, width, height, bytes_per_line, QImage.Format_RGB888).rgbSwapped()
            
            # Scale image to fit display while maintaining aspect ratio
            pixmap = QPixmap.fromImage(q_image)
            scaled_pixmap = pixmap.scaled(
                self.camera_frame.size(), 
                Qt.KeepAspectRatio, 
                Qt.SmoothTransformation
            )
            self.camera_frame.setPixmap(scaled_pixmap)

            # Scan for barcodes
            barcodes = pyzbar.decode(frame)
            if barcodes:
                for barcode in barcodes:
                    barcode_data = barcode.data.decode('utf-8')
                    if barcode_data and barcode_data != self.last_barcode:
                        self.last_barcode = barcode_data
                        self._on_barcode_detected(barcode_data)
                        return

        except Exception as e:
            print(f"Error processing camera frame: {e}")

    def _on_barcode_detected(self, barcode: str):
        """Handle successful barcode detection."""
        if not self._scanning_active:
            return

        print(f"Barcode detected: {barcode}")
        self.stop_scanning()
        self.info_label.setText(f"Barcode scanned: {barcode}")
        self.barcode_scanned.emit(barcode)

    def _on_camera_error(self, error_msg: str):
        """Handle camera errors."""
        print(f"Camera error: {error_msg}")
        self.stop_scanning()
        self.info_label.setText(f"Camera error: {error_msg}")
        self.retry_button.show()

    def _on_scan_timeout(self):
        """Handle scan timeout."""
        if not self._scanning_active:
            return

        print("Scan timeout")
        self.stop_scanning()
        self.info_label.setText("Scan timeout. Try manual entry or retry.")
        self.retry_button.show()
        self.scan_failed.emit()

    def resizeEvent(self, event):
        """Handle window resize to keep overlay positioned correctly."""
        super().resizeEvent(event)
        if hasattr(self, '_overlay'):
            self._overlay.setGeometry(self.rect())

        top_row = QHBoxLayout()
        top_row.setContentsMargins(0, 0, 0, 0)
        top_row.setSpacing(0)

        # Back button (bigger click target)

        self.back_button = QPushButton("← Back")
        self.back_button.setMinimumSize(64, 64)   # keep big hit area
        self.back_button.setMaximumSize(128, 128)
        self.back_button.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)

        # remove padding from stylesheet (important for touch), keep visuals
        self.back_button.setStyleSheet(
            "font-size: 20px;"
            "border-radius: 10px;"
            "border: 1.5px solid #bbb;"
            "background: rgba(245,246,250,0.96);"
            "padding: 0px;"                # <- removed padding here
            "margin: 0px;"                 # keep margins at 0 (we use layout for spacing)
        )

        self.back_button.setObjectName("link_button")


        self.back_button.clicked.connect(lambda: self._on_back_clicked())

        top_row.addWidget(self.back_button, 0, Qt.AlignLeft | Qt.AlignTop)
        top_row.addStretch()
        ol_layout.addLayout(top_row)

        ol_layout.addStretch()

        # Info label centered near bottom
        self.info_label = QLabel("Align the barcode with your camera.")
        self.info_label.setAlignment(Qt.AlignCenter)
        self.info_label.setStyleSheet(
            "color: white; background: rgba(0,0,0,0.45); border-radius: 12px;"
            "border: none; padding: 10px 18px; font-size: 18px;"
        )
        self.info_label.setMinimumHeight(36)
        # put label centered horizontally
        bottom_row = QHBoxLayout()
        bottom_row.addStretch()
        bottom_row.addWidget(self.info_label, 0, Qt.AlignHCenter | Qt.AlignBottom)
        bottom_row.addStretch()
        ol_layout.addLayout(bottom_row)

        # Ensure overlay is above camera and visible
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
            # decode barcodes (keeps behaviour similar to previous update_frame)
            barcodes = pyzbar.decode(frame)
            found_new = False
            for barcode in barcodes:
                barcode_data = barcode.data.decode("utf-8")
                (x, y, w, h) = barcode.rect
                cv2.rectangle(frame, (x, y), (x + w, y + h), (0, 255, 0), 2)
                cv2.putText(frame, barcode_data, (x, y - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 255, 0), 2)
                if barcode_data != self.last_barcode:
                    self.last_barcode = barcode_data
                    self.barcode_scanned.emit(barcode_data)
                    found_new = True

            # convert and display
            rgb_image = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            h, w, ch = rgb_image.shape
            bytes_per_line = ch * w
            qt_image = QImage(rgb_image.data, w, h, bytes_per_line, QImage.Format_RGB888)
            scaled_pixmap = QPixmap.fromImage(qt_image).scaled(self.camera_frame.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation)
            self.camera_frame.setPixmap(scaled_pixmap)
        except Exception as e:
            # On unexpected error, stop worker and show message
            self._on_camera_error(f"Frame handling error: {e}")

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
