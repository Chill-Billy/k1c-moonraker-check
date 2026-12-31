"""Report local evidence without starting Moonraker or opening its database."""

import os
from pathlib import Path
import re
import stat


_LOCAL_ERRORS = (OSError, ValueError, TypeError, IndexError, KeyError, RuntimeError)
_SQLITE_HEADER = b"SQLite format 3\0"
_RECOVERY_PHASES = ("staging", "switching", "active", "rolling-back", "rolled-back")


def _read_regular(path, limit):
    if path.resolve() != path or not stat.S_ISREG(path.lstat().st_mode):
        raise ValueError("Unexpected local file layout.")
    flags = os.O_RDONLY | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_NOFOLLOW", 0)
    with os.fdopen(os.open(path, flags), "rb") as stream:
        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
            raise ValueError("The local file is not regular.")
        return stream.read(limit)


def _firmware(path):
    try:
        data = _read_regular(path, 8193)
    except _LOCAL_ERRORS:
        return "unavailable"
    versions = [line for line in data.splitlines() if line.startswith(b"ota_version=")]
    if len(data) <= 8192 and versions == [b"ota_version=1.3.3.46"]:
        return "1.3.3.46"
    return "unsupported"


def _commit(installer, errors):
    repo = installer.REPO
    git_dir = repo / ".git"
    try:
        if not git_dir.is_dir() or git_dir.resolve() != git_dir:
            return None
        environment = {
            "PATH": os.environ.get("PATH", os.defpath),
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_OPTIONAL_LOCKS": "0",
            "GIT_TERMINAL_PROMPT": "0",
            "GIT_ALLOW_PROTOCOL": "",
            "GIT_NO_LAZY_FETCH": "1",
            "GIT_NO_REPLACE_OBJECTS": "1",
        }
        raw = installer.command(["git", "-C", repo, "rev-parse", "--verify", "HEAD"],
                                "Read the local Moonraker commit", timeout=5, env=environment).strip()
        return raw.decode("ascii") if re.fullmatch(rb"[0-9a-f]{40}", raw) else None
    except errors:
        return None


def _service(installer, errors):
    try:
        pid_path = installer.PID_FILE
        # /var/run may be an alias for /run. The PID file itself must be regular.
        pid = _read_regular(pid_path.parent.resolve() / pid_path.name, 33).strip()
        if re.fullmatch(rb"[1-9][0-9]{0,9}", pid) is None or int(pid) <= 1:
            return "unverified"
        return "detected" if installer.process() is not None else "not_detected"
    except FileNotFoundError:
        return "not_detected"
    except errors:
        return "unverified"


def _launcher(installer, errors):
    try:
        data = _read_regular(installer.SERVICE, 65537)
        if data == installer.START_GUARD:
            return "start_guard"
        if data.count(installer.HOOK_BLOCK) == 1:
            original = data.replace(installer.HOOK_BLOCK, installer.OLD_BLOCK)
            if installer.launcher_hook(original) == data:
                return "managed"
        installer.launcher_hook(data)
        return "stock"
    except errors:
        return "unverified"


def _environment(installer):
    live = installer.LIVE
    try:
        actual = live.resolve(strict=True)
        if live.is_symlink() and actual == installer.VENV:
            kind = "managed"
        elif actual == live:
            kind = "stock"
        else:
            return "unverified"
        return kind if (actual / "bin/python").is_file() else "unverified"
    except FileNotFoundError:
        return "missing"
    except _LOCAL_ERRORS:
        return "unverified"


def _database(path):
    try:
        sqlite = _read_regular(path, len(_SQLITE_HEADER)) == _SQLITE_HEADER
        if not sqlite:
            return "unverified"
    except FileNotFoundError:
        sqlite = False
    except _LOCAL_ERRORS:
        return "unverified"
    try:
        lmdb = bool(_read_regular(path.with_name("data.mdb"), 1))
        if not lmdb:
            return "unverified"
    except FileNotFoundError:
        lmdb = False
    except _LOCAL_ERRORS:
        return "unverified"
    if sqlite and lmdb:
        return "mixed"
    if sqlite:
        return "sqlite"
    return "lmdb" if lmdb else "missing"


def _recovery(installer, errors):
    try:
        installer.BASE.lstat()
    except FileNotFoundError:
        return "none"
    except errors:
        return "unverified"
    try:
        state = _read_regular(installer.STATE, 1024 * 1024 + 1)
        if 0 < len(state) <= 1024 * 1024:
            phase = installer.read_state().get("phase")
            if phase in _RECOVERY_PHASES:
                return phase
    except errors:
        pass
    return "unverified"


def diagnose(installer, *, firmware_path=Path("/etc/ota_info")):
    """Return only known labels and a syntactically valid local commit hash."""
    errors = (*_LOCAL_ERRORS, installer.InstallError)
    firmware = _firmware(firmware_path)
    commit = _commit(installer, errors)
    reviewed = commit in installer.STOCK_SOURCES
    service = _service(installer, errors)
    launcher = _launcher(installer, errors)
    environment = _environment(installer)
    database = _database(installer.DATABASE)
    recovery = _recovery(installer, errors)

    next_step = "review_setup"
    if recovery in ("staging", "switching", "rolling-back", "unverified") or launcher == "start_guard":
        next_step = "review_recovery"
    elif service != "detected":
        next_step = "review_stopped_service"
    elif firmware == "1.3.3.46" and database == "sqlite":
        if recovery == "active" and launcher == environment == "managed":
            next_step = "run_setup_check"
        elif recovery in ("none", "rolled-back") and launcher == environment == "stock" and reviewed:
            next_step = "run_setup_check"

    return {"status": "diagnosed", "firmware": firmware, "commit": commit, "reviewed_commit": reviewed,
            "service": service, "launcher": launcher, "environment": environment, "database": database,
            "recovery": recovery, "next_step": next_step}
