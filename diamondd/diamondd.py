#!/usr/bin/env python3
import os
import sys
import json
import socket
import stat
import threading
import subprocess
import signal
import time

import gi
gi.require_version("Gtk", "3.0")
try:
    gi.require_version("AppIndicator3", "0.1")
    from gi.repository import AppIndicator3
    HAVE_INDICATOR = True
except (ValueError, ImportError):
    HAVE_INDICATOR = False
from gi.repository import Gtk, GLib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from diamondd_common import (
    APP_NAME, ensure_dirs, load_registry, save_registry,
    get_app_entry, socket_path, LOCK_PATH, PERMISSION_KEYS,
    get_permission, set_permission
)
from diamondd_sysinfo import get_sysinfo, scan_installed_apps
from diamondd_services import ServiceManager


class PermissionPrompt:
    def __init__(self):
        self.lock = threading.Lock()

    def ask(self, app_name, message):
        result_holder = {}
        event = threading.Event()

        def show_dialog():
            dialog = Gtk.MessageDialog(
                transient_for=None,
                flags=0,
                message_type=Gtk.MessageType.QUESTION,
                buttons=Gtk.ButtonsType.NONE,
                text="%s is requesting permission" % app_name,
            )
            dialog.format_secondary_text(message)
            dialog.add_button("Deny", Gtk.ResponseType.NO)
            dialog.add_button("Allow once", Gtk.ResponseType.APPLY)
            dialog.add_button("Always allow", Gtk.ResponseType.YES)
            response = dialog.run()
            dialog.destroy()
            result_holder["response"] = response
            event.set()
            return False

        with self.lock:
            GLib.idle_add(show_dialog)
            event.wait(timeout=120)

        response = result_holder.get("response", Gtk.ResponseType.NO)
        if response == Gtk.ResponseType.YES:
            return "granted", True
        if response == Gtk.ResponseType.APPLY:
            return "granted", False
        return "denied", False


class DiamondDaemon:
    def __init__(self):
        ensure_dirs()
        self.registry = load_registry()
        self.registry_lock = threading.Lock()
        self.sock = None
        self.running = True
        self.prompt = PermissionPrompt()
        self.services = ServiceManager()

    def acquire_lock(self):
        if os.path.exists(LOCK_PATH):
            try:
                with open(LOCK_PATH, "r") as f:
                    old_pid = int(f.read().strip())
                os.kill(old_pid, 0)
                return False
            except (ValueError, ProcessLookupError, PermissionError, FileNotFoundError):
                pass
        with open(LOCK_PATH, "w") as f:
            f.write(str(os.getpid()))
        return True

    def release_lock(self):
        try:
            os.remove(LOCK_PATH)
        except FileNotFoundError:
            pass

    def handle_client(self, conn):
        try:
            data = conn.recv(65536)
            if not data:
                return
            request = json.loads(data.decode("utf-8"))
            response = self.dispatch(request)
            conn.sendall(json.dumps(response).encode("utf-8"))
        except (json.JSONDecodeError, ConnectionError):
            pass
        finally:
            conn.close()

    def check_permission(self, app_id, key, reason):
        with self.registry_lock:
            entry = get_app_entry(self.registry, app_id)
            if entry is None:
                return False
            current = get_permission(entry, key)
            app_name = entry.get("name", app_id)

        if current == "granted":
            return True
        if current == "denied":
            return False

        message = reason or "This app is requesting the '%s' permission." % key
        decision, remember = self.prompt.ask(app_name, message)

        if remember:
            with self.registry_lock:
                set_permission(self.registry, app_id, key, decision)

        return decision == "granted"

    def dispatch(self, request):
        cmd = request.get("cmd")

        if cmd == "checkin":
            with self.registry_lock:
                app_id = request.get("app")
                entry = get_app_entry(self.registry, app_id)
                if entry is None:
                    return {"ok": False, "reason": "unregistered"}
                if not entry.get("enabled", False):
                    return {"ok": False, "reason": "disabled"}
                return {"ok": True}

        if cmd == "status":
            with self.registry_lock:
                return {"ok": True, "registry": self.registry}

        if cmd == "reload":
            with self.registry_lock:
                self.registry = load_registry()
                return {"ok": True}

        if cmd == "ping":
            return {"ok": True, "app": APP_NAME}

        if cmd == "sysinfo":
            app_id = request.get("app")
            if not self.check_permission(app_id, "system_info", request.get("reason")):
                return {"ok": False, "reason": "permission_denied"}
            return {"ok": True, "sysinfo": get_sysinfo()}

        if cmd == "list_apps":
            app_id = request.get("app")
            if not self.check_permission(app_id, "list_apps", request.get("reason")):
                return {"ok": False, "reason": "permission_denied"}
            return {"ok": True, "apps": scan_installed_apps()}

        if cmd == "request_admin":
            app_id = request.get("app")
            granted = self.check_permission(app_id, "admin", request.get("reason"))
            return {"ok": granted, "granted": granted}

        if cmd == "service_register":
            self.services.register(
                request.get("name"), request.get("exec"),
                request.get("working_dir"), request.get("restart", False),
                request.get("autostart", False)
            )
            return {"ok": True}

        if cmd == "service_unregister":
            ok = self.services.unregister(request.get("name"))
            return {"ok": ok}

        if cmd == "service_start":
            ok, reason = self.services.start(request.get("name"))
            return {"ok": ok, "reason": reason}

        if cmd == "service_stop":
            ok, reason = self.services.stop(request.get("name"))
            return {"ok": ok, "reason": reason}

        if cmd == "service_restart":
            ok, reason = self.services.restart(request.get("name"))
            return {"ok": ok, "reason": reason}

        if cmd == "service_status":
            status = self.services.status(request.get("name"))
            if status is None:
                return {"ok": False, "reason": "not_registered"}
            return {"ok": True, "status": status}

        if cmd == "service_list":
            return {"ok": True, "services": self.services.list_services()}

        if cmd == "service_set_enabled":
            ok = self.services.set_enabled(request.get("name"), request.get("autostart", False))
            return {"ok": ok}

        if cmd == "systemctl_dispatch":
            return self.handle_systemctl(request)

        return {"ok": False, "reason": "unknown_command"}

    def handle_systemctl(self, request):
        with self.registry_lock:
            use_diamondd_init = self.registry["settings"].get("use_diamondd_init", False)
        if not use_diamondd_init:
            return {"ok": False, "reason": "diamondd_init_disabled"}

        action = request.get("action")
        unit = request.get("unit")
        if not unit:
            return {"ok": False, "reason": "no_unit"}

        status = self.services.status(unit)
        if status is None:
            return {"ok": False, "reason": "unmanaged_unit"}

        if action == "start":
            ok, reason = self.services.start(unit)
        elif action == "stop":
            ok, reason = self.services.stop(unit)
        elif action == "restart":
            ok, reason = self.services.restart(unit)
        elif action == "status":
            ok, reason = True, json.dumps(self.services.status(unit))
        elif action == "enable":
            ok, reason = self.services.set_enabled(unit, True), "enabled"
        elif action == "disable":
            ok, reason = self.services.set_enabled(unit, False), "disabled"
        else:
            return {"ok": False, "reason": "unsupported_action"}

        return {"ok": ok, "reason": reason}

    def serve(self):
        path = socket_path()
        if os.path.exists(path):
            os.remove(path)
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.bind(path)
        try:
            os.chmod(path, stat.S_IRUSR | stat.S_IWUSR)
        except OSError:
            pass
        self.sock.listen(16)
        while self.running:
            try:
                conn, _ = self.sock.accept()
            except OSError:
                break
            threading.Thread(target=self.handle_client, args=(conn,), daemon=True).start()

    def stop(self):
        self.running = False
        self.services.stop_all()
        if self.sock:
            try:
                self.sock.close()
            except OSError:
                pass
        path = socket_path()
        if os.path.exists(path):
            os.remove(path)
        self.release_lock()


