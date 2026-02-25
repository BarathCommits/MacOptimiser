#!/bin/bash
# Install weekly schedule: Mac Optimiser runs every Sunday at 12:00 AM.
set -e
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PLIST_NAME="com.macoptimiser.weekly.plist"
LAUNCH_AGENTS="$HOME/Library/LaunchAgents"

mkdir -p "$SCRIPT_DIR/logs"
cp "$SCRIPT_DIR/$PLIST_NAME" "$LAUNCH_AGENTS/$PLIST_NAME"
launchctl load "$LAUNCH_AGENTS/$PLIST_NAME"
echo "Scheduled: Mac Optimiser will run every Sunday at 12:00 AM."
echo "Report will be saved to: $SCRIPT_DIR/logs/weekly-report.txt"
