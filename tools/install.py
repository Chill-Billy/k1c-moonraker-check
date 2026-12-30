#!/usr/bin/env python3
"""Install or remove the offline Moonraker profile for a supported K1C."""

import argparse
from contextlib import closing, contextmanager
from configparser import ConfigParser, Error as ConfigError
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import socket
import sqlite3
import stat
import subprocess
import sys
import tarfile
import tempfile
import time
from urllib.error import URLError
from urllib.request import ProxyHandler, build_opener

from k1c_install_bundle import (
    InstallError, RUNTIME_NAME, require, sha, stage_runtime, stage_wheels, verify_bundle,
)


OLD = "43264ce144209740d7e6c6968f52f42cfacd74e6"
TARGET = "44c800f5b01becb9d98e45ce5defc83baa16139f"
BUILTIN_REQUIREMENTS = "scripts/moonraker-requirements.txt"
REQUIREMENTS_SHA = "1e347aac8a4bc04f24ad30b0d0b82f9f880be07b9fe47b0c85c084dde5b6756f"
PIP_VERSION = b"pip 26.3.1 "
FIRMWARE_LAUNCHER_SHA = "56134acab1e229f42c1ddf377fe07ccdda4f65507d70a6c533bf085e5cdec828"
DATA = Path("/usr/data")
BASE = DATA / "k1c-moonraker-runtime"
RUNTIME = BASE / RUNTIME_NAME
VENV = BASE / "moonraker-env"
WHEELS = BASE / "wheels"
STAGED_ASSETS = BASE / "staging-assets"
WORKER = BASE / "restart-moonraker.py"
RECOVERY = BASE / "recovery"
STATE = RECOVERY / "state.json"
LIVE = DATA / "moonraker/moonraker-env"
REPO = LIVE.parent / "moonraker"
ENTRY = REPO / "moonraker/moonraker.py"
CONFIG = DATA / "printer_data/config/moonraker.conf"
DATABASE = DATA / "printer_data/database/moonraker-sql.db"
SERVICE = Path("/etc/init.d/S56moonraker_service")
PID_FILE = Path("/var/run/moonraker.pid")
RESTART_LOCK = Path("/var/run/k1c-moonraker-restart.lock")
OBJECTS = "/printer/objects/query?print_stats&pause_resume&extruder&heater_bed&virtual_sdcard"
KLIPPY_SOCKET = Path("/tmp/klippy_uds")
OLD_BLOCK = b"  restart|reload)\n        restart\n        ;;\n"
HOOK_BLOCK = (
    b"  restart|reload)\n"
    b"        /usr/bin/setsid /usr/bin/python3.8 -I -B "
    b"/usr/data/k1c-moonraker-runtime/restart-moonraker.py </dev/null >/dev/null 2>&1 &\n"
    b"        ;;\n"
)
API = build_opener(ProxyHandler({}))
MIN_RESERVE = 96 * 1024 * 1024
ENV_ALLOW = ("HOME", "PATH", "LANG", "LC_ALL", "LC_CTYPE", "TZ")


def command(args, label, timeout=30, cwd=None, env=None):
    try:
        result = subprocess.run(args, cwd=cwd, env=env, capture_output=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired) as error:
        raise InstallError(f"{label} failed ({type(error).__name__}).") from None
    require(result.returncode == 0, f"{label} exited with code {result.returncode}.")
    return result.stdout


def api(endpoint):
    with API.open("http://127.0.0.1:7125" + endpoint, timeout=5) as response:
        return json.load(response)["result"]


def ready():
    info = api("/server/info")
    require(info["klippy_connected"] and info["klippy_state"] == "ready" and not info["failed_components"],
            "Moonraker components and Klipper must be ready.")
    return info


def idle_objects(data):
    require(data["print_stats"]["state"] in {"standby", "complete", "cancelled", "error"} and
            data["pause_resume"]["is_paused"] is False and
            data["virtual_sdcard"]["is_active"] is False and
            data["heater_bed"]["target"] == 0 and data["extruder"]["target"] == 0,
            "Finish any print and let both heater targets return to zero.")


