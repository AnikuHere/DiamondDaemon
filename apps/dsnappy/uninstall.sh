#!/usr/bin/env bash
set -e

APP_DIR="$HOME/.local/share/diamondd/apps/dsnappy"
BIN_DIR="$HOME/.local/bin"
APPLICATIONS_DIR="$HOME/.local/share/applications"
DAEMON_BIN="$HOME/.local/share/diamondd/bin"

rm -rf "$APP_DIR"
rm -f "$BIN_DIR/dsnappy"
rm -f "$APPLICATIONS_DIR/dsnappy.desktop"

if [ -d "$DAEMON_BIN" ]; then
python3 - <<PYEOF
import sys
sys.path.insert(0, "$DAEMON_BIN")
from diamondd_common import load_registry, save_registry, get_app_entry
registry = load_registry()
entry = get_app_entry(registry, "dsnappy")
if entry is not None:
    entry["installed"] = False
    entry["enabled"] = False
    save_registry(registry)
PYEOF
fi

echo "dSnappy uninstalled."
