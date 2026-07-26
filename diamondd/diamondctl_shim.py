#!/usr/bin/env python3
import os
import sys
import json
import socket
import subprocess

sys.path.insert(0, os.path.expanduser("~/.local/share/diamondd/bin"))
from diamondd_common import socket_path, load_registry

REAL_SYSTEMCTL_CANDIDATES = ["/usr/bin/systemctl", "/bin/systemctl"]

SUPPORTED_ACTIONS = ("start", "stop", "restart", "status", "enable", "disable")


def find_real_systemctl():
    for path in REAL_SYSTEMCTL_CANDIDATES:
        if os.path.exists(path):
            return path
    return None


def send_to_diamondd(request, timeout=5.0):
    path = socket_path()
    if not os.path.exists(path):
        return None
    sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    sock.settimeout(timeout)
    try:
        sock.connect(path)
        sock.sendall(json.dumps(request).encode("utf-8"))
        data = sock.recv(65536)
        return json.loads(data.decode("utf-8"))
    except (ConnectionError, OSError, json.JSONDecodeError):
        return None
    finally:
        sock.close()


def resource_limit_args():
    registry = load_registry()
    settings = registry.get("settings", {})
    mode = settings.get("systemd_fallback_mode", "auto")
    if mode == "off":
        return []
    if mode == "manual":
        mem_mb = settings.get("systemd_manual_memory_mb", 1024)
        cpu_pct = settings.get("systemd_manual_cpu_percent", 50)
    else:
        try:
            with open("/proc/meminfo") as f:
                total_kb = int(f.readline().split()[1])
            mem_mb = max(256, int(total_kb / 1024 * 0.25))
        except (OSError, ValueError, IndexError):
            mem_mb = 1024
        cpu_count = os.cpu_count() or 1
        cpu_pct = int(100 / cpu_count * 0.5 * cpu_count)
        cpu_pct = max(25, min(cpu_pct, 75))
    if not shutil_which("systemd-run"):
        return []
    return ["systemd-run", "--scope", "--user",
            "-p", "MemoryMax=%dM" % mem_mb,
            "-p", "CPUQuota=%d%%" % cpu_pct, "--"]


def shutil_which(name):
    for directory in os.environ.get("PATH", "").split(os.pathsep):
        candidate = os.path.join(directory, name)
        if os.path.isfile(candidate) and os.access(candidate, os.X_OK):
            return candidate
    return None


def fallback_to_systemd(args):
    real = find_real_systemctl()
    if real is None:
        print("diamondd: no real systemctl found on this system", file=sys.stderr)
        return 1

    action = args[0] if args else ""
    limit_prefix = resource_limit_args() if action == "start" else []
    cmd = limit_prefix + [real] + args
    result = subprocess.run(cmd)
    return result.returncode


def main():
    args = sys.argv[1:]
    registry = load_registry()
    use_diamondd_init = registry.get("settings", {}).get("use_diamondd_init", False)

    if not use_diamondd_init or not args or args[0] not in SUPPORTED_ACTIONS:
        sys.exit(fallback_to_systemd(args))

    action = args[0]
    unit = args[1] if len(args) > 1 else None
    if unit is None:
        sys.exit(fallback_to_systemd(args))

    unit = unit.replace(".service", "")

    response = send_to_diamondd({"cmd": "systemctl_dispatch", "action": action, "unit": unit})

    if response is None or not response.get("ok"):
        reason = response.get("reason") if response else "diamondd_unreachable"
        if reason == "unmanaged_unit":
            print("diamondd: '%s' is not a DiamondD-managed service, falling back to systemd" % unit,
                  file=sys.stderr)
        sys.exit(fallback_to_systemd(args))

    if action == "status":
        print(response.get("reason", ""))
    sys.exit(0)


if __name__ == "__main__":
    main()