def idle(require_components=True):
    info = ready() if require_components else api("/server/info")
    require(info["klippy_connected"] and info["klippy_state"] == "ready",
            "Klipper readiness could not be verified.")
    idle_objects(api(OBJECTS)["status"])
    require(api("/server/job_queue/status")["queued_jobs"] == [], "The job queue must be empty.")
    status = api("/machine/update/status")
    require(status["busy"] is False, "Wait for the current update to finish.")
    return info, status["version_info"]["moonraker"]


def offline_idle(config):
    settings = ConfigParser(interpolation=None, inline_comment_prefixes=("#", ";"), strict=False)
    settings.read_string(base_config(config).decode("utf-8"))
    require(not settings.getboolean("job_queue", "load_on_startup", fallback=False),
            "Offline recovery cannot start a service configured to load queued jobs on startup.")
    path = settings.get("server", "klippy_uds_address", fallback=str(KLIPPY_SOCKET)).strip()
    require(path == str(KLIPPY_SOCKET) and KLIPPY_SOCKET.is_socket() and not KLIPPY_SOCKET.is_symlink(),
            "The supported direct Klipper socket is unavailable.")
    objects = {"webhooks": ["state"], "print_stats": ["state"], "pause_resume": ["is_paused"],
               "virtual_sdcard": ["is_active"], "extruder": ["target"], "heater_bed": ["target"]}
    request = {"id": 1, "method": "objects/query", "params": {"objects": objects}}
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
        client.settimeout(4)
        client.connect(str(KLIPPY_SOCKET))
        client.sendall(json.dumps(request).encode("ascii") + b"\x03")
        payload = bytearray()
        deadline = time.monotonic() + 4
        while b"\x03" not in payload and time.monotonic() < deadline:
            data = client.recv(4096)
            require(data and len(payload) + len(data) <= 16 * 1024, "Invalid Klipper safety response.")
            payload.extend(data)
    require(b"\x03" in payload, "Incomplete Klipper safety response.")
    reply = json.loads(payload.split(b"\x03", 1)[0])
    require(reply.get("id") == 1 and "result" in reply, "Invalid Klipper safety response.")
    status = reply["result"]["status"]
    require(status["webhooks"]["state"] == "ready", "Klipper readiness could not be verified.")
    idle_objects(status)
    require(process() is None, "Moonraker restarted during the offline safety check.")


def git(*args):
    return command(["git", "-C", REPO, *args], "Moonraker repository check",
                   env=dict(os.environ, GIT_OPTIONAL_LOCKS="0", GIT_TERMINAL_PROMPT="0"))


def upstream():
    commit = git("rev-parse", "HEAD").decode("ascii").strip()
    require(commit in (OLD, TARGET), "The current Moonraker commit is outside this profile.")
    remote = git("config", "--get", "remote.origin.url").decode("utf-8").strip().casefold().rstrip("/")
    require(remote in {"https://github.com/arksine/moonraker", "https://github.com/arksine/moonraker.git"},
            "The Moonraker origin differs from the supported upstream.")
    branch = git("symbolic-ref", "HEAD").decode("ascii").strip()
    for rev in (commit, TARGET):
        req = git("show", rev + ":" + BUILTIN_REQUIREMENTS)
        require(hashlib.sha256(req).hexdigest() == REQUIREMENTS_SHA,
                "The Python requirements differ from the supported profile.")
    git("merge-base", "--is-ancestor", commit, TARGET)
    return commit, branch


def local_files():
    status = git("status", "--porcelain=v1", "--untracked-files=all", "-z")
    rows = [row for row in status.split(b"\0") if row]
    require(all(row.startswith(b"?? ") for row in rows), "The checkout has tracked changes.")
    tracked = set(git("ls-tree", "-r", "--name-only", "-z", TARGET).split(b"\0"))
    local = {}
    for row in rows:
        rel = row[3:]
        require(rel not in tracked and not any(
            name.startswith(rel + b"/") or rel.startswith(name + b"/") for name in tracked if name
        ), "The target conflicts with a local file.")
        name = os.fsdecode(rel)
        path = REPO / name
        require(path.resolve().is_file(), "A local repository entry is unsupported.")
        local[name] = (os.readlink(path) if path.is_symlink() else None, sha(path))
    return local


