#!/usr/bin/env python3
import os
import sys
import json

sys.path.insert(0, os.path.expanduser("~/.local/share/diamondd/bin"))
from diamondd_client import require_diamondd

require_diamondd("ddates", "dDates")

import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, GLib

EVENTS_PATH = os.path.expanduser("~/.local/share/diamondd/ddates/events.json")


def load_events():
    if not os.path.exists(EVENTS_PATH):
        return {}
    with open(EVENTS_PATH, "r") as f:
        return json.load(f)


def save_events(events):
    os.makedirs(os.path.dirname(EVENTS_PATH), exist_ok=True)
    with open(EVENTS_PATH, "w") as f:
        json.dump(events, f, indent=2)


class EventDialog(Gtk.Dialog):
    def __init__(self, parent, title="", time_="", notes=""):
        super().__init__(title="Event", transient_for=parent, flags=0)
        self.add_buttons(
            Gtk.STOCK_CANCEL, Gtk.ResponseType.CANCEL,
            Gtk.STOCK_OK, Gtk.ResponseType.OK,
        )
        box = self.get_content_area()
        box.set_spacing(8)
        box.set_border_width(10)

        box.add(Gtk.Label(label="Title", xalign=0))
        self.title_entry = Gtk.Entry()
        self.title_entry.set_text(title)
        box.add(self.title_entry)

        box.add(Gtk.Label(label="Time", xalign=0))
        self.time_entry = Gtk.Entry()
        self.time_entry.set_text(time_)
        self.time_entry.set_placeholder_text("e.g. 14:30")
        box.add(self.time_entry)

        box.add(Gtk.Label(label="Notes", xalign=0))
        self.notes_view = Gtk.TextView()
        self.notes_view.get_buffer().set_text(notes)
        notes_scroller = Gtk.ScrolledWindow()
        notes_scroller.set_size_request(-1, 100)
        notes_scroller.add(self.notes_view)
        box.add(notes_scroller)

        self.show_all()

    def get_values(self):
        buffer = self.notes_view.get_buffer()
        start, end = buffer.get_bounds()
        return {
            "title": self.title_entry.get_text(),
            "time": self.time_entry.get_text(),
            "notes": buffer.get_text(start, end, True),
        }


class BsDatesWindow(Gtk.Window):
    def __init__(self):
        super().__init__(title="dDates")
        self.set_default_size(760, 520)
        self.events = load_events()

        header = Gtk.HeaderBar()
        header.set_show_close_button(True)
        header.set_title("dDates")
        header.set_subtitle("Calendar")
        self.set_titlebar(header)

        paned = Gtk.Paned(orientation=Gtk.Orientation.HORIZONTAL)
        self.add(paned)

        self.calendar = Gtk.Calendar()
        self.calendar.connect("day-selected", self.on_day_selected)
        paned.pack1(self.calendar, False, False)

        side = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        side.set_margin_top(10)
        side.set_margin_bottom(10)
        side.set_margin_start(10)
        side.set_margin_end(10)
        paned.pack2(side, True, False)

        self.day_label = Gtk.Label(xalign=0)
        self.day_label.set_markup("<b>Events</b>")
        side.pack_start(self.day_label, False, False, 0)

        scroller = Gtk.ScrolledWindow()
        scroller.set_vexpand(True)
        side.pack_start(scroller, True, True, 0)

        self.event_list = Gtk.ListBox()
        scroller.add(self.event_list)

        btn_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        side.pack_start(btn_box, False, False, 0)

        add_btn = Gtk.Button(label="Add event")
        add_btn.connect("clicked", self.add_event)
        btn_box.pack_start(add_btn, False, False, 0)

        edit_btn = Gtk.Button(label="Edit")
        edit_btn.connect("clicked", self.edit_event)
        btn_box.pack_start(edit_btn, False, False, 0)

        delete_btn = Gtk.Button(label="Delete")
        delete_btn.connect("clicked", self.delete_event)
        btn_box.pack_start(delete_btn, False, False, 0)

        self.connect("destroy", Gtk.main_quit)
        self.refresh_events()

    def selected_date_key(self):
        year, month, day = self.calendar.get_date()
        return "%04d-%02d-%02d" % (year, month + 1, day)

    def on_day_selected(self, *_):
        self.refresh_events()

    def refresh_events(self):
        key = self.selected_date_key()
        self.day_label.set_markup("<b>Events for %s</b>" % key)
        for child in self.event_list.get_children():
            self.event_list.remove(child)
        for event in self.events.get(key, []):
            row = Gtk.ListBoxRow()
            label = Gtk.Label(label="%s  %s" % (event.get("time", ""), event.get("title", "")), xalign=0)
            row.add(label)
            row.event_data = event
            self.event_list.add(row)
        self.event_list.show_all()

    def add_event(self, *_):
        dialog = EventDialog(self)
        if dialog.run() == Gtk.ResponseType.OK:
            values = dialog.get_values()
            key = self.selected_date_key()
            self.events.setdefault(key, []).append(values)
            save_events(self.events)
            self.refresh_events()
        dialog.destroy()

    def edit_event(self, *_):
        row = self.event_list.get_selected_row()
        if not row:
            return
        event = row.event_data
        dialog = EventDialog(self, event.get("title", ""), event.get("time", ""), event.get("notes", ""))
        if dialog.run() == Gtk.ResponseType.OK:
            values = dialog.get_values()
            event.update(values)
            save_events(self.events)
            self.refresh_events()
        dialog.destroy()

    def delete_event(self, *_):
        row = self.event_list.get_selected_row()
        if not row:
            return
        key = self.selected_date_key()
        self.events[key] = [e for e in self.events.get(key, []) if e is not row.event_data]
        save_events(self.events)
        self.refresh_events()


def main():
    win = BsDatesWindow()
    win.show_all()
    Gtk.main()


if __name__ == "__main__":
    main()
