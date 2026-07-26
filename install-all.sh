#!/usr/bin/env bash
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "== Installing Diamond Daemon core =="
bash "$SCRIPT_DIR/diamondd/install.sh"

APPS=(dstore dtxt dmic dsnappy dlens dmv dplay daf ddates)

for app in "${APPS[@]}"; do
  echo "== Installing $app =="
  bash "$SCRIPT_DIR/apps/$app/install.sh"
done

echo
echo "All apps installed. Restarting Diamond Daemon to pick up the updated registry..."
pkill -f "diamondd.py" 2>/dev/null || true
sleep 1
nohup "$HOME/.local/bin/diamondd" >/dev/null 2>&1 &

echo
echo "Done. Diamond Daemon is running in the tray and all 9 apps are installed and enabled."
echo "Open dParameters from the tray icon to manage them."
