#!/usr/bin/env python3
"""Run the installed Moonraker offer check as a single K1C background service."""

from contextlib import contextmanager
import json
import os
from pathlib import Path
import re
import selectors
import signal
import stat
import subprocess
import sys
import time


PYTHON = "/usr/bin/python3.8"
TOOLS = Path("/usr/data/k1c-moonraker-tool/v0.2.2/tools")
RUNNER = TOOLS / "automatic_offer_service.py"
SETUP = TOOLS / "setup.py"
CONTROL = Path("/var/run/k1c-moonraker-offer")
STATUS = Path("/usr/data/k1c-moonraker-runtime/recovery/automatic-offer-status.json")

POLL_SECONDS = 300
FIRST_RETRY_SECONDS = 15
MAX_BACKOFF_SECONDS = 1800
OFFER_TIMEOUT_SECONDS = 240
STOP_WAIT_SECONDS = 45
MAX_OUTPUT = 16384

_SHA = re.compile(r"[0-9a-f]{40}")
_STATES = {
    "already_current", "automatic_disabled", "busy", "disabled", "deferred", "initial_pending", "initial_verify",
    "mismatch", "offer_failed", "prepared", "registration_pending", "skipped", "target_not_local",
    "transition_pending", "unsupported", "unsupported_transition", "verified", "verify_pending",
    "waiting", "waiting_for_idle", "waiting_for_profile", "waiting_for_restart_fix",
}
_REASONS = {
    "automatic_offer_disabled", "busy", "dependency_manifest_changed", "device_busy", "device_busy_or_not_ready",
    "empty_diff", "firmware_or_profile_unavailable", "gui_offer_not_verified", "insufficient_recovery_space",
    "maintenance_busy", "malformed_diff", "managed_tool_or_recovery_required", "not_the_official_branch_tip",
    "offline_dependencies_unavailable", "outside_documentation", "preparation_failed", "preparation_unresolved",
    "restart_fix_required", "runtime_or_dependency_baseline", "source_commit", "target_commit",
    "target_not_supported", "tool_catalog_unavailable", "unconfirmed_ancestry_or_manifests", "unsupported_change",
    "unsupported_mode", "upstream_preflight_unavailable", "verification_failed",
}
_BUSY_STATES = {"busy", "deferred", "waiting_for_idle"}
_BUSY_REASONS = {"device_busy", "device_busy_or_not_ready", "maintenance_busy"}


def public_result(output, returncode):
    """Keep only fixed status codes and public upstream commit hashes."""
    if returncode not in (0, 3):
        return {"status": "offer_failed"}
    try:
        result = json.loads(output)
    except (ValueError, RecursionError):
        return {"status": "invalid_offer_result"}
    if not isinstance(result, dict):
        return {"status": "invalid_offer_result"}
    state = result.get("status")
    if not isinstance(state, str) or state not in _STATES:
        return {"status": "invalid_offer_result"}
    if returncode == 3 and state not in {"initial_pending", "transition_pending"}:
        return {"status": "offer_failed"}
    clean = {"status": state}
    for key in ("current", "pin", "target"):
        value = result.get(key)
        if isinstance(value, str) and _SHA.fullmatch(value):
            clean[key] = value
    if result.get("gui_ready") is True and (
            state != "prepared" or not all(key in clean for key in ("current", "pin", "target"))
            or clean["target"] != clean["pin"] or clean["target"] == clean["current"]):
        return {"status": "invalid_offer_result"}
    reason = result.get("reason")
    if isinstance(reason, str) and reason in _REASONS:
        clean["reason"] = reason
    reasons = result.get("reasons")
    if isinstance(reasons, list):
        clean_reasons = sorted({item for item in reasons if isinstance(item, str) and item in _REASONS})
        if clean_reasons:
            clean["reasons"] = clean_reasons
    if type(result.get("gui_ready")) is bool:
        clean["gui_ready"] = result["gui_ready"]
    return clean


def _private_file(fd):
    info = os.fstat(fd)
    if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid()
            or info.st_nlink != 1 or info.st_mode & 0o077):
        raise OSError("Unexpected service file")


