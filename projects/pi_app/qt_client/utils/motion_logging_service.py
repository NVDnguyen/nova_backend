# utils/motion_logging_service.py

import requests
import json
from datetime import datetime
from typing import Optional
from PyQt5.QtCore import QObject, pyqtSignal, QTimer
import threading
import queue
import time

class MotionLoggingService(QObject):
    """
    Service to handle logging motion data and UWB location data to the FastAPI backend.
    Runs in a separate thread to avoid blocking the UI.
    """
    
    log_sent = pyqtSignal(bool, str)  # success, message
    
    def __init__(self, backend_url: str = "http://localhost:5000", 
                 cart_id: Optional[str] = None, session_id: Optional[str] = None,
                 batch_size: int = 10, flush_interval: int = 5000):
        super().__init__()
        self.backend_url = backend_url.rstrip('/')
        self.cart_id = cart_id
        self.session_id = session_id
        self.batch_size = batch_size
        
        # Queue for batching logs
        self.log_queue = queue.Queue()
        self.event_queue = queue.Queue()
        self.location_queue = queue.Queue()  # New queue for UWB locations
        
        # Threading
        self.running = True
        self.worker_thread = None
        
        # Timer for periodic flushing
        self.flush_timer = QTimer()
        self.flush_timer.timeout.connect(self._flush_queues)
        self.flush_timer.start(flush_interval)  # Flush every 5 seconds
        
    def start_service(self):
        """Start the background logging service."""
        if self.worker_thread is None or not self.worker_thread.is_alive():
            self.running = True
            self.worker_thread = threading.Thread(target=self._worker_loop, daemon=True)
            self.worker_thread.start()
            print("[INFO] Motion logging service started")
    
    def stop_service(self):
        """Stop the background logging service."""
        self.running = False
        self.flush_timer.stop()
        self._flush_queues()  # Send any remaining logs
        if self.worker_thread:
            self.worker_thread.join(timeout=2)
        print("[INFO] Motion logging service stopped")
    
    def log_motion_data(self, state: int, weight: float, last_stable_weight: Optional[float] = None):
        """
        Queue motion sensor data for logging.
        
        Args:
            state: Motion state (0=idle, 1=adding, 2=removing)
            weight: Current weight in grams
            last_stable_weight: Previous stable weight in grams
        """
        motion_data = {
            "state": state,
            "weight": weight,
            "last_stable_weight": last_stable_weight,
            "timestamp": datetime.utcnow().isoformat(),
            "cart_id": self.cart_id,
            "session_id": self.session_id
        }
        
        try:
            self.log_queue.put_nowait(motion_data)
        except queue.Full:
            print("[WARNING] Motion log queue is full, dropping oldest entry")
            try:
                self.log_queue.get_nowait()  # Remove oldest
                self.log_queue.put_nowait(motion_data)  # Add new
            except queue.Empty:
                pass
    
    def log_motion_event(self, event_type: str, weight_before: float, weight_after: float):
        """
        Queue motion event for logging (processed add/remove operations).
        
        Args:
            event_type: "add" or "remove"
            weight_before: Weight before operation in grams
            weight_after: Weight after operation in grams
        """
        weight_difference = weight_after - weight_before
        
        event_data = {
            "event_type": event_type,
            "weight_before": weight_before,
            "weight_after": weight_after,
            "weight_difference": weight_difference,
            "timestamp": datetime.utcnow().isoformat(),
            "cart_id": self.cart_id,
            "session_id": self.session_id,
            "processed_by": "qt_client"
        }
        
        try:
            self.event_queue.put_nowait(event_data)
        except queue.Full:
            print("[WARNING] Motion event queue is full, dropping oldest entry")
            try:
                self.event_queue.get_nowait()  # Remove oldest
                self.event_queue.put_nowait(event_data)  # Add new
            except queue.Empty:
                pass
    
    def log_uwb_location(self, x: float, y: float, raw_distances: Optional[list] = None, 
                        filtered: bool = True, tracking_mode: bool = True):
        """
        Queue UWB location data for logging.
        
        Args:
            x: X coordinate position
            y: Y coordinate position
            raw_distances: Raw distance measurements to anchors
            filtered: Whether position was filtered/smoothed
            tracking_mode: Whether tracking mode was active
        """
        location_data = {
            "x": x,
            "y": y,
            "timestamp": datetime.utcnow().isoformat(),
            "cart_id": self.cart_id,
            "session_id": self.session_id,
            "raw_distances": raw_distances,
            "filtered": filtered,
            "tracking_mode": tracking_mode
        }
        
        try:
            self.location_queue.put_nowait(location_data)
        except queue.Full:
            print("[WARNING] UWB location queue is full, dropping oldest entry")
            try:
                self.location_queue.get_nowait()  # Remove oldest
                self.location_queue.put_nowait(location_data)  # Add new
            except queue.Empty:
                pass
    
    def _worker_loop(self):
        """Background worker that sends queued logs to the backend."""
        while self.running:
            try:
                time.sleep(1)  # Check every second
                if not self.log_queue.empty() or not self.event_queue.empty():
                    self._flush_queues()
            except Exception as e:
                print(f"[ERROR] Motion logging worker error: {e}")
                time.sleep(5)  # Wait before retrying
    
    def _flush_queues(self):
        """Send all queued logs to the backend."""
        # Flush motion logs
        motion_logs = []
        while not self.log_queue.empty() and len(motion_logs) < self.batch_size:
            try:
                motion_logs.append(self.log_queue.get_nowait())
            except queue.Empty:
                break
        
        if motion_logs:
            self._send_motion_logs(motion_logs)
        
        # Flush motion events
        motion_events = []
        while not self.event_queue.empty() and len(motion_events) < self.batch_size:
            try:
                motion_events.append(self.event_queue.get_nowait())
            except queue.Empty:
                break
        
        if motion_events:
            self._send_motion_events(motion_events)
        
        # Flush UWB location logs
        location_logs = []
        while not self.location_queue.empty() and len(location_logs) < self.batch_size:
            try:
                location_logs.append(self.location_queue.get_nowait())
            except queue.Empty:
                break
        
        if location_logs:
            self._send_location_logs(location_logs)
    
    def _send_motion_logs(self, logs):
        """Send motion logs to the backend."""
        for log_data in logs:
            try:
                response = requests.post(
                    f"{self.backend_url}/api/motion/log",
                    json=log_data,
                    timeout=10
                )
                if response.status_code == 201:
                    # Successful log
                    continue
                else:
                    print(f"[WARNING] Failed to send motion log: {response.status_code} - {response.text}")
                    self.log_sent.emit(False, f"HTTP {response.status_code}")
            except requests.RequestException as e:
                print(f"[ERROR] Network error sending motion log: {e}")
                self.log_sent.emit(False, str(e))
                # Re-queue the log for retry
                try:
                    self.log_queue.put_nowait(log_data)
                except queue.Full:
                    pass  # Drop if queue is full
    
    def _send_motion_events(self, events):
        """Send motion events to the backend."""
        for event_data in events:
            try:
                response = requests.post(
                    f"{self.backend_url}/api/motion/event",
                    json=event_data,
                    timeout=10
                )
                if response.status_code == 201:
                    # Successful log
                    self.log_sent.emit(True, "Event logged successfully")
                else:
                    print(f"[WARNING] Failed to send motion event: {response.status_code} - {response.text}")
                    self.log_sent.emit(False, f"HTTP {response.status_code}")
            except requests.RequestException as e:
                print(f"[ERROR] Network error sending motion event: {e}")
                self.log_sent.emit(False, str(e))
                # Re-queue the event for retry
                try:
                    self.event_queue.put_nowait(event_data)
                except queue.Full:
                    pass  # Drop if queue is full
    
    def _send_location_logs(self, location_logs):
        """Send UWB location logs to the backend."""
        for location_data in location_logs:
            try:
                response = requests.post(
                    f"{self.backend_url}/api/motion/uwb-location",
                    json=location_data,
                    timeout=10
                )
                if response.status_code == 201:
                    # Successful log
                    continue
                else:
                    print(f"[WARNING] Failed to send UWB location: {response.status_code} - {response.text}")
                    self.log_sent.emit(False, f"HTTP {response.status_code}")
            except requests.RequestException as e:
                print(f"[ERROR] Network error sending UWB location: {e}")
                self.log_sent.emit(False, str(e))
                # Re-queue the location for retry
                try:
                    self.location_queue.put_nowait(location_data)
                except queue.Full:
                    pass  # Drop if queue is full
    
    def set_session_id(self, session_id: str):
        """Update the session ID for subsequent logs."""
        self.session_id = session_id
    
    def set_cart_id(self, cart_id: str):
        """Update the cart ID for subsequent logs."""
        self.cart_id = cart_id
