import os
import subprocess
import threading
import time

from diamondd_common import load_services, save_services, get_service_entry


class ServiceManager:
    def __init__(self):
        self.lock = threading.Lock()
        self.processes = {}
        self.running = True
        self.monitor_thread = threading.Thread(target=self._monitor_loop, daemon=True)
        self.monitor_thread.start()

    def list_services(self):
        with self.lock:
            services = load_services()
            for svc in services.get("services", []):
                svc["running"] = svc["name"] in self.processes and self.processes[svc["name"]].poll() is None
            return services

    def register(self, name, exec_cmd, working_dir=None, restart=False, autostart=False):
        with self.lock:
            services = load_services()
            existing = get_service_entry(services, name)
            entry = {
                "name": name,
                "exec": exec_cmd,
                "working_dir": working_dir or os.path.expanduser("~"),
                "restart": restart,
                "autostart": autostart,
            }
            if existing:
                services["services"].remove(existing)
            services["services"].append(entry)
            save_services(services)
            return True

    def unregister(self, name):
        with self.lock:
            self.stop(name)
            services = load_services()
            existing = get_service_entry(services, name)
            if existing:
                services["services"].remove(existing)
                save_services(services)
                return True
            return False

    def start(self, name):
        with self.lock:
            if name in self.processes and self.processes[name].poll() is None:
                return True, "already_running"
            services = load_services()
            entry = get_service_entry(services, name)
            if entry is None:
                return False, "not_registered"
            try:
                proc = subprocess.Popen(
                    entry["exec"], shell=True, cwd=entry.get("working_dir"),
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
                )
            except OSError as exc:
                return False, str(exc)
            self.processes[name] = proc
            return True, "started"

    def stop(self, name):
        with self.lock:
            proc = self.processes.get(name)
            if proc is None or proc.poll() is not None:
                return True, "not_running"
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
            del self.processes[name]
            return True, "stopped"

    def restart(self, name):
        self.stop(name)
        return self.start(name)

    def status(self, name):
        with self.lock:
            services = load_services()
            entry = get_service_entry(services, name)
            if entry is None:
                return None
            proc = self.processes.get(name)
            running = proc is not None and proc.poll() is None
            return {
                "name": name,
                "running": running,
                "pid": proc.pid if running else None,
                "restart": entry.get("restart", False),
                "autostart": entry.get("autostart", False),
            }

    def set_enabled(self, name, autostart):
        with self.lock:
            services = load_services()
            entry = get_service_entry(services, name)
            if entry is None:
                return False
            entry["autostart"] = autostart
            save_services(services)
            return True

    def start_autostart_services(self):
        services = load_services()
        for entry in services.get("services", []):
            if entry.get("autostart"):
                self.start(entry["name"])

    def _monitor_loop(self):
        while self.running:
            time.sleep(3)
            with self.lock:
                services = load_services()
                for name, proc in list(self.processes.items()):
                    if proc.poll() is not None:
                        entry = get_service_entry(services, name)
                        del self.processes[name]
                        if entry and entry.get("restart"):
                            try:
                                new_proc = subprocess.Popen(
                                    entry["exec"], shell=True, cwd=entry.get("working_dir"),
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
                                )
                                self.processes[name] = new_proc
                            except OSError:
                                pass

    def stop_all(self):
        self.running = False
        with self.lock:
            for name, proc in list(self.processes.items()):
                if proc.poll() is None:
                    proc.terminate()
