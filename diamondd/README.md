# Diamond Daemon (diamondd)

Central integration service for the Diamond app family: dSTORE, dTXT, dMIC, dSnappy,
dLENS, dMV, dPlay, dAF, dParameters, dDates.

## What it does

- Runs in the background from login (autostart entry), with a tray icon.
- Holds the registry of all Diamond apps: enabled/disabled, installed/not installed,
  and per-app permissions for system info, app list, and admin requests.
- Exposes a Unix domain socket at `$XDG_RUNTIME_DIR/diamondd.sock`, restricted
  to your user (mode 0600).
- Any Diamond app checks in over that socket before it finishes launching. If the
  daemon isn't running, or the app is disabled in dParameters, the app refuses
  to start and shows an error dialog instead.
- Also serves a system-info API (RAM, storage, OS/distro, kernel, date/time),
  an installed-app listing, and an admin-elevation confirmation prompt — each
  gated by a per-app permission the user can grant, deny, or leave as "ask".
- Runs a small service manager for background processes it registers itself,
  and can shim the `systemctl` command to route through that manager first,
  falling back to real systemd for anything it doesn't handle.
- dParameters is the settings GUI: enable/disable each app, reinstall or delete
  it, toggle dSTORE's Flathub/Snap sources, review permissions, and configure
  the service manager.

## Files

- `diamondd.py` — the daemon: socket server, tray icon, permission prompts,
  service manager wiring.
- `dparameters.py` — settings window (Apps / Permissions / Service Manager tabs).
- `diamondd_client.py` — drop this next to any Diamond app; call
  `require_diamondd(app_id, app_name)` before building any UI, plus
  `get_sysinfo`, `list_installed_apps`, `request_admin`, and `service_*` helpers.
- `diamondd_common.py` — shared paths, registry read/write, permission helpers.
- `diamondd_sysinfo.py` — RAM/storage/OS/kernel/app-list gathering.
- `diamondd_services.py` — the user-space service manager (register, start,
  stop, restart, status, autostart, crash-restart monitoring).
- `diamondctl_shim.py` — the logic behind the optional `systemctl` shim.
- `registry_default.json` — the nine default app entries, their permissions,
  and global settings.
- `example_integration.py` — minimal example of a companion app checking in.

## Install

```bash
chmod +x install.sh uninstall.sh
./install.sh
```

Installs to `~/.local/share/diamondd`, adds `diamondd` and `dparameters` to
`~/.local/bin`, drops the autostart entry, and starts the daemon immediately.

## Linking a new Diamond app

1. Copy `diamondd_client.py` alongside the app, or import it from
   `~/.local/share/diamondd/bin`.
2. At the very top of the app's `main()`, before any window is created:

```python
from diamondd_client import require_diamondd
require_diamondd("dmic", "dMIC")
```

3. To use the system API:

```python
from diamondd_client import get_sysinfo, list_installed_apps, request_admin

info, err = get_sysinfo("dmic", reason="Show free disk space before recording")
apps, err = list_installed_apps("dmic", reason="Find other audio apps to hand off to")
if request_admin("dmic", reason="Install a missing audio codec"):
    subprocess.run(["pkexec", "apt-get", "install", "-y", "some-codec"])
```

4. Add the app's `id` to `registry_default.json` (or via dParameters) if it
   isn't already one of the nine defaults, including a default `permissions`
   block (`{"system_info": "ask", "list_apps": "ask", "admin": "ask"}`).
5. Give the app its own `install.sh` / `uninstall.sh` at
   `~/.local/share/diamondd/apps/<id>/` — dParameters calls those for
   Reinstall/Delete.

## Uninstall

```bash
./uninstall.sh
```
