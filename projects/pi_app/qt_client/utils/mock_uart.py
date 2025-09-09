# utils/mock_uart.py
# Mock UART implementation for development/testing

import time
import random
import threading
import numpy as np
from typing import Dict, Any, Optional

class MockSILABSUARTReader:
    """Mock implementation of SILABSUARTReader for development mode."""
    
    def __init__(self, serial_port='/dev/ttyUSB0', baud_rate=115200):
        self.serial_port = serial_port
        self.baud_rate = baud_rate
        self.is_open = False
        self._simulate_thread = None
        self._stop_simulation = False
        self._data_callback = None
        
        # Simulation parameters
        self.base_weight = 100.0  # Base weight in grams
        self.weight_noise = 2.0   # Weight variation
        self.state_change_probability = 0.05  # Probability of state change per read
        self.current_state = 0    # 0=idle, 1=adding, 2=removing
        
    def open_serial(self):
        """Mock serial port opening."""
        print(f"[MOCK] Opening mock serial port {self.serial_port} at {self.baud_rate} baud")
        self.is_open = True
        self._start_simulation()
        
    def close_serial(self):
        """Mock serial port closing."""
        print("[MOCK] Closing mock serial port")
        self.is_open = False
        self._stop_simulation = True
        if self._simulate_thread:
            self._simulate_thread.join(timeout=1)
            
    def _start_simulation(self):
        """Start the mock data simulation thread."""
        self._stop_simulation = False
        self._simulate_thread = threading.Thread(target=self._simulate_data, daemon=True)
        self._simulate_thread.start()
        
    def _simulate_data(self):
        """Simulate realistic motion sensor data."""
        state_duration = 0
        target_weight_change = 0
        
        while not self._stop_simulation and self.is_open:
            # Simulate state changes
            if state_duration <= 0:
                # Randomly change state
                if random.random() < self.state_change_probability:
                    if self.current_state == 0:  # Currently idle
                        self.current_state = random.choice([1, 2])  # Start adding or removing
                        state_duration = random.randint(10, 30)  # State lasts 1-3 seconds (at 10ms intervals)
                        target_weight_change = random.uniform(50, 200) if self.current_state == 1 else -random.uniform(30, 150)
                    else:
                        self.current_state = 0  # Return to idle
                        state_duration = random.randint(50, 200)  # Idle for 5-20 seconds
                        # Apply the weight change when returning to idle
                        self.base_weight += target_weight_change
                        self.base_weight = max(0, self.base_weight)  # Don't go negative
                        target_weight_change = 0
            else:
                state_duration -= 1
                
            # Simulate gradual weight change during add/remove operations
            current_weight = self.base_weight
            if self.current_state != 0 and target_weight_change != 0:
                # Gradually apply weight change during the operation
                progress = 1 - (state_duration / (10 if self.current_state == 1 else 15))
                current_weight += target_weight_change * progress
                
            # Add some noise to the weight
            current_weight += random.uniform(-self.weight_noise, self.weight_noise)
            current_weight = max(0, current_weight)
            
            # Create mock packet
            packet = {
                'state': self.current_state,
                'weight': round(current_weight, 2)
            }
            
            # Store the packet for read_uart to return
            self._last_packet = packet
            
            time.sleep(0.01)  # 10ms delay like real implementation
            
    def read_uart(self) -> Optional[Dict[str, Any]]:
        """Mock UART reading that returns simulated data."""
        if not self.is_open:
            return None
            
        # Return the last simulated packet
        if hasattr(self, '_last_packet'):
            packet = self._last_packet
            # Clear the packet so it's only returned once
            self._last_packet = None
            return packet
            
        return None


class MockLoadMotionReader:
    """Mock LoadMotionReader for development mode."""
    
    def __init__(self, port='/dev/ttyUSB0', baudrate=115200, log_file='cart_sensor.log',
                 max_log_size=100*1024, queue_size=10, backend_url="http://localhost:5000",
                 cart_id=None, session_id=None, parent=None):
        print(f"[MOCK] Initializing MockLoadMotionReader")
        print(f"[MOCK] Port: {port}, Baudrate: {baudrate}")
        print(f"[MOCK] Log file: {log_file}")
        print(f"[MOCK] Backend URL: {backend_url}")
        
        # Store parameters
        self.port = port
        self.baudrate = baudrate
        self.log_file = log_file
        self.backend_url = backend_url
        self.cart_id = cart_id
        self.session_id = session_id
        
        # Mock attributes
        self._running = False
        self._callbacks = []
        self._data_callbacks = []
        
    def register_state_callback(self, callback):
        """Register a state change callback."""
        self._callbacks.append(callback)
        print(f"[MOCK] Registered state callback: {callback}")
        
    def new_data_connect(self, callback):
        """Connect to new data signal (mock)."""
        self._data_callbacks.append(callback)
        print(f"[MOCK] Connected data callback: {callback}")
        
    def error_connect(self, callback):
        """Connect to error signal (mock)."""
        print(f"[MOCK] Connected error callback: {callback}")
        
    def start(self):
        """Start the mock motion reader."""
        print("[MOCK] Starting MockLoadMotionReader")
        self._running = True
        
        # Simulate some initial data after a delay
        import threading
        def simulate_initial_data():
            time.sleep(2)
            if self._running:
                print("[MOCK] Simulating initial motion data...")
                # Simulate an add operation
                for callback in self._data_callbacks:
                    callback({'state': 1, 'weight': 150.5})
                time.sleep(1)
                for callback in self._data_callbacks:
                    callback({'state': 0, 'weight': 150.5})
                    
                # Trigger state callback
                for callback in self._callbacks:
                    callback(1, 150.5, 100.0)  # state, current_weight, previous_weight
                    
        threading.Thread(target=simulate_initial_data, daemon=True).start()
        
    def stop(self):
        """Stop the mock motion reader."""
        print("[MOCK] Stopping MockLoadMotionReader")
        self._running = False
        
    def set_session_id(self, session_id: str):
        """Update session ID."""
        self.session_id = session_id
        print(f"[MOCK] Updated session ID: {session_id}")
        
    def set_cart_id(self, cart_id: str):
        """Update cart ID."""
        self.cart_id = cart_id
        print(f"[MOCK] Updated cart ID: {cart_id}")


