#!/usr/bin/env python3
import os
import sys
import json
import socket
import stat
import subprocess

import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, GLib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from diamondd_common import (
    load_registry, save_registry, app_install_dir, socket_path,
    PERMISSION_KEYS, load_services
)

BIN_DIR = os.path.expanduser("~/.local/bin")
DAEMON_BIN_DIR = os.path.expanduser("~/.local/share/diamondd/bin")
SYSTEMCTL_SHIM_PATH = os.path.join(BIN_DIR, "systemctl")
SHIM_MARKER = "diamondctl_shim"


def notify_daemon_reload():
    path = socket_path()
    if not os.path.exists(path):
        return
    try:
        sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        sock.settimeout(1.5)
        sock.connect(path)
        sock.sendall(json.dumps({"cmd": "reload"}).encode("utf-8"))
        sock.recv(4096)
        sock.close()
    except OSError:
        pass


def install_systemctl_shim():
    os.makedirs(BIN_DIR, exist_ok=True)
    with open(SYSTEMCTL_SHIM_PATH, "w") as f:
        f.write("#!/usr/bin/env bash\n")
        f.write("# %s\n" % SHIM_MARKER)
        f.write('exec python3 "%s" "$@"\n' % os.path.join(DAEMON_BIN_DIR, "diamondctl_shim.py"))
    os.chmod(SYSTEMCTL_SHIM_PATH, 0o755)


def remove_systemctl_shim():
    if os.path.exists(SYSTEMCTL_SHIM_PATH):
        with open(SYSTEMCTL_SHIM_PATH, "r") as f:
            content = f.read()
        if SHIM_MARKER in content:
            os.remove(SYSTEMCTL_SHIM_PATH)