class DiamondDaemonTray:
    def __init__(self, daemon):
        self.daemon = daemon
        if HAVE_INDICATOR:
            self.indicator = AppIndicator3.Indicator.new(
                "diamondd", "applications-system",
                AppIndicator3.IndicatorCategory.APPLICATION_STATUS
            )
            self.indicator.set_status(AppIndicator3.IndicatorStatus.ACTIVE)
            self.indicator.set_menu(self.build_menu())
        else:
            self.status_icon = Gtk.StatusIcon()
            self.status_icon.set_from_icon_name("applications-system")
            self.status_icon.set_tooltip_text(APP_NAME)
            self.status_icon.connect("popup-menu", self.on_popup)
            self.status_icon.connect("activate", lambda *_: self.open_parameters())

    def on_popup(self, icon, button, time_):
        menu = self.build_menu()
        menu.popup(None, None, Gtk.StatusIcon.position_menu, icon, button, time_)

    def build_menu(self):
        menu = Gtk.Menu()

        item_status = Gtk.MenuItem(label="Diamond Daemon running")
        item_status.set_sensitive(False)
        menu.append(item_status)

        menu.append(Gtk.SeparatorMenuItem())

        item_params = Gtk.MenuItem(label="Open dParameters")
        item_params.connect("activate", lambda *_: self.open_parameters())
        menu.append(item_params)

        apps_menu = Gtk.Menu()
        apps_item = Gtk.MenuItem(label="Linked apps")
        apps_item.set_submenu(apps_menu)
        with self.daemon.registry_lock:
            for app in self.daemon.registry.get("apps", []):
                state = "enabled" if app.get("enabled") else "disabled"
                sub = Gtk.MenuItem(label="%s (%s)" % (app["name"], state))
                sub.set_sensitive(False)
                apps_menu.append(sub)
        menu.append(apps_item)

        menu.append(Gtk.SeparatorMenuItem())

        item_quit = Gtk.MenuItem(label="Quit Diamond Daemon")
        item_quit.connect("activate", lambda *_: self.quit())
        menu.append(item_quit)

        menu.show_all()
        return menu

    def open_parameters(self):
        script_dir = os.path.dirname(os.path.abspath(__file__))
        subprocess.Popen([sys.executable, os.path.join(script_dir, "dparameters.py")])

    def quit(self):
        self.daemon.stop()
        Gtk.main_quit()


def main():
    daemon = DiamondDaemon()
    if not daemon.acquire_lock():
        print("Diamond Daemon is already running.")
        sys.exit(0)

    server_thread = threading.Thread(target=daemon.serve, daemon=True)
    server_thread.start()

    daemon.services.start_autostart_services()

    tray = DiamondDaemonTray(daemon)

    def handle_sigterm(signum, frame):
        daemon.stop()
        Gtk.main_quit()

    signal.signal(signal.SIGTERM, handle_sigterm)
    signal.signal(signal.SIGINT, handle_sigterm)

    Gtk.main()
    daemon.stop()


if __name__ == "__main__":
    main()