def process(strict=True):
    try:
        pid = int(PID_FILE.read_text().strip())
        require(pid > 1, "The Moonraker PID file is invalid.")
        path = Path("/proc") / str(pid)
        fields = (path / "stat").read_text().rsplit(")", 1)[1].split()
        if fields[0] == "Z":
            return None
        args = (path / "cmdline").read_bytes().split(b"\0")
        if not args[0] or args[0].rsplit(b"/", 1)[-1] == b"start-stop-daemon":
            return None
        expected = ENTRY.as_posix().encode() in args and any(
            pair == (b"-d", os.fsencode(DATA / "printer_data")) for pair in zip(args, args[1:])
        )
        if not expected:
            require(not strict, "The PID file belongs to a different Moonraker layout.")
            return None
        return pid, fields[19], (path / "exe").resolve(strict=True)
    except (FileNotFoundError, ProcessLookupError):
        return None


def old_process_gone(pid, started):
    stat_path = Path("/proc") / str(pid) / "stat"
    try:
        fields = stat_path.read_text().rsplit(")", 1)[1].split()
    except (FileNotFoundError, ProcessLookupError):
        return True
    return fields[0] == "Z" or fields[19] != started


def wait_for(check, seconds, message):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        try:
            found = check()
            if found:
                return found
        except (URLError, TimeoutError, ConnectionError):
            pass
        time.sleep(0.5)
    raise InstallError(message)


def stop():
    before = process()
    if before is None:
        return
    command([SERVICE, "stop"], "Moonraker stop")
    wait_for(lambda: old_process_gone(*before[:2]), 25, "The old Moonraker process did not stop.")


def start(commit, python):
    require(process() is None, "A Moonraker service is already running.")
    command([SERVICE, "start"], "Moonraker start")

    def available():
        proc = process(strict=False)
        if proc is None or not proc[2].samefile(python):
            return False
        info = api("/server/info")
        if info["klippy_state"] != "ready" or info["klippy_connected"] is not True:
            return False
        require(not info["failed_components"], "Moonraker reported a failed component.")
        suffix = info["moonraker_version"].split("-g")[-1]
        require(len(suffix) >= 7 and commit.startswith(suffix), "The running Moonraker commit changed.")
        return info

    return wait_for(available, 85, "Moonraker and Klipper did not become ready.")


def installed_firmware():
    require(os.name == "posix" and os.geteuid() == 0 and os.uname().machine.startswith("mips"),
            "Run this command as root on the supported K1C.")
    firmware = Path("/etc/ota_info").read_text(encoding="utf-8").splitlines()
    require([line for line in firmware if line.startswith("ota_version=")] == ["ota_version=1.3.3.46"],
            "This profile supports firmware 1.3.3.46.")
    require(DATA.resolve() == DATA and BASE.resolve() == BASE, "The device data layout is unsupported.")
    require(os.access("/usr/bin/python3.8", os.X_OK) and os.access("/usr/bin/setsid", os.X_OK)
            and Path("/lib/libatomic.so.1").is_file(), "Required firmware tools or libraries are missing.")


def base_config(config):
    require(not re.search(rb"(?im)^\s*\[\s*(include\s|update_manager\s+moonraker\s*\])", config),
            "Config includes and an existing Moonraker override require a separate profile.")
    return config


def config_pin(config):
    return config + b"\n[update_manager moonraker]\npinned_commit: " + TARGET.encode() + b"\n"


def launcher_hook(launcher):
    require(hashlib.sha256(launcher).hexdigest() == FIRMWARE_LAUNCHER_SHA and launcher.count(OLD_BLOCK) == 1,
            "The installed Moonraker init script differs from the supported Guilouz launcher.")
    return launcher.replace(OLD_BLOCK, HOOK_BLOCK)