class AppRow(Gtk.Box):
    def __init__(self, app, on_change, on_reinstall, on_delete):
        super().__init__(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        self.app = app
        self.on_change = on_change

        self.set_margin_top(6)
        self.set_margin_bottom(6)
        self.set_margin_start(10)
        self.set_margin_end(10)

        self.check = Gtk.CheckButton()
        self.check.set_active(app.get("enabled", False))
        self.check.connect("toggled", self.toggled)
        self.pack_start(self.check, False, False, 0)

        text_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        name_label = Gtk.Label(label=app["name"], xalign=0)
        name_label.set_markup("<b>%s</b>" % GLib.markup_escape_text(app["name"]))
        desc_label = Gtk.Label(label=app["desc"], xalign=0)
        desc_label.set_line_wrap(True)
        text_box.pack_start(name_label, False, False, 0)
        text_box.pack_start(desc_label, False, False, 0)
        self.pack_start(text_box, True, True, 0)

        status_text = "Installed" if app.get("installed") else "Not installed"
        status_label = Gtk.Label(label=status_text)
        self.pack_start(status_label, False, False, 0)

        reinstall_btn = Gtk.Button(label="Reinstall")
        reinstall_btn.connect("clicked", lambda *_: on_reinstall(app))
        self.pack_start(reinstall_btn, False, False, 0)

        delete_btn = Gtk.Button(label="Delete")
        delete_btn.connect("clicked", lambda *_: on_delete(app))
        self.pack_start(delete_btn, False, False, 0)

    def toggled(self, widget):
        self.app["enabled"] = widget.get_active()
        self.on_change()


class PermissionRow(Gtk.Box):
    LABELS = {"system_info": "System info", "list_apps": "Installed app list", "admin": "Admin elevation"}
    VALUES = ["ask", "granted", "denied"]

    def __init__(self, app, on_change):
        super().__init__(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        self.app = app
        self.on_change = on_change
        self.set_margin_top(6)
        self.set_margin_bottom(6)
        self.set_margin_start(10)
        self.set_margin_end(10)

        name_label = Gtk.Label(label=app["name"], xalign=0)
        name_label.set_size_request(120, -1)
        self.pack_start(name_label, False, False, 0)

        permissions = app.setdefault("permissions", {})
        for key in PERMISSION_KEYS:
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            label = Gtk.Label(label=self.LABELS.get(key, key), xalign=0)
            label.get_style_context().add_class("dim-label")
            box.pack_start(label, False, False, 0)

            combo = Gtk.ComboBoxText()
            for value in self.VALUES:
                combo.append(value, value)
            combo.set_active_id(permissions.get(key, "ask"))
            combo.connect("changed", self.make_handler(key))
            box.pack_start(combo, False, False, 0)

            self.pack_start(box, True, True, 0)

    def make_handler(self, key):
        def handler(combo):
            self.app.setdefault("permissions", {})[key] = combo.get_active_id()
            self.on_change()
        return handler


class ParametersWindow(Gtk.Window):
    def __init__(self):
        super().__init__(title="dParameters")
        self.set_default_size(680, 620)
        self.registry = load_registry()

        header = Gtk.HeaderBar()
        header.set_show_close_button(True)
        header.set_title("dParameters")
        header.set_subtitle("Settings for Diamond Daemon and linked apps")
        self.set_titlebar(header)

        notebook = Gtk.Notebook()
        self.add(notebook)

        notebook.append_page(self.build_apps_tab(), Gtk.Label(label="Apps"))
        notebook.append_page(self.build_permissions_tab(), Gtk.Label(label="Permissions"))
        notebook.append_page(self.build_services_tab(), Gtk.Label(label="Service Manager"))

        self.status_bar = Gtk.Label(label="", xalign=0)
        self.status_bar.set_margin_start(10)
        self.status_bar.set_margin_bottom(8)

        root_with_status = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.remove(notebook)
        root_with_status.pack_start(notebook, True, True, 0)
        root_with_status.pack_start(self.status_bar, False, False, 0)
        self.add(root_with_status)

        self.connect("destroy", Gtk.main_quit)

    def build_apps_tab(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)

        scroller = Gtk.ScrolledWindow()
        scroller.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        box.pack_start(scroller, True, True, 0)

        self.listbox = Gtk.ListBox()
        self.listbox.set_selection_mode(Gtk.SelectionMode.NONE)
        scroller.add(self.listbox)

        for app in self.registry.get("apps", []):
            row = AppRow(app, self.save, self.reinstall_app, self.delete_app)
            self.listbox.add(row)

        settings_frame = Gtk.Frame(label="dSTORE sources")
        settings_frame.set_margin_top(10)
        settings_frame.set_margin_bottom(10)
        settings_frame.set_margin_start(10)
        settings_frame.set_margin_end(10)
        settings_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        settings_box.set_margin_top(8)
        settings_box.set_margin_bottom(8)
        settings_box.set_margin_start(8)
        settings_box.set_margin_end(8)
        settings_frame.add(settings_box)

        self.flathub_check = Gtk.CheckButton(label="Fetch apps from Flathub")
        self.flathub_check.set_active(self.registry["settings"].get("flathub_enabled", True))
        self.flathub_check.connect("toggled", self.settings_changed)
        settings_box.pack_start(self.flathub_check, False, False, 0)

        self.snap_check = Gtk.CheckButton(label="Fetch apps from Canonical Snap")
        self.snap_check.set_active(self.registry["settings"].get("snap_enabled", False))
        self.snap_check.connect("toggled", self.settings_changed)
        settings_box.pack_start(self.snap_check, False, False, 0)

        self.boot_check = Gtk.CheckButton(label="Start Diamond Daemon on boot")
        self.boot_check.set_active(self.registry["settings"].get("start_on_boot", True))
        self.boot_check.connect("toggled", self.settings_changed)
        settings_box.pack_start(self.boot_check, False, False, 0)

        box.pack_start(settings_frame, False, False, 0)
        return box

    def build_permissions_tab(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)

        info_label = Gtk.Label(
            label="Controls whether apps can read system info, list installed apps, or request admin elevation without being asked each time.",
            xalign=0
        )
        info_label.set_line_wrap(True)
        info_label.set_margin_top(10)
        info_label.set_margin_start(10)
        info_label.set_margin_end(10)
        box.pack_start(info_label, False, False, 0)

        scroller = Gtk.ScrolledWindow()
        scroller.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        box.pack_start(scroller, True, True, 0)

        self.permission_listbox = Gtk.ListBox()
        self.permission_listbox.set_selection_mode(Gtk.SelectionMode.NONE)
        scroller.add(self.permission_listbox)

        for app in self.registry.get("apps", []):
            row = PermissionRow(app, self.save)
            self.permission_listbox.add(row)

        return box

    def build_services_tab(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        box.set_margin_top(12)
        box.set_margin_bottom(12)
        box.set_margin_start(12)
        box.set_margin_end(12)

        warning_label = Gtk.Label(
            label=("DiamondD's service manager only handles services it registers itself. "
                   "It does not replace systemd as your init system or touch boot, cgroups, or "
                   "system-level units. When enabled, the 'systemctl' command tries DiamondD's "
                   "own managed services first, then falls back to real systemd for everything else."),
            xalign=0
        )
        warning_label.set_line_wrap(True)
        box.pack_start(warning_label, False, False, 0)

        self.init_check = Gtk.CheckButton(label="Use DiamondD instead of systemD (for its own services)")
        self.init_check.set_active(self.registry["settings"].get("use_diamondd_init", False))
        self.init_check.connect("toggled", self.init_toggled)
        box.pack_start(self.init_check, False, False, 0)

        limit_frame = Gtk.Frame(label="systemd fallback resource limits")
        limit_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        limit_box.set_margin_top(8)
        limit_box.set_margin_bottom(8)
        limit_box.set_margin_start(8)
        limit_box.set_margin_end(8)
        limit_frame.add(limit_box)
        box.pack_start(limit_frame, False, False, 0)

        mode = self.registry["settings"].get("systemd_fallback_mode", "auto")

        self.mode_auto = Gtk.RadioButton.new_with_label_from_widget(None, "Auto (based on hardware)")
        limit_box.pack_start(self.mode_auto, False, False, 0)
        self.mode_manual = Gtk.RadioButton.new_with_label_from_widget(self.mode_auto, "Manual")
        limit_box.pack_start(self.mode_manual, False, False, 0)
        self.mode_off = Gtk.RadioButton.new_with_label_from_widget(self.mode_auto, "Off (no limits)")
        limit_box.pack_start(self.mode_off, False, False, 0)

        {"auto": self.mode_auto, "manual": self.mode_manual, "off": self.mode_off}[mode].set_active(True)

        manual_grid = Gtk.Grid(column_spacing=10, row_spacing=6)
        manual_grid.set_margin_top(6)
        limit_box.pack_start(manual_grid, False, False, 0)

        manual_grid.attach(Gtk.Label(label="Memory limit (MB)", xalign=0), 0, 0, 1, 1)
        self.mem_spin = Gtk.SpinButton.new_with_range(128, 65536, 128)
        self.mem_spin.set_value(self.registry["settings"].get("systemd_manual_memory_mb", 1024))
        manual_grid.attach(self.mem_spin, 1, 0, 1, 1)

        manual_grid.attach(Gtk.Label(label="CPU quota (%)", xalign=0), 0, 1, 1, 1)
        self.cpu_spin = Gtk.SpinButton.new_with_range(5, 100, 5)
        self.cpu_spin.set_value(self.registry["settings"].get("systemd_manual_cpu_percent", 50))
        manual_grid.attach(self.cpu_spin, 1, 1, 1, 1)

        self.mode_auto.connect("toggled", self.mode_changed)
        self.mode_manual.connect("toggled", self.mode_changed)
        self.mode_off.connect("toggled", self.mode_changed)
        self.mem_spin.connect("value-changed", self.mode_changed)
        self.cpu_spin.connect("value-changed", self.mode_changed)
        manual_grid.set_sensitive(mode == "manual")
        self.manual_grid = manual_grid

        services_frame = Gtk.Frame(label="DiamondD-managed services")
        services_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        services_box.set_margin_top(8)
        services_box.set_margin_bottom(8)
        services_box.set_margin_start(8)
        services_box.set_margin_end(8)
        services_frame.add(services_box)
        box.pack_start(services_frame, True, True, 0)

        services_scroller = Gtk.ScrolledWindow()
        services_scroller.set_vexpand(True)
        services_box.pack_start(services_scroller, True, True, 0)

        self.services_listbox = Gtk.ListBox()
        services_scroller.add(self.services_listbox)
        self.refresh_services_list()

        refresh_btn = Gtk.Button(label="Refresh")
        refresh_btn.connect("clicked", lambda *_: self.refresh_services_list())
        services_box.pack_start(refresh_btn, False, False, 0)

        return box

    def refresh_services_list(self):
        for child in self.services_listbox.get_children():
            self.services_listbox.remove(child)
        services = load_services().get("services", [])
        if not services:
            empty = Gtk.Label(label="No services registered yet.", xalign=0)
            empty.set_margin_top(6)
            empty.set_margin_start(6)
            self.services_listbox.add(empty)
        for svc in services:
            row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            row.set_margin_top(4)
            row.set_margin_bottom(4)
            row.set_margin_start(6)
            row.set_margin_end(6)
            label = Gtk.Label(label="%s  (%s)" % (svc["name"], svc.get("exec", "")), xalign=0)
            row.pack_start(label, True, True, 0)
            autostart_label = Gtk.Label(label="autostart: %s" % svc.get("autostart", False))
            row.pack_start(autostart_label, False, False, 0)
            self.services_listbox.add(row)
        self.services_listbox.show_all()

    def init_toggled(self, widget):
        self.registry["settings"]["use_diamondd_init"] = widget.get_active()
        if widget.get_active():
            install_systemctl_shim()
            self.status_bar.set_text(
                "systemctl now routes through DiamondD first (~/.local/bin must be earlier in PATH than /usr/bin)."
            )
        else:
            remove_systemctl_shim()
            self.status_bar.set_text("systemctl restored to the real binary.")
        self.save()

    def mode_changed(self, *_):
        if self.mode_auto.get_active():
            mode = "auto"
        elif self.mode_manual.get_active():
            mode = "manual"
        else:
            mode = "off"
        self.registry["settings"]["systemd_fallback_mode"] = mode
        self.registry["settings"]["systemd_manual_memory_mb"] = int(self.mem_spin.get_value())
        self.registry["settings"]["systemd_manual_cpu_percent"] = int(self.cpu_spin.get_value())
        self.manual_grid.set_sensitive(mode == "manual")
        self.save()

    def settings_changed(self, *_):
        self.registry["settings"]["flathub_enabled"] = self.flathub_check.get_active()
        self.registry["settings"]["snap_enabled"] = self.snap_check.get_active()
        self.registry["settings"]["start_on_boot"] = self.boot_check.get_active()
        self.save()

    def save(self):
        save_registry(self.registry)
        notify_daemon_reload()
        self.status_bar.set_text("Saved.")

    def run_script(self, app, script_name):
        install_dir = app_install_dir(app["id"])
        script_path = os.path.join(install_dir, script_name)
        if not os.path.exists(script_path):
            self.status_bar.set_text("No %s script found for %s." % (script_name, app["name"]))
            return False
        try:
            subprocess.run(["bash", script_path], check=True)
            return True
        except subprocess.CalledProcessError:
            self.status_bar.set_text("%s failed for %s." % (script_name, app["name"]))
            return False

    def reinstall_app(self, app):
        self.status_bar.set_text("Reinstalling %s..." % app["name"])
        if self.run_script(app, "install.sh"):
            app["installed"] = True
            self.save()
            self.status_bar.set_text("%s reinstalled." % app["name"])

    def delete_app(self, app):
        dialog = Gtk.MessageDialog(
            transient_for=self,
            flags=0,
            message_type=Gtk.MessageType.QUESTION,
            buttons=Gtk.ButtonsType.YES_NO,
            text="Delete %s?" % app["name"],
        )
        dialog.format_secondary_text("This will uninstall %s and disable it in Diamond Daemon." % app["name"])
        response = dialog.run()
        dialog.destroy()
        if response != Gtk.ResponseType.YES:
            return
        self.run_script(app, "uninstall.sh")
        app["installed"] = False
        app["enabled"] = False
        self.save()
        for row in self.listbox.get_children():
            if row.app["id"] == app["id"]:
                row.check.set_active(False)
        self.status_bar.set_text("%s deleted." % app["name"])


def main():
    win = ParametersWindow()
    win.show_all()
    Gtk.main()


if __name__ == "__main__":
    main()
