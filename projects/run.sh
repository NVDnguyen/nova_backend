#!/bin/bash

# List devices for reference

# Python virtual environment
PYTHON_VENV="/home/pi/venv/bin/python3"

# Paths to Python applications
NOVA_MANAGER="/home/pi/icc-25-nova/projects/nova_manager/main.py"
QT_CLIENT="/home/pi/icc-25-nova/projects/pi_app/qt_client/main.py"

PLATFORM_ARG="--platform eglfs"

# Function to check if application exists
check_app_exists() {
    if [ ! -f "$1" ]; then
        echo "Error: Application does not exist at path: $1"
        exit 1
    fi
}

# Check both apps
check_app_exists "$NOVA_MANAGER"
check_app_exists "$QT_CLIENT"

# v4l2-ctl --list-devices
# Disable USB autosuspend (ensure webcam always powered)
echo on | sudo tee /sys/bus/usb/devices/1-1.3/power/control

# Configure Logitech C930e webcam before running the app
v4l2-ctl -d /dev/video0 -c focus_automatic_continuous=0
v4l2-ctl -d /dev/video0 -c focus_absolute=200

# Start Nova Manager
echo "Starting Nova Manager..."
"$PYTHON_VENV" "$NOVA_MANAGER" simulate $PLATFORM_ARG

NOVA_EXIT_CODE=$?
echo "Nova Manager exited with code: $NOVA_EXIT_CODE"

sleep 2

# Optionally start Qt Client
# echo "Running Qt Client..."
# sudo "$PYTHON_VENV" "$QT_CLIENT" $PLATFORM_ARG
# QT_EXIT_CODE=$?
# echo "Qt Client exited with code: $QT_EXIT_CODE"

echo "Done."
exit 0
