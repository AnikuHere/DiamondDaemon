#!/usr/bin/env python3
import os
import sys
import shutil
import subprocess
from datetime import datetime

sys.path.insert(0, os.path.expanduser("~/.local/share/diamondd/bin"))
from diamondd_client import require_diamondd

require_diamondd("dsnappy", "dSnappy")

import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, GLib

PICTURES_DIR = os.path.expanduser("~/Pictures/dSnappy")
VIDEOS_DIR = os.path.expanduser("~/Videos/dSnappy")


def timestamp_name(ext):
    return "dsnappy_%s.%s" % (datetime.now().strftime("%Y-%m-%d_%H-%M-%S"), ext)


class BsSnappyWindow(Gtk.Window):
    def __init__(self):
        super().__init__(title="dSnappy")
        self.set_default_size(420, 320)
        os.makedirs(PICTURES_DIR, exist_ok=True)
        os.makedirs(VIDEOS_DIR, exist_ok=True)

        self.record_process = None

        header = Gtk.HeaderBar()
        header.set_show_close_button(True)
        header.set_title("dSnappy")
        header.set_subtitle("Diamond Daemon edition")
        self.set_titlebar(header)

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        root.set_margin_top(20)
        root.set_margin_bottom(20)
        root.set_margin_start(20)
        root.set_margin_end(20)
        self.add(root)

        shot_label = Gtk.Label(label="Screenshot", xalign=0)
        shot_label.set_markup("<b>Screenshot</b>")
        root.pack_start(shot_label, False, False, 0)

        shot_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        root.pack_start(shot_box, False, False, 0)

        full_btn = Gtk.Button(label="Full screen")
        full_btn.connect("clicked", lambda *_: self.take_screenshot("full"))
        shot_box.pack_start(full_btn, True, True, 0)

        region_btn = Gtk.Button(label="Select region")
        region_btn.connect("clicked", lambda *_: self.take_screenshot("region"))
        shot_box.pack_start(region_btn, True, True, 0)

        window_btn = Gtk.Button(label="Active window")
        window_btn.connect("clicked", lambda *_: self.take_screenshot("window"))
        shot_box.pack_start(window_btn, True, True, 0)

        root.pack_start(Gtk.Separator(), False, False, 6)

        rec_label = Gtk.Label(label="Screen recording", xalign=0)
        rec_label.set_markup("<b>Screen recording</b>")
        root.pack_start(rec_label, False, False, 0)

        self.record_btn = Gtk.Button(label="Start recording")
        self.record_btn.connect("clicked", self.toggle_record)
        root.pack_start(self.record_btn, False, False, 0)

        root.pack_start(Gtk.Separator(), False, False, 6)

        open_folder_btn = Gtk.Button(label="Open dSnappy folder")
        open_folder_btn.connect("clicked", lambda *_: subprocess.Popen(
            ["xdg-open", PICTURES_DIR]))
        root.pack_start(open_folder_btn, False, False, 0)

        self.status_label = Gtk.Label(label="", xalign=0)
        root.pack_start(self.status_label, False, False, 0)

        self.connect("destroy", self.on_close)

    def take_screenshot(self, mode):
        path = os.path.join(PICTURES_DIR, timestamp_name("png"))
        if mode == "full" and shutil.which("import"):
            subprocess.run(["import", "-window", "root", path])
        elif mode == "region" and shutil.which("import"):
            subprocess.run(["import", path])
        elif mode == "window" and shutil.which("import"):
            subprocess.run(["import", "-frame", path])
        elif shutil.which("gnome-screenshot"):
            flags = {"full": ["-f", path], "region": ["-a", "-f", path],
                     "window": ["-w", "-f", path]}[mode]
            subprocess.run(["gnome-screenshot"] + flags)
        elif shutil.which("scrot"):
            flags = {"full": [], "region": ["-s"], "window": ["-u"]}[mode]
            subprocess.run(["scrot"] + flags + [path])
        else:
            self.status_label.set_text("No screenshot backend found (install scrot or imagemagick).")
            return
        self.status_label.set_text("Saved %s" % os.path.basename(path))

    def toggle_record(self, *_):
        if self.record_process is None:
            self.start_record()
        else:
            self.stop_record()

    def start_record(self):
        ffmpeg = shutil.which("ffmpeg")
        if not ffmpeg:
            self.status_label.set_text("ffmpeg not found, cannot record.")
            return
        display = os.environ.get("DISPLAY", ":0.0")
        path = os.path.join(VIDEOS_DIR, timestamp_name("mp4"))
        cmd = [
            ffmpeg, "-y", "-video_size", "1920x1080", "-framerate", "30",
            "-f", "x11grab", "-i", display,
            "-f", "pulse", "-i", "default",
            "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac",
            path,
        ]
        self.record_process = subprocess.Popen(cmd, stdin=subprocess.PIPE,
                                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.current_video_path = path
        self.record_btn.set_label("Stop recording")
        self.status_label.set_text("Recording...")

    def stop_record(self):
        if self.record_process is None:
            return
        try:
            self.record_process.communicate(input=b"q", timeout=5)
        except Exception:
            self.record_process.terminate()
        self.record_process = None
        self.record_btn.set_label("Start recording")
        self.status_label.set_text("Saved %s" % os.path.basename(self.current_video_path))

    def on_close(self, *_):
        if self.record_process is not None:
            self.stop_record()
        Gtk.main_quit()


def main():
    win = BsSnappyWindow()
    win.show_all()
    Gtk.main()


if __name__ == "__main__":
    main()
