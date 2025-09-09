# screens/map_sreen.py
import sys
import os
import numpy as np
from functools import lru_cache
import asyncio
import aiohttp
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QLineEdit, QListWidget, QLabel, QHBoxLayout, 
    QMessageBox, QPushButton
)
from PyQt5.QtCore import Qt, QPoint, QTimer, QProcess, QProcessEnvironment, QRunnable, QThreadPool, pyqtSignal, QObject
from PyQt5.QtGui import QColor
from PIL import Image
import pyqtgraph as pg
import io
from utils.serial_reader import create_uwb_reader
from utils.motion_logging_service import MotionLoggingService
import time
import aiohttp
import requests
Image.MAX_IMAGE_PIXELS = None

# Set Qt platform plugin for macOS compatibility
if sys.platform == 'darwin':
    os.environ.setdefault('QT_MAC_WANTS_LAYER', '1')
    os.environ.setdefault('QT_LOGGING_RULES', '*.debug=false')

class WorkerSignals(QObject):
    result = pyqtSignal(list)
    error = pyqtSignal(str)

class SearchWorker(QRunnable):
    def __init__(self, base_url, text):
        super().__init__()
        self.base_url = base_url
        self.text = text
        self.signals = WorkerSignals()

    def run(self):
        try:
            # Use synchronous requests for simplicity in QRunnable
            resp = requests.get(f"{self.base_url}/api/map/search", params={"q": self.text}, timeout=3)
            resp.raise_for_status()
            self.signals.result.emit(resp.json())
        except Exception as e:
            self.signals.error.emit(str(e))

