import subprocess
import logging
import os
import re
import glob
import threading
import time
from silabs_cli.silabs_comm import SilabsCommander
from PyQt5.QtWidgets import (QApplication, QMainWindow, QFrame, QLabel, QProgressBar, 
                             QPushButton, QVBoxLayout, QWidget)
from PyQt5.QtCore import Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QFont
import sys
import random
# Define tag pattern for git tags (e.g., v1.0.0)
TAG_PATTERN = r"v\d+\.\d+\.\d+"

# Set up paths
parent_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
icc_25_nova_path = parent_dir  # Adjust as necessary
LOG_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "log.log")
main_program_path = os.path.join(parent_dir, "pi_app", "qt_client", "run.sh")
scale_firmware_folder_path = os.path.join(parent_dir, "scale_firmware")
print(f"Using repository path: {icc_25_nova_path}")

# Set up logging
logging.basicConfig(
    filename=LOG_FILE,
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)

class UpdateGUI(QMainWindow):
    # Define signals for thread-safe GUI updates
    status_updated = pyqtSignal(str)
    progress_updated = pyqtSignal(int)
    result_shown = pyqtSignal(str, str)

    def __init__(self):
        super().__init__()
        self.setWindowTitle("SCI by NOVA - Firmware Update")
        self.setWindowState(Qt.WindowFullScreen)  # Full-screen mode
        self.setStyleSheet("background-color: #F5F6F5;")  # Clean white background

        # Color scheme
        self.bg_color = "#F5F6F5"  # White background
        self.accent_color = "#4CAF50"  # Modern green
        self.text_color = "#333333"  # Dark gray for text
        self.error_color = "#D32F2F"  # Red for errors
        self.cancel_color = "#D32F2F"  # Red for cancel button

        # Main widget and layout
        self.central_widget = QWidget()
        self.setCentralWidget(self.central_widget)
        self.main_layout = QVBoxLayout(self.central_widget)
        self.main_layout.setAlignment(Qt.AlignCenter)

        # Main frame
        self.main_frame = QFrame()
        self.main_frame.setStyleSheet(f"background-color: {self.bg_color};")
        self.main_layout.addWidget(self.main_frame)
        self.frame_layout = QVBoxLayout(self.main_frame)
        self.frame_layout.setAlignment(Qt.AlignCenter)

        # Branding/Logo
        self.logo_label = QLabel("SCI by NOVA")
        self.logo_label.setFont(QFont("Helvetica", 24, QFont.Bold))
        self.logo_label.setStyleSheet(f"color: {self.accent_color};")
        self.frame_layout.addWidget(self.logo_label, alignment=Qt.AlignCenter)
        self.frame_layout.addSpacing(10)

        # Status label
        self.status_label = QLabel("Initializing SCI...")
        self.status_label.setFont(QFont("Helvetica", 16, QFont.Bold))
        self.status_label.setStyleSheet(f"color: {self.text_color};")
        self.frame_layout.addWidget(self.status_label, alignment=Qt.AlignCenter)
        self.frame_layout.addSpacing(20)

        # Progress frame
        self.progress_frame = QFrame()
        self.progress_layout = QVBoxLayout(self.progress_frame)
        self.frame_layout.addWidget(self.progress_frame)

        # Progress bar
        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.progress.setTextVisible(False)
        self.progress.setMaximum(100)
        self.progress.setStyleSheet(
            f"QProgressBar {{ border: none; background-color: {self.bg_color}; }}"
            f"QProgressBar::chunk {{ background-color: {self.accent_color}; }}"
        )
        self.progress.setFixedWidth(400)
        self.progress_layout.addWidget(self.progress, alignment=Qt.AlignCenter)

        # Percentage label
        self.progress_label = QLabel("0%")
        self.progress_label.setFont(QFont("Helvetica", 12))
        self.progress_label.setStyleSheet(f"color: {self.text_color};")
        self.progress_layout.addWidget(self.progress_label, alignment=Qt.AlignCenter)
        self.frame_layout.addSpacing(10)

        # Loading spinner
        self.spinner_label = QLabel("")
        self.spinner_label.setFont(QFont("Helvetica", 14))
        self.spinner_label.setStyleSheet(f"color: {self.accent_color};")
        self.frame_layout.addWidget(self.spinner_label, alignment=Qt.AlignCenter)
        self.frame_layout.addSpacing(15)

        # Result label
        self.result_label = QLabel("")
        self.result_label.setFont(QFont("Helvetica", 12))
        self.result_label.setStyleSheet(f"color: {self.text_color};")
        self.result_label.setWordWrap(True)
        self.result_label.setFixedWidth(500)
        self.frame_layout.addWidget(self.result_label, alignment=Qt.AlignCenter)
        self.frame_layout.addSpacing(10)

        # Cancel button
        self.cancel_button = QPushButton("Cancel")
        self.cancel_button.setFont(QFont("Helvetica", 10, QFont.Bold))
        self.cancel_button.setStyleSheet(
            f"QPushButton {{ background-color: {self.cancel_color}; color: white; padding: 8px; "
            f"border: none; border-radius: 5px; }}"
            f"QPushButton:hover {{ background-color: #B71C1C; }}"
        )
        self.cancel_button.setFixedWidth(100)
        self.cancel_button.clicked.connect(self.cancel)
        self.frame_layout.addWidget(self.cancel_button, alignment=Qt.AlignCenter)
        self.frame_layout.addSpacing(20)

        # Threading event to signal completion
        self.complete_event = threading.Event()
        self.cancelled = False

        # Spinner animation timer
        self.spinner_timer = QTimer()
        self.spinner_timer.timeout.connect(self.animate_spinner)
        self.spinner_chars = ["⠋", "⠙", "⠹", "⠸", "⠼", "⠴", "⠦", "⠧", "⠇", "⠏"]
        self.spinner_index = 0

        # Connect signals to slots
        self.status_updated.connect(self.update_status)
        self.progress_updated.connect(self.update_progress)
        self.result_shown.connect(self.show_result)

    def update_status(self, message):
        """Update the status label"""
        if not self.cancelled:
            self.status_label.setText(message)

    def update_progress(self, value):
        """Update the progress bar and percentage"""
        if not self.cancelled:
            self.progress.setValue(int(value))
            self.progress_label.setText(f"{int(value)}%")

    def show_result(self, message, color="white"):
        """Show the final result and close the window after a delay"""
        if not self.cancelled:
            result_color = (self.error_color if color in ["red", "orange", "yellow"] 
                           else self.accent_color if color == "green" else self.text_color)
            self.result_label.setStyleSheet(f"color: {result_color};")
            self.result_label.setText(message)
            QTimer.singleShot(3000, self.close)

    def animate_spinner(self):
        """Simulate a loading spinner during firmware update"""
        if not self.complete_event.is_set() and not self.cancelled:
            self.spinner_label.setText(f"Updating... {self.spinner_chars[self.spinner_index % len(self.spinner_chars)]}")
            self.spinner_index += 1
        else:
            self.spinner_label.setText("")
            self.spinner_timer.stop()

    def start_spinner(self):
        """Start the spinner animation"""
        self.spinner_index = 0
        self.spinner_timer.start(100)  # Update every 100ms

    def cancel(self):
        """Cancel update and launch main program immediately."""
        # Flag stop spinner
        self.cancelled = True
        self.complete_event.set()
        self.spinner_timer.stop()

        # Update UI to reflect cancellation
        self.cancel_button.setEnabled(False)
        self.status_label.setText("Launching SCI...")
        self.progress.setValue(100)
        self.progress_label.setText("100%")

        logging.info("User cancelled update. Launching main program directly.")
        run_program(self)

