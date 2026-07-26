import os
import json
import shutil

APP_NAME = "Diamond Daemon"
DAEMON_ID = "diamondd"

CONFIG_DIR = os.path.expanduser("~/.config/diamondd")
DATA_DIR = os.path.expanduser("~/.local/share/diamondd")
APPS_DIR = os.path.join(DATA_DIR, "apps")
LOG_DIR = os.path.join(DATA_DIR, "logs")
REGISTRY_PATH = os.path.join(CONFIG_DIR, "registry.json")
LOCK_PATH = os.path.join(CONFIG_DIR, "diamondd.lock")
DEFAULT_REGISTRY_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "registry_default.json")
SERVICES_PATH = os.path.join(CONFIG_DIR, "services.json")

PERMISSION_KEYS = ("system_info", "list_apps", "admin")

def socket_path():
    runtime_dir = os.environ.get("XDG_RUNTIME_DIR")
    if runtime_dir and os.path.isdir(runtime_dir):
        return os.path.join(runtime_dir, "diamondd.sock")
    return os.path.join(DATA_DIR, "diamondd.sock")

def ensure_dirs():
    for path in (CONFIG_DIR, DATA_DIR, APPS_DIR, LOG_DIR):
        os.makedirs(path, exist_ok=True)

def load_registry():
    ensure_dirs()
    if not os.path.exists(REGISTRY_PATH):
        shutil.copyfile(DEFAULT_REGISTRY_PATH, REGISTRY_PATH)
    with open(REGISTRY_PATH, "r") as f:
        return json.load(f)

def save_registry(registry):
    ensure_dirs()
    tmp_path = REGISTRY_PATH + ".tmp"
    with open(tmp_path, "w") as f:
        json.dump(registry, f, indent=2)
    os.replace(tmp_path, REGISTRY_PATH)

def get_app_entry(registry, app_id):
    for app in registry.get("apps", []):
        if app["id"] == app_id:
            return app
    return None

def app_install_dir(app_id):
    return os.path.join(APPS_DIR, app_id)

def get_permission(app_entry, key):
    if app_entry is None:
        return "deny"
    return app_entry.setdefault("permissions", {}).setdefault(key, "ask")

def set_permission(registry, app_id, key, value):
    entry = get_app_entry(registry, app_id)
    if entry is None:
        return False
    entry.setdefault("permissions", {})[key] = value
    save_registry(registry)
    return True

def load_services():
    if not os.path.exists(SERVICES_PATH):
        return {"services": []}
    with open(SERVICES_PATH, "r") as f:
        return json.load(f)

def save_services(services):
    ensure_dirs()
    tmp_path = SERVICES_PATH + ".tmp"
    with open(tmp_path, "w") as f:
        json.dump(services, f, indent=2)
    os.replace(tmp_path, SERVICES_PATH)

def get_service_entry(services, name):
    for svc in services.get("services", []):
        if svc["name"] == name:
            return svc
    return None
