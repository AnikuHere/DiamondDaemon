#!/usr/bin/env python3
import os
import sys
import shutil
import subprocess
import threading

sys.path.insert(0, os.path.expanduser("~/.local/share/diamondd/bin"))
from diamondd_client import require_diamondd
from diamondd_common import load_registry

require_diamondd("dstore", "dSTORE")

import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, GLib


def flathub_search(query):
    if not shutil.which("flatpak"):
        return []
    try:
        result = subprocess.run(
            ["flatpak", "search", query, "--columns=name,application,version"],
            capture_output=True, text=True, timeout=20
        )
    except subprocess.SubprocessError:
        return []
    entries = []
    for line in result.stdout.splitlines():
        parts = line.split("\t")
        if len(parts) >= 2:
            entries.append({"name": parts[0], "id": parts[1], "source": "Flathub"})
    return entries


def snap_search(query):
    if not shutil.which("snap"):
        return []
    try:
        result = subprocess.run(
            ["snap", "find", query], capture_output=True, text=True, timeout=20
        )
    except subprocess.SubprocessError:
        return []
    entries = []
    lines = result.stdout.splitlines()
    for line in lines[1:]:
        parts = line.split()
        if parts:
            entries.append({"name": parts[0], "id": parts[0], "source": "Snap"})
    return entries


def flatpak_installed():
    if not shutil.which("flatpak"):
        return set()
    try:
        result = subprocess.run(
            ["flatpak", "list", "--columns=application"],
            capture_output=True, text=True, timeout=20
        )
    except subprocess.SubprocessError:
        return set()
    return set(line.strip() for line in result.stdout.splitlines() if line.strip())


class BsStoreWindow(Gtk.Window):
    def __init__(self):
        super().__init__(title="dSTORE")
        self.set_default_size(760, 560)

        registry = load_registry()
        settings = registry.get("settings", {})
        self.flathub_enabled = settings.get("flathub_enabled", True)
        self.snap_enabled = settings.get("snap_enabled", False)

        header = Gtk.HeaderBar()
        header.set_show_close_button(True)
        header.set_title("dSTORE")
        sources = []
        if self.flathub_enabled:
            sources.append("Flathub")
        if self.snap_enabled:
            sources.append("Snap")
        header.set_subtitle("Sources: %s" % (", ".join(sources) if sources else "none enabled"))
        self.set_titlebar(header)

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        root.set_margin_top(12)
        root.set_margin_bottom(12)
        root.set_margin_start(12)
        root.set_margin_end(12)
        self.add(root)

        self.search_entry = Gtk.SearchEntry()
        self.search_entry.set_placeholder_text("Search apps to install...")
        self.search_entry.connect("activate", self.on_search)
        root.pack_start(self.search_entry, False, False, 0)

        scroller = Gtk.ScrolledWindow()
        scroller.set_vexpand(True)
        root.pack_start(scroller, True, True, 0)

        self.listbox = Gtk.ListBox()
        scroller.add(self.listbox)

        self.status_label = Gtk.Label(label="Enable Flathub or Snap in dParameters, then search.", xalign=0)
        root.pack_start(self.status_label, False, False, 0)

        self.connect("destroy", Gtk.main_quit)

    def on_search(self, *_):
        query = self.search_entry.get_text().strip()
        if not query:
            return
        if not self.flathub_enabled and not self.snap_enabled:
            self.status_label.set_text("No app sources enabled. Turn on Flathub or Snap in dParameters.")
            return
        self.status_label.set_text("Searching...")
        threading.Thread(target=self.do_search, args=(query,), daemon=True).start()

    def do_search(self, query):
        results = []
        if self.flathub_enabled:
            results += flathub_search(query)
        if self.snap_enabled:
            results += snap_search(query)
        installed = flatpak_installed()
        GLib.idle_add(self.show_results, results, installed)

    def show_results(self, results, installed):
        for child in self.listbox.get_children():
            self.listbox.remove(child)
        if not results:
            self.status_label.set_text("No results.")
            return
        for entry in results:
            row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
            row.set_margin_top(4)
            row.set_margin_bottom(4)
            row.set_margin_start(6)
            row.set_margin_end(6)
            text_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
            name_label = Gtk.Label(label=entry["name"], xalign=0)
            text_box.pack_start(name_label, False, False, 0)
            source_label = Gtk.Label(label="%s  (%s)" % (entry["source"], entry["id"]), xalign=0)
            source_label.get_style_context().add_class("dim-label")
            text_box.pack_start(source_label, False, False, 0)
            row.pack_start(text_box, True, True, 0)

            is_installed = entry["source"] == "Flathub" and entry["id"] in installed
            action_btn = Gtk.Button(label="Installed" if is_installed else "Install")
            action_btn.set_sensitive(not is_installed)
            action_btn.connect("clicked", lambda btn, e=entry: self.install(btn, e))
            row.pack_start(action_btn, False, False, 0)

            self.listbox.add(row)
        self.listbox.show_all()
        self.status_label.set_text("Found %d results." % len(results))

    def install(self, button, entry):
        button.set_label("Installing...")
        button.set_sensitive(False)
        threading.Thread(target=self.do_install, args=(button, entry), daemon=True).start()

    def do_install(self, button, entry):
        if entry["source"] == "Flathub":
            cmd = ["flatpak", "install", "-y", "--user", "flathub", entry["id"]]
        else:
            cmd = ["pkexec", "snap", "install", entry["id"]]
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
            ok = result.returncode == 0
        except subprocess.SubprocessError:
            ok = False
        GLib.idle_add(self.finish_install, button, ok)

    def finish_install(self, button, ok):
        button.set_label("Installed" if ok else "Failed, retry")
        button.set_sensitive(not ok)


def main():
    win = BsStoreWindow()
    win.show_all()
    Gtk.main()


if __name__ == "__main__":
    main()