def run_command(command, cwd=None):
    """Run a shell command and return the output"""
    try:
        result = subprocess.run(command, cwd=cwd, shell=True, capture_output=True, text=True, check=True)
        logging.info(f"Command executed: {command}\nOutput: {result.stdout}")
        return True, result.stdout
    except subprocess.CalledProcessError as e:
        logging.error(f"Command failed: {command}\nStderr: {e.stderr}")
        return False, e.stderr
    except Exception as e:
        logging.error(f"Exception running command {command}: {str(e)}")
        return False, str(e)

def get_current_tag():
    """Get the current tag of the repo"""
    success, output = run_command("git describe --tags --exact-match", icc_25_nova_path)
    if success:
        return output.strip()
    logging.warning("No exact tag found, getting latest commit")
    success, output = run_command("git rev-parse --short HEAD", icc_25_nova_path)
    return output.strip() if success else None

def get_latest_remote_tag():
    """Get the latest tag from remote"""
    success, _ = run_command("git fetch --tags", icc_25_nova_path)
    if not success:
        logging.error("Failed to fetch tags")
        return None
    success, output = run_command("git tag --sort=-version:refname", icc_25_nova_path)
    if not success:
        logging.error("Failed to list tags")
        return None
    tags = [tag for tag in output.splitlines() if re.match(TAG_PATTERN, tag)]
    return tags[0] if tags else None

