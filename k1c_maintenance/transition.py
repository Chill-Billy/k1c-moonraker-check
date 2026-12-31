"""Maintain an installed K1C Moonraker profile through exact reviewed transitions."""

import argparse
from contextlib import closing
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import sqlite3
import sys
import tempfile
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request

from .automatic import DOCUMENTATION_DIFF_ARGS, classify_documentation_diff
from .deployment import VERSION_DIRECTORY, WORKER_SHA, stop_automatic
from .managed_config import TOOL_NAME, TOOL_ORIGIN, TOOL_PATH, read_managed_config, render_config
from .profiles import REQUIREMENTS_PATH, SYSTEM_DEPENDENCIES_PATH, evaluate_transition, load_profiles, parse_profiles


LEGACY_TOOLS = Path("/usr/data/k1c-moonraker-tool/tools")
PREVIOUS_TOOLS = LEGACY_TOOLS.parent / "v0.2.1" / "tools"
UPDATED_TOOLS = LEGACY_TOOLS.parent / VERSION_DIRECTORY / "tools"
INSTALLER_STATE = Path("/usr/data/k1c-moonraker-runtime/recovery/state.json")
UPDATED_INSTALLER_SHA = "f19279d4fc89ac3fbff940876210e76c01dea935fc8452885aeeb40840ee69fa"
LEGACY_HASHES = {
    "install.py": "d7658962ae44c08d2b974d19bf8084bc3683de48578e2bcb7ebc29deeb9bdb3b",
    "k1c_install_bundle.py": "d420de113c42afa86bddc5fed499ae34a2f65f7dcae3778ca3ff8683d535331a",
    "restart_moonraker.py": "96c2174060d21bffc3f685113d139309cd03f24bc856690a11d3288004848a2a",
}
MOONRAKER_ORIGIN = "https://github.com/Arksine/moonraker.git"
V41_BASE_COMMIT = "c390c46f04149ca5960b5bc40f4576573e1b0e66"
TOOL_CHECKOUT = Path(TOOL_PATH)
COMMIT = re.compile(r"[a-f0-9]{40}")
ACTIVE_PHASES = {"configuring", "prepared", "updating", "complete", "rolling-back"}
AUTO_PROFILE = "automatic-documentation-v1"
STOCK_CONFIRMATION = "RESTORE STOCK"


class TransitionError(ValueError):
    """The device does not meet a safe transition precondition."""


class OfflineDependenciesError(TransitionError):
    """The target could not satisfy the verified offline package constraints."""


def require(condition, message):
    if not condition:
        raise TransitionError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def _installer_record():
    path = INSTALLER_STATE
    if not path.exists() and not path.is_symlink():
        return None
    require(path.is_file() and path.resolve() == path, "The installer recovery record path is unexpected.")
    metadata = path.stat()
    require(0 < metadata.st_size <= 1024 * 1024, "The installer recovery record size is unexpected.")
    if os.name == "posix":
        require(metadata.st_uid == 0 and not metadata.st_mode & 0o022,
                "The installer recovery record ownership or mode is unexpected.")
    record = json.loads(path.read_text(encoding="ascii"))
    require(isinstance(record, dict) and record.get("installer_version", VERSION_DIRECTORY) == VERSION_DIRECTORY
            and record.get("phase") in ("staging", "switching", "active", "rolling-back", "rolled-back"),
            "The installer recovery record does not identify a supported version.")
    return record


def _verified_module(name, path, source):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    exec(compile(source, str(path), "exec", dont_inherit=True), module.__dict__)
    return module


