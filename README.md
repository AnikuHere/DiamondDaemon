# DiamondD
A daemon called Diamond. What did you expect?

## Contents

```
diamondd-suite/
  diamondd/            core daemon, tray, dParameters, client library, sysinfo,
                        service manager, systemctl shim, shared themes, shared icons
  apps/
    dstore/            Flathub / Snap app store, with icons and home recommendations
    dtxt/               text/code editor, themes, symbols, font size, tab rename
    dmic/               voice recorder
    dsnappy/            screenshot and screen recorder (DiamondD edition)
    dlens/              camera + Circle to Search + in-app webview search results
    dmv/                video trimmer and merger
    dplay/              game launcher (desktop entries, Steam, Lutris, Wine, Waydroid, Bottles)
    daf/                app finder, fixed icon sizing and description wrapping
    ddates/             calendar with multiple profiles and themes
    dfiles/             NEW: tabbed file explorer with animated navigation and themes
    dmonjav/            NEW: DiamondD edition of Monjav (vendored source + build script)
    dterminal/          NEW: real terminal with a native Xencom parser + 3D viewport
  install-all.sh
  uninstall-all.sh
```

Each app under `apps/<id>/` has its own `<id>.py`, `<id>.desktop`, `install.sh`,
and `uninstall.sh` — the same layout dParameters expects when you hit
Reinstall or Delete on an individual app later.

## Requirements

- Python 3 with PyGObject (`python3-gi`), GTK 3
- `ffmpeg` — used by dMIC, dSnappy, dMV
- Optional: `gir1.2-appindicator3-0.1` for the tray icon
- Optional: `gir1.2-gtksource-4` for syntax highlighting in dTXT
- Optional: `gir1.2-webkit2-4.1` (or `4.0`) for dLENS's in-app search results —
  without it, dLENS falls back to opening your browser
- **`pynput`** (`pip install pynput --break-system-packages`) for dLENS's F9
  global Circle to Search hotkey — without it, the hotkey service just won't
  register; the in-app button still works
- Optional: `scrot` or `imagemagick` (`import`) for dSnappy and dLENS's screen
  region capture
