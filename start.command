#!/bin/bash

cd "$(dirname "$0")"

clear

echo "=================================="
echo "          GYRO FREECAM"
echo "            macOS"
echo "=================================="
echo

if ! command -v python3 >/dev/null 2>&1; then
    echo "Python 3 is required."
    echo "Install it from https://www.python.org/downloads/macos/"
    read -r -p "Press Enter to exit..."
    exit 1
fi

if [ ! -f "gyro.py" ] || [ ! -f "page.html" ]; then
    echo "Missing project files."
    read -r -p "Press Enter to exit..."
    exit 1
fi

if [ ! -d ".venv" ]; then
    echo "Creating virtual environment..."
    python3 -m venv .venv || exit 1
fi

PYTHON=".venv/bin/python"

echo "Installing dependencies..."
"$PYTHON" -m pip install --upgrade pip

if ! "$PYTHON" -m pip install -r requirements.txt; then
    echo
    echo "Dependency installation failed."
    read -r -p "Press Enter to exit..."
    exit 1
fi

echo
echo "Starting Gyro Freecam..."
echo

"$PYTHON" gyro.py

echo
read -r -p "Press Enter to exit..."
