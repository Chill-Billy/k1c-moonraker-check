#!/usr/bin/env python3
"""Restart the K1C Moonraker service from an independent Linux session."""

import fcntl
import json
import os
from pathlib import Path
import subprocess
import time
from urllib.error import URLError
from urllib.request import urlopen


SERVICE = Path("/etc/init.d/S56moonraker_service")
ENTRY_POINT = b"/usr/data/moonraker/moonraker/moonraker/moonraker.py"
PID_FILE = Path("/var/run/moonraker.pid")
LOCK_FILE = Path("/var/run/k1c-moonraker-restart.lock")
LOG_FILE = Path("/var/run/k1c-moonraker-restart.log")


def service_process():
    try:
        pid = int(PID_FILE.read_text().strip())
        if pid <= 1:
            raise RuntimeError("Invalid Moonraker PID")
        process = Path("/proc") / str(pid)
        stat = (process / "stat").read_text().rsplit(")", 1)[1].split()
        if stat[0] == "Z":
            return None
        args = (process / "cmdline").read_bytes().split(b"\0")
        if ENTRY_POINT not in args:
            if args[0].rsplit(b"/", 1)[-1] == b"start-stop-daemon":
                return None
            raise RuntimeError("PID file does not identify Moonraker")
        return pid, stat[19]
    except (FileNotFoundError, ProcessLookupError):
        return None


def previous_alive(previous):
    pid, started = previous
    try:
        stat = (Path("/proc") / str(pid) / "stat").read_text().rsplit(")", 1)[1].split()
    except (FileNotFoundError, ProcessLookupError):
        return False
    return stat[0] != "Z" and stat[19] == started


def api_ready():
    try:
        with urlopen("http://127.0.0.1:7125/server/info", timeout=2) as response:
            data = json.load(response)["result"]
    except (URLError, TimeoutError, ConnectionError):
        return False
    return data["klippy_connected"] and data["klippy_state"] == "ready"


def wait_for(predicate, seconds):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        result = service_process()
        if predicate(result):
            return result
        time.sleep(0.25)
    raise RuntimeError("Moonraker process transition timed out")


def restart(log):
    if os.getsid(0) != os.getpid():
        raise RuntimeError("Restart worker has no independent session")
    previous = service_process()
    if previous is None:
        raise RuntimeError("Moonraker process was absent before the restart")
    log.write(f"Stopping Moonraker PID {previous[0]}\n")
    stopped = subprocess.run([SERVICE, "stop"], timeout=15, capture_output=True)
    if stopped.returncode and service_process() is not None:
        raise RuntimeError("Moonraker stop returned an error")
    wait_for(lambda _result: not previous_alive(previous), 25)
    if service_process() is None:
        subprocess.run([SERVICE, "start"], timeout=15, capture_output=True, check=True)
    current = wait_for(lambda result: result is not None and result != previous and api_ready(), 75)
    log.write(f"Started Moonraker PID {current[0]}; Klipper ready\n")


def main():
    os.umask(0o077)
    with LOCK_FILE.open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return
        with LOG_FILE.open("w", buffering=1) as log:
            try:
                # Let the Supervisor compatibility shim return its reply.
                time.sleep(0.5)
                restart(log)
            except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as error:
                log.write(f"Restart failed ({type(error).__name__})\n")
                raise SystemExit(1)


if __name__ == "__main__":
    main()