def stock_preflight():
    installed_firmware()
    if BASE.exists():
        require(read_state()["phase"] == "rolled-back"
                and {path.name for path in BASE.iterdir()} == {RECOVERY.name},
                "A runtime or recovery already exists. See status.")
    require(not BASE.is_symlink(), "The runtime directory is an unexpected link.")
    require(LIVE.is_dir() and LIVE.resolve() == LIVE and SERVICE.is_file() and not SERVICE.is_symlink()
            and CONFIG.is_file() and CONFIG.resolve() == CONFIG
            and DATABASE.is_file() and DATABASE.resolve() == DATABASE,
            "The stock Guilouz environment, config or database layout is unsupported.")
    proc = process()
    require(proc and proc[2].samefile(LIVE / "bin/python"), "The running service does not use the stock venv.")
    commit, branch = upstream()
    info, updater = idle()
    require(updater["is_valid"] and not updater["is_dirty"] and updater["current_hash"] == commit,
            "Refresh Moonraker's update status and check the supported Git checkout.")
    machine = api("/server/config")["config"]["machine"]
    require(machine.get("provider") == "supervisord_cli", "The configured supervisor shim is unsupported.")
    launcher = SERVICE.read_bytes()
    patched = launcher_hook(launcher)
    conf = base_config(CONFIG.read_bytes())
    return {"commit": commit, "branch": branch, "components": info["components"]}, conf, launcher, patched


def replace(path, data, reference=None):
    descriptor, name = tempfile.mkstemp(prefix=".k1c-moonraker-", dir=path.parent)
    temp = Path(name)
    try:
        with os.fdopen(descriptor, "wb") as stream:
            if reference is not None:
                st = reference.stat()
                os.fchmod(stream.fileno(), stat.S_IMODE(st.st_mode))
                os.fchown(stream.fileno(), st.st_uid, st.st_gid)
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        temp.replace(path)
    finally:
        if temp.exists():
            temp.unlink()


def history(database=DATABASE):
    digest = hashlib.sha256()
    with closing(sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)) as connection:
        for row in connection.execute("SELECT * FROM job_history ORDER BY instance_id, job_id"):
            digest.update(repr(row).encode("utf-8") + b"\n")
    return digest.hexdigest()


def backup_database(expected):
    path = RECOVERY / DATABASE.name
    with closing(sqlite3.connect(DATABASE.as_uri() + "?mode=ro", uri=True)) as source:
        with closing(sqlite3.connect(path)) as target:
            source.backup(target)
            require(target.execute("PRAGMA integrity_check").fetchall() == [("ok",)],
                    "The database backup failed its integrity check.")
    require(history(path) == expected, "The history changed during the safety backup.")


def python_env():
    env = {key: value for key, value in os.environ.items() if key in ENV_ALLOW}
    env.update(PIP_CONFIG_FILE=os.devnull, PIP_DISABLE_PIP_VERSION_CHECK="1",
               PIP_NO_INDEX="1", PIP_NO_CACHE_DIR="1")
    return env


def pip_probe():
    env = python_env()
    env["PIP_CONFIG_FILE"] = str(VENV / "pip.conf")
    pip = [LIVE / "bin/python", "-I", "-B", "-m", "pip"]
    require(command([*pip, "--version"], "pip version check", env=env).startswith(PIP_VERSION),
            "The active package installer version differs from the profile.")
    command([*pip, "check"], "Moonraker pip check", timeout=70, env=env)
    report = command([*pip, "install", "--dry-run", "--upgrade", "--quiet", "--report", "-",
                      "-r", REPO / BUILTIN_REQUIREMENTS],
                     "Offline requirements check", timeout=120, env=env, cwd=REPO)
    require(json.loads(report)["install"] == [], "The installed packages do not fully satisfy the profile.")


