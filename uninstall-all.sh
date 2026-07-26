#!/usr/bin/env bash
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

APPS=(dstore dtxt dmic dsnappy dlens dmv dplay daf ddates)

for app in "${APPS[@]}"; do
  echo "== Uninstalling $app =="
  bash "$SCRIPT_DIR/apps/$app/uninstall.sh" || true
done

echo "== Uninstalling Diamond Daemon core =="
bash "$SCRIPT_DIR/diamondd/uninstall.sh"
