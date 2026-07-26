#!/usr/bin/env python3
import os
import sys
import glob
import subprocess
import configparser

sys.path.insert(0, os.path.expanduser("~/.local/share/diamondd/bin"))
from diamondd_client import require_diamondd

require_diamondd("daf", "dAF")

import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, Gdk, GLib

DESKTOP_DIRS = [
    "/usr/share/applications",
    "/var/lib/flatpak/exports/share/applications",
    os.path.expanduser("~/.local/share/flatpak/exports/share/applications"),
    os.path.expanduser("~/.local/share/applications"),
]


def scan_apps():
    apps = []
    seen = set()
    for base in DESKTOP_DIRS:
        for path in glob.glob(os.path.join(base, "*.desktop")):
            if path in seen:
                continue
            seen.add(path)
            parser = configparser.ConfigParser(interpolation=None, strict=False)
            try:
                parser.read(path, encoding="utf-8")
            except configparser.Error:
                continue
            if "Desktop Entry" not in parser:
                continue
            entry = parser["Desktop Entry"]
            if entry.get("NoDisplay", "false").lower() == "true":
                continue
            if entry.get("Type", "Application") != "Application":
                continue
            name = entry.get("Name")
            exec_line = entry.get("Exec")
            if not name or not exec_line:
                continue
            apps.append({
                "name": name,
                "exec": exec_line,
                "icon": entry.get("Icon", "application-x-executable"),
                "comment": entry.get("Comment", ""),
            })
    apps.sort(key=lambda a: a["name"].lower())
    return apps


class BsAfWindow(Gtk.Window):
    def __init__(self):
        super().__init__(title="dAF")
        self.set_default_size(480, 560)
        self.set_type_hint(Gdk.WindowTypeHint.DIALOG)

        self.apps = scan_apps()

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        root.set_margin_top(12)
        root.set_margin_bottom(12)
        root.set_margin_start(12)
        root.set_margin_end(12)
        self.add(root)

        self.search_entry = Gtk.SearchEntry()
        self.search_entry.set_placeholder_text("Search apps...")
        self.search_entry.connect("changed", self.on_search_changed)
        self.search_entry.connect("activate", self.on_activate)
        root.pack_start(self.search_entry, False, False, 0)

        scroller = Gtk.ScrolledWindow()
        scroller.set_vexpand(True)
        root.pack_start(scroller, True, True, 0)

        self.listbox = Gtk.ListBox()
        self.listbox.connect("row-activated", self.on_row_activated)
        scroller.add(self.listbox)

        self.populate(self.apps)

        self.connect("key-press-event", self.on_key_press)
        self.connect("destroy", Gtk.main_quit)

    def populate(self, apps):
        for child in self.listbox.get_children():
            self.listbox.remove(child)
        for app in apps:
            row = Gtk.ListBoxRow()
            box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
            box.set_margin_top(4)
            box.set_margin_bottom(4)
            box.set_margin_start(6)
            box.set_margin_end(6)
            icon = Gtk.Image.new_from_icon_name(app["icon"], Gtk.IconSize.LARGE_TOOLBAR)
            box.pack_start(icon, False, False, 0)
            text_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
            name_label = Gtk.Label(label=app["name"], xalign=0)
            text_box.pack_start(name_label, False, False, 0)
            if app["comment"]:
                comment_label = Gtk.Label(label=app["comment"], xalign=0)
                comment_label.get_style_context().add_class("dim-label")
                text_box.pack_start(comment_label, False, False, 0)
            box.pack_start(text_box, True, True, 0)
            row.add(box)
            row.app = app
            self.listbox.add(row)
        self.listbox.show_all()
        first = self.listbox.get_row_at_index(0)
        if first:
            self.listbox.select_row(first)

    def on_search_changed(self, entry):
        query = entry.get_text().lower()
        filtered = [a for a in self.apps if query in a["name"].lower()]
        self.populate(filtered)

    def on_activate(self, *_):
        row = self.listbox.get_selected_row()
        if row:
            self.launch(row.app)

    def on_row_activated(self, listbox, row):
        self.launch(row.app)

    def on_key_press(self, widget, event):
        if event.keyval == Gdk.KEY_Escape:
            Gtk.main_quit()
        return False

    def launch(self, app):
        exec_line = [p for p in app["exec"].split() if not p.startswith("%")]
        if exec_line:
            subprocess.Popen(exec_line)
        Gtk.main_quit()


def main():
    win = BsAfWindow()
    win.show_all()
    win.search_entry.grab_focus()
    Gtk.main()


if __name__ == "__main__":
    main()