def load_installer(tools=None, *, use_recovery=True):
    """Verify the installer selected for setup, maintenance or local package inspection."""
    require(use_recovery or tools is not None, "A package is required for local inspection.")
    record = _installer_record() if use_recovery else None
    if tools is not None and (record is None or record["phase"] == "rolled-back"):
        directory, version = tools, VERSION_DIRECTORY
    elif record is not None and record.get("installer_version") == VERSION_DIRECTORY:
        directory, version = UPDATED_TOOLS, VERSION_DIRECTORY
    else:
        directory, version = LEGACY_TOOLS, None
        if not directory.exists() and not directory.is_symlink():
            directory = PREVIOUS_TOOLS

    require(directory.resolve() == directory, "Unexpected installer tools path.")
    hashes = ({**LEGACY_HASHES, "install.py": UPDATED_INSTALLER_SHA} if version else {
        name: LEGACY_HASHES[name] for name in ("install.py", "k1c_install_bundle.py")
    })
    sources = {}
    for name, sha in hashes.items():
        path = directory / name
        require(path.is_file() and not path.is_symlink(), "The verified base installer files are unavailable.")
        sources[name] = path.read_bytes()
        require(digest(sources[name]) == sha,
                "The verified base installer files are unavailable.")
    bundle_name = "k1c_install_bundle"
    bundle_file = bundle_name + ".py"
    previous_bundle = sys.modules.get(bundle_name)
    sys.modules[bundle_name] = _verified_module(bundle_name, directory / bundle_file, sources[bundle_file])
    try:
        installer = _verified_module("k1c_stock_installer", directory / "install.py", sources["install.py"])
    finally:
        if previous_bundle is None:
            sys.modules.pop(bundle_name, None)
        else:
            sys.modules[bundle_name] = previous_bundle

    if not use_recovery:
        return installer
    read_state = installer.read_state

    def read_selected_state():
        state = read_state()
        legacy_record = "installer_version" not in state
        require((legacy_record and (version is None or state["phase"] == "rolled-back"))
                or (version is not None and state.get("installer_version") == version),
                "The installer recovery version changed. Run the command again.")
        return state

    installer.read_state = read_selected_state
    return installer


def confirm_stock(read):
    """Require two distinct positive answers before returning to stock."""
    first = read("Restore the original installation (verwaltete Runtime aufgeben)? [yes/ja/N] ")
    if first.strip().casefold() not in ("ja", "yes"):
        return False
    second = read("Type RESTORE STOCK to confirm / Zur Bestätigung eingeben: ")
    return second.strip() == STOCK_CONFIRMATION


