#!/usr/bin/env python3
import sys
import os

sys.path.insert(0, os.path.expanduser("~/.local/share/diamondd/bin"))
from diamondd_client import require_diamondd, get_sysinfo

APP_ID = "dtxt"
APP_NAME = "dTXT"

require_diamondd(APP_ID, APP_NAME)

import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk

info, err = get_sysinfo(APP_ID, reason="Show free RAM in the status bar")

win = Gtk.Window(title=APP_NAME)
win.set_default_size(700, 500)
win.connect("destroy", Gtk.main_quit)

if info:
    label = Gtk.Label(label="RAM available: %d MB" % info["ram"]["available_mb"])
    win.add(label)

win.show_all()
Gtk.main()
