#!/bin/bash


PYTHON_VENV="/home/pi/venv/bin/python3"

NOVA_MANAGER="/home/pi/icc-25-nova/projects/nova_manager/main.py"
QT_CLIENT="/home/pi/icc-25-nova/projects/pi_app/qt_client/main.py"

PLATFORM_ARG="--platform eglfs"

check_app_exists() {
    if [ ! -f "$1" ]; then
        echo "Lỗi: Ứng dụng không tồn tại tại đường dẫn: $1"
        exit 1
    fi
}

check_app_exists "$NOVA_MANAGER"
check_app_exists "$QT_CLIENT"

echo "Đang khởi chạy Nova Manager..."
"$PYTHON_VENV" "$NOVA_MANAGER" $PLATFORM_ARG

NOVA_EXIT_CODE=$?
echo "Nova Manager đã thoát với mã: $NOVA_EXIT_CODE"

sleep 2

# echo "Running Qt Client..."
# sudo "$PYTHON_VENV" "$QT_CLIENT" $PLATFORM_ARG


# QT_EXIT_CODE=$?
# echo "Qt Client đã thoát với mã: $QT_EXIT_CODE"

echo "Done."
exit 0