def check_for_updates():
    """Check if there is a newer tag available"""
    logging.info("Checking for updates...")
    current_tag = get_current_tag()
    if not current_tag:
        logging.error("No current tag found, cannot check for updates")
        return False, None
    latest_tag = get_latest_remote_tag()
    if not latest_tag:
        logging.error("No latest tag found, cannot check for updates")
        return False, None
    if current_tag == latest_tag:
        logging.info(f"No updates available. Current tag: {current_tag}")
        return False, current_tag
    logging.info(f"New update available: {latest_tag} (current: {current_tag})")
    return True, current_tag

def pull_updates():      
    """Forcefully sync with the latest remote tag using checkout and reset"""
    logging.info("Fetching and resetting to the latest remote tag...")
    latest_tag = get_latest_remote_tag()
    if not latest_tag:
        logging.error("No latest tag found, cannot sync with remote")
        return False, "No latest tag found"
    commands = [
        "git fetch origin --tags",
        f"git checkout {latest_tag}",
        "git reset --hard origin/HEAD"
    ]

    for cmd in commands:
        success, output = run_command(cmd, icc_25_nova_path)
        if not success:
            logging.error(f"Failed to execute {cmd}: {output}")
            return False, output

    logging.info(f"Successfully synced to tag {latest_tag}")
    return True, None

def run_program(gui=None):
    """Run the main program"""
    logging.info("Running main program...")
    if gui is not None:
        gui.close() 
    try:
        os.execv("/bin/bash", ["bash", main_program_path])
    except subprocess.CalledProcessError as e:
        logging.error(f"Failed to run main program: {e}\nStdout: {e.stdout}\nStderr: {e.stderr}")
        return False, f"{e}\nStderr: {e.stderr}"
    except Exception as e:
        logging.error(f"Unexpected error in run_program: {str(e)}")
        return False, str(e)      


def rollback():
    """Rollback to the previous tag"""
    logging.info("Rolling back to previous tag...")
    success, output = run_command("git checkout HEAD~1", icc_25_nova_path)
    if not success:
        logging.error(f"Rollback failed: {output}")
        return False, output
    success, output = run_command("git reset --hard", icc_25_nova_path)
    if not success:
        logging.error(f"Rollback failed on reset: {output}")
        return False, output
    logging.info("Rollback successful")
    return True, None

def update_scale_firmware(gui):
    """Update the scale firmware with simulated progress"""
    logging.info("Updating scale firmware...")
    gui.status_updated.emit("Updating scale firmware...")
    gui.complete_event.clear()
    gui.start_spinner()

    commander = SilabsCommander()
    device_info = commander.probe_adapter()
    logging.info(device_info)
    port = commander.parse_probe_output(device_info)
    
    s37_files = glob.glob(os.path.join(scale_firmware_folder_path, "*.s37"))
    if not s37_files:
        logging.error("No .s37 firmware file found in scale_firmware_folder_path")
        gui.complete_event.set()
        return False, "No .s37 firmware file found"
    s37_file = s37_files[0]
    
    for i in range(10):
        if gui.cancelled:
            gui.complete_event.set()
            return False, "Firmware update cancelled"
        gui.progress_updated.emit(50 + i * 5)
        time.sleep(1.0)  # Increased to reduce CPU load
        
    commander.flash_signed_from_s37(input_file=s37_file)
    gui.complete_event.set()
    logging.info(f"Verifying firmware on port {port}...")
    verify = commander.verify(port=port, timeout=10)
    
    return (True, None) if verify else (False, "Firmware update failed")

