#!/usr/bin/env python3
import os
import sys
import shutil
import subprocess
import tempfile

sys.path.insert(0, os.path.expanduser("~/.local/share/diamondd/bin"))
from diamondd_client import require_diamondd

require_diamondd("dmv", "dMV")

import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, GLib


class ClipRow(Gtk.Box):
    def __init__(self, path, on_remove, on_move):
        super().__init__(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.path = path
        self.set_margin_top(2)
        self.set_margin_bottom(2)
        label = Gtk.Label(label=os.path.basename(path), xalign=0)
        self.pack_start(label, True, True, 0)
        up_btn = Gtk.Button.new_from_icon_name("go-up", Gtk.IconSize.BUTTON)
        up_btn.connect("clicked", lambda *_: on_move(self, -1))
        self.pack_start(up_btn, False, False, 0)
        down_btn = Gtk.Button.new_from_icon_name("go-down", Gtk.IconSize.BUTTON)
        down_btn.connect("clicked", lambda *_: on_move(self, 1))
        self.pack_start(down_btn, False, False, 0)
        remove_btn = Gtk.Button.new_from_icon_name("edit-delete", Gtk.IconSize.BUTTON)
        remove_btn.connect("clicked", lambda *_: on_remove(self))
        self.pack_start(remove_btn, False, False, 0)


class BsMvWindow(Gtk.Window):
    def __init__(self):
        super().__init__(title="dMV")
        self.set_default_size(760, 620)

        header = Gtk.HeaderBar()
        header.set_show_close_button(True)
        header.set_title("dMV")
        header.set_subtitle("Video editor")
        self.set_titlebar(header)

        notebook = Gtk.Notebook()
        self.add(notebook)

        notebook.append_page(self.build_trim_page(), Gtk.Label(label="Trim"))
        notebook.append_page(self.build_merge_page(), Gtk.Label(label="Merge"))

        self.connect("destroy", Gtk.main_quit)

    def build_trim_page(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        box.set_margin_top(16)
        box.set_margin_bottom(16)
        box.set_margin_start(16)
        box.set_margin_end(16)

        file_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        box.pack_start(file_box, False, False, 0)
        self.trim_path_label = Gtk.Label(label="No file selected", xalign=0)
        file_box.pack_start(self.trim_path_label, True, True, 0)
        choose_btn = Gtk.Button(label="Choose video...")
        choose_btn.connect("clicked", self.choose_trim_file)
        file_box.pack_start(choose_btn, False, False, 0)

        grid = Gtk.Grid(column_spacing=10, row_spacing=8)
        box.pack_start(grid, False, False, 0)

        grid.attach(Gtk.Label(label="Start (seconds)", xalign=0), 0, 0, 1, 1)
        self.start_spin = Gtk.SpinButton.new_with_range(0, 100000, 1)
        grid.attach(self.start_spin, 1, 0, 1, 1)

        grid.attach(Gtk.Label(label="End (seconds)", xalign=0), 0, 1, 1, 1)
        self.end_spin = Gtk.SpinButton.new_with_range(0, 100000, 1)
        self.end_spin.set_value(10)
        grid.attach(self.end_spin, 1, 1, 1, 1)

        export_btn = Gtk.Button(label="Export trimmed clip")
        export_btn.connect("clicked", self.export_trim)
        box.pack_start(export_btn, False, False, 0)

        self.trim_status = Gtk.Label(label="", xalign=0)
        box.pack_start(self.trim_status, False, False, 0)

        return box

    def build_merge_page(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        box.set_margin_top(16)
        box.set_margin_bottom(16)
        box.set_margin_start(16)
        box.set_margin_end(16)

        add_btn = Gtk.Button(label="Add clip...")
        add_btn.connect("clicked", self.add_merge_clip)
        box.pack_start(add_btn, False, False, 0)

        scroller = Gtk.ScrolledWindow()
        scroller.set_vexpand(True)
        box.pack_start(scroller, True, True, 0)

        self.merge_list = Gtk.ListBox()
        scroller.add(self.merge_list)

        export_btn = Gtk.Button(label="Merge and export")
        export_btn.connect("clicked", self.export_merge)
        box.pack_start(export_btn, False, False, 0)

        self.merge_status = Gtk.Label(label="", xalign=0)
        box.pack_start(self.merge_status, False, False, 0)

        return box

    def choose_trim_file(self, *_):
        path = self.pick_video()
        if path:
            self.trim_path = path
            self.trim_path_label.set_text(path)

    def pick_video(self):
        dialog = Gtk.FileChooserDialog(
            title="Choose video", parent=self, action=Gtk.FileChooserAction.OPEN
        )
        dialog.add_buttons(
            Gtk.STOCK_CANCEL, Gtk.ResponseType.CANCEL,
            Gtk.STOCK_OPEN, Gtk.ResponseType.OK,
        )
        video_filter = Gtk.FileFilter()
        video_filter.set_name("Videos")
        video_filter.add_mime_type("video/mp4")
        video_filter.add_mime_type("video/x-matroska")
        video_filter.add_pattern("*.mp4")
        video_filter.add_pattern("*.mkv")
        video_filter.add_pattern("*.mov")
        dialog.add_filter(video_filter)
        path = None
        if dialog.run() == Gtk.ResponseType.OK:
            path = dialog.get_filename()
        dialog.destroy()
        return path

    def export_trim(self, *_):
        if not getattr(self, "trim_path", None):
            self.trim_status.set_text("Choose a video first.")
            return
        ffmpeg = shutil.which("ffmpeg")
        if not ffmpeg:
            self.trim_status.set_text("ffmpeg not found.")
            return
        save_dialog = Gtk.FileChooserDialog(
            title="Export trimmed clip", parent=self, action=Gtk.FileChooserAction.SAVE
        )
        save_dialog.add_buttons(
            Gtk.STOCK_CANCEL, Gtk.ResponseType.CANCEL,
            Gtk.STOCK_SAVE, Gtk.ResponseType.OK,
        )
        save_dialog.set_current_name("trimmed.mp4")
        save_dialog.set_do_overwrite_confirmation(True)
        if save_dialog.run() != Gtk.ResponseType.OK:
            save_dialog.destroy()
            return
        out_path = save_dialog.get_filename()
        save_dialog.destroy()

        start = self.start_spin.get_value()
        end = self.end_spin.get_value()
        duration = max(end - start, 0.1)
        self.trim_status.set_text("Exporting...")
        cmd = [ffmpeg, "-y", "-ss", str(start), "-i", self.trim_path,
               "-t", str(duration), "-c", "copy", out_path]
        result = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        if result.returncode == 0:
            self.trim_status.set_text("Exported to %s" % out_path)
        else:
            self.trim_status.set_text("Export failed.")

    def add_merge_clip(self, *_):
        path = self.pick_video()
        if path:
            row = ClipRow(path, self.remove_merge_clip, self.move_merge_clip)
            row.show_all()
            self.merge_list.add(row)

    def remove_merge_clip(self, row):
        self.merge_list.remove(row)

    def move_merge_clip(self, row, direction):
        index = row.get_parent().get_index()
        new_index = max(0, index + direction)
        self.merge_list.remove(row)
        self.merge_list.insert(row, new_index)

    def export_merge(self, *_):
        rows = self.merge_list.get_children()
        if len(rows) < 2:
            self.merge_status.set_text("Add at least two clips.")
            return
        ffmpeg = shutil.which("ffmpeg")
        if not ffmpeg:
            self.merge_status.set_text("ffmpeg not found.")
            return
        save_dialog = Gtk.FileChooserDialog(
            title="Export merged video", parent=self, action=Gtk.FileChooserAction.SAVE
        )
        save_dialog.add_buttons(
            Gtk.STOCK_CANCEL, Gtk.ResponseType.CANCEL,
            Gtk.STOCK_SAVE, Gtk.ResponseType.OK,
        )
        save_dialog.set_current_name("merged.mp4")
        save_dialog.set_do_overwrite_confirmation(True)
        if save_dialog.run() != Gtk.ResponseType.OK:
            save_dialog.destroy()
            return
        out_path = save_dialog.get_filename()
        save_dialog.destroy()

        self.merge_status.set_text("Merging...")
        with tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False) as list_file:
            for row in rows:
                list_file.write("file '%s'\n" % row.path.replace("'", "'\\''"))
            list_path = list_file.name
        cmd = [ffmpeg, "-y", "-f", "concat", "-safe", "0", "-i", list_path,
               "-c", "copy", out_path]
        result = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        os.remove(list_path)
        if result.returncode == 0:
            self.merge_status.set_text("Exported to %s" % out_path)
        else:
            self.merge_status.set_text("Merge failed, clips may need matching formats.")


def main():
    win = BsMvWindow()
    win.show_all()
    Gtk.main()


if __name__ == "__main__":
    main()