class Maintenance:
    def __init__(self, installer, profiles=None):
        self.installer = installer
        self.catalog_cache = installer.RECOVERY / "automatic-profiles.json"
        self.profiles = self._recovery_profiles() if profiles is None else profiles
        self.directory = installer.RECOVERY / "maintenance"
        self.journal = self.directory / "transition.json"
        self.lock = installer.DATA / ".k1c-moonraker-install.lock"

    def _recovery_profiles(self):
        profiles = load_profiles()
        path = self.catalog_cache
        if not path.exists() and not path.is_symlink():
            return profiles
        require(path.is_file() and path.resolve() == path,
                "The saved automatic profile catalog path is unexpected.")
        metadata = path.stat()
        require(metadata.st_uid == 0 and not metadata.st_mode & 0o022,
                "The saved automatic profile catalog ownership or mode is unexpected.")
        cached = load_profiles(path)
        require(set(profiles).issubset(cached), "The saved catalog no longer includes the bundled recovery profiles.")
        return cached

    def reload_stable_profiles(self):
        """Accept additive profile data from the stable tool checkout, without executing its code."""
        i = self.installer
        require(TOOL_CHECKOUT.is_dir(), "The stable tool checkout is missing.")
        self._tool_checkout()
        args = ["git", "-C", TOOL_CHECKOUT]
        head = i.command([*args, "rev-parse", "HEAD"], "Tool catalog commit").decode("ascii").strip()
        require(COMMIT.fullmatch(head), "The stable tool commit is invalid.")
        tags = i.command([*args, "tag", "--points-at", head], "Tool catalog tags").decode("utf-8").splitlines()
        if not any(re.fullmatch(r"v(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)", tag) for tag in tags):
            return
        i.command([*args, "merge-base", "--is-ancestor", head, "refs/remotes/origin/main"],
                  "Tool catalog published branch check")
        object_id = head + ":k1c_maintenance/profiles.json"
        size = int(i.command([*args, "cat-file", "-s", object_id], "Tool catalog size").strip())
        require(0 < size <= 64 * 1024, "The stable tool catalog size is unexpected.")
        content = i.command([*args, "show", object_id], "Read stable tool catalog")
        require(len(content) == size, "The stable tool catalog changed while reading.")
        new_profiles = parse_profiles(content)
        # Older stable tags cannot remove profiles used by already recorded transitions.
        if set(self.profiles) < set(new_profiles):
            i.replace(self.catalog_cache, content)
            self.profiles = new_profiles

    def _base(self):
        i = self.installer
        i.installed_firmware()
        original_config = i.RECOVERY / i.CONFIG.name
        original_service = i.RECOVERY / i.SERVICE.name
        for path in (i.CONFIG, i.DATABASE, i.SERVICE, original_config, original_service, i.WORKER):
            require(path.is_file() and path.resolve() == path, "The device or recovery layout has unexpected files.")
        recovery = i.read_state()
        require(recovery["phase"] == "active" and i.LIVE.is_symlink() and i.LIVE.resolve() == i.VENV,
                "An active v0.1.0 managed runtime is required.")
        require(i.VENV.resolve() == i.VENV and i.REPO.resolve() == i.REPO,
                "The runtime or Git checkout is outside the expected path.")
        saved = i.RECOVERY / i.LIVE.name
        require(saved.resolve() == saved and (saved / "bin/python").is_file(),
                "The original Python environment is unavailable for recovery.")
        require(i.launcher_hook(original_service.read_bytes()) == i.SERVICE.read_bytes()
                and digest(i.WORKER.read_bytes()) in {LEGACY_HASHES["restart_moonraker.py"], WORKER_SHA},
                "The managed startup service or restart worker changed.")
        origin = i.git("config", "--get", "remote.origin.url").decode("utf-8").strip().casefold().rstrip("/")
        require(origin in (MOONRAKER_ORIGIN.casefold(), MOONRAKER_ORIGIN.casefold()[:-4]),
                "Moonraker does not use the supported official origin.")
        return original_config.read_bytes(), recovery

    def _checkout(self, recovery):
        i = self.installer
        source = i.git("rev-parse", "HEAD").decode("ascii").strip()
        branch = i.git("symbolic-ref", "HEAD").decode("ascii").strip()
        require(branch == recovery["branch"] and COMMIT.fullmatch(source),
                "The Moonraker checkout differs from the original profile.")
        return source

    def _base_commit(self, recovery):
        commit = recovery.get("base_commit", self.installer.TARGET)
        require(commit in (self.installer.TARGET, V41_BASE_COMMIT), "The recorded managed base is unsupported.")
        return commit

    def _local_files(self, target):
        i = self.installer
        status = i.git("status", "--porcelain=v1", "--untracked-files=all", "-z")
        rows = [row for row in status.split(b"\0") if row]
        require(all(row.startswith(b"?? ") for row in rows), "The Moonraker checkout has tracked changes.")
        tracked = set(i.git("ls-tree", "-r", "--name-only", "-z", target).split(b"\0")) - {b""}
        entries = {}
        for row in rows:
            relative = row[3:]
            require(relative not in tracked and not any(
                name.startswith(relative + b"/") or relative.startswith(name + b"/") for name in tracked
            ), "A local file conflicts with the target checkout.")
            path = i.REPO / os.fsdecode(relative)
            require(path.is_file(), "A local entry is not a regular file.")
            entries[os.fsdecode(relative)] = [os.readlink(path) if path.is_symlink() else None, i.sha(path)]
        return entries

    def _packages(self, requirements):
        i = self.installer
        pip = [i.VENV / "bin/python", "-I", "-B", "-m", "pip"]
        env = i.python_env()
        env["PIP_CONFIG_FILE"] = str(i.VENV / "pip.conf")
        require(i.command([*pip, "--version"], "pip version check", env=env).startswith(i.PIP_VERSION),
                "The installed pip version differs from the managed runtime.")
        try:
            i.command([*pip, "check"], "Package consistency check", timeout=70, env=env)
            with tempfile.TemporaryDirectory(prefix="k1c-target-requirements-") as directory:
                path = Path(directory) / "requirements.txt"
                path.write_bytes(requirements)
                report = i.command([*pip, "install", "--no-index", "--only-binary=:all:", "--dry-run",
                                    "--quiet", "--report", "-", "-r", path],
                                   "Offline target requirements check", timeout=120, env=env, cwd=i.REPO)
            if json.loads(report)["install"] == []:
                return
        except (i.InstallError, KeyError, ValueError):
            pass
        raise OfflineDependenciesError("The target does not have a verified offline package profile.")

    def _latest(self):
        git = self.installer.git
        url = git("ls-remote", "--get-url", MOONRAKER_ORIGIN).decode("ascii").strip()
        require(url == MOONRAKER_ORIGIN, "Git rewrites the official Moonraker URL.")
        output = git("-c", "http.sslVerify=true", "ls-remote", "--exit-code", MOONRAKER_ORIGIN, "refs/heads/master")
        match = re.fullmatch(rb"([0-9a-f]{40})\trefs/heads/master\n?", output)
        require(match, "The public Moonraker target could not be identified.")
        return match.group(1).decode("ascii")

    def _evaluate(self, source, target, fetch=False, official_tip=None, recorded_profile=None):
        i = self.installer
        require(COMMIT.fullmatch(target), "Use a full lowercase Moonraker commit hash.")
        if source == target:
            return "already_current", None, ()
        reviewed = any(p.target_commit == target for p in self.profiles)
        automatic = recorded_profile == AUTO_PROFILE or not reviewed
        if not automatic and not any(p.source_commit == source and p.target_commit == target for p in self.profiles):
            return "unsupported_transition", None, ("source_commit",)
        if automatic and recorded_profile != AUTO_PROFILE and target != (official_tip or self._latest()):
            return "waiting_for_profile", None, ("not_the_official_branch_tip",)
        try:
            i.git("cat-file", "-e", target + "^{commit}")
        except i.InstallError:
            if not fetch:
                return "target_not_local", None, ("target_commit",)
            i.command(["git", "-C", i.REPO, "fetch", "--no-tags", "--no-recurse-submodules",
                       MOONRAKER_ORIGIN, target], "Fetch the exact Moonraker target", timeout=100,
                      env=dict(os.environ, GIT_TERMINAL_PROMPT="0", GIT_ALLOW_PROTOCOL="https"))
        try:
            i.git("merge-base", "--is-ancestor", source, target)
            requested = i.git("show", target + ":" + REQUIREMENTS_PATH)
            system = i.git("show", target + ":" + SYSTEM_DEPENDENCIES_PATH)
        except i.InstallError:
            if not automatic:
                raise
            return "waiting_for_profile", None, ("unconfirmed_ancestry_or_manifests",)
        runtime = i.command([i.VENV / "bin/python", "-I", "-B", "-c",
                             "import platform;print(platform.python_implementation());print(platform.python_version())"],
                            "Runtime version check", env=i.python_env()).decode("ascii").splitlines()
        require(len(runtime) == 2, "Could not read the active runtime version.")
        current_requirements = i.git("show", source + ":" + REQUIREMENTS_PATH)
        current_system = i.git("show", source + ":" + SYSTEM_DEPENDENCIES_PATH)
        if automatic:
            if requested != current_requirements or system != current_system:
                return "waiting_for_profile", None, ("dependency_manifest_changed",)
            raw = i.git(*DOCUMENTATION_DIFF_ARGS, source, target, "--")
            comparison = classify_documentation_diff(raw)
            if not comparison.allowed:
                return "waiting_for_profile", None, (comparison.reason,)
            if not any(runtime == [p.runtime.implementation, p.runtime.version]
                       and digest(requested) == p.requirements.sha256
                       and digest(system) == p.system_dependencies.sha256 for p in self.profiles):
                return "waiting_for_profile", None, ("runtime_or_dependency_baseline",)
            self._local_files(target)
            self._packages(requested)
            return "supported", AUTO_PROFILE, ()
        decision = evaluate_transition(
            self.profiles, source_commit=source, target_commit=target, firmware_model="K1C",
            firmware_version="1.3.3.46", runtime_implementation=runtime[0], runtime_version=runtime[1],
            managed_runtime=i.LIVE.is_symlink() and i.LIVE.resolve() == i.VENV,
            source_requirements_sha256=digest(current_requirements),
            target_requirements_sha256=digest(requested),
            source_system_dependencies_sha256=digest(current_system),
            target_system_dependencies_sha256=digest(system),
        )
        if decision.status == "supported":
            self._local_files(target)
            self._packages(requested)
        return decision.status, decision.profile.id if decision.profile else None, decision.reasons

    def check(self, target):
        base, recovery = self._base()
        source = self._checkout(recovery)
        pin, tool = read_managed_config(base, self.installer.CONFIG.read_bytes())
        self._validate_pin(source, pin, self._record(recovery), recovery)
        official_tip = self._latest() if target is None else None
        if target is None:
            target = official_tip
        decision, profile, reasons = self._evaluate(source, target, official_tip=official_tip)
        return {"current": source, "target": target, "pin": pin, "tool_entry": tool, "decision": decision,
                "profile": profile, "reasons": list(reasons)}

    def _record(self, recovery=None):
        if not self.journal.exists():
            return None
        require(self.journal.is_file() and self.journal.resolve() == self.journal,
                "The maintenance record path is unexpected.")
        row = json.loads(self.journal.read_text(encoding="ascii"))
        self._validate_chain(row, recovery)
        return row

    def _validate_chain(self, row, recovery=None):
        used = set()
        child = None
        while row is not None:
            require(isinstance(row, dict) and row.get("phase") in ACTIVE_PHASES | {"rolled-back"} and
                    type(row.get("tool_entry")) is bool and type(row.get("previous_tool")) is bool and
                    isinstance(row.get("backup_id"), str) and re.fullmatch(r"[0-9]{16,20}", row["backup_id"]) and
                    all(isinstance(row.get(key), str) and COMMIT.fullmatch(row[key]) for key in ("source", "target")) and
                    row["source"] != row["target"] and isinstance(row.get("local_files"), dict),
                    "The maintenance record is invalid.")
            require(row["backup_id"] not in used, "Duplicate maintenance backup in the recovery chain.")
            require(row.get("profile") == AUTO_PROFILE or
                    any(p.source_commit == row["source"] and p.target_commit == row["target"]
                        and p.id == row.get("profile") for p in self.profiles),
                    "A recorded transition no longer matches a supported profile. Keep the recovery files.")
            if child is not None:
                require(row["phase"] == "complete" and row["target"] == child["source"],
                        "The maintenance recovery chain is discontinuous.")
            used.add(row["backup_id"])
            child, row = row, row.get("previous")
        require(child is not None, "The maintenance record is empty.")
        if recovery is not None:
            require(child["source"] == self._base_commit(recovery),
                    "The recovery chain does not reach the original managed commit.")

    def _save(self, record, phase):
        updated = dict(record, phase=phase)
        self.installer.replace(self.journal, json.dumps(updated, sort_keys=True).encode("ascii"))
        return updated

    def _backup(self, config, history):
        i = self.installer
        self.directory.mkdir(mode=0o700, exist_ok=True)
        require(self.directory.resolve() == self.directory, "Unexpected maintenance data path.")
        folder = self.directory / str(time.time_ns())
        folder.mkdir(mode=0o700)
        i.replace(folder / "before-moonraker.conf", config)
        path = folder / "before-moonraker.sqlite"
        with closing(sqlite3.connect(i.DATABASE.as_uri() + "?mode=ro", uri=True)) as source:
            with closing(sqlite3.connect(path)) as target:
                source.backup(target)
                require(target.execute("PRAGMA integrity_check").fetchall() == [("ok",)],
                        "The maintenance safety backup did not pass its integrity check.")
        require(i.history(path) == history, "The job history changed during backup.")
        return folder.name

    def _backup_config(self, record, base):
        path = self.directory / record["backup_id"] / "before-moonraker.conf"
        require(path.is_file() and path.resolve() == path, "The pre-migration configuration backup is missing.")
        expected = render_config(base, record["source"], record["previous_tool"])
        require(path.read_bytes() == expected, "The pre-migration configuration backup changed.")
        return expected

    def _tool_checkout(self):
        i = self.installer
        if not TOOL_CHECKOUT.exists():
            require(not TOOL_CHECKOUT.is_symlink(), "The tool checkout path is a link.")
            with tempfile.TemporaryDirectory(prefix="k1c-tool-clone-", dir=i.DATA) as directory:
                staged = Path(directory) / "source"
                i.command(["git", "-c", "core.hooksPath=/dev/null", "clone", "--single-branch",
                           "--branch", "main", TOOL_ORIGIN, staged],
                          "Clone the independent maintenance tool repository", timeout=110,
                          env=dict(os.environ, GIT_ALLOW_PROTOCOL="https", GIT_TERMINAL_PROMPT="0"))
                staged.rename(TOOL_CHECKOUT)
        require(TOOL_CHECKOUT.is_dir() and TOOL_CHECKOUT.resolve() == TOOL_CHECKOUT and
                (TOOL_CHECKOUT / ".git").is_dir() and not (TOOL_CHECKOUT / ".git").is_symlink(),
                "The tool checkout path is unexpected.")
        args = ["git", "-C", TOOL_CHECKOUT]
        require(i.command([*args, "config", "--get", "remote.origin.url"], "Tool origin").decode().strip()
                == TOOL_ORIGIN and i.command([*args, "symbolic-ref", "HEAD"], "Tool branch").decode().strip()
                == "refs/heads/main" and not i.command([*args, "status", "--porcelain"], "Tool checkout status"),
                "The independent tool checkout is not the expected clean repository.")

    def _loaded(self, pin, tool):
        config = self.installer.api("/server/config")["config"]
        require(config.get("update_manager moonraker", {}).get("pinned_commit") == pin,
                "The service has not loaded the expected exact pin.")
        require(("update_manager " + TOOL_NAME in config) == tool,
                "The expected update manager entry was not loaded.")

    def _validate_pin(self, source, pin, previous, recovery):
        require(previous is None or previous["phase"] in {"complete", "rolled-back"},
                "An earlier transition is pending. Finish or roll it back first.")
        expected = self._base_commit(recovery)
        if previous is not None:
            expected = previous["target"] if previous["phase"] == "complete" else previous["source"]
        require(pin == expected == source,
                "The running version and configuration differ from the recorded profile.")

    def prepare(self, target, tool_entry, *, announce=True):
        i = self.installer
        base, recovery = self._base()
        previous = self._record(recovery)
        source = self._checkout(recovery)
        before = i.CONFIG.read_bytes()
        pin, had_tool = read_managed_config(base, before)
        self._validate_pin(source, pin, previous, recovery)
        official_tip = self._latest() if target is None else None
        if target is None:
            target = official_tip
        if target != source:
            i.idle()
        decision, profile, reasons = self._evaluate(source, target, fetch=True, official_tip=official_tip)
        if decision == "already_current":
            if announce:
                print("The requested Moonraker commit is already running.")
            return False
        details = f" ({', '.join(reasons)})" if reasons else ""
        require(decision == "supported",
                f"Transition decision: {decision}{details}. Wait for a compatible tool profile. "
                "To leave the managed profile, run restore-stock in an interactive terminal.")
        tool_entry = tool_entry or had_tool
        if tool_entry:
            self._tool_checkout()
        i.idle()
        history = i.history()
        preceding = previous
        if previous is not None and previous["phase"] == "rolled-back":
            preceding = previous.get("previous")
        record = {"profile": profile, "source": source, "target": target, "previous_tool": had_tool,
                  "tool_entry": tool_entry, "local_files": self._local_files(target),
                  "backup_id": self._backup(before, history), "previous": preceding}
        with i.device_lock(i.RESTART_LOCK):
            i.idle()
            require(i.CONFIG.read_bytes() == before and i.history() == history and
                    self._checkout(recovery) == source and self._local_files(target) == record["local_files"],
                    "The configuration, checkout or job history changed during preparation.")
            record = self._save(record, "configuring")
            i.stop()
            i.replace(i.CONFIG, render_config(base, target, tool_entry), i.CONFIG)
            i.start(source, i.VENV / "bin/python")
            self._loaded(target, tool_entry)
            require(i.history() == history, "The job history changed during configuration reload.")
            self._save(record, "prepared")
        if announce:
            print("Prepared exact target " + target + ". Use the single Moonraker update and then run verify.")
        return True

    def configure_tool(self, enabled):
        i = self.installer
        base, recovery = self._base()
        source = self._checkout(recovery)
        before = i.CONFIG.read_bytes()
        pin, registered = read_managed_config(base, before)
        self._validate_pin(source, pin, self._record(recovery), recovery)
        if enabled:
            i.idle()
            self._tool_checkout()
        if registered == enabled:
            self._loaded(pin, enabled)
            return
        config = render_config(base, pin, enabled)
        with i.device_lock(i.RESTART_LOCK):
            i.idle()
            history = i.history()
            require(i.CONFIG.read_bytes() == before and self._checkout(recovery) == source,
                    "The configuration or Moonraker checkout changed during registration.")
            i.stop()
            try:
                i.replace(i.CONFIG, config, i.CONFIG)
                i.start(source, i.VENV / "bin/python")
                self._loaded(pin, enabled)
            except Exception:
                if i.process(strict=False):
                    i.idle(require_components=False)
                else:
                    i.offline_idle(base)
                require(i.CONFIG.read_bytes() in (before, config), "The configuration changed during registration.")
                i.stop()
                i.replace(i.CONFIG, before, i.CONFIG)
                i.start(source, i.VENV / "bin/python")
                raise
            require(i.history() == history, "The job history changed during registration.")
        if enabled:
            print("Independent tool entry registered. The Moonraker pin remains " + pin + ".")

    def _post(self, path, name, timeout):
        request = Request("http://127.0.0.1:7125" + path,
                          data=json.dumps({"name": name}).encode("ascii"),
                          headers={"Content-Type": "application/json"}, method="POST")
        with self.installer.API.open(request, timeout=timeout) as response:
            return json.load(response)["result"]

    def _refresh(self):
        until = time.monotonic() + 50
        while time.monotonic() < until:
            self.installer.idle()
            try:
                self._post("/machine/update/refresh", "moonraker", 45)
                return
            except HTTPError as error:
                if error.code != 503:
                    raise
                time.sleep(2)
        raise TransitionError("The named status refresh did not become available.")

    def _validate_active(self, base, record):
        i = self.installer
        self._backup_config(record, base)
        pin, tool = read_managed_config(base, i.CONFIG.read_bytes())
        require(pin == record["target"] and (record["phase"] == "complete" or tool == record["tool_entry"]),
                "The migration config changed during the transition.")
        self._loaded(pin, tool)
        require(self._local_files(record["target"]) == record["local_files"],
                "A local Moonraker file changed during the transition.")
        return tool

    def apply(self):
        i = self.installer
        base, recovery = self._base()
        record = self._record(recovery)
        require(record is not None and record["phase"] == "prepared", "Prepare an exact update first.")
        self._validate_active(base, record)
        require(self._checkout(recovery) == record["source"], "The running source changed. Use verify if already updated.")
        decision, profile, _ = self._evaluate(record["source"], record["target"], recorded_profile=record["profile"])
        require(decision == "supported" and profile == record["profile"],
                "The exact profile no longer passes preflight.")
        self._refresh()
        info, updater = i.idle()
        suffix = info["moonraker_version"].split("-g")[-1]
        require(len(suffix) >= 7 and record["source"].startswith(suffix) and
                updater["current_hash"] == record["source"] and updater["remote_hash"] == record["target"]
                and updater["is_valid"] and not updater["is_dirty"] and not updater.get("detached"),
                "The updater does not offer the exact verified clean transition.")
        self._validate_active(base, record)
        before = i.process()
        require(before is not None, "The active Moonraker process is missing.")
        history = i.history()
        self._save(record, "updating")
        try:
            response = self._post("/machine/update/upgrade", "moonraker", 145)
            print("Single-update response received." if response == "ok" else "Inspecting the single-update result.")
        except (URLError, TimeoutError, ConnectionError):
            print("The single-update connection ended. Checking the result without sending it again.")

        def restarted():
            process = i.process(strict=False)
            if process and process[:2] != before[:2]:
                current = i.api("/server/info")
                if current["klippy_connected"] and current["klippy_state"] == "ready":
                    return True
            return False

        i.wait_for(restarted, 110, "No verified restart. Use verify or rollback-managed before another update.")
        require(i.history() == history, "The job history changed during the single update.")
        self.verify()

    def verify(self, *, announce=True):
        i = self.installer
        base, recovery = self._base()
        record = self._record(recovery)
        require(record is not None and record["phase"] in {"prepared", "updating", "complete"},
                "There is no prepared maintenance update to verify.")
        registered = self._validate_active(base, record)
        require(self._checkout(recovery) == record["target"], "The prepared target is not running.")
        info, update = i.idle()
        process = i.process()
        suffix = info["moonraker_version"].split("-g")[-1]
        require(process and process[2].samefile(i.VENV / "bin/python") and len(suffix) >= 7
                and record["target"].startswith(suffix) and update["current_hash"] == record["target"]
                and set(recovery["components"]).issubset(info["components"]),
                "The target service, runtime or Klipper connection did not verify.")
        decision, profile, _ = self._evaluate(record["source"], record["target"], recorded_profile=record["profile"])
        require(decision == "supported" and profile == record["profile"],
                "The installed target no longer matches the profile.")
        if registered:
            require(TOOL_NAME in i.api("/machine/update/status")["version_info"],
                    "The independent tool updater did not appear in the update list.")
            if announce:
                print("Independent tool updater present: " + TOOL_NAME)
        self._save(record, "complete")
        if announce:
            print("Verified target " + record["target"] + " with ready Klipper and offline packages.")

    def rollback_managed(self, record=None, *, announce=True):
        i = self.installer
        base, recovery = self._base()
        if record is None:
            record = self._record(recovery)
        require(record is not None and record["phase"] in ACTIVE_PHASES, "No managed transition to roll back.")
        original = self._backup_config(record, base)
        with i.device_lock(i.RESTART_LOCK):
            if i.process(strict=False):
                i.idle(require_components=False)
            else:
                i.offline_idle(base)
            actual = i.CONFIG.read_bytes()
            pin, _ = read_managed_config(base, actual)
            require(actual == original or pin == record["target"],
                    "Configuration changed outside the managed profile. Backups retained.")
            head = self._checkout(recovery)
            require(head in (record["source"], record["target"]) and
                    self._local_files(record["source"]) == record["local_files"],
                    "Git or a local extension changed outside the transition. Backups retained.")
            history = i.history()
            self._save(record, "rolling-back")
            i.stop()
            if head != record["source"]:
                i.git("reset", "--keep", record["source"])
            i.replace(i.CONFIG, original, i.CONFIG)
            info = i.start(record["source"], i.VENV / "bin/python")
            self._loaded(record["source"], record["previous_tool"])
            require(self._checkout(recovery) == record["source"] and i.history() == history and
                    self._local_files(record["source"]) == record["local_files"] and
                    set(recovery["components"]).issubset(info["components"]),
                    "Managed rollback verification failed. Backups retained.")
            i.pip_probe()
            self._save(record, "rolled-back")
        if announce:
            print("Managed rollback verified at " + record["source"] + ". Current job history retained.")

    def restore_stock(self):
        i = self.installer
        stop_automatic(i)
        base, recovery = self._base()
        base_commit = self._base_commit(recovery)
        record = self._record(recovery)
        chain = []
        while record is not None:
            if record["phase"] in ACTIVE_PHASES:
                chain.append(record)
            record = record.get("previous")
        require(not chain or chain[-1]["source"] == base_commit,
                "The recovery chain does not reach the original managed commit.")
        for transition in chain:
            self._backup_config(transition, base)
            require(self._local_files(transition["source"]) == transition["local_files"],
                    "Local files changed after a recorded transition. Backups retained.")
        for transition in chain:
            self.rollback_managed(transition)
        pin, tool = read_managed_config(base, i.CONFIG.read_bytes())
        require(pin == self._checkout(recovery) == base_commit,
                "Restore the recorded managed base before returning to stock.")
        if tool:
            self.configure_tool(False)
        expected = i.config_pin(base) if base_commit == i.TARGET else render_config(base, base_commit)
        require(i.CONFIG.read_bytes() == expected, "The managed section could not be removed safely.")
        i.rollback(recovery)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("check", "register-tool", "prepare", "update", "apply", "verify",
                                           "rollback-managed", "restore-stock"))
    parser.add_argument("--target", help="Exact Moonraker commit for check, prepare or update")
    parser.add_argument("--tool-entry", action="store_true", help="Prepare the independent tool update entry")
    args = parser.parse_args(argv)
    if args.target and args.action not in {"check", "prepare", "update"}:
        parser.error("--target applies only to check, prepare or update.")
    if args.tool_entry and args.action not in {"prepare", "update"}:
        parser.error("--tool-entry applies only to prepare or update.")
    os.environ["GIT_NO_REPLACE_OBJECTS"] = "1"
    os.environ.pop("GIT_SSL_NO_VERIFY", None)
    installer = load_installer()
    tool = Maintenance(installer)
    try:
        if args.action == "check":
            report = tool.check(args.target)
            print(json.dumps(report, indent=2))
            return 0 if report["decision"] in {"supported", "already_current"} else 3
        if args.action == "restore-stock":
            require(sys.stdin.isatty() and sys.stdout.isatty(), "Stock recovery requires an interactive terminal.")
            if not confirm_stock(input):
                print("Stock recovery cancelled. The managed profile is retained.")
                return 3
        with installer.device_lock(tool.lock):
            if args.action in {"prepare", "update"}:
                prepared = tool.prepare(args.target, args.tool_entry)
                if prepared and args.action == "update":
                    tool.apply()
            elif args.action == "register-tool":
                tool.configure_tool(True)
            else:
                actions = {"apply": tool.apply, "verify": tool.verify,
                           "rollback-managed": tool.rollback_managed, "restore-stock": tool.restore_stock}
                actions[args.action]()
        return 0
    except installer.InstallError as error:
        raise TransitionError(str(error)) from None


def run():
    os.umask(0o077)
    try:
        return main()
    except (ValueError, OSError, KeyError) as error:
        print(f"Stopped: {error}", file=sys.stderr)
        return 1
    except EOFError:
        print("Stock recovery cancelled. The managed profile is retained.", file=sys.stderr)
        return 3


if __name__ == "__main__":
    sys.exit(run())
