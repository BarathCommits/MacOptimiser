#!/bin/bash
# Remove the weekly schedule.
set -e
PLIST_NAME="com.macoptimiser.weekly.plist"
LAUNCH_AGENTS="$HOME/Library/LaunchAgents"

launchctl unload "$LAUNCH_AGENTS/$PLIST_NAME" 2>/dev/null || true
rm -f "$LAUNCH_AGENTS/$PLIST_NAME"
echo "Weekly schedule removed."
