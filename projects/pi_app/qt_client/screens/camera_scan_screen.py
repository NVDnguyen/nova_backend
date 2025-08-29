from PyQt5.QtWidgets import QWidget, QVBoxLayout, QLabel, QPushButton, QHBoxLayout, QSizePolicy, QInputDialog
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
    def setText(self,text):
        print("setText",text)
        if self.info_label.text()!=text:
            return self.info_label.setText(text)
    def getText(self) -> str:
        return self.info_label.text()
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
        self.manual_entry_button.clicked.connect(self._on_manual_entry_clicked)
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
        self.last_barcode=None

    def start_scanning(self):
        """Start camera capture and barcode scanning."""
        if self._scanning_active:
            return

        self._scanning_active = True
        self.retry_button.hide()
        if not self.last_barcode:
            self.setText("Position barcode in camera view")
        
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

    def stop_scanning(self,clear=True):
        """Stop camera capture and scanning."""
        if not self._scanning_active:
            return

        self._scanning_active = False
        self._scan_timeout_timer.stop()

        if self._cam_worker:
            self._cam_worker.stop()
            self._cam_worker.wait(1000)
            self._cam_worker = None
        if clear:
            self.camera_frame.clear()
            self.camera_frame.setText("Camera stopped")

    def _on_frame_ready(self, frame):
        """Handle new camera frame."""
        if not self._scanning_active:
            return
        try:
            # Scan for barcodes
            barcodes = pyzbar.decode(frame)
            # Draw bounding boxes on a copy of the frame
            draw_frame = frame.copy()
            for barcode in barcodes:
                rect = barcode.rect
                # Draw rectangle: (x, y), (x+w, y+h)
                cv2.rectangle(
                    draw_frame,
                    (rect.left, rect.top),
                    (rect.left + rect.width, rect.top + rect.height),
                    (0, 255, 0), 2
                )
                # Optionally, draw the barcode data above the box
                barcode_data = barcode.data.decode('utf-8')
                cv2.putText(
                    draw_frame,
                    barcode_data,
                    (rect.left, rect.top - 10),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.6,
                    (0, 255, 0),
                    2
                )

            # Convert to RGB for Qt
            rgb_image = cv2.cvtColor(draw_frame, cv2.COLOR_BGR2RGB)
            h, w, ch = rgb_image.shape
            bytes_per_line = ch * w
            qt_image = QImage(rgb_image.data, w, h, bytes_per_line, QImage.Format_RGB888)
            scaled_pixmap = QPixmap.fromImage(qt_image).scaled(self.camera_frame.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation)
            self.camera_frame.setPixmap(scaled_pixmap)

            for barcode in barcodes:
                barcode_data = barcode.data.decode('utf-8')
                if barcode_data != self.last_barcode:
                    self.last_barcode = barcode_data
                    self.barcode_scanned.emit(barcode_data)
                    self.last_barcode = barcode_data
                    # self.setText(f"Barcode scanned: {barcode_data}")
                    self.barcode_scanned.emit(barcode_data)
                    break
        except Exception as e:
            print(f"Error processing camera frame: {e}")

    def _on_camera_error(self, error_msg: str):
        """Handle camera errors."""
        print(f"Camera error: {error_msg}")
        self.stop_scanning()
        self.setText(f"Camera error: {error_msg}")
        self.retry_button.show()

    def _on_scan_timeout(self):
        """Handle scan timeout."""
        if not self._scanning_active:
            return

        print("Scan timeout")
        self.stop_scanning()
        self.setText("Scan timeout. Try manual entry or retry.")
        self.retry_button.show()
        self.scan_failed.emit()

    def _on_manual_entry_clicked(self):
        """Handle manual entry button click."""
        text, ok = QInputDialog.getText(self, 'Manual Barcode Entry', 'Enter barcode:')
        if ok and text.strip():
            self.barcode_scanned.emit(text.strip())

    def resizeEvent(self, event):
        """Handle window resize to keep overlay positioned correctly."""
        super().resizeEvent(event)
        if hasattr(self, '_overlay'):
            self._overlay.setGeometry(self.rect())