class MapScreen(QWidget):
    def __init__(self, api_base_url, return_home_callback=None):
        super().__init__()
        self.api_base_url = api_base_url
        self.return_home_callback = return_home_callback
        
        # Initialize location logging service
        self.motion_logger = MotionLoggingService(
            backend_url=api_base_url,
            cart_id="default_cart",  # You may want to make this configurable
            session_id=None  # This should be set when session is available
        )
        self.motion_logger.start_service()
        
        # Tracking attributes
        self.uwb_reader = None
        self.position_history = []
        self.trail_history = []
        self.target = None
        self.fps_time = time.time()
        self.tracking_mode = False
        self.selected_product = None
        self.product_locations = []
        self.product_markers = []
        self.product_texts = []
        self.navigation_active = False
        self.threadpool = QThreadPool()
        self.search_cache = {}  # Cache for search results
        self.debounce_timer = QTimer(self)  # Debounce timer for search
        self.debounce_timer.setSingleShot(True)
        self.debounce_timer.timeout.connect(self.perform_search)

        # Initialize pyqtgraph with safe settings
        try:
            pg.setConfigOptions(antialias=True, useOpenGL=False)
            pg.setConfigOption('background', 'w')
            pg.setConfigOption('foreground', 'k')
        except Exception as e:
            print(f"Warning: Could not set pyqtgraph config: {e}")

        self.init_ui()

        # Timer for plot updates
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update_plot)
        self.timer.start(10)

    def init_ui(self):
        # Main layout
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)
        self.setLayout(main_layout)

        # PlotWidget
        self.plot_widget = pg.PlotWidget()
        self.plot_widget.setBackground('w')
        main_layout.addWidget(self.plot_widget)
        self.plot_widget.hideAxis('left')
        self.plot_widget.hideAxis('bottom')

        # Load image
        self.load_map_image()

        # Floating search bar
        self.floating_bar = QWidget(self)
        self.floating_bar.setStyleSheet(
            "background: rgba(255,255,255,0.98); border-radius: 12px; border: 1.5px solid #b0b8c1;"
        )
        self.floating_bar.setMinimumWidth(0)
        self.floating_bar.setMaximumWidth(420)

        floating_layout = QVBoxLayout(self.floating_bar)
        floating_layout.setContentsMargins(8, 8, 8, 8)
        floating_layout.setSpacing(6)

        # Search row
        search_row = QHBoxLayout()
        search_row.setSpacing(6)

        # Home button
        self.home_button = QPushButton("<")
        self.home_button.setMinimumSize(80, 80)
        self.home_button.setMaximumSize(80, 80)
        self.home_button.setStyleSheet(
            "font-size: 26px; border-radius: 12px; border: 2px solid #bbb; "
            "background: #f5f6fa; padding: 0px;"
        )
        self.home_button.clicked.connect(self.on_home_clicked)
        search_row.addWidget(self.home_button)

        # Search bar
        self.search_bar = QLineEdit()
        self.search_bar.setPlaceholderText("Search for a product...")
        self.search_bar.setMinimumHeight(80)
        self.search_bar.setStyleSheet(
            "padding: 10px; font-size: 20px; border-radius: 8px; border: 2px solid #bbb;"
        )
        self.search_bar.textChanged.connect(self.on_search_text_changed)
        search_row.addWidget(self.search_bar)

        # Tracking Mode button
        self.tracking_button = QPushButton("Tracking Mode")
        self.tracking_button.setMinimumSize(150, 80)
        self.tracking_button.setStyleSheet(
            "font-size: 20px; border-radius: 8px; border: 2px solid #bbb; "
            "background: #f5f6fa; padding: 0px;"
        )
        self.tracking_button.clicked.connect(self.toggle_tracking_mode)
        search_row.addWidget(self.tracking_button)

        floating_layout.addLayout(search_row)

        # Suggestions list
        self.suggestions_list = QListWidget(None)
        self.suggestions_list.setWindowFlags(Qt.ToolTip)
        self.suggestions_list.setFocusPolicy(Qt.NoFocus)
        self.suggestions_list.setStyleSheet(
            "font-size: 18px; border-radius: 8px; border: 2px solid #ddd; "
            "background: #fafbfc; min-width: 120px; min-height: 40px;"
        )
        self.suggestions_list.itemClicked.connect(self.on_suggestion_clicked)
        self.suggestions_list.setMaximumHeight(180)
        self.suggestions_list.hide()

        # Position floating bar
        self.floating_bar.move(10, 100)
        self.floating_bar.setMinimumHeight(65)
        self.floating_bar.adjustSize()
        self.floating_bar.raise_()
        self.floating_bar.show()

        # Toggle button
        self.toggle_floating_btn = QPushButton("≡", self)
        self.toggle_floating_btn.setFixedSize(60, 60)
        self.toggle_floating_btn.setStyleSheet("""
            QPushButton {
                font-size: 24px;
                border-radius: 30px;
                background: rgba(50, 50, 50, 0.5);
                color: white;
            }
            QPushButton:hover {
                background: rgba(70, 70, 70, 0.9);
            }
        """)
        self.toggle_floating_btn.clicked.connect(self.toggle_floating_bar)
        self.toggle_floating_btn.raise_()
        self.toggle_floating_btn.show()

    def toggle_floating_bar(self):
        if self.floating_bar.isVisible():
            self.floating_bar.hide()
        else:
            self.floating_bar.show()
            self.floating_bar.raise_()

    def load_map_image(self):
        try:
            resp = requests.get(f"{self.api_base_url}/api/map/map_image")
            if resp.ok:
                image_bytes = resp.content
                img = Image.open(io.BytesIO(image_bytes))
                arr = np.array(img)
                arr = np.rot90(arr, k=3)

                self.bg = pg.ImageItem(arr)
                self.bg.setZValue(-200)
                self.bg.setRect(0, 0, 6900, 3320)
                self.plot_widget.addItem(self.bg)

                self.plot_widget.setXRange(0, 7400)
                self.plot_widget.setYRange(0, 3825)
                self.plot_widget.setLimits(
                    xMin=-500, xMax=7400,
                    yMin=-500, yMax=4300
                )

                self.target_scatter = self.plot_widget.plot(
                    [], [], pen=None, symbol='x', symbolSize=20,
                    symbolBrush='g'
                )
                self.path_curve = self.plot_widget.plot(
                    [], [], pen=pg.mkPen('r', width=4)
                )
                self.fpt_scatter = self.plot_widget.plot(
                    [], [], pen=None,
                    symbol='o', symbolSize=40,
                    symbolBrush=pg.mkBrush(QColor(0, 255, 255, 200))
                )
                self.trail_curve = self.plot_widget.plot(
                    [], [], pen=pg.mkPen(QColor(0, 255, 255, 150), width=1)
                )
                self.fpt_text = pg.TextItem(
                    text="SCI", color='r',
                    anchor=(0.5, -1.0)
                )
                self.plot_widget.addItem(self.fpt_text)

                self.fpt_scatter.hide()
                self.trail_curve.hide()
                self.fpt_text.hide()

                self.plot_widget.scene().sigMouseClicked.connect(self.on_click)
        except Exception as e:
            print(f"Error loading map image: {e}")
            self.plot_widget.setXRange(0, 6900)
            self.plot_widget.setYRange(0, 3325)

    def on_click(self, ev):
        pos = ev.scenePos()
        vb = self.plot_widget.getViewBox()
        mp = vb.mapSceneToView(pos)
        x, y = mp.x(), mp.y()
        if 0 <= x <= 10000 and 0 <= y <= 10000:
            self.target = np.array([x, y])
            self.target_scatter.setData([x], [y])
            self.path_curve.setData([], [])

    def toggle_tracking_mode(self):
        if self.tracking_button.text() == "Tracking Mode":
            self.start_tracking()
            self.tracking_button.setText("Stop Tracking")
        else:
            self.stop_tracking()
            self.tracking_button.setText("Tracking Mode")

    def start_tracking(self):
        if self.uwb_reader is None:
            self.uwb_reader = create_uwb_reader(
                port='/dev/ttyACM0', 
                baudrate=115200,
                location_logger=self.motion_logger
            )

        if not self.uwb_reader.start_reading():
            QMessageBox.warning(self, "Connection Error", "Could not connect to UWB device.")
            self.tracking_button.setText("Tracking Mode")
            return

        self.fpt_scatter.show()
        self.trail_curve.show()
        self.fpt_text.show()
        self.position_history = []
        self.trail_history = []
        self.tracking_mode = True

    def stop_tracking(self):
        if self.uwb_reader:
            self.uwb_reader.stop_reading()
        self.fpt_scatter.hide()
        self.trail_curve.hide()
        self.fpt_text.hide()
        self.tracking_mode = False

    def update_plot(self):
        if not self.tracking_mode or not self.uwb_reader or not self.uwb_reader.is_reading:
            return

        raw_data = self.uwb_reader.get_latest_data()
        if not raw_data:
            return

        pos = self.uwb_reader.process_data(raw_data)
        if pos is None:
            return

        self.position_history.append(pos)
        if len(self.position_history) > 60:
            self.position_history.pop(0)
        filtered = np.median(np.array(self.position_history), axis=0)
        x, y = filtered[0], filtered[1]

        self.fpt_scatter.setData([x], [y])
        self.fpt_text.setPos(x, y)

        self.trail_history.append(filtered)
        if len(self.trail_history) > 50:
            self.trail_history.pop(0)
        trail = np.array(self.trail_history)
        self.trail_curve.setData(trail[:,0], trail[:,1])

        if self.navigation_active and self.target is not None:
            distance = np.sqrt((x - self.target[0])**2 + (y - self.target[1])**2)
            if distance < 400:
                self.path_curve.setData([], [])
                self.navigation_active = False
                QMessageBox.information(self, "Navigation", "You have reached your destination!")
            else:
                lx = [x, self.target[0]]
                ly = [y, self.target[1]]
                self.path_curve.setData(lx, ly)

        now = time.time()
        fps = 1.0 / (now - self.fps_time)
        self.fps_time = now
        self.setWindowTitle(f"UWB Tracking (FPS: {fps:.1f})")

    def on_search_text_changed(self, text):
        """Debounce search input to prevent spamming requests."""
        self.debounce_timer.stop()
        if text:
            self.debounce_timer.start(300)  # 300ms debounce delay
        else:
            self.suggestions_list.clear()
            self.suggestions_list.hide()

    def perform_search(self):
        """Execute search with caching and background worker."""
        text = self.search_bar.text()
        if not text:
            return

        # Check cache first
        if text in self.search_cache:
            self.display_suggestions(self.search_cache[text])
            return

        # Run search in background
        worker = SearchWorker(self.api_base_url, text)
        worker.signals.result.connect(self.display_suggestions)
        worker.signals.error.connect(self.display_error)
        self.threadpool.start(worker)

    def display_suggestions(self, suggestions):
        """Display search suggestions and cache results."""
        text = self.search_bar.text()
        self.search_cache[text] = suggestions  # Cache the result
        self.suggestions_list.clear()
        if suggestions:
            self.suggestions_list.addItems(suggestions)
            self.position_suggestions_list()
            self.suggestions_list.show()
            self.search_bar.setFocus()
        else:
            self.suggestions_list.hide()

    def display_error(self, error):
        """Display error in suggestions list."""
        self.suggestions_list.clear()
        self.suggestions_list.addItem(f"Error: {error}")
        self.position_suggestions_list()
        self.suggestions_list.show()
        self.search_bar.setFocus()

    def position_suggestions_list(self):
        search_bar_geom = self.search_bar.geometry()
        global_pos = self.search_bar.mapToGlobal(QPoint(0, search_bar_geom.height()))
        max_text_width = self.suggestions_list.sizeHintForColumn(0) + 10
        width = max(search_bar_geom.width(), max_text_width, 300)
        row_height = self.suggestions_list.sizeHintForRow(0) or 24
        visible_count = min(self.suggestions_list.count(), 6)
        height = row_height * visible_count + 10

        self.suggestions_list.setGeometry(global_pos.x(), global_pos.y(), width, height)
        self.suggestions_list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.suggestions_list.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.suggestions_list.setStyleSheet("""
            QListWidget {
                font-size: 18px; 
                border-radius: 8px; 
                border: 2px solid #ddd; 
                background: #fafbfc; 
                min-width: 120px; 
                min-height: 40px;
            }
            QScrollBar:vertical {
                width: 30px;         
                margin: 2px 0 2px 0;
                border-radius: 4px;
            }
            QScrollBar::handle:vertical {
                background: #bbb;
                border-radius: 4px;
                min-height: 20px;
            }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
                height: 0;  
            }
        """)

    def on_suggestion_clicked(self, item):
        self.suggestions_list.hide()
        product_name = item.text()
        self.selected_product = product_name
        try:
            resp = requests.get(f"{self.api_base_url}/api/map/location", params={"name": product_name})
            if resp.ok:
                product = resp.json()
                self.product_details = product
                self.product_locations = product.get("location", [])
                self.update_map_with_locations()
                if self.product_locations:
                    loc = self.product_locations[0]
                    x = loc.get("x", 0)
                    y = loc.get("y", 0)
                    self.target = np.array([x, y])
                    self.target_scatter.setData([x], [y])
                    self.navigation_active = True
        except Exception as e:
            print(f"Error getting product location: {e}")

    def show_product_details_popup(self, product):
        currency = product.get('currency', 'VND')
        details = f"Name: {product.get('name', '')}\n"
        details += f"Subtitle: {product.get('subtitle', '')}\n"
        details += f"Price: {product.get('price', '')} {currency} / {product.get('unit', '')}\n"
        details += f"Quantity: {product.get('quantity', '')}\n"
        QMessageBox.information(self, "Product Details", details)

    def update_map_with_locations(self):
        if not self.product_locations:
            return

        # Clear old markers and texts
        for marker in self.product_markers:
            self.plot_widget.removeItem(marker)
        for text in self.product_texts:
            self.plot_widget.removeItem(text)
        self.product_markers = []
        self.product_texts = []

        for loc in self.product_locations:
            x = loc.get("x", 0)
            y = loc.get("y", 0)
            marker = pg.ScatterPlotItem([x], [y], size=20, symbol='s', 
                                        brush=pg.mkBrush(QColor(255, 0, 0, 200)),
                                        pen=pg.mkPen(QColor(0, 0, 0)))
            self.plot_widget.addItem(marker)
            self.product_markers.append(marker)

            text_item = pg.TextItem(
                text=self.selected_product, 
                color=pg.mkColor('black'),
                anchor=(0.5, 1.5)
            )
            text_item.setPos(x, y)
            self.plot_widget.addItem(text_item)
            self.product_texts.append(text_item)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        margin = 10
        self.floating_bar.move(margin, margin)
        parent_width = self.width()
        max_width = min(420, parent_width - 2 * margin)
        self.floating_bar.setFixedWidth(max_width)
        if self.suggestions_list.isVisible():
            self.position_suggestions_list()

        btn_margin = 15
        self.toggle_floating_btn.move(
            btn_margin,
            self.height() - self.toggle_floating_btn.height() - btn_margin
        )

    def on_home_clicked(self):
        if self.return_home_callback:
            self.return_home_callback()
        else:
            self.close()

    def set_api_base_url(self, api_base_url):
        self.api_base_url = api_base_url
        # Update the motion logger's backend URL
        if self.motion_logger:
            self.motion_logger.backend_url = api_base_url.rstrip('/')
    
    def set_session_id(self, session_id):
        """Set the session ID for location logging."""
        if self.motion_logger:
            self.motion_logger.set_session_id(session_id)
    
    def set_cart_id(self, cart_id):
        """Set the cart ID for location logging."""
        if self.motion_logger:
            self.motion_logger.set_cart_id(cart_id)

    def closeEvent(self, event):
        self.stop_tracking()
        if self.motion_logger:
            self.motion_logger.stop_service()
        super().closeEvent(event)