@contextmanager
def _lock(name):
    import fcntl

    fd = os.open(CONTROL / name, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    try:
        _private_file(fd)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            yield None
        else:
            # Closing the descriptor releases the lock, unless a child still owns it.
            yield fd
    finally:
        os.close(fd)


def _control_dir():
    CONTROL.mkdir(mode=0o700, exist_ok=True)
    info = CONTROL.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.geteuid() or info.st_mode & 0o077:
        raise OSError("Unexpected service directory")


def _stopping():
    return os.path.lexists(CONTROL / "stop")


def _publish(result):
    # Keep one result and at most one scratch file. Repeated identical checks need no flash write.
    temporary = STATUS.with_name(".automatic-offer-status.tmp")
    try:
        info = STATUS.parent.lstat()
        if (not stat.S_ISDIR(info.st_mode) or info.st_uid != os.geteuid()
                or info.st_mode & 0o022 or STATUS.parent.resolve() != STATUS.parent):
            return
        if STATUS.exists() or STATUS.is_symlink():
            fd = os.open(STATUS, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
            with os.fdopen(fd, "rb") as stream:
                _private_file(stream.fileno())
                try:
                    previous = json.loads(stream.read(MAX_OUTPUT))
                except (ValueError, RecursionError):
                    previous = None
            if isinstance(previous, dict):
                previous.pop("recorded_at", None)
                if previous == result:
                    return
        fd = os.open(temporary, os.O_CREAT | os.O_WRONLY | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
        with os.fdopen(fd, "wb") as stream:
            _private_file(stream.fileno())
            stream.truncate(0)
            record = dict(result, recorded_at=int(time.time()))
            stream.write((json.dumps(record, sort_keys=True) + "\n").encode("ascii"))
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, STATUS)
    except OSError:
        # A missing/full data partition must not abort an in-flight transition.
        pass


def _spawn_offer(lock_fd):
    if SETUP.resolve(strict=True) != SETUP or not SETUP.is_file():
        raise OSError("Unexpected setup path")
    return subprocess.Popen(
        [PYTHON, "-I", "-B", str(SETUP), "offer"], cwd=TOOLS.parent,
        stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        start_new_session=True, pass_fds=(lock_fd,),
    )


def _read_result(child, publish):
    deadline = time.monotonic() + OFFER_TIMEOUT_SECONDS
    overdue = False
    output = bytearray()
    with child.stdout as stream, selectors.DefaultSelector() as selector:
        selector.register(stream, selectors.EVENT_READ)
        while True:
            events = selector.select(timeout=1)
            if events:
                data = os.read(stream.fileno(), 4096)
                if not data:
                    selector.unregister(stream)
                remaining = MAX_OUTPUT + 1 - len(output)
                if remaining > 0:
                    output.extend(data[:remaining])
                elif child.poll() is not None:
                    break
            elif child.poll() is not None:
                break
            if not overdue and time.monotonic() >= deadline:
                overdue = True
                # The offer may be writing a journal or restarting Moonraker. Keep its lock.
                publish({"status": "offer_overdue"})
    returncode = child.wait()
    if len(output) > MAX_OUTPUT:
        return {"status": "invalid_offer_result"}
    return public_result(output, returncode)


def _run(lock_fd):
    import fcntl

    try:
        lock_stat = (CONTROL / "worker.lock").lstat()
        fd_stat = os.fstat(lock_fd)
        _private_file(lock_fd)
        if not os.path.samestat(lock_stat, fd_stat):
            raise OSError("Unexpected worker descriptor")
        fcntl.flock(lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        shutdown = False

        def finish(_signum, _frame):
            nonlocal shutdown
            shutdown = True

        signal.signal(signal.SIGTERM, finish)
        signal.signal(signal.SIGINT, finish)
        next_check = time.monotonic()
        retry = FIRST_RETRY_SECONDS
        while not shutdown and not _stopping():
            wait = next_check - time.monotonic()
            if wait > 0:
                time.sleep(min(wait, 1))
                continue
            with _lock("control.lock") as control_fd:
                if control_fd is None:
                    next_check = time.monotonic() + 1
                    continue
                if shutdown or _stopping():
                    break
                try:
                    child = _spawn_offer(lock_fd)
                except OSError:
                    child = None
            result = _read_result(child, _publish) if child else {"status": "offer_failed"}
            _publish(result)
            busy = result["status"] in _BUSY_STATES or result.get("reason") in _BUSY_REASONS
            failed = result["status"] == "offer_failed" or result.get("reason") == "upstream_preflight_unavailable"
            if busy or failed:
                limit = POLL_SECONDS if busy else MAX_BACKOFF_SECONDS
                next_check = time.monotonic() + min(retry, limit)
                retry = min(limit, retry * 2)
            else:
                next_check = time.monotonic() + POLL_SECONDS
                retry = FIRST_RETRY_SECONDS
    finally:
        os.close(lock_fd)


def _start():
    with _lock("control.lock") as control_fd:
        if control_fd is None:
            return 1
        with _lock("worker.lock") as lock_fd:
            if lock_fd is None:
                return 1 if _stopping() else 0
            if RUNNER.resolve(strict=True) != RUNNER or not RUNNER.is_file():
                return 1
            (CONTROL / "stop").unlink(missing_ok=True)
            subprocess.Popen(
                [PYTHON, "-I", "-B", str(RUNNER), "_run", str(lock_fd)], cwd="/",
                start_new_session=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL, pass_fds=(lock_fd,),
            )
    return 0


def _stop():
    with _lock("control.lock") as control_fd:
        if control_fd is None:
            return 1
        fd = os.open(CONTROL / "stop", os.O_CREAT | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
        try:
            _private_file(fd)
        finally:
            os.close(fd)
        deadline = time.monotonic() + STOP_WAIT_SECONDS
        while True:
            with _lock("worker.lock") as lock_fd:
                if lock_fd is not None:
                    return 0
            if time.monotonic() >= deadline:
                print("The active Moonraker offer is still finishing.", file=sys.stderr)
                return 1
            time.sleep(0.25)


def _status():
    with _lock("worker.lock") as lock_fd:
        if lock_fd is not None:
            print("stopped")
            return 3
        print("stopping" if _stopping() else "running")
        return 0


def main(argv):
    if (sys.platform != "linux" or not sys.flags.isolated or not sys.dont_write_bytecode
            or os.geteuid() != 0):
        print("Run the K1C service with the firmware Python as root and use -I -B.", file=sys.stderr)
        return 2
    actions = {"start": _start, "stop": _stop, "status": _status}
    os.umask(0o077)
    try:
        if len(argv) == 1 and argv[0] in actions:
            _control_dir()
            return actions[argv[0]]()
        if len(argv) == 2 and argv[0] == "_run" and argv[1].isdecimal() and int(argv[1]) > 2:
            _run(int(argv[1]))
            return 0
    except (OSError, ValueError):
        print("The Moonraker offer service could not complete its action.", file=sys.stderr)
        return 1
    print("Usage: automatic_offer_service.py start|stop|status", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
