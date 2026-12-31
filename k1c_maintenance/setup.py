"""Check or set up one supported K1C Moonraker installation."""

import argparse
from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import sys
import tarfile
from typing import Optional

from .deployment import stop_automatic
from .diagnose import diagnose
from .managed_config import read_managed_config, render_config
from .transition import MOONRAKER_ORIGIN, Maintenance, OfflineDependenciesError, TransitionError, digest, require


_ERRORS = (OSError, ValueError, KeyError, tarfile.TarError, sqlite3.Error)
_GUI_ACTION = "Use only the Moonraker update in Mainsail or Fluidd, then run the maintenance verify command."
_PENDING_ACTION = "Leave the update button untouched. Inspect the maintenance record and use verify or rollback-managed."


@dataclass(frozen=True)
class DeviceState:
    kind: str
    current: str
    pin: Optional[str] = None
    tool_entry: bool = False
    base: bytes = b""
    recovery: Optional[dict] = None
    transition: Optional[dict] = None
    initial: Optional[dict] = None

    def report(self, status=None, **details):
        return {
            "status": status or self.kind,
            "current": self.current,
            "pin": self.pin,
            "tool_entry": self.tool_entry,
            "gui_ready": False,
            **details,
        }


class Setup:
    """Orchestrate the verified legacy installer and the maintenance entry points."""

    def __init__(self, installer, provision, bundle, profiles=None, deployment=None):
        self.installer = installer
        self.provision = provision
        self.bundle = Path(bundle)
        self.initial_sources = getattr(installer, "INITIAL_SOURCES", (installer.OLD,))
        self.direct_sources = getattr(installer, "DIRECT_SOURCES", ())
        self.maintenance = Maintenance(installer, profiles)
        self.deployment = deployment
        self.initial_journal = self.maintenance.directory / "initial-upgrade.json"
        self.errors = (*_ERRORS, installer.InstallError)

    def verify_bundle(self):
        """Verify the offline assets using the installer module's own profile."""
        _, runtime_bytes, wheel_bytes = self.installer.verify_bundle(self.bundle)
        return {"status": "bundle_verified", "unpacked_bytes": runtime_bytes + wheel_bytes}

    def _initial_record(self, recovery):
        path = self.initial_journal
        if not path.exists() and not path.is_symlink():
            return None
        require(path.is_file() and path.resolve() == path, "The initial update record path is unexpected.")
        row = json.loads(path.read_text(encoding="ascii"))
        i = self.installer
        require(
            isinstance(row, dict)
            and set(row) == {"source", "target", "phase", "config", "history", "local_files", "backup_id", "pid"}
            and row["source"] in self.initial_sources
            and (row["source"], row["target"]) == (recovery["commit"], i.TARGET)
            and recovery.get("base_commit", i.TARGET) == i.TARGET
            and row["phase"] in ("requested", "complete")
            and all(isinstance(row[name], str) and re.fullmatch(r"[a-f0-9]{64}", row[name])
                    for name in ("config", "history"))
            and isinstance(row["backup_id"], str) and re.fullmatch(r"[0-9]{16,20}", row["backup_id"])
            and isinstance(row["local_files"], dict)
            and isinstance(row["pid"], list) and len(row["pid"]) == 2
            and type(row["pid"][0]) is int and row["pid"][0] > 1
            and isinstance(row["pid"][1], str) and row["pid"][1].isdecimal(),
            "The initial update record is invalid. Keep the recovery files.",
        )
        return row

    def _running(self, state, info):
        i = self.installer
        process = i.process()
        suffix = info["moonraker_version"].split("-g")[-1]
        require(
            process and process[2].samefile(i.VENV / "bin/python")
            and len(suffix) >= 7 and state.current.startswith(suffix)
            and info["klippy_connected"] is True and info["klippy_state"] == "ready"
            and not info["failed_components"]
            and set(state.recovery["components"]).issubset(info["components"]),
            "The expected managed Moonraker process and Klipper are not ready.",
        )
        self.maintenance._loaded(state.pin, state.tool_entry)
        return process

    def _idle_status(self, state, target=None):
        i = self.installer
        info, updater = i.idle()
        process = self._running(state, info)
        require(
            self.maintenance._checkout(state.recovery) == state.current
            and updater["current_hash"] == state.current
            and updater["is_valid"] is True and updater["is_dirty"] is False
            and updater.get("detached", False) is False,
            "The Moonraker updater does not match the clean running checkout.",
        )
        if target is not None:
            require(updater["remote_hash"] == target,
                    "The updater does not offer the exact pinned Moonraker target.")
        return process

    def _fetch_environment(self):
        return dict(self.installer.python_env(), GIT_TERMINAL_PROMPT="0", GIT_ALLOW_PROTOCOL="https",
                    GIT_NO_REPLACE_OBJECTS="1")

    def _official_fetch_url(self):
        i = self.installer
        url = i.command(["git", "-C", i.REPO, "ls-remote", "--get-url", MOONRAKER_ORIGIN],
                        "Official Moonraker URL check", env=self._fetch_environment())
        require(url.decode("ascii").strip() == MOONRAKER_ORIGIN,
                "Git rewrites the official Moonraker URL.")

    def _stock_target(self, source):
        i = self.installer
        return i.DIRECT_TARGET if source in self.direct_sources else i.TARGET

    def _stock_without_target(self, source, target):
        """Check the stock source while its exact target object is missing."""
        i = self.installer
        i.installed_firmware()
        if i.BASE.exists():
            require(i.read_state()["phase"] == "rolled-back"
                    and {path.name for path in i.BASE.iterdir()} == {i.RECOVERY.name},
                    "A runtime or recovery already exists. See status.")
        require(i.LIVE.is_dir() and i.LIVE.resolve() == i.LIVE
                and all(path.is_file() and path.resolve() == path for path in (i.CONFIG, i.DATABASE, i.SERVICE)),
                "The stock Guilouz environment, config or database layout is unsupported.")
        process = i.process()
        require(process and process[2].samefile(i.LIVE / "bin/python"),
                "The running service does not use the stock venv.")
        origin = i.git("config", "--get", "remote.origin.url").decode("utf-8").strip().casefold().rstrip("/")
        require(origin in (MOONRAKER_ORIGIN.casefold(), MOONRAKER_ORIGIN.casefold()[:-4]),
                "Moonraker does not use the supported official origin.")
        self._official_fetch_url()
        require(i.git("symbolic-ref", "HEAD").startswith(b"refs/heads/")
                and not i.git("status", "--porcelain=v1", "--untracked-files=no", "-z"),
                "The initial checkout has changed from the supported stock profile.")
        if source in self.direct_sources:
            i.verify_source(source)
            i.migration_history(i.DATABASE)
        else:
            require(digest(i.git("show", source + ":" + i.BUILTIN_REQUIREMENTS)) == i.REQUIREMENTS_SHA,
                    "The initial checkout requirements have changed from the supported stock profile.")
        info, updater = i.idle()
        suffix = info["moonraker_version"].split("-g")[-1]
        require(len(suffix) >= 7 and source.startswith(suffix) and updater["current_hash"] == source
                and updater["is_valid"] is True and updater["is_dirty"] is False
                and updater.get("detached", False) is False,
                "The stock updater does not match the clean running checkout.")
        machine = i.api("/server/config")["config"]["machine"]
        require(machine.get("provider") == "supervisord_cli", "The configured supervisor shim is unsupported.")
        i.launcher_hook(i.SERVICE.read_bytes())
        config = i.base_config(i.CONFIG.read_bytes())
        render_config(config, target, register_tool=True)
        return DeviceState("target_fetch_required", source)

    def _stock(self):
        i = self.installer
        try:
            details, config, _, _ = i.stock_preflight()
        except i.InstallError as error:
            try:
                source = i.git("rev-parse", "HEAD").decode("ascii").strip()
            except i.InstallError:
                raise error from None
            if source not in (*self.initial_sources, *self.direct_sources):
                raise error
            target = self._stock_target(source)
            try:
                i.git("cat-file", "-e", target + "^{commit}")
            except i.InstallError:
                return self._stock_without_target(source, target)
            raise error
        render_config(config, self._stock_target(details["commit"]), register_tool=True)
        return DeviceState("stock", details["commit"])

    def _fetch_initial_target(self, source):
        i = self.installer
        target = self._stock_target(source)
        self._official_fetch_url()
        i.command(["git", "-C", i.REPO, "-c", "http.sslVerify=true",
                   "-c", "http." + MOONRAKER_ORIGIN + ".sslVerify=true",
                   "-c", "http.followRedirects=false", "-c", "credential.helper=",
                   "fetch", "--no-tags", "--no-recurse-submodules", MOONRAKER_ORIGIN, target],
                  "Fetch the exact initial Moonraker commit", timeout=100, env=self._fetch_environment())
        state = self._stock()
        require(state.kind == "stock" and state.current == source,
                "The source checkout or pinned initial target changed during fetch.")
        return state

    def _snapshot(self):
        i = self.installer
        m = self.maintenance
        require(not i.BASE.is_symlink(), "The managed runtime directory is an unexpected link.")
        phase = i.read_state()["phase"] if i.BASE.exists() else None
        if phase in (None, "rolled-back"):
            return self._stock()
        require(phase == "active", "Finish the earlier legacy installation or recovery before setup.")

        base, recovery = m._base()
        source = m._checkout(recovery)
        pin, tool = read_managed_config(base, i.CONFIG.read_bytes())
        record = m._record(recovery)
        initial = self._initial_record(recovery)
        kind = "managed"
        if source in self.initial_sources:
            require(record is None, "A later maintenance journal is incompatible with a pre-v39 base.")
            require(source == recovery["commit"] and pin == i.TARGET and not tool
                    and (initial is None or initial["phase"] == "requested"),
                    "The managed checkout requires the original v39 pin and recovery layout.")
            checkout = self._initial_checkout(source)
            require(checkout == (source, recovery["branch"]),
                    "The initial Moonraker checkout or dependencies differ from the legacy profile.")
            kind = "initial_pending" if initial else "initial"
        elif initial and initial["phase"] == "requested":
            require(source == pin == i.TARGET and record is None and not tool,
                    "Resolve the initial update before proceeding with maintenance.")
            kind = "initial_verify"
        elif record is not None and record["phase"] not in ("complete", "rolled-back"):
            if record["phase"] in ("prepared", "updating") and source == record["target"]:
                kind = "verify_pending"
            elif record["phase"] == "prepared" and source == record["source"]:
                kind = "prepared"
            else:
                kind = "transition_pending"
        else:
            m._validate_pin(source, pin, record, recovery)

        state = DeviceState(kind, source, pin, tool, base, recovery, record, initial)
        if kind in ("prepared", "verify_pending"):
            m._validate_active(base, record)
        if kind not in ("initial_pending", "transition_pending"):
            self._running(state, i.ready())
        return state

    def check(self):
        """Inspect the installed base and the local offline assets, without a remote lookup."""
        self.installer.installed_firmware()
        state = self._snapshot()
        if state.kind in ("stock", "target_fetch_required"):
            assets = self.verify_bundle()
            if state.current in self.direct_sources:
                target = self._stock_target(state.current)
                if state.current == target:
                    return state.report(target=target, unpacked_bytes=assets["unpacked_bytes"],
                                        strategy="adopt_v41",
                                        next_action="Run setup install to start v41 with the managed runtime and keep the stock recovery.")
                action = ("Run setup install online to fetch and verify v41 before migrating."
                          if state.kind == "target_fetch_required" else
                          "Run setup install to start v41 with the managed runtime and keep the stock recovery.")
                return state.report(target=target, unpacked_bytes=assets["unpacked_bytes"],
                                    strategy="direct_to_v41", next_action=action)
            if state.kind == "target_fetch_required":
                return state.report(target=self.installer.TARGET, unpacked_bytes=assets["unpacked_bytes"],
                                    next_action="Run setup install online to fetch and verify the exact v39 commit.")
            return state.report(unpacked_bytes=assets["unpacked_bytes"],
                                next_action="Run setup install to establish the managed runtime.")
        if state.kind == "initial_pending":
            return state.report(next_action="Inspect the outstanding v39 update. Setup will not send it again.")
        if state.kind == "transition_pending":
            return state.report(next_action=_PENDING_ACTION)
        if state.kind in ("prepared", "verify_pending", "initial_verify"):
            return state.report(target=state.pin, next_action="Run setup install to verify the existing transition.")
        return state.report(next_action="Run setup install to finish registration and check the next target.")

    def _save_initial(self, record, phase):
        path = self.initial_journal
        require(not path.is_symlink() and path.parent.resolve() == path.parent,
                "The initial update record directory is unexpected.")
        self.installer.replace(path, json.dumps(dict(record, phase=phase), sort_keys=True).encode("ascii"))

    def _local_snapshot(self):
        # Match the arrays produced when legacy's path tuples enter the journal.
        return {name: list(value) for name, value in self.installer.local_files().items()}

    def _initial_checkout(self, source):
        i = self.installer
        if source in self.direct_sources:
            return i.upstream(i.TARGET)
        return i.upstream()

    def _complete_initial(self, state):
        i = self.installer
        m = self.maintenance
        journal = state.initial
        require(state.kind == "initial_verify" and journal is not None,
                "The exact v39 result has not been verified.")
        original = m.directory / journal["backup_id"] / "before-moonraker.conf"
        require(original.is_file() and original.resolve() == original,
                "The initial update configuration backup is missing.")
        expected = render_config(state.base, i.TARGET)
        require(digest(expected) == journal["config"] and original.read_bytes() == expected
                and i.CONFIG.read_bytes() == expected,
                "The configuration changed during the initial update.")
        process = self._idle_status(state)
        require(list(process[:2]) != journal["pid"]
                and self._local_snapshot() == journal["local_files"] and i.history() == journal["history"],
                "The initial update did not preserve the expected restart, local files or print history.")
        require(self._initial_checkout(i.TARGET) == (i.TARGET, state.recovery["branch"]),
                "The initial Moonraker update finished on an unexpected checkout.")
        i.pip_probe()
        self._save_initial(journal, "complete")
        return self._snapshot()

    def _finish_initial(self, state):
        i = self.installer
        m = self.maintenance
        require(state.kind == "initial" and state.initial is None, "There is already an initial update request.")
        before = self._idle_status(state)
        config = i.CONFIG.read_bytes()
        history = i.history()
        local_files = self._local_snapshot()
        i.pip_probe()
        m._refresh()
        backup = m._backup(config, history)
        require(self._idle_status(state, target=i.TARGET)[:2] == before[:2]
                and i.CONFIG.read_bytes() == config and i.history() == history
                and self._local_snapshot() == local_files
                and self._initial_checkout(state.current) == (state.current, state.recovery["branch"]),
                "The initial update checks changed before the request.")
        journal = {
            "source": state.current, "target": i.TARGET, "config": digest(config), "history": history,
            "local_files": local_files, "backup_id": backup, "pid": list(before[:2]),
        }
        self._save_initial(journal, "requested")
        try:
            m._post("/machine/update/upgrade", "moonraker", 145)
        except self.errors:
            print("The initial update response was interrupted. Checking the result without sending it again.")

        def reached_target():
            process = i.process(strict=False)
            if not process or process[:2] == before[:2] or m._checkout(state.recovery) != i.TARGET:
                return False
            info = i.api("/server/info")
            suffix = info["moonraker_version"].split("-g")[-1]
            return (info["klippy_connected"] is True and info["klippy_state"] == "ready"
                    and len(suffix) >= 7 and i.TARGET.startswith(suffix))

        i.wait_for(reached_target, 110, "The v39 update is unresolved. Run setup check before taking another action.")
        return self._complete_initial(self._snapshot())

    def _waiting(self, state, status, reason, **details):
        return state.report(status, reason=reason,
                            next_action="Keep the current Moonraker pin and rerun setup after resolving the prerequisite.",
                            **details)

    def _gui(self, state, *, own_preparation=False):
        m = self.maintenance
        try:
            m._refresh()
            current = self._snapshot()
            require(current.kind == "prepared" and current == state,
                    "The prepared transition changed during the named refresh.")
            if not own_preparation:
                decision, profile, _ = m._evaluate(
                    state.current, state.pin, recorded_profile=state.transition["profile"],
                )
                require(decision == "supported" and profile == state.transition["profile"],
                        "The existing exact transition no longer passes preflight.")
            self._idle_status(current, target=state.pin)
        except self.errors:
            if own_preparation:
                try:
                    same = self._snapshot()
                    require(same.kind == "prepared" and same == state,
                            "The prepared transition changed. Keep its recovery files.")
                    self._idle_status(same)
                    m.rollback_managed(announce=False)
                    return self._waiting(self._snapshot(), "waiting", "gui_offer_not_verified")
                except self.errors:
                    pass
            return state.report("transition_pending", target=state.pin, reason="gui_offer_not_verified",
                                next_action=_PENDING_ACTION)
        return current.report("prepared", target=current.pin, gui_ready=True, next_action=_GUI_ACTION)

    def _stage_next(self, state):
        m = self.maintenance
        try:
            target = m._latest()
            decision, _, reasons = m._evaluate(state.current, target, fetch=True, official_tip=target)
        except OfflineDependenciesError:
            return self._waiting(state, "waiting", "offline_dependencies_unavailable", target=target)
        except self.errors:
            return self._waiting(state, "waiting", "upstream_preflight_unavailable")
        if decision == "already_current":
            return state.report("already_current", target=target,
                                next_action="Use the independent tool update entry for future checked profiles.")
        if decision != "supported":
            return self._waiting(state, decision, "target_not_supported", target=target, reasons=list(reasons))
        try:
            require(m.prepare(target, tool_entry=True, announce=False), "The exact transition was not prepared.")
            prepared = self._snapshot()
            require(prepared.kind == "prepared" and prepared.current == state.current and prepared.pin == target,
                    "The prepared state differs from the checked transition.")
        except self.errors:
            try:
                unchanged = self._snapshot()
                if unchanged == state:
                    return self._waiting(state, "waiting", "preparation_failed", target=target)
            except self.errors:
                pass
            return state.report("transition_pending", pin=None, target=target, reason="preparation_unresolved",
                                next_action=_PENDING_ACTION)
        return self._gui(prepared, own_preparation=True)

    def _enable_automatic(self, state):
        require(self.deployment is not None, "The automatic offer service is unavailable.")
        require(state.kind in {"managed", "prepared"} and state.tool_entry,
                "Automatic offers require the managed base and its separate tool entry.")
        self._idle_status(state)
        self.deployment.install_worker()
        self.deployment.enable()
        return state.report("automatic_enabled", next_action="The next compatible Moonraker offer will appear in the update manager.")

    def enable_auto(self):
        i = self.installer
        i.installed_firmware()
        with i.device_lock(self.maintenance.lock):
            return self._enable_automatic(self._snapshot())

    def disable_auto(self):
        i = self.installer
        m = self.maintenance
        i.installed_firmware()
        stop_automatic(i)
        with i.device_lock(m.lock):
            try:
                state = self._snapshot()
            except self.errors:
                return {"status": "automatic_disabled_pending", "gui_ready": False,
                        "reason": "state_unavailable", "next_action": _PENDING_ACTION}
            if state.kind == "prepared":
                try:
                    self._idle_status(state)
                    m.rollback_managed(announce=False)
                    return self._snapshot().report("automatic_disabled")
                except self.errors:
                    return state.report("automatic_disabled_pending", next_action=_PENDING_ACTION)
            if state.kind in {"verify_pending", "transition_pending", "initial_pending"}:
                return state.report("automatic_disabled_pending", next_action=_PENDING_ACTION)
            return state.report("automatic_disabled")

    def offer(self):
        """Check and prepare an offer on an opted-in managed device. Never apply it."""
        i = self.installer
        m = self.maintenance
        i.installed_firmware()
        require(self.deployment is not None, "The automatic offer service is unavailable.")
        with i.device_lock(m.lock):
            self.deployment.require_ready()
            state = self._snapshot()
            if state.kind not in {"managed", "prepared", "verify_pending"} or not state.tool_entry:
                return state.report("waiting", reason="managed_tool_or_recovery_required")
            try:
                self._idle_status(state)
            except self.errors:
                return state.report("waiting", reason="device_busy_or_not_ready")
            if state.kind == "verify_pending":
                try:
                    m.verify(announce=False)
                except self.errors:
                    return state.report("transition_pending", reason="verification_failed", next_action=_PENDING_ACTION)
                return self._snapshot().report("verified", target=state.current)
            if state.kind == "prepared":
                # Keep the offer fixed while waiting for the user's click.
                try:
                    self._idle_status(state, target=state.pin)
                except self.errors:
                    return self._gui(state)
                return state.report("prepared", target=state.pin, gui_ready=True, next_action=_GUI_ACTION)
            if shutil.disk_usage(i.DATA).free < i.MIN_RESERVE + i.DATABASE.stat().st_size:
                return state.report("waiting", reason="insufficient_recovery_space")
            try:
                m.reload_stable_profiles()
            except self.errors:
                return state.report("waiting", reason="tool_catalog_unavailable")
            return self._stage_next(state)

    def install(self, *, enable_auto=False):
        """Install the base as necessary and offer one exact eligible GUI update."""
        i = self.installer
        m = self.maintenance
        i.installed_firmware()
        with i.device_lock(m.lock):
            state = self._snapshot()
            if state.kind == "initial_pending":
                return state.report(next_action="Inspect the outstanding v39 update. Setup will not send it again.")
            if state.kind == "transition_pending":
                return state.report(next_action=_PENDING_ACTION)
            if state.kind in ("stock", "target_fetch_required"):
                self.verify_bundle()
                if state.kind == "target_fetch_required":
                    state = self._fetch_initial_target(state.current)
            else:
                self._idle_status(state)
            self.provision()
            if state.kind == "stock":
                i.install(self.bundle)
                state = self._snapshot()
            if self.deployment is not None and (not enable_auto or state.kind in {"initial", "initial_verify"}):
                self.deployment.install_worker()
            if state.kind == "initial":
                state = self._finish_initial(state)
            if state.kind == "initial_verify":
                state = self._complete_initial(state)
            if state.kind == "verify_pending":
                m.verify()
                state = self._snapshot()
            if state.kind == "prepared":
                if enable_auto:
                    return self._enable_automatic(state)
                return self._gui(state)
            require(state.kind == "managed", "Resolve the recorded transition before proceeding with setup.")
            self._idle_status(state)
            i.pip_probe()
            if not state.tool_entry:
                try:
                    m.configure_tool(True)
                except self.errors:
                    observed = self._snapshot()
                    require(observed.kind == "managed" and observed.current == state.current and observed.pin == state.pin,
                            "Registration changed the checked Moonraker profile. Inspect the active configuration.")
                    return self._waiting(observed, "registration_pending", "tool_registration_unavailable")
                registered = self._snapshot()
                require(registered.kind == "managed" and registered.current == state.current
                        and registered.pin == state.pin and registered.tool_entry,
                        "The tool entry or the existing Moonraker pin could not be verified.")
                state = registered
            if enable_auto:
                return self._enable_automatic(state)
            return self._stage_next(state)


