# DiamondDaemon
A daemon. Called Diamond. What did you expect?
# Diamond Daemon Suite

Diamond Daemon (diamondd) plus all 9 linked apps, ready to install as one set.

## Contents

```
diamondd-suite/
  diamondd/            core daemon, tray, dParameters, client library, sysinfo,
                       service manager, systemctl shim
  apps/
    dstore/           Flathub / Snap app store
    dtxt/             text and code editor
    dmic/             voice recorder
    dsnappy/          screenshot and screen recorder (DiamondD edition)
    dlens/            camera capture + Google Lens / Bing search handoff
    dmv/              video trimmer and merger
    dplay/            game launcher (desktop entries, Steam, Lutris)
    daf/              app finder
    ddates/           calendar
  install-all.sh
  uninstall-all.sh
```

Each app under `apps/<id>/` has its own `<id>.py`, `<id>.desktop`, `install.sh`,
and `uninstall.sh` — the same layout dParameters expects when you hit
Reinstall or Delete on an individual app later.

## Requirements

- Python 3 with PyGObject (`python3-gi`), GTK 3
- `ffmpeg` — used by dMIC, dSnappy, dMV
- Optional: `gir1.2-appindicator3-0.1` for the tray icon (falls back to a
  plain status icon if missing)
- Optional: `gir1.2-gtksource-4` for syntax highlighting in dTXT
- Optional: `scrot` or `imagemagick` for dSnappy screenshots
- Optional: `fswebcam` for dLENS camera capture
- Optional: `flatpak` and/or `snapd` for dSTORE
- Optional: `lutris` for dPlay's Lutris scan
- Optional: `systemd-run` (usually present with systemd) if you want resource
  limits applied to the systemd fallback path

## Install everything

```bash
chmod +x install-all.sh uninstall-all.sh
./install-all.sh
```

Installs Diamond Daemon first, then all 9 apps, marking each `installed: true`
and enabled, then restarts the daemon.

## Uninstall everything

```bash
./uninstall-all.sh
```

## How the linking works

Every app imports `diamondd_client.py` and calls `require_diamondd("<id>", "<Name>")`
before building any UI. That call connects to the daemon's Unix socket
(auto-starting it if needed), confirms the app is registered and enabled, and
exits with an error dialog if either check fails. Toggling an app off in
dParameters takes effect immediately on its next launch attempt.

## System info & permissions API

Any linked app can ask Diamond Daemon for:

- `get_sysinfo(app_id)` — RAM total/available, storage total/available, OS
  and distro name, kernel version, CPU count, current date and time.
- `list_installed_apps(app_id)` — every `.desktop` entry on the system.
- `request_admin(app_id, reason)` — asks the user to approve an admin-level
  action. This does **not** let an app run an arbitrary command as root over
  the socket (that would be a local privilege-escalation service); it only
  returns a yes/no decision. The app still has to call `pkexec` itself for
  whatever it needs elevated.

The first two are gated by a permission the user sees as a popup the first
time an app asks: **Deny**, **Allow once**, or **Always allow**. Decisions
made with "Always allow" or "Deny" are remembered per app and can be reviewed
or revoked any time from dParameters → **Permissions**. "Allow once" doesn't
get written to disk, so that app gets asked again next time.

The socket itself is a Unix domain socket restricted to your user (mode
0600) — only your own processes can reach it, not other users on the same
machine.

## "Use DiamondD instead of systemD" — what this actually is

This does **not** replace systemd as your init system (PID 1). Doing that for
real means owning the boot sequence, cgroups, and mount namespaces — getting
it wrong can leave a machine that won't boot, and that's not something to
fake. What dParameters → **Service Manager** actually gives you:

- A small service registry Diamond Daemon manages itself (start/stop/restart/
  status/enable-autostart), for background processes you register with it.
  It monitors and restarts them if they crash and `restart` is set.
- A `systemctl` shim installed at `~/.local/bin/systemctl` (only while the
  toggle is on). When a `systemctl start/stop/restart/status/enable/disable
  <name>` call resolves to this shim ahead of the real one in your `PATH`, it
  first checks whether DiamondD has a registered service by that name. If so,
  it handles it. If not — or for anything outside those six actions — it
  transparently execs the real `systemctl` at `/usr/bin/systemctl` or
  `/bin/systemctl`, so system services keep working exactly as before.
- Resource limits on that systemd fallback, via `systemd-run --scope`, in
  three modes: **Auto** (roughly a quarter of total RAM and half your CPU
  count, computed from `get_sysinfo`), **Manual** (your own MB/CPU% values),
  or **Off**.

One real limitation worth knowing: the shim only catches `systemctl` calls
that get resolved through `PATH` lookup. A program that invokes
`/usr/bin/systemctl` by absolute path, or system-level calls issued by root
processes outside your session, will bypass it entirely — which is the safe
outcome, since this shim was never meant to intercept those.
