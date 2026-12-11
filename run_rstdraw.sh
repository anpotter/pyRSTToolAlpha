#!/usr/bin/env bash
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR/src"

if command -v python3 >/dev/null 2>&1; then
    exec python3 main.py "$@"
elif command -v python >/dev/null 2>&1; then
    exec python main.py "$@"
else
    echo "Error: Python 3 is required to run rstdraw."
    echo "Please install Python 3 from https://python.org and try again."
    read -p "Press Enter to exit..."
    exit 1
fi