def stage(paths):
    STAGED_ASSETS.mkdir(mode=0o700)
    for path in paths.values():
        shutil.copyfile(path, STAGED_ASSETS / path.name)
    paths, _, _ = verify_bundle(STAGED_ASSETS)
    stage_runtime(paths["runtime"], BASE)
    constraints, _ = stage_wheels(paths["wheels"], paths["lock"], WHEELS)
    python = RUNTIME / "bin/python3.13"
    env = python_env()
    probe = (
        "import os,socket,ssl,sqlite3,sys,zlib;"
        "assert sys.version_info[:3]==(3,13,18);"
        "assert ssl.create_default_context().cert_store_stats()['x509_ca']>0;"
        "target=os.path.realpath('/lib/libatomic.so.1');"
        "assert {os.path.realpath(s.split()[-1]) for s in open('/proc/self/maps') "
        "if '/libatomic.so.' in s}=={target}"
    )
    command([python, "-I", "-B", "-c", probe], "Firmware ABI and SSL probe",
            env=dict(env, LD_BIND_NOW="1"))
    command([python, "-I", "-B", "-m", "venv", "--copies", VENV],
            "Offline environment setup", timeout=200, env=env)
    pip = [VENV / "bin/python", "-I", "-B", "-m", "pip"]
    require(command([*pip, "--version"], "Offline pip version check", env=env).startswith(PIP_VERSION),
            "The bundled package installer version differs from the profile.")
    command([*pip, "install", "--no-index", "--only-binary=:all:", "--no-compile",
             "--require-hashes", "--find-links", WHEELS, "-r", paths["lock"]],
            "Offline wheel installation", timeout=400, env=env)
    command([*pip, "check"], "Offline package consistency", timeout=75, env=env)
    (VENV / "constraints.txt").write_text(constraints, encoding="ascii")
    (VENV / "pip.conf").write_text(
        "[global]\nno-cache-dir = true\ndisable-pip-version-check = true\n"
        "[install]\nno-index = true\nonly-binary = :all:\n"
        f"find-links = {WHEELS}\nconstraint = {VENV / 'constraints.txt'}\n", encoding="ascii")
    command([VENV / "bin/python", "-I", "-B", "-c",
             "import PIL.Image, streaming_form_data, tornado, dbus_fast"],
            "Native component imports", env=env)
    shutil.rmtree(STAGED_ASSETS)


def save_state(state):
    replace(STATE, json.dumps(state, sort_keys=True).encode("ascii"))


def ensure_unchanged(expected_commit, expected_branch, snapshot):
    require(upstream() == (expected_commit, expected_branch) and local_files() == snapshot,
            "The Moonraker checkout or a local extension changed during preparation.")


def set_live_config(config, launcher, patched):
    replace(CONFIG, config_pin(config), CONFIG)
    worker = Path(__file__).with_name("restart_moonraker.py")
    replace(WORKER, worker.read_bytes())
    with tempfile.NamedTemporaryFile() as preview:
        preview.write(patched)
        preview.flush()
        command(["/bin/sh", "-n", preview.name], "Restart hook syntax check")
    require(SERVICE.read_bytes() == launcher, "The service launcher changed during setup.")
    replace(SERVICE, patched, SERVICE)


