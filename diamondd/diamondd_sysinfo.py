import os
import glob
import platform
import shutil
import configparser
from datetime import datetime

DESKTOP_DIRS = [
    "/usr/share/applications",
    "/var/lib/flatpak/exports/share/applications",
    os.path.expanduser("~/.local/share/flatpak/exports/share/applications"),
    os.path.expanduser("~/.local/share/applications"),
]


def read_meminfo():
    total_kb = 0
    available_kb = 0
    try:
        with open("/proc/meminfo", "r") as f:
            for line in f:
                if line.startswith("MemTotal:"):
                    total_kb = int(line.split()[1])
                elif line.startswith("MemAvailable:"):
                    available_kb = int(line.split()[1])
    except (FileNotFoundError, ValueError):
        pass
    return {
        "total_mb": total_kb // 1024,
        "available_mb": available_kb // 1024,
    }


def read_storage(path="/"):
    usage = shutil.disk_usage(path)
    return {
        "total_gb": round(usage.total / (1024 ** 3), 1),
        "available_gb": round(usage.free / (1024 ** 3), 1),
        "used_gb": round(usage.used / (1024 ** 3), 1),
    }


def read_os_release():
    info = {}
    try:
        with open("/etc/os-release", "r") as f:
            for line in f:
                if "=" in line:
                    key, _, value = line.strip().partition("=")
                    info[key] = value.strip('"')
    except FileNotFoundError:
        pass
    return {
        "name": info.get("PRETTY_NAME", platform.system()),
        "id": info.get("ID", ""),
        "version": info.get("VERSION_ID", ""),
    }


def read_kernel():
    return platform.release()


def read_cpu_count():
    return os.cpu_count() or 1


def get_sysinfo():
    now = datetime.now()
    return {
        "ram": read_meminfo(),
        "storage_home": read_storage(os.path.expanduser("~")),
        "os": read_os_release(),
        "kernel": read_kernel(),
        "cpu_count": read_cpu_count(),
        "date": now.strftime("%Y-%m-%d"),
        "time": now.strftime("%H:%M:%S"),
        "hostname": platform.node(),
    }


def scan_installed_apps():
    apps = []
    seen = set()
    for base in DESKTOP_DIRS:
        for path in glob.glob(os.path.join(base, "*.desktop")):
            if path in seen:
                continue
            seen.add(path)
            parser = configparser.ConfigParser(interpolation=None, strict=False)
            try:
                parser.read(path, encoding="utf-8")
            except configparser.Error:
                continue
            if "Desktop Entry" not in parser:
                continue
            entry = parser["Desktop Entry"]
            if entry.get("NoDisplay", "false").lower() == "true":
                continue
            name = entry.get("Name")
            if not name:
                continue
            apps.append({
                "name": name,
                "exec": entry.get("Exec", ""),
                "categories": entry.get("Categories", ""),
            })
    apps.sort(key=lambda a: a["name"].lower())
    return apps
