#!/usr/bin/env bash
set -e

INSTALL_DIR="$HOME/.local/share/diamondd"
BIN_DIR="$HOME/.local/bin"
AUTOSTART_DIR="$HOME/.config/autostart"
APPLICATIONS_DIR="$HOME/.local/share/applications"
CONFIG_DIR="$HOME/.config/diamondd"

pkill -f "diamondd.py" 2>/dev/null || true

rm -rf "$INSTALL_DIR/bin"
rm -f "$BIN_DIR/diamondd" "$BIN_DIR/dparameters"
rm -f "$AUTOSTART_DIR/diamondd.desktop"
rm -f "$APPLICATIONS_DIR/dparameters.desktop"

if [ -f "$BIN_DIR/systemctl" ] && grep -q "diamondctl_shim" "$BIN_DIR/systemctl" 2>/dev/null; then
  rm -f "$BIN_DIR/systemctl"
  echo "Removed the systemctl shim; systemctl will resolve to the real binary again."
fi

read -p "Also remove Diamond Daemon settings and registry at $CONFIG_DIR? [y/N] " confirm
if [[ "$confirm" =~ ^[Yy]$ ]]; then
  rm -rf "$CONFIG_DIR"
fi

echo "Diamond Daemon uninstalled."