class MockUWBSerialReader:
    """Mock UWB Serial Reader for development mode."""
    
    def __init__(self, port='/dev/ttyACM0', baudrate=115200, location_logger=None):
        self.port = port
        self.baudrate = baudrate
        self.location_logger = location_logger
        self.is_reading = False
        self.position_history = []
        self.last_logged_time = 0
        self.log_interval = 1.0
        self._simulate_thread = None
        self._stop_simulation = False
        
        # Simulation parameters for UWB positioning
        self.current_position = [3000.0, 1500.0]  # Start near center of map
        self.target_position = [3000.0, 1500.0]
        self.movement_speed = 50.0  # pixels per second
        self.position_noise = 10.0  # noise in position readings
        self.raw_distances = [1000, 1200, 1500, 800]  # Mock distances to anchors
        
        print(f"[MOCK] Initialized MockUWBSerialReader on {port}")
    
    def start_reading(self):
        """Start mock UWB reading simulation."""
        print("[MOCK] Starting UWB simulation...")
        self.is_reading = True
        self._stop_simulation = False
        self._simulate_thread = threading.Thread(target=self._simulate_uwb_data, daemon=True)
        self._simulate_thread.start()
        return True
    
    def stop_reading(self):
        """Stop mock UWB reading simulation."""
        print("[MOCK] Stopping UWB simulation...")
        self.is_reading = False
        self._stop_simulation = True
        if self._simulate_thread:
            self._simulate_thread.join(timeout=1)
    
    def _simulate_uwb_data(self):
        """Simulate realistic UWB positioning data."""
        import time
        while not self._stop_simulation and self.is_reading:
            # Simulate random walk movement
            if random.random() < 0.1:  # 10% chance to change direction
                self.target_position = [
                    random.uniform(500, 6500),  # X range
                    random.uniform(200, 3000)   # Y range
                ]
            
            # Move towards target
            dx = self.target_position[0] - self.current_position[0]
            dy = self.target_position[1] - self.current_position[1]
            distance = (dx**2 + dy**2)**0.5
            
            if distance > 5:  # Only move if not at target
                move_x = (dx / distance) * self.movement_speed * 0.1  # 0.1 sec interval
                move_y = (dy / distance) * self.movement_speed * 0.1
                self.current_position[0] += move_x
                self.current_position[1] += move_y
            
            # Add noise to position
            noisy_x = self.current_position[0] + random.uniform(-self.position_noise, self.position_noise)
            noisy_y = self.current_position[1] + random.uniform(-self.position_noise, self.position_noise)
            
            # Update mock raw distances (simulate distance to anchors)
            for i in range(4):
                self.raw_distances[i] += random.randint(-5, 5)
                self.raw_distances[i] = max(100, min(8000, self.raw_distances[i]))
            
            # Store position for get_latest_data
            self._current_mock_data = f"0x{1000+i:04x}: ={self.raw_distances[0]} 0x{1001+i:04x}: ={self.raw_distances[1]} 0x{1002+i:04x}: ={self.raw_distances[2]} 0x{1003+i:04x}: ={self.raw_distances[3]}"
            self._current_position = [noisy_x, noisy_y]
            
            time.sleep(0.1)  # 10Hz update rate
    
    def get_latest_data(self):
        """Return mock serial data string."""
        if hasattr(self, '_current_mock_data'):
            data = self._current_mock_data
            return data
        return None
    
    def lse_trilateration(self, distances):
        """Mock trilateration - just return current simulated position."""
        return self._current_position if hasattr(self, '_current_position') else [3000.0, 1500.0]
    
    def process_data(self, raw_data):
        """Process mock data and return position."""
        if not raw_data:
            return None
            
        # Simulate the same processing as real UWBSerialReader
        import re
        import numpy as np
        
        serial_pattern = re.compile(r'0x[\da-f]{4}:\s*=(\d+)')
        dist = list(map(int, serial_pattern.findall(raw_data)))
        
        if len(dist) < 4:
            return None
        
        # Use simulated position
        pos = np.array(self._current_position if hasattr(self, '_current_position') else [3000.0, 1500.0])
        
        # Add to position history for filtering
        self.position_history.append(pos)
        if len(self.position_history) > 50:
            self.position_history.pop(0)
        
        filtered_pos = np.median(np.array(self.position_history), axis=0)
        
        # Log location data if logger is available
        current_time = time.time()
        if (self.location_logger and 
            current_time - self.last_logged_time >= self.log_interval):
            self.location_logger.log_uwb_location(
                x=float(filtered_pos[0]),
                y=float(filtered_pos[1]),
                raw_distances=dist[:4],
                filtered=True,
                tracking_mode=self.is_reading
            )
            self.last_logged_time = current_time
        
        return filtered_pos
    
    def set_location_logger(self, logger):
        """Set the location logger for this mock UWB reader."""
        self.location_logger = logger