def install(bundle):
    state, config, launcher, patched = stock_preflight()
    paths, runtime_bytes, wheel_bytes = verify_bundle(bundle)
    require(shutil.disk_usage(DATA).free >= runtime_bytes + wheel_bytes + 128 * 1024 * 1024 + MIN_RESERVE,
            "Space is insufficient for staging, the environment and the data reserve.")
    snap = local_files()
    retire_previous()
    state["phase"] = "staging"
    initial = Path(tempfile.mkdtemp(prefix=".k1c-moonraker-prepare-", dir=DATA))
    try:
        recovery = initial / RECOVERY.name
        recovery.mkdir(mode=0o700)
        replace(recovery / CONFIG.name, config, CONFIG)
        replace(recovery / SERVICE.name, launcher, SERVICE)
        replace(recovery / STATE.name, json.dumps(state, sort_keys=True).encode("ascii"))
        initial.rename(BASE)
    finally:
        if initial.is_dir():
            shutil.rmtree(initial)
    try:
        print("Staging the verified runtime and offline packages.", flush=True)
        stage(paths)
        idle()
        ensure_unchanged(state["commit"], state["branch"], snap)
        require(CONFIG.read_bytes() == config and SERVICE.read_bytes() == launcher,
                "The configuration or launcher changed during staging.")
        original_history = history()
        backup_database(original_history)
        idle()
        state["phase"] = "switching"
        save_state(state)
        os.sync()
        idle()
        ensure_unchanged(state["commit"], state["branch"], snap)
        require(CONFIG.read_bytes() == config and SERVICE.read_bytes() == launcher,
                "The configuration or launcher changed before activation.")
        stop()
        LIVE.rename(RECOVERY / LIVE.name)
        LIVE.symlink_to(VENV, target_is_directory=True)
        set_live_config(config, launcher, patched)
        info = start(state["commit"], VENV / "bin/python")
        require(set(state["components"]).issubset(info["components"]), "A Moonraker component disappeared.")
        active = api("/server/config")["config"]["update_manager moonraker"]
        require(active.get("pinned_commit") == TARGET, "The active Moonraker target was not applied.")
        pip_probe()
        require(history() == original_history, "The print history changed during installation.")
        ensure_unchanged(state["commit"], state["branch"], snap)
        state["phase"] = "active"
        save_state(state)
        print("Installed. Moonraker and Klipper are ready. The single Moonraker update remains in Mainsail.")
    except (Exception, KeyboardInterrupt):
        if state["phase"] == "switching":
            try:
                rollback(state)
            except Exception:
                print("Automatic recovery stopped. Backups are retained. Run status and follow the recovery guide.",
                      file=sys.stderr)
        elif state["phase"] == "staging":
            cleanup_stage()
            state["phase"] = "rolled-back"
            save_state(state)
        raise


def cleanup_stage():
    for path in (VENV, RUNTIME, WHEELS, STAGED_ASSETS):
        require(not path.is_symlink(), "A staged directory has an unexpected link.")
        if path.is_dir():
            shutil.rmtree(path)
    if WORKER.is_file() and not WORKER.is_symlink():
        WORKER.unlink()


def retire_previous():
    if not BASE.exists():
        return
    require(read_state()["phase"] == "rolled-back",
            "Finish the earlier installation or recovery before reinstalling.")
    require({path.name for path in BASE.iterdir()} == {RECOVERY.name},
            "The previous recovery directory contains unexpected files.")
    destination = DATA / f"k1c-moonraker-recovery-{time.time_ns()}"
    require(not destination.exists() and not destination.is_symlink(), "Recovery archive already exists.")
    BASE.rename(destination)


