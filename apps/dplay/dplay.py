#!/usr/bin/env python3
import os
import sys
import glob
import shutil
import subprocess
import configparser

sys.path.insert(0, os.path.expanduser("~/.local/share/diamondd/bin"))
from diamondd_client import require_diamondd

require_diamondd("dplay", "dPlay")

import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, GLib

DESKTOP_DIRS = [
    "/usr/share/applications",
    "/var/lib/flatpak/exports/share/applications",
    os.path.expanduser("~/.local/share/flatpak/exports/share/applications"),
    os.path.expanduser("~/.local/share/applications"),
]

STEAM_APPS_DIR = os.path.expanduser("~/.local/share/Steam/steamapps")
STEAM_APPS_DIR_ALT = os.path.expanduser("~/.steam/steam/steamapps")


def scan_desktop_games():
    games = []
    for base in DESKTOP_DIRS:
        for path in glob.glob(os.path.join(base, "*.desktop")):
            parser = configparser.ConfigParser(interpolation=None, strict=False)
            try:
                parser.read(path, encoding="utf-8")
            except configparser.Error:
                continue
            if "Desktop Entry" not in parser:
                continue
            entry = parser["Desktop Entry"]
            categories = entry.get("Categories", "")
            if "Game" not in categories.split(";"):
                continue
            if entry.get("NoDisplay", "false").lower() == "true":
                continue
            games.append({
                "name": entry.get("Name", os.path.basename(path)),
                "exec": entry.get("Exec", ""),
                "source": "Installed",
            })
    return games


def scan_steam_games():
    games = []
    for apps_dir in (STEAM_APPS_DIR, STEAM_APPS_DIR_ALT):
        for manifest in glob.glob(os.path.join(apps_dir, "appmanifest_*.acf")):
            name = None
            app_id = None
            with open(manifest, "r", errors="ignore") as f:
                for line in f:
                    line = line.strip()
                    if line.startswith('"name"'):
                        parts = line.split('"')
                        if len(parts) >= 4:
                            name = parts[3]
                    if line.startswith('"appid"'):
                        parts = line.split('"')
                        if len(parts) >= 4:
                            app_id = parts[3]
            if name and app_id:
                games.append({
                    "name": name,
                    "exec": "steam steam://rungameid/%s" % app_id,
                    "source": "Steam",
                })
    return games


def scan_lutris_games():
    if not shutil.which("lutris"):
        return []
    games = []
    try:
        result = subprocess.run(["lutris", "-l"], capture_output=True, text=True, timeout=10)
    except (subprocess.SubprocessError, OSError):
        return []
    for line in result.stdout.splitlines():
        if "|" not in line:
            continue
        parts = [p.strip() for p in line.split("|")]
        if len(parts) >= 2 and parts[0].isdigit():
            slug = parts[1]
            games.append({
                "name": slug,
                "exec": "lutris lutris:rungame/%s" % slug,
                "source": "Lutris",
            })
    return games


class BsPlayWindow(Gtk.Window):
    def __init__(self):
        super().__init__(title="dPlay")
        self.set_default_size(700, 560)

        header = Gtk.HeaderBar()
        header.set_show_close_button(True)
        header.set_title("dPlay")
        header.set_subtitle("Game launcher")
        self.set_titlebar(header)

        refresh_btn = Gtk.Button.new_from_icon_name("view-refresh", Gtk.IconSize.BUTTON)
        refresh_btn.connect("clicked", lambda *_: self.refresh())
        header.pack_end(refresh_btn)

        scroller = Gtk.ScrolledWindow()
        self.add(scroller)

        self.flowbox = Gtk.FlowBox()
        self.flowbox.set_valign(Gtk.Align.START)
        self.flowbox.set_max_children_per_line(4)
        self.flowbox.set_selection_mode(Gtk.SelectionMode.NONE)
        self.flowbox.set_margin_top(12)
        self.flowbox.set_margin_bottom(12)
        self.flowbox.set_margin_start(12)
        self.flowbox.set_margin_end(12)
        scroller.add(self.flowbox)

        self.connect("destroy", Gtk.main_quit)
        self.refresh()

    def refresh(self):
        for child in self.flowbox.get_children():
            self.flowbox.remove(child)
        games = scan_desktop_games() + scan_steam_games() + scan_lutris_games()
        if not games:
            empty = Gtk.Label(label="No games found yet. Install some from dSTORE, Steam, or Lutris.")
            self.flowbox.add(empty)
        for game in sorted(games, key=lambda g: g["name"].lower()):
            self.flowbox.add(self.build_tile(game))
        self.flowbox.show_all()

    def build_tile(self, game):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        box.set_size_request(150, 120)
        box.set_margin_top(6)
        box.set_margin_bottom(6)
        box.set_margin_start(6)
        box.set_margin_end(6)

        icon = Gtk.Image.new_from_icon_name("applications-games", Gtk.IconSize.DIALOG)
        box.pack_start(icon, False, False, 0)

        name_label = Gtk.Label(label=game["name"])
        name_label.set_line_wrap(True)
        name_label.set_justify(Gtk.Justification.CENTER)
        box.pack_start(name_label, False, False, 0)

        source_label = Gtk.Label(label=game["source"])
        source_label.get_style_context().add_class("dim-label")
        box.pack_start(source_label, False, False, 0)

        launch_btn = Gtk.Button(label="Launch")
        launch_btn.connect("clicked", lambda *_: self.launch(game))
        box.pack_start(launch_btn, False, False, 0)

        return box

    def launch(self, game):
        exec_line = game["exec"].split()
        exec_line = [p for p in exec_line if not p.startswith("%")]
        if exec_line:
            subprocess.Popen(exec_line)


def main():
    win = BsPlayWindow()
    win.show_all()
    Gtk.main()


if __name__ == "__main__":
    main()
