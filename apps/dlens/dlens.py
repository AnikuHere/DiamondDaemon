#!/usr/bin/env python3
import os
import sys
import shutil
import subprocess
import webbrowser
from datetime import datetime

sys.path.insert(0, os.path.expanduser("~/.local/share/diamondd/bin"))
from diamondd_client import require_diamondd

require_diamondd("dlens", "dLENS")

import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, GdkPixbuf, GLib

CAPTURES_DIR = os.path.expanduser("~/Pictures/dLENS")


class BsLensWindow(Gtk.Window):
    def __init__(self):
        super().__init__(title="dLENS")
        self.set_default_size(560, 560)
        os.makedirs(CAPTURES_DIR, exist_ok=True)
        self.last_capture = None

        header = Gtk.HeaderBar()
        header.set_show_close_button(True)
        header.set_title("dLENS")
        header.set_subtitle("Camera and reverse image search")
        self.set_titlebar(header)

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        root.set_margin_top(16)
        root.set_margin_bottom(16)
        root.set_margin_start(16)
        root.set_margin_end(16)
        self.add(root)

        self.preview = Gtk.Image()
        frame = Gtk.Frame()
        frame.add(self.preview)
        frame.set_size_request(-1, 360)
        root.pack_start(frame, True, True, 0)

        btn_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        btn_box.set_halign(Gtk.Align.CENTER)
        root.pack_start(btn_box, False, False, 0)

        capture_btn = Gtk.Button(label="Capture photo")
        capture_btn.connect("clicked", self.capture)
        btn_box.pack_start(capture_btn, False, False, 0)

        browse_btn = Gtk.Button(label="Choose image...")
        browse_btn.connect("clicked", self.browse_image)
        btn_box.pack_start(browse_btn, False, False, 0)

        search_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        search_box.set_halign(Gtk.Align.CENTER)
        root.pack_start(search_box, False, False, 0)

        lens_btn = Gtk.Button(label="Search with Google Lens")
        lens_btn.connect("clicked", lambda *_: self.open_search("lens"))
        search_box.pack_start(lens_btn, False, False, 0)

        bing_btn = Gtk.Button(label="Search with Bing")
        bing_btn.connect("clicked", lambda *_: self.open_search("bing"))
        search_box.pack_start(bing_btn, False, False, 0)

        self.status_label = Gtk.Label(label="No image captured yet.", xalign=0)
        root.pack_start(self.status_label, False, False, 0)

        self.connect("destroy", Gtk.main_quit)

    def capture(self, *_):
        path = os.path.join(CAPTURES_DIR, "capture_%s.jpg" % datetime.now().strftime("%Y-%m-%d_%H-%M-%S"))
        if shutil.which("fswebcam"):
            result = subprocess.run(["fswebcam", "-r", "1280x720", "--no-banner", path],
                                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        elif shutil.which("ffmpeg"):
            result = subprocess.run(
                ["ffmpeg", "-y", "-f", "v4l2", "-i", "/dev/video0", "-frames:v", "1", path],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
            )
        else:
            self.status_label.set_text("No camera backend found (install fswebcam or ffmpeg).")
            return
        if os.path.exists(path):
            self.set_preview(path)
        else:
            self.status_label.set_text("Capture failed. Is a webcam connected?")

    def browse_image(self, *_):
        dialog = Gtk.FileChooserDialog(
            title="Choose image", parent=self, action=Gtk.FileChooserAction.OPEN
        )
        dialog.add_buttons(
            Gtk.STOCK_CANCEL, Gtk.ResponseType.CANCEL,
            Gtk.STOCK_OPEN, Gtk.ResponseType.OK,
        )
        img_filter = Gtk.FileFilter()
        img_filter.set_name("Images")
        img_filter.add_mime_type("image/png")
        img_filter.add_mime_type("image/jpeg")
        dialog.add_filter(img_filter)
        if dialog.run() == Gtk.ResponseType.OK:
            self.set_preview(dialog.get_filename())
        dialog.destroy()

    def set_preview(self, path):
        self.last_capture = path
        pixbuf = GdkPixbuf.Pixbuf.new_from_file_at_scale(path, 480, 340, True)
        self.preview.set_from_pixbuf(pixbuf)
        self.status_label.set_text("Ready: %s" % os.path.basename(path))

    def open_search(self, engine):
        if not self.last_capture:
            self.status_label.set_text("Capture or choose an image first.")
            return
        subprocess.Popen(["xdg-open", os.path.dirname(self.last_capture)])
        if engine == "lens":
            webbrowser.open("https://lens.google.com/upload")
            self.status_label.set_text(
                "Opened Google Lens. Upload %s from the folder that just opened." % os.path.basename(self.last_capture)
            )
        else:
            webbrowser.open("https://www.bing.com/visualsearch")
            self.status_label.set_text(
                "Opened Bing Visual Search. Upload %s from the folder that just opened." % os.path.basename(self.last_capture)
            )


def main():
    win = BsLensWindow()
    win.show_all()
    Gtk.main()


if __name__ == "__main__":
    main()
