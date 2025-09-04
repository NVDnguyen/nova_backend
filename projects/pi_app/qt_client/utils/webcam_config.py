# utils/webcam_auto.py

import subprocess

def set_webcam_focus(device="/dev/video0", focus_value=200):
    """
    Set webcam focus manually (disable autofocus and set custom value).
    Executed only once when called.
    """
    try:
        # Disable autofocus
        subprocess.run(
            ["v4l2-ctl", "-d", device, "-c", "focus_automatic_continuous=0"],
            check=True
        )
        # Set manual focus value
        subprocess.run(
            ["v4l2-ctl", "-d", device, "-c", f"focus_absolute={focus_value}"],
            check=True
        )
        print(f"Focus set to {focus_value} on {device}")
    except subprocess.CalledProcessError as e:
        print(f"Error setting webcam focus: {e}")

# v4l2-ctl --list-devices
# v4l2-ctl -d /dev/video0 -c focus_automatic_continuous=0
# v4l2-ctl -d /dev/video0 -c focus_absolute=200
