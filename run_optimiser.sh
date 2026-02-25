#!/bin/bash
# Run Mac Optimiser with sudo for full system checks.
set -e
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"
if ! python3 -c "import pathlib" 2>/dev/null; then
  echo "Python 3 is required." >&2
  exit 1
fi
exec sudo python3 mac_optimiser.py
