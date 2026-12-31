from contextlib import nullcontext
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import MagicMock, Mock, call, patch

from k1c_maintenance.managed_config import render_config
from k1c_maintenance.setup import DeviceState, Setup, run
from k1c_maintenance.transition import MOONRAKER_ORIGIN, OfflineDependenciesError, TransitionError, digest


V31 = "e0942594efb1c141ba2ff004257f5833aae21e28"
V35 = "43264ce144209740d7e6c6968f52f42cfacd74e6"
V39 = "44c800f5b01becb9d98e45ce5defc83baa16139f"
V41 = "c390c46f04149ca5960b5bc40f4576573e1b0e66"
UNKNOWN = "d" * 40
BASE = b"[server]\nport: 7125\n"
BRANCH = "refs/heads/master"
RECOVERY = {"phase": "active", "branch": BRANCH, "components": ["machine"], "commit": V35}
HISTORY = "a" * 64


class FixtureInstallError(Exception):
    pass


class UnifiedSetupTests(unittest.TestCase):
    def setUp(self):
        root = Path("fixture")
        self.installer = Mock(
            DATA=root, RECOVERY=root / "recovery", VENV=root / "managed-venv",
            OLD=V35, INITIAL_SOURCES=(V31, V35), DIRECT_SOURCES=dict.fromkeys((V31, V35, V39, V41)),
            TARGET=V39, DIRECT_TARGET=V41, InstallError=FixtureInstallError,
        )
        self.installer.__file__ = str(root / "tools/install.py")
        self.installer.BASE.is_symlink.return_value = False
        self.installer.BASE.exists.return_value = False
        self.installer.stock_preflight.return_value = ({"commit": V35}, BASE, b"", b"")
        self.installer.verify_bundle.return_value = ({}, 32, 16)
        self.installer.device_lock.return_value = nullcontext()
        self.provision = Mock()
        self.setup = Setup(self.installer, self.provision, root / "bundle")
        self.m = self.setup.maintenance

    def test_check_reports_unsupported_device_before_inspecting_its_checkout(self):
        self.installer.installed_firmware.side_effect = FixtureInstallError("Unsupported firmware.")
        with self.assertRaisesRegex(FixtureInstallError, "Unsupported firmware"):
            self.setup.check()
        self.installer.git.assert_not_called()
        self.provision.assert_not_called()

    def test_missing_checkout_keeps_the_original_stock_preflight_error(self):
        self.installer.stock_preflight.side_effect = FixtureInstallError("Unsupported stock environment.")
        self.installer.git.side_effect = FixtureInstallError("No checkout.")
        with self.assertRaisesRegex(FixtureInstallError, "Unsupported stock environment"):
            self.setup.check()
        self.provision.assert_not_called()

    def state(self, kind, current=V39, pin=V39, tool=True, **details):
        return DeviceState(kind, current, pin, tool, BASE, RECOVERY, **details)

    def prepared(self):
        return self.state("prepared", pin=V41, transition={
            "phase": "prepared", "source": V39, "target": V41, "profile": "fixture",
        })

    def automatic_offer_fixture(self, state):
        self.setup.deployment = Mock()
        self.setup._snapshot = Mock(return_value=state)
        self.setup._idle_status = Mock()
        self.setup._stage_next = Mock(return_value=state.report("prepared", target=V41, gui_ready=True))
        self.m.reload_stable_profiles = Mock()
        self.m.apply = Mock()
        self.m.verify = Mock()

    def test_automatic_offer_checks_the_managed_target_without_install_or_apply(self):
        state = self.state("managed")
        self.automatic_offer_fixture(state)
        self.installer.MIN_RESERVE = 100
        self.installer.DATABASE.stat.return_value.st_size = 100
        with patch("k1c_maintenance.setup.shutil.disk_usage", return_value=Mock(free=1000)):
            self.assertTrue(self.setup.offer()["gui_ready"])
        self.setup.deployment.require_ready.assert_called_once_with()
        self.m.reload_stable_profiles.assert_called_once_with()
        self.setup._stage_next.assert_called_once_with(state)
        self.installer.install.assert_not_called()
        self.m.apply.assert_not_called()
        self.provision.assert_not_called()

    def test_automatic_offer_does_not_prepare_while_the_printer_is_busy(self):
        self.automatic_offer_fixture(self.state("managed"))
        self.setup._idle_status.side_effect = FixtureInstallError("printer busy")
        self.assertEqual(self.setup.offer()["reason"], "device_busy_or_not_ready")
        self.setup._stage_next.assert_not_called()
        self.m.reload_stable_profiles.assert_not_called()

    def test_automatic_offer_keeps_existing_pin_and_does_not_restage(self):
        self.automatic_offer_fixture(self.prepared())
        self.assertEqual(self.setup.offer()["target"], V41)
        self.setup._stage_next.assert_not_called()
        self.m.apply.assert_not_called()

    def test_automatic_offer_verifies_a_user_update_before_considering_another(self):
        landed = self.state("verify_pending", current=V41, pin=V41)
        verified = self.state("managed", current=V41, pin=V41)
        self.automatic_offer_fixture(landed)
        self.setup._snapshot.side_effect = [landed, verified]
        self.assertEqual(self.setup.offer()["status"], "verified")
        self.m.verify.assert_called_once_with(announce=False)
        self.setup._stage_next.assert_not_called()
        self.m.apply.assert_not_called()

    def test_unavailable_offline_dependency_keeps_the_current_pin(self):
        state = self.state("managed")
        self.m._latest = Mock(return_value=V41)
        self.m._evaluate = Mock(side_effect=OfflineDependenciesError("Unsafe wheelhouse."))
        self.m.prepare = Mock()
        report = self.setup._stage_next(state)
        self.assertEqual(report["reason"], "offline_dependencies_unavailable")
        self.assertEqual(report["pin"], V39)
        self.assertFalse(report["gui_ready"])
        self.m.prepare.assert_not_called()

    def normal_process(self, current, remote):
        executable = Mock()
        executable.samefile.return_value = True
        self.installer.process.return_value = (123, "700", executable)
        self.installer.idle.return_value = ({
            "klippy_connected": True, "klippy_state": "ready", "failed_components": [],
            "components": ["machine"], "moonraker_version": "v0.11.0-test-g" + current[:7],
        }, {"current_hash": current, "remote_hash": remote, "is_valid": True, "is_dirty": False})
        self.m._checkout = Mock(return_value=current)
        self.m._loaded = Mock()

    def missing_target(self, *, source=V35, target=V41, rewritten=False, fetch_error=False):
        i = self.installer
        i.REPO = Path("fixture/moonraker")
        i.LIVE = MagicMock(is_dir=Mock(return_value=True))
        i.LIVE.resolve.return_value = i.LIVE
        for path in (i.CONFIG, i.DATABASE, i.SERVICE):
            path.is_file.return_value = True
            path.resolve.return_value = path
        i.CONFIG.read_bytes.return_value = BASE
        i.base_config.side_effect = lambda content: content
        i.api.return_value = {"config": {"machine": {"provider": "supervisord_cli"}}}
        i.python_env.return_value = {}
        i.BUILTIN_REQUIREMENTS = "scripts/moonraker-requirements.txt"
        requirements = b"# Fixture requirements\n"
        i.REQUIREMENTS_SHA = digest(requirements)
        self.normal_process(source, source)
        events = []

        def git(*args):
            if args == ("cat-file", "-e", target + "^{commit}"):
                if "fetch" not in events or fetch_error:
                    raise FixtureInstallError("The target object is missing.")
                return b""
            return {
                ("rev-parse", "HEAD"): source.encode(),
                ("config", "--get", "remote.origin.url"): MOONRAKER_ORIGIN.encode(),
                ("symbolic-ref", "HEAD"): BRANCH.encode(),
                ("status", "--porcelain=v1", "--untracked-files=no", "-z"): b"",
                ("show", source + ":" + i.BUILTIN_REQUIREMENTS): requirements,
            }[args]

        def command(args, _label, *, env, **options):
            self.assertEqual(env["GIT_ALLOW_PROTOCOL"], "https")
            self.assertEqual(env["GIT_TERMINAL_PROMPT"], "0")
            self.assertEqual(env["GIT_NO_REPLACE_OBJECTS"], "1")
            if "--get-url" in args:
                self.assertEqual(args, ["git", "-C", i.REPO, "ls-remote", "--get-url", MOONRAKER_ORIGIN])
                return ("https://unsupported.invalid/source" if rewritten else MOONRAKER_ORIGIN).encode()
            self.assertEqual(args[-5:], ["fetch", "--no-tags", "--no-recurse-submodules", MOONRAKER_ORIGIN, target])
            self.assertIn("http.sslVerify=true", args)
            self.assertIn("http.followRedirects=false", args)
            self.assertEqual(options["timeout"], 100)
            events.append("fetch")
            if fetch_error:
                raise FixtureInstallError("Fetch unavailable.")
            return b""

        def stock_preflight():
            events.append("legacy preflight")
            if "fetch" not in events or fetch_error:
                raise FixtureInstallError("The target object is missing.")
            return {"commit": source}, BASE, b"", b""

        def verified(_bundle):
            events.append("bundle")
            return {}, 32, 16

        def legacy_install(_bundle):
            events.append("legacy install")
            raise FixtureInstallError("Fixture stops at legacy installer entry.")

        i.git.side_effect = git
        i.command.side_effect = command
        i.stock_preflight.side_effect = stock_preflight
        i.verify_bundle.side_effect = verified
        i.install.side_effect = legacy_install
        self.provision.side_effect = lambda: events.append("provision")
        return events

    def test_check_identifies_stock_and_verifies_local_bundle_without_provisioning(self):
        self.m._latest = Mock(side_effect=AssertionError("unexpected upstream query"))
        result = self.setup.check()
        self.assertEqual((result["status"], result["current"], result["pin"]), ("stock", V35, None))
        self.assertEqual(result["unpacked_bytes"], 48)
        self.installer.verify_bundle.assert_called_once_with(self.setup.bundle)
        self.installer.install.assert_not_called()
        self.m._latest.assert_not_called()
        self.provision.assert_not_called()

    def test_verify_bundle_cli_uses_local_default_before_device_checks(self):
        with patch("builtins.print") as output, patch.object(os, "umask"), patch.dict(os.environ):
            self.assertEqual(run(self.installer, self.provision, ["verify-bundle"]), 0)
        self.assertEqual(json.loads(output.call_args.args[0]), {"status": "bundle_verified", "unpacked_bytes": 48})
        self.installer.verify_bundle.assert_called_once_with(Path(self.installer.__file__).resolve().parents[1] / "bundle")
        self.installer.installed_firmware.assert_not_called()
        self.provision.assert_not_called()

    def test_diagnose_cli_dispatches_without_setup_or_provisioning(self):
        expected = {"status": "diagnosed", "service": "not_detected"}
        deployment = Mock()
        with patch("builtins.print") as output, patch.object(os, "umask"), patch.dict(os.environ), \
                patch("k1c_maintenance.setup.diagnose", return_value=expected) as probe, \
                patch("k1c_maintenance.setup.Setup", side_effect=AssertionError("setup during diagnosis")):
            self.assertEqual(run(self.installer, self.provision, ["diagnose"], deployment=deployment), 0)
        self.assertEqual(json.loads(output.call_args.args[0]), expected)
        probe.assert_called_once_with(self.installer)
        self.provision.assert_not_called()
        self.assertFalse(deployment.mock_calls)

    def test_legacy_installer_verifies_bundle_then_finishes_only_the_v39_base(self):
        self.setup.direct_sources = ()
        initial = self.state("initial", current=V35, tool=False)
        managed = self.state("managed", tool=False)
        registered = self.state("managed")
        self.setup._snapshot = Mock(side_effect=[DeviceState("stock", V35), initial, registered])
        self.setup._finish_initial = Mock(return_value=managed)
        self.setup._idle_status = Mock()
        self.setup._stage_next = Mock(return_value={"status": "prepared", "target": V41})
        self.m.configure_tool = Mock()
        calls = Mock()
        calls.attach_mock(self.installer.verify_bundle, "verified")
        calls.attach_mock(self.provision, "provision")
        calls.attach_mock(self.installer.install, "install")
        calls.attach_mock(self.setup._finish_initial, "finish")
        calls.attach_mock(self.m.configure_tool, "register")
        calls.attach_mock(self.setup._stage_next, "stage")
        self.assertEqual(self.setup.install()["target"], V41)
        self.assertEqual(calls.mock_calls, [
            call.verified(self.setup.bundle), call.provision(), call.install(self.setup.bundle),
            call.finish(initial), call.register(True), call.stage(registered),
        ])
        self.installer.device_lock.assert_called_once_with(self.m.lock)

    def test_missing_offline_asset_stops_before_provisioning_or_install(self):
        self.installer.verify_bundle.side_effect = FixtureInstallError("Missing offline asset.")
        with self.assertRaisesRegex(FixtureInstallError, "Missing offline asset"):
            self.setup.install()
        self.provision.assert_not_called()
        self.installer.install.assert_not_called()

    def test_stock_check_rejects_configuration_the_maintenance_parser_cannot_register(self):
        broken = BASE + b"\n[DEFAULT]\nport: 7125\n"
        self.installer.stock_preflight.return_value = ({"commit": V35}, broken, b"", b"")
        for operation in (self.setup.check, self.setup.install):
            with self.subTest(operation=operation.__name__):
                with self.assertRaisesRegex(ValueError, "defaults inherited"):
                    operation()
        self.installer.verify_bundle.assert_not_called()
        self.installer.install.assert_not_called()
        self.provision.assert_not_called()

    def test_check_or_preview_identifies_missing_exact_target_without_a_fetch(self):
        events = self.missing_target()
        result = self.setup.check()
        self.assertEqual((result["status"], result["current"], result["target"], result["gui_ready"]),
                         ("target_fetch_required", V35, V41, False))
        self.assertEqual(events, ["legacy preflight", "bundle"])
        self.provision.assert_not_called()
        self.installer.install.assert_not_called()

    def test_rewritten_origin_stops_before_fetch_or_writes(self):
        events = self.missing_target(rewritten=True)
        with self.assertRaisesRegex(TransitionError, "rewrites the official"):
            self.setup.install()
        self.assertEqual(events, ["legacy preflight"])
        self.provision.assert_not_called()
        self.installer.install.assert_not_called()

    def test_fetch_failure_keeps_runtime_and_configuration_untouched(self):
        events = self.missing_target(fetch_error=True)
        with self.assertRaisesRegex(FixtureInstallError, "Fetch unavailable"):
            self.setup.install()
        self.assertEqual(events, ["legacy preflight", "bundle", "fetch"])
        self.provision.assert_not_called()
        self.installer.install.assert_not_called()

    def test_fetch_of_exact_v39_precedes_full_legacy_check_and_any_setup_writes(self):
        self.setup.direct_sources = ()
        events = self.missing_target(target=V39)
        with self.assertRaisesRegex(FixtureInstallError, "legacy installer entry"):
            self.setup.install()
        self.assertEqual(events, ["legacy preflight", "bundle", "fetch", "legacy preflight", "provision", "legacy install"])

    def test_direct_check_requires_exact_v41_and_validates_history_before_fetch(self):
        events = self.missing_target(source=V31, target=V41)
        result = self.setup.check()
        self.assertEqual((result["status"], result["current"], result["target"], result["strategy"]),
                         ("target_fetch_required", V31, V41, "direct_to_v41"))
        self.installer.verify_source.assert_called_once_with(V31)
        self.installer.migration_history.assert_called_once_with(self.installer.DATABASE)
        self.assertEqual(events, ["legacy preflight", "bundle"])
        self.installer.migration_history.side_effect = FixtureInstallError("Unsupported database.")
        with self.assertRaisesRegex(FixtureInstallError, "Unsupported database"):
            self.setup.install()
        self.assertNotIn("fetch", events)
        self.provision.assert_not_called()
        self.installer.install.assert_not_called()

    def test_direct_fetch_rechecks_stock_before_provisioning(self):
        events = self.missing_target(source=V31, target=V41)
        with self.assertRaisesRegex(FixtureInstallError, "legacy installer entry"):
            self.setup.install()
        self.assertEqual(events, ["legacy preflight", "bundle", "fetch", "legacy preflight", "provision", "legacy install"])

    def test_direct_install_registers_managed_v41_without_a_v39_update(self):
        for source in (V31, V35, V39, V41):
            with self.subTest(source=source):
                managed = self.state("managed", V41, V41, tool=False)
                registered = self.state("managed", V41, V41)
                self.setup._snapshot = Mock(side_effect=[DeviceState("stock", source), managed, registered])
                self.setup._idle_status = Mock()
                self.setup._finish_initial = Mock()
                self.setup._stage_next = Mock(return_value=registered.report())
                self.m.configure_tool = Mock()
                self.installer.install.reset_mock()
                result = self.setup.install()
                self.assertEqual((result["current"], result["pin"]), (V41, V41))
                self.installer.install.assert_called_once_with(self.setup.bundle)
                self.setup._finish_initial.assert_not_called()
                self.m.configure_tool.assert_called_once_with(True)
                self.setup._stage_next.assert_called_once_with(registered)

    def test_managed_base_skips_install_and_unknown_target_keeps_its_pin(self):
        state = self.state("managed", current=V41, pin=V41)
        self.setup._snapshot = Mock(return_value=state)
        self.setup._idle_status = Mock()
        self.m.configure_tool = Mock()
        self.m._latest = Mock(return_value=UNKNOWN)
        self.m._evaluate = Mock(return_value=("waiting_for_profile", None, ("outside_documentation",)))
        self.m.prepare = Mock()
        result = self.setup.install()
        self.assertEqual((result["status"], result["current"], result["pin"], result["gui_ready"]),
                         ("waiting_for_profile", V41, V41, False))
        self.installer.install.assert_not_called()
        self.installer.verify_bundle.assert_not_called()
        self.m.configure_tool.assert_not_called()
        self.m.prepare.assert_not_called()

    def test_unavailable_tool_registration_leaves_checked_pin_active(self):
        state = self.state("managed", tool=False)
        self.setup._snapshot = Mock(return_value=state)
        self.setup._idle_status = Mock()
        self.m.configure_tool = Mock(side_effect=FixtureInstallError("Tool origin unavailable."))
        self.setup._stage_next = Mock()
        result = self.setup.install()
        self.assertEqual((result["status"], result["pin"], result["gui_ready"]),
                         ("registration_pending", V39, False))
        self.setup._stage_next.assert_not_called()

    def test_initial_update_records_checks_before_one_named_upgrade_request(self):
        state = self.state("initial", current=V31, tool=False)
        self.installer.CONFIG.read_bytes.return_value = render_config(BASE, V39)
        self.installer.history.return_value = HISTORY
        self.installer.local_files.return_value = {"fixture.py": (None, "b" * 64)}
        self.installer.upstream.return_value = (V31, BRANCH)
        self.setup._idle_status = Mock(return_value=(123, "500", Mock()))
        self.m._backup = Mock(return_value="1760000000000000001")
        self.m._refresh = Mock()
        self.setup._save_initial = Mock()
        self.m._post = Mock(side_effect=TimeoutError)
        self.setup._snapshot = Mock(return_value=self.state("initial_verify", tool=False))
        self.setup._complete_initial = Mock(return_value=self.state("managed", tool=False))
        actions = Mock()
        actions.attach_mock(self.setup._save_initial, "save")
        actions.attach_mock(self.m._post, "post")
        actions.attach_mock(self.setup._complete_initial, "complete")
        with patch("builtins.print"):
            result = self.setup._finish_initial(state)
        self.assertEqual(result.current, V39)
        self.m._refresh.assert_called_once_with()
        self.setup._idle_status.assert_called_with(state, target=V39)
        journal, phase = self.setup._save_initial.call_args.args
        self.assertEqual((journal["source"], journal["target"], phase), (V31, V39, "requested"))
        self.assertEqual(journal["local_files"], {"fixture.py": [None, "b" * 64]})
        self.assertEqual(actions.mock_calls, [
            call.save(journal, "requested"), call.post("/machine/update/upgrade", "moonraker", 145),
            call.complete(self.setup._snapshot.return_value),
        ])

    def test_unresolved_initial_request_is_never_sent_again(self):
        pending = self.state("initial_pending", current=V35, tool=False)
        self.setup._snapshot = Mock(return_value=pending)
        self.setup._finish_initial = Mock()
        self.m._post = Mock()
        result = self.setup.install()
        self.assertEqual((result["status"], result["pin"]), ("initial_pending", V39))
        self.provision.assert_not_called()
        self.setup._finish_initial.assert_not_called()
        self.m._post.assert_not_called()

    def test_initial_completion_checks_saved_files_and_history(self):
        config = render_config(BASE, V39)
        local = {"fixture.py": [None, "b" * 64]}
        journal = {"config": digest(config), "history": HISTORY, "local_files": local,
                   "backup_id": "1760000000000000001", "pid": [123, "500"]}
        state = self.state("initial_verify", tool=False, initial=journal)
        self.installer.CONFIG.read_bytes.return_value = config
        self.installer.history.return_value = HISTORY
        self.installer.local_files.return_value = {"fixture.py": tuple(local["fixture.py"])}
        self.installer.upstream.return_value = (V39, BRANCH)
        self.setup._idle_status = Mock(return_value=(124, "701", Mock()))
        self.setup._save_initial = Mock()
        self.setup._snapshot = Mock(return_value=self.state("managed", tool=False))
        with tempfile.TemporaryDirectory() as directory:
            self.m.directory = Path(directory).resolve()
            backup = self.m.directory / journal["backup_id"] / "before-moonraker.conf"
            backup.parent.mkdir()
            backup.write_bytes(config)
            self.assertEqual(self.setup._complete_initial(state).kind, "managed")
            self.setup._save_initial.assert_called_once_with(journal, "complete")
            self.setup._save_initial.reset_mock()
            self.installer.history.return_value = "c" * 64
            with self.assertRaisesRegex(TransitionError, "print history"):
                self.setup._complete_initial(state)
            self.setup._save_initial.assert_not_called()

    def test_existing_completed_update_result_is_verified_before_other_steps(self):
        arrived = self.state("verify_pending", current=V41, pin=V41)
        managed = self.state("managed", current=V41, pin=V41)
        self.setup._snapshot = Mock(side_effect=[arrived, managed])
        self.setup._idle_status = Mock()
        self.setup._stage_next = Mock(return_value={"status": "already_current"})
        self.m.verify = Mock()
        self.m.apply = Mock()
        self.setup.install()
        self.m.verify.assert_called_once_with()
        self.m.apply.assert_not_called()
        self.setup._stage_next.assert_called_once_with(managed)

    def test_prepared_target_is_gui_ready_only_after_named_refresh_and_exact_offer(self):
        state = self.prepared()
        self.normal_process(V39, V41)
        self.setup._snapshot = Mock(return_value=state)
        self.m._refresh = Mock()
        self.m._evaluate = Mock(return_value=("supported", "fixture", ()))
        result = self.setup._gui(state)
        self.assertEqual((result["status"], result["target"], result["gui_ready"]), ("prepared", V41, True))
        self.m._refresh.assert_called_once_with()
        self.m._loaded.assert_called_once_with(V41, True)

    def test_stage_defers_gui_instruction_until_strict_offer_verification(self):
        state = self.state("managed")
        prepared = self.prepared()
        self.m._latest = Mock(return_value=V41)
        self.m._evaluate = Mock(return_value=("supported", "fixture", ()))
        self.m.prepare = Mock(return_value=True)
        self.m._post = Mock()
        self.setup._snapshot = Mock(return_value=prepared)
        self.setup._gui = Mock(return_value={"status": "transition_pending", "gui_ready": False})
        self.assertFalse(self.setup._stage_next(state)["gui_ready"])
        self.m.prepare.assert_called_once_with(V41, tool_entry=True, announce=False)
        self.setup._gui.assert_called_once_with(prepared, own_preparation=True)
        self.m._post.assert_not_called()

    def test_cached_wrong_target_never_marks_existing_preparation_gui_ready(self):
        state = self.prepared()
        self.normal_process(V39, UNKNOWN)
        self.setup._snapshot = Mock(return_value=state)
        self.m._refresh = Mock()
        self.m._evaluate = Mock(return_value=("supported", "fixture", ()))
        self.m.rollback_managed = Mock()
        result = self.setup._gui(state)
        self.assertEqual((result["status"], result["target"], result["gui_ready"]),
                         ("transition_pending", V41, False))
        self.m.rollback_managed.assert_not_called()

    def test_cached_wrong_target_restores_own_preparation_if_source_is_still_safe(self):
        state = self.prepared()
        self.normal_process(V39, UNKNOWN)
        self.setup._snapshot = Mock(side_effect=[state, state, self.state("managed")])
        self.m._refresh = Mock()
        self.m.rollback_managed = Mock()
        result = self.setup._gui(state, own_preparation=True)
        self.assertEqual((result["status"], result["pin"], result["gui_ready"]), ("waiting", V39, False))
        self.m.rollback_managed.assert_called_once_with(announce=False)


if __name__ == "__main__":
    unittest.main()
