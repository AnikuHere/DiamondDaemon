#!/usr/bin/env python3
import os
import sys

sys.path.insert(0, os.path.expanduser("~/.local/share/diamondd/bin"))
from diamondd_client import require_diamondd

require_diamondd("dtxt", "dTXT")

import gi
gi.require_version("Gtk", "3.0")
try:
    gi.require_version("GtkSource", "4")
    from gi.repository import GtkSource
    HAVE_SOURCE = True
except (ValueError, ImportError):
    HAVE_SOURCE = False
from gi.repository import Gtk, Gdk, GLib


class Document(Gtk.ScrolledWindow):
    def __init__(self):
        super().__init__()
        self.path = None
        if HAVE_SOURCE:
            self.buffer = GtkSource.Buffer()
            manager = GtkSource.LanguageManager.get_default()
            self.buffer.set_highlight_syntax(True)
            self.view = GtkSource.View.new_with_buffer(self.buffer)
            self.view.set_show_line_numbers(True)
            self.view.set_tab_width(4)
            self.view.set_insert_spaces_instead_of_tabs(True)
            self.lang_manager = manager
        else:
            self.buffer = Gtk.TextBuffer()
            self.view = Gtk.TextView(buffer=self.buffer)
        self.view.set_monospace(True)
        self.add(self.view)

    def set_language_from_path(self, path):
        if not HAVE_SOURCE:
            return
        lang = self.lang_manager.guess_language(path, None)
        if lang:
            self.buffer.set_language(lang)

    def get_text(self):
        start, end = self.buffer.get_bounds()
        return self.buffer.get_text(start, end, True)

    def set_text(self, text):
        self.buffer.set_text(text)


class BsTxtWindow(Gtk.Window):
    def __init__(self):
        super().__init__(title="dTXT")
        self.set_default_size(900, 650)

        header = Gtk.HeaderBar()
        header.set_show_close_button(True)
        header.set_title("dTXT")
        self.set_titlebar(header)

        new_btn = Gtk.Button.new_from_icon_name("document-new", Gtk.IconSize.BUTTON)
        new_btn.connect("clicked", self.new_tab)
        header.pack_start(new_btn)

        open_btn = Gtk.Button.new_from_icon_name("document-open", Gtk.IconSize.BUTTON)
        open_btn.connect("clicked", self.open_file)
        header.pack_start(open_btn)

        save_btn = Gtk.Button.new_from_icon_name("document-save", Gtk.IconSize.BUTTON)
        save_btn.connect("clicked", self.save_file)
        header.pack_start(save_btn)

        save_as_btn = Gtk.Button.new_from_icon_name("document-save-as", Gtk.IconSize.BUTTON)
        save_as_btn.connect("clicked", self.save_file_as)
        header.pack_end(save_as_btn)

        self.notebook = Gtk.Notebook()
        self.notebook.set_scrollable(True)
        self.add(self.notebook)

        self.new_tab()

        self.connect("destroy", Gtk.main_quit)
        self.connect("key-press-event", self.on_key_press)

    def current_doc(self):
        index = self.notebook.get_current_page()
        if index < 0:
            return None
        return self.notebook.get_nth_page(index)

    def new_tab(self, *_):
        doc = Document()
        label = Gtk.Label(label="untitled")
        doc.show_all()
        page_index = self.notebook.append_page(doc, label)
        self.notebook.set_current_page(page_index)
        self.notebook.set_tab_reorderable(doc, True)
        return doc

    def open_file(self, *_):
        dialog = Gtk.FileChooserDialog(
            title="Open File", parent=self, action=Gtk.FileChooserAction.OPEN
        )
        dialog.add_buttons(
            Gtk.STOCK_CANCEL, Gtk.ResponseType.CANCEL,
            Gtk.STOCK_OPEN, Gtk.ResponseType.OK,
        )
        if dialog.run() == Gtk.ResponseType.OK:
            path = dialog.get_filename()
            with open(path, "r", errors="replace") as f:
                content = f.read()
            doc = self.new_tab()
            doc.set_text(content)
            doc.path = path
            doc.set_language_from_path(path)
            self.notebook.set_tab_label_text(doc, os.path.basename(path))
        dialog.destroy()

    def save_file(self, *_):
        doc = self.current_doc()
        if doc is None:
            return
        if doc.path is None:
            self.save_file_as()
            return
        with open(doc.path, "w") as f:
            f.write(doc.get_text())

    def save_file_as(self, *_):
        doc = self.current_doc()
        if doc is None:
            return
        dialog = Gtk.FileChooserDialog(
            title="Save File", parent=self, action=Gtk.FileChooserAction.SAVE
        )
        dialog.add_buttons(
            Gtk.STOCK_CANCEL, Gtk.ResponseType.CANCEL,
            Gtk.STOCK_SAVE, Gtk.ResponseType.OK,
        )
        dialog.set_do_overwrite_confirmation(True)
        if dialog.run() == Gtk.ResponseType.OK:
            path = dialog.get_filename()
            with open(path, "w") as f:
                f.write(doc.get_text())
            doc.path = path
            doc.set_language_from_path(path)
            self.notebook.set_tab_label_text(doc, os.path.basename(path))
        dialog.destroy()

    def on_key_press(self, widget, event):
        ctrl = event.state & Gdk.ModifierType.CONTROL_MASK
        if ctrl and event.keyval == Gdk.KEY_s:
            self.save_file()
            return True
        if ctrl and event.keyval == Gdk.KEY_o:
            self.open_file()
            return True
        if ctrl and event.keyval == Gdk.KEY_n:
            self.new_tab()
            return True
        return False


def main():
    win = BsTxtWindow()
    win.show_all()
    Gtk.main()


if __name__ == "__main__":
    main()