- Optional: `fswebcam` for dLENS camera capture
- Optional: `flatpak` and/or `snapd` for dSTORE
- Optional: `lutris`, Wine, Waydroid, or Bottles for dPlay's extra scanners
- Optional: `systemd-run` for resource limits on the systemd fallback
- **Rust + Cargo** (https://rustup.rs) if you want dMonjav to actually build —
  see the dMonjav section below

## Install everything

```bash
chmod +x install-all.sh uninstall-all.sh
./install-all.sh
```

Installs Diamond Daemon first, then all 11 apps, marking each `installed:
true` and enabled, then restarts the daemon. dMonjav's build step is
best-effort and won't abort the rest of the install if Rust isn't present.

## Uninstall everything

```bash
./uninstall-all.sh
```

## What changed this round

**dLENS** — added Circle to Search: click the button in the app, or press
**F9** anywhere (registered as a DiamondD-managed background service via
`pynput`, so it works even when dLENS isn't open) to select a screen region
and search it immediately. Search results now render inside the app through
an embedded WebKit2 webview instead of just opening your browser with nothing
attached — when you click the upload control on Google Lens or Bing's page
inside that webview, dLENS supplies your captured image automatically
instead of a real file picker (this uses WebKit2GTK's `run-file-chooser`
signal, a legitimate embedding API, not a workaround). If WebKit2GTK isn't
installed, it falls back to the old browser handoff and tells you so plainly
rather than pretending it worked.

**dSTORE** — the home screen now shows ten popular Flathub apps with real
icons and descriptions pulled from Flathub's documented `/api/v2/appstream`
endpoint. Search results show icons the same way. Clicking any result opens
a detail page with "Download from Flathub" / "Download from Canonical Snap"
buttons instead of installing immediately. On the install bug: the most
likely cause was that the user-scope Flathub remote was never registered —
`dstore.py` now checks for it and runs `flatpak remote-add --user
--if-not-exists flathub ...` before installing. Snap installs now surface
the actual error text instead of failing silently, and retry automatically
with `--classic` if that's what the error says is needed. I couldn't test
either path against a live Flathub/snapd setup from where this was built, so
if installs still fail, the error message you now see will say why —
share it and it can be fixed further.

**dTXT** — Save As now offers format filters, plus a new Format menu
(toggle comment, indent/unindent, upper/lowercase, trim trailing whitespace),
a Symbols popover (arrows, math, checkmarks, brackets, misc.), A+/A- font
size controls, double-click-to-rename tabs (renames the file on disk too if
it's already saved), and a Theme menu with **Dark**, **Medium Dark (Gray)**,
**Coder/Matrix**, and **COTR** (rainbow accents).

**dDATES** — profiles: switch between named calendars from the header bar,
each backed by its own save file, with New/Delete profile controls. Same
four themes as dTXT.

**dAF** — icons now load at a forced, consistent pixel size instead of
whatever size happened to be available, fixing the mismatched sizing.
Descriptions wrap and ellipsize inside the row instead of forcing horizontal
scrolling.

**dFiles (new)** — tabbed file explorer. Each tab has its own back/forward/up
history and path bar; navigating a folder crossfades the view via
`Gtk.Revealer` (GTK3's built-in animation widget — a real, if modest,
transition, not a placeholder). Same four themes as dTXT.

**dMonjav (new)** — DiamondD edition of Monjav
(https://github.com/AnikuHere/monjav), your own Rust terminal/3D-model
project. See the dedicated section below — there's real scope information
here worth reading before you expect it to "just work."

**dPLAY** — now shows real icons per game/app, and scans Wine (via
winemenubuilder's generated `.desktop` entries), Waydroid (`waydroid app
list`), and Bottles (`bottles-cli`, direct or via Flatpak) in addition to
the existing desktop-entry, Steam, and Lutris scans. The Waydroid and
Bottles output-parsing is based on their documented/typical CLI output
format — I don't have a live Waydroid or Bottles setup to test against from
here, so if either comes back empty on your machine when it shouldn't,
that's the first place to check.

## dMonjav — important scope notes

I cloned your actual Monjav repo to build this, so this is grounded in the
real source, not a guess. Three things worth knowing before you use it:

1. **No Rust toolchain was available in the sandbox this was built in**, and
   its network allowlist doesn't include rustup's installer domain, so the
   vendored source and build script are written correctly against what's in
   the repo, but **not compiled or tested here.** `dmonjav/build.sh` handles
   the known `Cargo.toml`-expects-`src/main.rs` layout issue your own README
   flags (the vendored copy already has `main.rs` moved into `src/`), and
   retries with the `indexmap` pin your README also mentions if the first
   build fails. If it still doesn't build, whatever cargo prints is the next
   thing to debug from — I can help with that directly if you paste the
   error.
2. **Current Monjav has no theme/config system in its source** — I checked
   (`grep`'d for theme/color code, found none). So "same themes as dTXT"
   applies to the dMonjav *launcher window* I built around it (Dark, Medium
   Dark, Coder/Matrix, COTR via the shared theme module), not to Monjav's
   own rendering. If you add theme support to Monjav itself later, the
   launcher is a natural place to wire a `--theme` flag through.
3. **`src/main.rs` as it exists right now doesn't open an interactive
   window** — it runs a boot self-test (parses a hardcoded Xencom stream,
   prints the result, exits). The dMonjav launcher runs it inside a terminal
   emulator so you can see that output, rather than pretending it's a live
   3D viewer yet.

## dTerminal — why it exists and how it actually works

While building dMonjav, it became clear Monjav's own `main.rs` doesn't open
an interactive window yet (see above), and `monjav-core` itself has no
windowing/GPU rendering backend wired up either — `render/mod.rs` and
`engine.rs` only compute quad geometry and raycasting math, nothing draws
pixels. So dTerminal is a from-scratch terminal that implements the Xencom
protocol independently, in Python, rather than depending on Monjav's Rust
engine at all:

- It forks a real shell (`$SHELL`) onto its own PTY (`pty.fork()`), so it's a
  genuinely usable terminal — not a wrapper around another terminal emulator.
- It renders that PTY's output through **VTE** (`gir1.2-vte-2.91`) for real
  ANSI/color/cursor support when installed, falling back to a plain text
  view if VTE isn't available.
- In parallel, every byte from the shell is scanned by a Python
  re-implementation of Monjav's actual lexer rules (`protocol/lexer.rs`,
  read directly from your repo to match its tokenization exactly — the
  `\x1b]Xencom;...\x07` OSC prefix/terminator, the `3SD define (tag N)` /
  `Point X- x,y,z` / `follow ...` line grammar from `syntax.md`). Anything
  that isn't a Xencom block passes through to the terminal display
  unchanged; anything that is gets turned into a 3D quad.
- Quads render in a side panel via basic yaw/pitch perspective projection
  (drag to rotate) — no GPU, just Cairo and trig, since none of Monjav's own
  render backend exists yet to depend on.
- Clicking inside a quad that has a `bind action` computes its UV coordinate
  (barycentric, quad split into two triangles) and writes the exact reverse
  event format `syntax.md` specifies
  (`\x1b[XencomAction:<name>;uv=<u>,<v>;tag=<id>\x07`) back to the shell's
  stdin — so the round-trip input handling described in your own spec
  actually works, not just the one-way rendering.

Worth knowing: this was written directly against your lexer's source and
your protocol doc, and it compiles, but there's no GTK display in the
sandbox this was built in, so the VTE integration, PTY resize handling, and
click-to-UV math haven't been run against a live X11/Wayland session. If the
3D panel or input round-trip doesn't behave exactly right on first run,
that's the part to test first and tell me about.



Every app imports `diamondd_client.py` and calls `require_diamondd("<id>",
"<Name>")` before building any UI. That call connects to the daemon's Unix
socket (auto-starting it if needed), confirms the app is registered and
enabled, and exits with an error dialog if either check fails.

## System info & permissions API

Any linked app can call `get_sysinfo`, `list_installed_apps`, and
`request_admin` from `diamondd_client.py`. Each is gated by a per-app
permission (ask / granted / denied) with a consent popup the first time an
app asks, reviewable from dParameters → **Permissions**. The socket is a
Unix domain socket restricted to your user (mode 0600).

## "Use DiamondD instead of systemD"

This is a real user-space service manager plus a `systemctl` command shim —
not a PID-1/init replacement. See dParameters → **Service Manager** for the
toggle and resource-limit modes (Auto/Manual/Off). Full explanation is in
`diamondd/README.md`.
