#!/bin/bash

echo "Starting Qt Client with high priority..." >> /home/pi/icc-25-nova/projects/nova_manager/log.log


echo "=========================================" >> /home/pi/icc-25-nova/projects/nova_manager/log.log

sudo /home/pi/venv/bin/python3 /home/pi/icc-25-nova/projects/pi_app/qt_client/main.py --platform eglfs >> /home/pi/icc-25-nova/projects/nova_manager/log.log 2>&1
