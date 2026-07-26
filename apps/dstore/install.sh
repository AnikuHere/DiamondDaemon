#!/usr/bin/env bash
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_DIR="$HOME/.local/share/diamondd/apps/dstore"
BIN_DIR="$HOME/.local/bin"
APPLICATIONS_DIR="$HOME/.local/share/applications"
DAEMON_BIN="$HOME/.local/share/diamondd/bin"

if [ ! -d "$DAEMON_BIN" ]; then
  echo "Diamond Daemon core is not installed. Run the diamondd install.sh first."
  exit 1
fi

mkdir -p "$APP_DIR" "$BIN_DIR" "$APPLICATIONS_DIR"
cp "$SCRIPT_DIR/dstore.py" "$APP_DIR/"
chmod +x "$APP_DIR/dstore.py"

cat > "$BIN_DIR/dstore" <<INNEREOF
#!/usr/bin/env bash
exec python3 "$APP_DIR/dstore.py" "\$@"
INNEREOF
chmod +x "$BIN_DIR/dstore"

cp "$SCRIPT_DIR/dstore.desktop" "$APPLICATIONS_DIR/"

python3 - <<PYEOF
import sys
sys.path.insert(0, "$DAEMON_BIN")
from diamondd_common import load_registry, save_registry, get_app_entry
registry = load_registry()
entry = get_app_entry(registry, "dstore")
if entry is not None:
    entry["installed"] = True
    save_registry(registry)
PYEOF

echo "dSTORE installed."
