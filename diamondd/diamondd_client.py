import os
import sys
import json
import socket
import subprocess
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from diamondd_common import socket_path


class DiamondDaemonUnavailable(Exception):
    pass


def _send(request, timeout=2.0):
    path = socket_path()
    if not os.path.exists(path):
        raise DiamondDaemonUnavailable("not_running")
    sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    sock.settimeout(timeout)
    try:
        sock.connect(path)
        sock.sendall(json.dumps(request).encode("utf-8"))
        data = sock.recv(65536)
        return json.loads(data.decode("utf-8"))
    except (ConnectionError, OSError, json.JSONDecodeError):
        raise DiamondDaemonUnavailable("unreachable")
    finally:
        sock.close()


def try_launch_daemon():
    script_dir = os.path.dirname(os.path.abspath(__file__))
    daemon_script = os.path.join(script_dir, "diamondd.py")
    if os.path.exists(daemon_script):
        subprocess.Popen([sys.executable, daemon_script],
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(20):
            time.sleep(0.25)
            if os.path.exists(socket_path()):
                return True
    return False


def checkin(app_id, auto_start=True):
    try:
        response = _send({"cmd": "checkin", "app": app_id})
    except DiamondDaemonUnavailable:
        if auto_start and try_launch_daemon():
            try:
                response = _send({"cmd": "checkin", "app": app_id})
            except DiamondDaemonUnavailable:
                return False, "not_running"
        else:
            return False, "not_running"
    return response.get("ok", False), response.get("reason")


def require_diamondd(app_id, app_display_name):
    ok, reason = checkin(app_id)
    if ok:
        return True

    import gi
    gi.require_version("Gtk", "3.0")
    from gi.repository import Gtk

    messages = {
        "not_running": "Diamond Daemon is not running. %s cannot start without it." % app_display_name,
        "disabled": "%s is disabled in dParameters. Enable it to continue." % app_display_name,
        "unregistered": "%s is not registered with Diamond Daemon." % app_display_name,
    }
    message = messages.get(reason, "%s could not check in with Diamond Daemon." % app_display_name)

    dialog = Gtk.MessageDialog(
        transient_for=None,
        flags=0,
        message_type=Gtk.MessageType.ERROR,
        buttons=Gtk.ButtonsType.OK,
        text="Diamond Daemon required",
    )
    dialog.format_secondary_text(message)
    dialog.run()
    dialog.destroy()
    sys.exit(1)


def get_sysinfo(app_id, reason=None):
    try:
        response = _send({"cmd": "sysinfo", "app": app_id, "reason": reason}, timeout=125.0)
    except DiamondDaemonUnavailable:
        return None, "not_running"
    if response.get("ok"):
        return response.get("sysinfo"), None
    return None, response.get("reason")


def list_installed_apps(app_id, reason=None):
    try:
        response = _send({"cmd": "list_apps", "app": app_id, "reason": reason}, timeout=125.0)
    except DiamondDaemonUnavailable:
        return None, "not_running"
    if response.get("ok"):
        return response.get("apps"), None
    return None, response.get("reason")


def request_admin(app_id, reason=None):
    try:
        response = _send({"cmd": "request_admin", "app": app_id, "reason": reason}, timeout=125.0)
    except DiamondDaemonUnavailable:
        return False
    return bool(response.get("granted"))


def service_register(name, exec_cmd, working_dir=None, restart=False, autostart=False):
    try:
        response = _send({
            "cmd": "service_register", "name": name, "exec": exec_cmd,
            "working_dir": working_dir, "restart": restart, "autostart": autostart
        })
    except DiamondDaemonUnavailable:
        return False
    return response.get("ok", False)


def service_start(name):
    try:
        response = _send({"cmd": "service_start", "name": name})
    except DiamondDaemonUnavailable:
        return False, "not_running"
    return response.get("ok", False), response.get("reason")


def service_stop(name):
    try:
        response = _send({"cmd": "service_stop", "name": name})
    except DiamondDaemonUnavailable:
        return False, "not_running"
    return response.get("ok", False), response.get("reason")


def service_status(name):
    try:
        response = _send({"cmd": "service_status", "name": name})
    except DiamondDaemonUnavailable:
        return None
    return response.get("status") if response.get("ok") else None


def service_list():
    try:
        response = _send({"cmd": "service_list"})
    except DiamondDaemonUnavailable:
        return []
    return response.get("services", {}).get("services", [])
