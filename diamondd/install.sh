#!/usr/bin/env bash
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
INSTALL_DIR="$HOME/.local/share/diamondd/bin"
BIN_DIR="$HOME/.local/bin"
AUTOSTART_DIR="$HOME/.config/autostart"
APPLICATIONS_DIR="$HOME/.local/share/applications"

mkdir -p "$INSTALL_DIR" "$BIN_DIR" "$AUTOSTART_DIR" "$APPLICATIONS_DIR"

cp "$SCRIPT_DIR/diamondd.py" "$INSTALL_DIR/"
cp "$SCRIPT_DIR/dparameters.py" "$INSTALL_DIR/"
cp "$SCRIPT_DIR/diamondd_client.py" "$INSTALL_DIR/"
cp "$SCRIPT_DIR/diamondd_common.py" "$INSTALL_DIR/"
cp "$SCRIPT_DIR/diamondd_sysinfo.py" "$INSTALL_DIR/"
cp "$SCRIPT_DIR/diamondd_services.py" "$INSTALL_DIR/"
cp "$SCRIPT_DIR/diamondctl_shim.py" "$INSTALL_DIR/"
cp "$SCRIPT_DIR/registry_default.json" "$INSTALL_DIR/"

chmod +x "$INSTALL_DIR/diamondd.py" "$INSTALL_DIR/dparameters.py" "$INSTALL_DIR/diamondctl_shim.py"

cat > "$BIN_DIR/diamondd" <<EOF
#!/usr/bin/env bash
exec python3 "$INSTALL_DIR/diamondd.py" "\$@"
EOF
chmod +x "$BIN_DIR/diamondd"

cat > "$BIN_DIR/dparameters" <<EOF
#!/usr/bin/env bash
exec python3 "$INSTALL_DIR/dparameters.py" "\$@"
EOF
chmod +x "$BIN_DIR/dparameters"

cp "$SCRIPT_DIR/share/autostart/diamondd.desktop" "$AUTOSTART_DIR/"
cp "$SCRIPT_DIR/share/applications/dparameters.desktop" "$APPLICATIONS_DIR/"

case ":$PATH:" in
  *":$BIN_DIR:"*) ;;
  *) echo "Add $BIN_DIR to your PATH to run diamondd and dparameters from anywhere." ;;
esac

nohup "$BIN_DIR/diamondd" >/dev/null 2>&1 &

echo "Diamond Daemon installed and started."