def rollback(state):
    with device_lock(RESTART_LOCK):
        installed_firmware()
        if state["phase"] in {"staging", "rolled-back"}:
            cleanup_stage()
            state["phase"] = "rolled-back"
            save_state(state)
            print("Staged runtime files cleared. Recovery files are retained.")
            return
        require(all(path.resolve() == path and path.is_file() for path in
                    (CONFIG, SERVICE, DATABASE, RECOVERY / CONFIG.name, RECOVERY / SERVICE.name))
                and LIVE.parent.resolve() == LIVE.parent and REPO.resolve() == REPO,
                "The installer recovery layout has unexpected links or missing files.")
        original_config = (RECOVERY / CONFIG.name).read_bytes()
        original_launcher = (RECOVERY / SERVICE.name).read_bytes()
        patched = launcher_hook(original_launcher)
        if (state["phase"] == "switching" and LIVE.is_dir() and not LIVE.is_symlink()
                and not (RECOVERY / LIVE.name).exists() and SERVICE.read_bytes() == original_launcher
                and CONFIG.read_bytes() == original_config and process() is not None):
            cleanup_stage()
            state["phase"] = "rolled-back"
            save_state(state)
            print("The original service is still running. Staged runtime files cleared.")
            return
        if process() is not None:
            idle(require_components=False)
        else:
            offline_idle(original_config)
            print("Direct Klipper safety check passed while Moonraker was stopped.", flush=True)
        commit, branch = upstream()
        require(branch == state["branch"], "The Moonraker branch changed. Backups are retained.")
        before = local_files()
        require(CONFIG.read_bytes() in (original_config, config_pin(original_config))
                and SERVICE.read_bytes() in (original_launcher, patched),
                "The config or launcher contains new edits. Backups are retained.")
        restore_venv = RECOVERY / LIVE.name
        needs_venv = LIVE.is_symlink() or not LIVE.exists()
        require(not LIVE.is_symlink() or LIVE.resolve() == VENV, "The live environment link changed.")
        if needs_venv:
            require(restore_venv.resolve() == restore_venv and (restore_venv / "bin/python").is_file(),
                    "The original environment is unavailable.")
        original_history = history()
        state["phase"] = "rolling-back"
        save_state(state)
        os.sync()
        stop()
        if commit != state["commit"]:
            git("reset", "--keep", state["commit"])
        if LIVE.is_symlink():
            LIVE.unlink()
        if needs_venv:
            restore_venv.rename(LIVE)
        replace(CONFIG, original_config, CONFIG)
        replace(SERVICE, original_launcher, SERVICE)
        info = start(state["commit"], LIVE / "bin/python")
        require(history() == original_history and before == local_files()
                and set(state["components"]).issubset(info["components"]),
                "Recovery verification needs attention. Backups are retained.")
        state["phase"] = "rolled-back"
        save_state(state)
        cleanup_stage()
        print("Original Moonraker environment restored. Current history and recovery files are retained.")


@contextmanager
def device_lock(path):
    import fcntl
    fd = os.open(path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "r+") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise InstallError("Another installer or Moonraker restart is in progress.") from None
        yield


def read_state():
    require(STATE.is_file() and STATE.resolve() == STATE, "There is no valid installer recovery record.")
    state = json.loads(STATE.read_text(encoding="ascii"))
    require(state.get("phase") in {"staging", "switching", "active", "rolling-back", "rolled-back"}
            and state.get("commit") in {OLD, TARGET}, "The installer recovery record is invalid.")
    return state


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("verify-bundle", "check", "install", "status", "rollback"))
    parser.add_argument("--bundle", type=Path, default=Path.cwd())
    args = parser.parse_args()
    if args.action == "verify-bundle":
        _, runtime_bytes, wheel_bytes = verify_bundle(args.bundle)
        print(f"Verified offline assets. Unpacked payload {runtime_bytes+wheel_bytes:,} bytes.")
        return
    installed_firmware()
    if args.action == "check":
        details, _, _, _ = stock_preflight()
        print(f"Compatible stock profile. Moonraker {details['commit'][:8]}.")
        return
    if args.action == "status":
        state = read_state()
        print("Installer phase:", state["phase"])
        if (proc := process()) is not None:
            print("Moonraker process is running. Installed commit:", upstream()[0][:8])
        if state["phase"] == "active":
            require(proc and proc[2].samefile(VENV / "bin/python"), "The running process is outside the profile.")
            info = ready()
            require(set(state["components"]).issubset(info["components"]), "A Moonraker component is missing.")
            require(api("/server/config")["config"]["update_manager moonraker"].get("pinned_commit") == TARGET,
                    "The supported Moonraker commit is no longer pinned.")
            pip_probe()
            print("Klipper and Moonraker components are ready. Offline package verification passed.")
        elif proc is None:
            print("Moonraker is not running. Use the recovery steps in the guide.")
        return
    with device_lock(DATA / ".k1c-moonraker-install.lock"):
        if args.action == "install":
            install(args.bundle)
        else:
            rollback(read_state())


if __name__ == "__main__":
    os.umask(0o077)
    try:
        main()
    except (InstallError, OSError, ValueError, KeyError, tarfile.TarError, sqlite3.Error, ConfigError) as error:
        message = str(error) if isinstance(error, InstallError) else type(error).__name__
        print(f"Stopped: {message}", file=sys.stderr)
        raise SystemExit(1)