def arguments(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("verify-bundle", "diagnose", "check", "install",
                                          "enable-auto", "disable-auto", "offer"))
    parser.add_argument("--enable-auto", action="store_true", help="Enable automatic offers during install.")
    parser.add_argument("--bundle", type=Path)
    args = parser.parse_args(argv)
    if args.enable_auto and args.action != "install":
        parser.error("--enable-auto is only supported with install.")
    if args.bundle is not None and args.action == "diagnose":
        parser.error("diagnose does not use a bundle directory.")
    return args


def run(installer, provision, argv=None, *, deployment=None):
    """Run the unified local command with the launcher's verified installer."""
    args = argv if isinstance(argv, argparse.Namespace) else arguments(argv)
    os.umask(0o077)
    os.environ["GIT_NO_REPLACE_OBJECTS"] = "1"
    try:
        if args.action == "diagnose":
            print(json.dumps(diagnose(installer), indent=2))
            return 0
        bundle = args.bundle or Path(installer.__file__).resolve().parents[1] / "bundle"
        setup = Setup(installer, provision, bundle, deployment=deployment)
        actions = {"verify-bundle": setup.verify_bundle, "check": setup.check,
                   "install": lambda: setup.install(enable_auto=args.enable_auto),
                   "enable-auto": setup.enable_auto, "disable-auto": setup.disable_auto, "offer": setup.offer}
        result = actions[args.action]()
        if deployment is not None and args.action == "check":
            result["automatic_offer"] = deployment.status()
        print(json.dumps(result, indent=2))
        return 3 if result["status"] in {"initial_pending", "transition_pending", "automatic_disabled_pending"} else 0
    except (TransitionError, installer.InstallError) as error:
        print(f"Stopped: {error}", file=sys.stderr)
        return 1
    except _ERRORS:
        print("Stopped: a local setup file, device check or recovery record could not be verified.", file=sys.stderr)
        return 1
