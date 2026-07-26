#!/usr/bin/env python3
import os
import sys
import subprocess
import shutil
import time
from datetime import datetime

sys.path.insert(0, os.path.expanduser("~/.local/share/diamondd/bin"))
from diamondd_client import require_diamondd

require_diamondd("dmic", "dMIC")

import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, GLib

RECORDINGS_DIR = os.path.expanduser("~/Music/dMIC")


def audio_input_args():
    if shutil.which("pactl") or shutil.which("pulseaudio"):
        return ["-f", "pulse", "-i", "default"]
    return ["-f", "alsa", "-i", "default"]


class BsMicWindow(Gtk.Window):
    def __init__(self):
        super().__init__(title="dMIC")
        self.set_default_size(480, 480)
        os.makedirs(RECORDINGS_DIR, exist_ok=True)

        self.process = None
        self.start_time = None
        self.current_path = None

        header = Gtk.HeaderBar()
        header.set_show_close_button(True)
        header.set_title("dMIC")
        header.set_subtitle("Voice recorder")
        self.set_titlebar(header)

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        root.set_margin_top(16)
        root.set_margin_bottom(16)
        root.set_margin_start(16)
        root.set_margin_end(16)
        self.add(root)

        self.timer_label = Gtk.Label(label="00:00:00")
        self.timer_label.set_markup("<span font='28'>00:00:00</span>")
        root.pack_start(self.timer_label, False, False, 0)

        btn_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        btn_box.set_halign(Gtk.Align.CENTER)
        root.pack_start(btn_box, False, False, 0)

        self.record_btn = Gtk.Button(label="Record")
        self.record_btn.connect("clicked", self.toggle_record)
        btn_box.pack_start(self.record_btn, False, False, 0)

        root.pack_start(Gtk.Separator(), False, False, 6)

        list_label = Gtk.Label(label="Recordings", xalign=0)
        root.pack_start(list_label, False, False, 0)

        scroller = Gtk.ScrolledWindow()
        scroller.set_vexpand(True)
        root.pack_start(scroller, True, True, 0)

        self.listbox = Gtk.ListBox()
        scroller.add(self.listbox)
        self.refresh_list()

        self.connect("destroy", self.on_close)
        GLib.timeout_add(500, self.tick)

    def refresh_list(self):
        for child in self.listbox.get_children():
            self.listbox.remove(child)
        files = sorted(os.listdir(RECORDINGS_DIR), reverse=True) if os.path.isdir(RECORDINGS_DIR) else []
        for name in files:
            if not name.lower().endswith((".wav", ".mp3", ".ogg")):
                continue
            row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            row.set_margin_top(4)
            row.set_margin_bottom(4)
            row.set_margin_start(8)
            row.set_margin_end(8)
            label = Gtk.Label(label=name, xalign=0)
            row.pack_start(label, True, True, 0)
            play_btn = Gtk.Button(label="Play")
            path = os.path.join(RECORDINGS_DIR, name)
            play_btn.connect("clicked", lambda *_a, p=path: self.play(p))
            row.pack_start(play_btn, False, False, 0)
            delete_btn = Gtk.Button(label="Delete")
            delete_btn.connect("clicked", lambda *_a, p=path: self.delete(p))
            row.pack_start(delete_btn, False, False, 0)
            self.listbox.add(row)
        self.listbox.show_all()

    def play(self, path):
        player = shutil.which("xdg-open") or shutil.which("ffplay")
        if player:
            subprocess.Popen([player, path])

    def delete(self, path):
        try:
            os.remove(path)
        except OSError:
            pass
        self.refresh_list()

    def toggle_record(self, *_):
        if self.process is None:
            self.start_record()
        else:
            self.stop_record()

    def start_record(self):
        ffmpeg = shutil.which("ffmpeg")
        if not ffmpeg:
            dialog = Gtk.MessageDialog(
                transient_for=self, flags=0, message_type=Gtk.MessageType.ERROR,
                buttons=Gtk.ButtonsType.OK, text="ffmpeg not found"
            )
            dialog.format_secondary_text("dMIC needs ffmpeg installed to record audio.")
            dialog.run()
            dialog.destroy()
            return
        timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        self.current_path = os.path.join(RECORDINGS_DIR, "recording_%s.wav" % timestamp)
        cmd = [ffmpeg, "-y"] + audio_input_args() + [self.current_path]
        self.process = subprocess.Popen(cmd, stdin=subprocess.PIPE,
                                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.start_time = time.time()
        self.record_btn.set_label("Stop")

    def stop_record(self):
        if self.process is None:
            return
        try:
            self.process.communicate(input=b"q", timeout=5)
        except Exception:
            self.process.terminate()
        self.process = None
        self.start_time = None
        self.record_btn.set_label("Record")
        self.timer_label.set_markup("<span font='28'>00:00:00</span>")
        self.refresh_list()

    def tick(self):
        if self.start_time is not None:
            elapsed = int(time.time() - self.start_time)
            hours, remainder = divmod(elapsed, 3600)
            minutes, seconds = divmod(remainder, 60)
            self.timer_label.set_markup(
                "<span font='28'>%02d:%02d:%02d</span>" % (hours, minutes, seconds)
            )
        return True

    def on_close(self, *_):
        if self.process is not None:
            self.stop_record()
        Gtk.main_quit()


def main():
    win = BsMicWindow()
    win.show_all()
    Gtk.main()


if __name__ == "__main__":
    main()
