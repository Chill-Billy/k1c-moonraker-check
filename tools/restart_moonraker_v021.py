#!/usr/bin/env python3
"""Restart the managed Moonraker service from an independent Linux session."""

from contextlib import ExitStack
from http.client import HTTPException
import json
import os
from pathlib import Path
import stat
import subprocess
import time
from urllib.request import ProxyHandler, build_opener


SERVICE = Path("/etc/init.d/S56moonraker_service")
ENTRY_POINT = b"/usr/data/moonraker/moonraker/moonraker/moonraker.py"
DATA_ARGUMENTS = [b"-d", b"/usr/data/printer_data"]
PID_FILE = Path("/var/run/moonraker.pid")
LOCK_FILE = Path("/var/run/k1c-moonraker-restart.lock")
LOG_FILE = Path("/var/run/k1c-moonraker-restart.log")
PERSISTENT_LOG_FILE = Path("/usr/data/k1c-moonraker-runtime/recovery/restart.log")
PROC_ROOT = Path("/proc")
API = build_opener(ProxyHandler({}))
RETRY = object()


class RestartError(RuntimeError):
    """An identified restart failure with a fixed, nonprivate reason code."""


def read_pid():
    try:
        value = PID_FILE.read_bytes().strip()
    except (FileNotFoundError, ProcessLookupError):
        return None
    if not value:
        return RETRY
    if len(value) > 10 or not value.isdigit() or not 1 < int(value) <= 2147483647:
        raise RestartError("invalid_pid_file")
    return int(value)


def process_start(pid):
    try:
        data = (PROC_ROOT / str(pid) / "stat").read_bytes()
    except (FileNotFoundError, ProcessLookupError):
        return None
    prefix, delimiter, fields = data.rpartition(b") ")
    fields = fields.split()
    if not delimiter or not prefix.startswith(str(pid).encode("ascii") + b" (") or len(fields) < 20:
        raise RestartError("invalid_process_stat")
    if fields[0] in (b"Z", b"X", b"x"):
        return None
    if not fields[19].isdigit():
        raise RestartError("invalid_process_stat")
    return fields[19]


def service_process():
    """Distinguish a missing service from a process whose identity is in flux."""
    pid = read_pid()
    if pid is None or pid is RETRY:
        return pid
    before = process_start(pid)
    if before is None:
        # A stale PID file can remain after a normal stop.
        if read_pid() == pid and process_start(pid) is None:
            return None
        return RETRY
    try:
        args = (PROC_ROOT / str(pid) / "cmdline").read_bytes().split(b"\0")
    except (FileNotFoundError, ProcessLookupError):
        return RETRY
    if process_start(pid) != before or read_pid() != pid:
        return RETRY
    if not args[0] or args[0].rsplit(b"/", 1)[-1] == b"start-stop-daemon":
        return RETRY
    if len(args) < 4 or args[1] != ENTRY_POINT or args[2:4] != DATA_ARGUMENTS:
        raise RestartError("foreign_pid")
    return pid, before


def previous_alive(previous):
    pid, started = previous
    return process_start(pid) == started


def api_ready():
    try:
        with API.open("http://127.0.0.1:7125/server/info", timeout=2) as response:
            data = json.load(response)["result"]
        return (data["klippy_connected"] is True and data["klippy_state"] == "ready"
                and data["failed_components"] == [])
    except (OSError, HTTPException, KeyError, TypeError, ValueError):
        return False


def wait_for(probe, seconds, timeout_code):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        result = probe()
        if result is not RETRY:
            return result
        time.sleep(0.25)
    raise RestartError(timeout_code)


def restart(report):
    if os.getsid(0) != os.getpid():
        raise RestartError("not_detached")
    report("stage=identify_previous")
    previous = wait_for(service_process, 5, "previous_identity_timeout")
    if previous is None:
        raise RestartError("previous_absent")
    report("stage=stop_previous")
    if service_process() != previous:
        raise RestartError("previous_identity_changed")
    stopped = subprocess.run([SERVICE, "stop"], timeout=15, capture_output=True)
    if stopped.returncode:
        report("stage=stop_returned_nonzero")
    report("stage=wait_previous_exit")
    # Do not read cmdline here. It can become empty before stat reports a zombie.
    wait_for(lambda: RETRY if previous_alive(previous) else None, 25, "previous_exit_timeout")

    report("stage=inspect_replacement")
    current = wait_for(service_process, 5, "replacement_identity_timeout")
    if current is None:
        report("stage=start_service")
        # Check again before asking the launcher to start a new process.
        current = wait_for(service_process, 5, "replacement_identity_timeout")
        if current is None:
            subprocess.run([SERVICE, "start"], timeout=15, capture_output=True, check=True)

    def ready_replacement():
        active = service_process()
        if active is not None and active is not RETRY and active != previous:
            if api_ready() and service_process() == active:
                return active
        return RETRY

    report("stage=wait_service_ready")
    wait_for(ready_replacement, 75, "service_readiness_timeout")
    report("outcome=ready")


def private_file(path, flags):
    fd = os.open(path, flags | os.O_CREAT | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_uid != os.geteuid():
            raise RestartError("unexpected_lock_or_log_file")
        os.fchmod(fd, 0o600)
    except (OSError, RestartError):
        os.close(fd)
        raise
    return fd


def main():
    import fcntl

    os.umask(0o077)
    with ExitStack() as stack:
        try:
            lock = private_file(LOCK_FILE, os.O_RDWR)
            stack.callback(os.close, lock)
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return 0
        except (OSError, RestartError):
            return 1

        logs = []
        for path in (LOG_FILE, PERSISTENT_LOG_FILE):
            try:
                fd = private_file(path, os.O_WRONLY)
                stack.callback(os.close, fd)
                os.ftruncate(fd, 0)
                logs.append(fd)
            except (OSError, RestartError):
                continue

        def report(event):
            timestamp = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
            for fd in logs:
                try:
                    os.write(fd, (timestamp + " " + event + "\n").encode("ascii"))
                    if event.startswith("outcome="):
                        os.fsync(fd)
                except OSError:
                    # A logging failure must not strand the stopped service.
                    pass

        try:
            # Let the Supervisor compatibility shim return its reply.
            time.sleep(0.5)
            restart(report)
        except RestartError as error:
            report("outcome=failed reason=" + str(error))
            return 1
        except (OSError, ValueError, subprocess.SubprocessError) as error:
            report("outcome=failed error_type=" + type(error).__name__)
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