def run_update_process(gui):
    """Run the update process in a separate thread"""
    try:
        gui.progress_updated.emit(10)
        gui.status_updated.emit("Checking for updates...")
        
        gui.status_updated.emit(f"")
        
        has_update, current_tag = check_for_updates()
        if gui.cancelled:
            return
        if not has_update:
            gui.status_updated.emit("No updates available. Launching SCI...")
            gui.progress_updated.emit(100)
            success, error = run_program(gui)
            if not success:
                gui.result_shown.emit(f"Program failed to run: {error}", "red")
                return
            gui.result_shown.emit("No updates. SCI launched successfully.", "green")
            return

        gui.status_updated.emit(f"New tag found: {get_latest_remote_tag()}! Syncing with remote...")
        gui.progress_updated.emit(30)
        success, error = pull_updates()
        if gui.cancelled:
            return
        if not success:
            gui.result_shown.emit(f"Failed to sync with remote: {error}. Launching current version.", "red")
            run_program(gui)
            return

        success, error = update_scale_firmware(gui)
        if gui.cancelled:
            return
        if not success:
            gui.status_updated.emit("Firmware update failed. Rolling back...")
            gui.progress_updated.emit(80)
            rollback_success, rollback_error = rollback()
            if not rollback_success:
                gui.result_shown.emit(f"Rollback failed: {rollback_error}. Manual intervention required.", "red")
                return
            gui.result_shown.emit(f"Firmware update failed: {error}. Rolled back.", "orange")
            run_program(gui)
            return

        gui.status_updated.emit("Firmware updated. Launching SCI...")
        gui.progress_updated.emit(100)
        success, error = run_program(gui)
        if gui.cancelled:
            return
        if not success:
            gui.status_updated.emit("Main program failed. Rolling back...")
            gui.progress_updated.emit(80)
            rollback_success, rollback_error = rollback()
            if not rollback_success:
                gui.result_shown.emit(f"Rollback failed: {rollback_error}. Manual intervention required.", "red")
                return
            gui.result_shown.emit(f"Main program failed: {error}. Rolled back.", "orange")
            run_program(gui)
            return

        gui.result_shown.emit("Update and SCI launched successfully!", "green")

    except Exception as e:
        logging.error(f"Unexpected error: {str(e)}")
        gui.result_shown.emit(f"Unexpected error: {str(e)}", "red")
        rollback_success, rollback_error = rollback()
        if not rollback_success:
            gui.result_shown.emit(f"Rollback failed: {rollback_error}. Manual intervention required.", "red")
            return
        
def run_update_process_simulated(gui):
    """Simulate update process with smooth progress to launching"""
    try:
        gui.progress_updated.emit(10)
        gui.status_updated.emit("Checking for updates...")
        time.sleep(0.6)

        gui.status_updated.emit("No updates available. Preparing to launch SCI...")
        gui.start_spinner()

        current = 10
        while current < 100:
            if gui.cancelled:
                gui.complete_event.set()
                gui.spinner_timer.stop()
                return
            step = random.randint(4, 12)
            current = min(100, current + step)
            gui.progress_updated.emit(current)

            if current < 40:
                gui.status_updated.emit("Initializing components...")
            elif current < 70:
                gui.status_updated.emit("Preparing runtime...")
            elif current < 95:
                gui.status_updated.emit("Finalizing...")
            else:
                gui.status_updated.emit("Launching SCI...")

            time.sleep(0.35)

        gui.complete_event.set()
        gui.spinner_timer.stop()

        success, error = run_program(gui)
        if gui.cancelled:
            return
        if not success:
            gui.result_shown.emit(f"Program failed to run: {error}", "red")
            return

        gui.result_shown.emit("No updates. SCI launched successfully.", "green")

    except Exception as e:
        logging.error(f"Unexpected error in simulate: {str(e)}")
        gui.result_shown.emit(f"Unexpected error: {str(e)}", "red")

def main(mode="real"):
    # Verify repository path
    if not icc_25_nova_path or not os.path.exists(icc_25_nova_path):
        logging.error(f"Repository path {icc_25_nova_path} does not exist")
        return

    # Ensure run.sh is executable
    if os.path.exists(main_program_path):
        subprocess.run(f"chmod +x {main_program_path}", shell=True)
    else:
        logging.error(f"Main program path {main_program_path} does not exist")
        return

    # Initialize Qt application
    app = QApplication(sys.argv)
    gui = UpdateGUI()

    if mode == "simulate":
        threading.Thread(target=lambda: run_update_process_simulated(gui), daemon=True).start()
    else:
        threading.Thread(target=lambda: run_update_process(gui), daemon=True).start()

    gui.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    if len(sys.argv) > 1:
        arg_mode = sys.argv[1].lower()
        if arg_mode not in ["real", "simulate"]:
            print("Usage: python script.py [real|simulate]")
            sys.exit(1)
    else:
        arg_mode = "real"

    main(mode=arg_mode)
