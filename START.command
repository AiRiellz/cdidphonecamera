#!/bin/bash
cd "$(dirname "$0")" || exit 1
VPY=.venv/bin/python
echo "Getting things ready, the first time takes a few minutes..."

fail() {
    echo
    echo "$1"
    exit 1
}

# Prints the first Python that really runs and is new enough.
# /usr/bin/python3 is skipped: it is too old, or only a popup offering developer tools.
find_python() {
    local dir name
    for dir in /opt/homebrew/bin /usr/local/bin /Library/Frameworks/Python.framework/Versions/Current/bin; do
        for name in python3 python3.14 python3.13 python3.12 python3.11 python3.10; do
            if "$dir/$name" -c "import sys; sys.exit(sys.version_info < (3, 10))" 2>/dev/null; then
                echo "$dir/$name"
                return
            fi
        done
    done
}

if [ ! -x "$VPY" ]; then
    PY=$(find_python)
    if [ -z "$PY" ]; then
        open "https://www.python.org/downloads/macos/"
        fail "Python 3.10 or newer is needed. Install it from the page that just opened, then run this again."
    fi
    "$PY" -m venv .venv || fail "Setup failed. Delete the .venv folder and try again."
fi
"$VPY" -m pip install --disable-pip-version-check -q -r requirements.txt ||
    fail "Setup failed. Check your internet, delete the .venv folder and try again."
exec "$VPY" gyro.py
