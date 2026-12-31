from contextlib import nullcontext
from dataclasses import replace
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, call, patch

from k1c_maintenance.automatic import DOCUMENTATION_DIFF_ARGS
from k1c_maintenance.managed_config import render_config
from k1c_maintenance.profiles import REQUIREMENTS_PATH, SYSTEM_DEPENDENCIES_PATH, load_profiles
from k1c_maintenance.transition import (
    AUTO_PROFILE, MOONRAKER_ORIGIN, Maintenance, TransitionError, confirm_stock, digest,
)


V39 = "44c800f5b01becb9d98e45ce5defc83baa16139f"
V41 = "c390c46f04149ca5960b5bc40f4576573e1b0e66"
DOCS_TARGET = "d" * 40
OTHER_TARGET = "e" * 40
BASE_CONFIG = b"# Moonraker configuration"
FIXTURE_REQUIREMENTS = b"tornado==6.6.2\n"
FIXTURE_SYSTEM_DEPENDENCIES = b'{"debian": []}\n'


class FixtureGitError(ValueError):
    pass


def transition_record(source, target, profile, backup_id, previous=None):
    return {
        "phase": "complete", "profile": profile, "source": source, "target": target,
        "backup_id": backup_id, "tool_entry": False, "previous_tool": False,
        "local_files": {}, "previous": previous,
    }


def raw_file_edit(path):
    # git diff --raw -z emits a mode/OID/status header and a path, both NUL terminated.
    return b":100644 100644 " + b"a" * 40 + b" " + b"b" * 40 + b" M\0" + path + b"\0"


class MaintenanceTransitionTests(unittest.TestCase):
    def setUp(self):
        self.profiles = load_profiles()
        self.baseline = next(profile for profile in self.profiles
                             if (profile.source_commit, profile.target_commit) == (V39, V41))

    def maintenance(self):
        directory = Path("/k1c-test")
        installer = Mock(TARGET=V39, DATA=directory, RECOVERY=directory / "recovery",
                         VENV=directory / "venv", InstallError=FixtureGitError)
        return Maintenance(installer, self.profiles)

    def automatic_fixture(self, *, changed_path=b"docs/external_api/update_manager.md",
                          target_requirements=FIXTURE_REQUIREMENTS,
                          target_system=FIXTURE_SYSTEM_DEPENDENCIES, official_tip=DOCS_TARGET):
        tool = self.maintenance()
        baseline = self.baseline
        # Keep the known transition and runtime profile, with hashes for portable
        # dependency fixtures so the test needs neither cached archives nor a device.
        tool.profiles = (replace(
            baseline,
            requirements=replace(baseline.requirements, sha256=digest(FIXTURE_REQUIREMENTS)),
            system_dependencies=replace(baseline.system_dependencies,
                                        sha256=digest(FIXTURE_SYSTEM_DEPENDENCIES)),
        ),)
        responses = {
            ("ls-remote", "--get-url", MOONRAKER_ORIGIN): MOONRAKER_ORIGIN.encode("ascii") + b"\n",
            ("-c", "http.sslVerify=true", "ls-remote", "--exit-code", MOONRAKER_ORIGIN, "refs/heads/master"):
                official_tip.encode("ascii") + b"\trefs/heads/master\n",
            ("cat-file", "-e", DOCS_TARGET + "^{commit}"): b"",
            ("merge-base", "--is-ancestor", V41, DOCS_TARGET): b"",
            ("show", V41 + ":" + REQUIREMENTS_PATH): FIXTURE_REQUIREMENTS,
            ("show", DOCS_TARGET + ":" + REQUIREMENTS_PATH): target_requirements,
            ("show", V41 + ":" + SYSTEM_DEPENDENCIES_PATH): FIXTURE_SYSTEM_DEPENDENCIES,
            ("show", DOCS_TARGET + ":" + SYSTEM_DEPENDENCIES_PATH): target_system,
            (*DOCUMENTATION_DIFF_ARGS, V41, DOCS_TARGET, "--"): raw_file_edit(changed_path),
        }
        tool.installer.git.side_effect = lambda *args: responses[args]
        tool.installer.command.return_value = b"CPython\n3.13.18\n"
        tool.installer.python_env.return_value = {}
        tool._local_files = Mock(return_value={})
        tool._packages = Mock()
        return tool

    def recovery_chain(self):
        older = transition_record(V39, V41, self.baseline.id, "1760000000000000001")
        newer = transition_record(V41, DOCS_TARGET, AUTO_PROFILE, "1760000000000000002", older)
        return older, newer

    def stock_fixture(self, record, *, base_commit=None):
        tool = self.maintenance()
        recovery = {"phase": "active", "commit": V39}
        if base_commit is not None:
            recovery["base_commit"] = base_commit
        tool._base = Mock(return_value=(BASE_CONFIG, recovery))
        tool._record = Mock(return_value=record)
        tool._backup_config = Mock()
        tool._local_files = Mock(return_value={})
        tool._checkout = Mock(return_value=record["target"] if record else (base_commit or V39))
        tool.rollback_managed = Mock()
        tool.configure_tool = Mock()
        return tool, recovery

    def assert_no_stock_mutation(self, tool):
        tool.rollback_managed.assert_not_called()
        tool.configure_tool.assert_not_called()
        tool.installer.stop.assert_not_called()
        tool.installer.start.assert_not_called()
        tool.installer.replace.assert_not_called()
        tool.installer.git.assert_not_called()
        tool.installer.rollback.assert_not_called()

    def test_stock_requires_two_distinct_affirmative_answers(self):
        for answers, accepted, prompts in (
            ([""], False, 1),
            (["no"], False, 1),
            (["yes", "yes"], False, 2),
            (["ja", "RESTORE STOCK"], True, 2),
        ):
            with self.subTest(answers=answers):
                read = Mock(side_effect=answers)
                self.assertIs(confirm_stock(read), accepted)
                self.assertEqual(read.call_count, prompts)

    def test_config_pin_must_match_checkout_and_record(self):
        tool = self.maintenance()
        tool._validate_pin(V39, V39, None, {})
        with self.assertRaises(TransitionError):
            tool._validate_pin(V39, V41, None, {})
        record = {"phase": "complete", "target": V41}
        tool._validate_pin(V41, V41, record, {})
        with self.assertRaises(TransitionError):
            tool._validate_pin(V41, V39, record, {})
        with self.assertRaises(TransitionError):
            tool._validate_pin(V41, V41, dict(record, phase="prepared"), {})

    def test_rollback_pin_comes_from_recorded_source(self):
        tool = self.maintenance()
        record = {"phase": "rolled-back", "source": V41}
        tool._validate_pin(V41, V41, record, {})
        with self.assertRaises(TransitionError):
            tool._validate_pin(V39, V39, record, {})

    def test_direct_v41_can_check_without_a_maintenance_transition(self):
        tool, recovery = self.stock_fixture(None, base_commit=V41)
        tool.installer.CONFIG.read_bytes.return_value = render_config(BASE_CONFIG, V41)
        result = tool.check(V41)
        self.assertEqual((result["current"], result["pin"], result["decision"]), (V41, V41, "already_current"))
        tool._record.assert_called_once_with(recovery)
        with self.assertRaisesRegex(TransitionError, "differ from the recorded profile"):
            tool._validate_pin(V41, V41, None, {})
        with self.assertRaisesRegex(TransitionError, "recorded managed base is unsupported"):
            tool._validate_pin(DOCS_TARGET, DOCS_TARGET, None, {"base_commit": DOCS_TARGET})

    def test_prepare_stops_before_writing_for_current_or_unknown_target(self):
        tool = self.maintenance()
        tool.installer.CONFIG.read_bytes.return_value = render_config(BASE_CONFIG, V39)
        tool._base = Mock(return_value=(BASE_CONFIG, {}))
        tool._record = Mock(return_value=None)
        tool._checkout = Mock(return_value=V39)
        tool._evaluate = Mock(side_effect=[("already_current", None, ()),
                                          ("waiting_for_profile", None, ("target_commit",))])
        tool._tool_checkout = Mock()
        tool._backup = Mock()
        tool._save = Mock()
        with patch("builtins.print"):
            self.assertIs(tool.prepare(V39, tool_entry=True), False)
        with self.assertRaisesRegex(TransitionError, "restore-stock"):
            tool.prepare(DOCS_TARGET, tool_entry=True)
        tool._tool_checkout.assert_not_called()
        tool._backup.assert_not_called()
        tool._save.assert_not_called()
        tool.installer.stop.assert_not_called()
        tool.installer.replace.assert_not_called()

    def test_automatic_official_documentation_target_uses_verified_baseline(self):
        tool = self.automatic_fixture()
        self.assertEqual(tool._evaluate(V41, DOCS_TARGET), ("supported", AUTO_PROFILE, ()))
        tool.installer.git.assert_any_call("merge-base", "--is-ancestor", V41, DOCS_TARGET)
        tool.installer.git.assert_any_call(*DOCUMENTATION_DIFF_ARGS, V41, DOCS_TARGET, "--")
        tool._local_files.assert_called_once_with(DOCS_TARGET)
        tool._packages.assert_called_once_with(FIXTURE_REQUIREMENTS)

    def test_automatic_official_target_with_code_waits_for_review(self):
        tool = self.automatic_fixture(changed_path=b"moonraker/components/machine.py")
        self.assertEqual(tool._evaluate(V41, DOCS_TARGET),
                         ("waiting_for_profile", None, ("outside_documentation",)))
        tool._local_files.assert_not_called()
        tool._packages.assert_not_called()

    def test_automatic_target_with_changed_dependency_files_waits_for_review(self):
        for changed in (
            {"target_requirements": b"tornado==6.6.3\n"},
            {"target_system": b'{"debian": ["git"]}\n'},
        ):
            with self.subTest(changed=changed):
                tool = self.automatic_fixture(**changed)
                self.assertEqual(tool._evaluate(V41, DOCS_TARGET),
                                 ("waiting_for_profile", None, ("dependency_manifest_changed",)))
                self.assertNotIn(call(*DOCUMENTATION_DIFF_ARGS, V41, DOCS_TARGET, "--"),
                                 tool.installer.git.call_args_list)
                tool._packages.assert_not_called()

    def test_automatic_target_outside_official_branch_tip_is_not_prepared(self):
        tool = self.automatic_fixture(official_tip=OTHER_TARGET)
        self.assertEqual(tool._evaluate(V41, DOCS_TARGET, fetch=True),
                         ("waiting_for_profile", None, ("not_the_official_branch_tip",)))
        self.assertEqual(tool.installer.git.call_args_list, [
            call("ls-remote", "--get-url", MOONRAKER_ORIGIN),
            call("-c", "http.sslVerify=true", "ls-remote", "--exit-code", MOONRAKER_ORIGIN, "refs/heads/master"),
        ])
        tool.installer.command.assert_not_called()
        tool._packages.assert_not_called()

    def test_upstream_rewrite_is_rejected_before_network_query(self):
        tool = self.maintenance()
        tool.installer.git.return_value = b"https://example.invalid/moonraker.git\n"
        with self.assertRaisesRegex(TransitionError, "rewrites the official"):
            tool._latest()
        tool.installer.git.assert_called_once_with("ls-remote", "--get-url", MOONRAKER_ORIGIN)

    def test_registration_keeps_the_pin_and_restores_config_if_start_fails(self):
        for fail in (False, True):
            with self.subTest(fail=fail), tempfile.TemporaryDirectory() as directory:
                tool = self.maintenance()
                installer = tool.installer
                installer.CONFIG = Path(directory) / "moonraker.conf"
                original = render_config(BASE_CONFIG, V39)
                installer.CONFIG.write_bytes(original)
                installer.device_lock.return_value = nullcontext()
                installer.replace.side_effect = lambda path, data, reference: path.write_bytes(data)
                installer.process.return_value = None
                tool._base = Mock(return_value=(BASE_CONFIG, {}))
                tool._record = Mock(return_value=None)
                tool._checkout = Mock(return_value=V39)
                tool._tool_checkout = Mock()
                tool._loaded = Mock()
                if fail:
                    installer.start.side_effect = [FixtureGitError("start failed"), {}]
                    with self.assertRaisesRegex(FixtureGitError, "start failed"):
                        tool.configure_tool(True)
                    self.assertEqual(installer.CONFIG.read_bytes(), original)
                    installer.offline_idle.assert_called_once_with(BASE_CONFIG)
                    self.assertEqual(installer.start.call_count, 2)
                else:
                    with patch("builtins.print"):
                        tool.configure_tool(True)
                    self.assertEqual(installer.CONFIG.read_bytes(), render_config(BASE_CONFIG, V39, True))
                    tool._loaded.assert_called_once_with(V39, True)
                    installer.start.assert_called_once_with(V39, installer.VENV / "bin/python")

    def test_journal_requires_continuous_records_and_distinct_backups(self):
        older, newer = self.recovery_chain()
        with tempfile.TemporaryDirectory() as directory:
            installer = Mock(DATA=Path(directory), RECOVERY=Path(directory) / "recovery", TARGET=V39)
            tool = Maintenance(installer, self.profiles)
            tool.directory.mkdir(parents=True)
            tool.journal.write_text(json.dumps(newer), encoding="ascii")
            self.assertEqual(tool._record(), newer)
            self.assertEqual(tool._record({}), newer)
            with self.assertRaisesRegex(TransitionError, "does not reach the original managed commit"):
                tool._record({"base_commit": V41})

            direct_chain = dict(newer, previous=None)
            tool.journal.write_text(json.dumps(direct_chain), encoding="ascii")
            self.assertEqual(tool._record({"base_commit": V41}), direct_chain)
            with self.assertRaisesRegex(TransitionError, "does not reach the original managed commit"):
                tool._record({})

            other = dict(older, target=OTHER_TARGET, profile=AUTO_PROFILE)
            broken = dict(newer, previous=other)
            tool.journal.write_text(json.dumps(broken), encoding="ascii")
            with self.assertRaisesRegex(TransitionError, "discontinuous"):
                tool._record()

            duplicate = dict(newer, backup_id=older["backup_id"])
            tool.journal.write_text(json.dumps(duplicate), encoding="ascii")
            with self.assertRaisesRegex(TransitionError, "Duplicate.*backup"):
                tool._record()

    def test_prepare_persists_only_the_preceding_active_chain(self):
        older, newer = self.recovery_chain()
        for preceding in (older, dict(newer, phase="rolled-back")):
            with self.subTest(phase=preceding["phase"]):
                tool = self.maintenance()
                tool.installer.CONFIG.read_bytes.return_value = render_config(BASE_CONFIG, V41)
                tool.installer.device_lock.return_value = nullcontext()
                tool._base = Mock(return_value=(BASE_CONFIG, {}))
                tool._record = Mock(return_value=preceding)
                tool._checkout = Mock(return_value=V41)
                tool._evaluate = Mock(return_value=("supported", AUTO_PROFILE, ()))
                tool._local_files = Mock(return_value={})
                tool._backup = Mock(return_value="1760000000000000003")
                tool._loaded = Mock()
                with patch("builtins.print"):
                    self.assertTrue(tool.prepare(DOCS_TARGET, tool_entry=False))
                written = [
                    json.loads(invocation.args[1]) for invocation in tool.installer.replace.call_args_list
                    if invocation.args[0] == tool.journal
                ]
                self.assertEqual([record["phase"] for record in written], ["configuring", "prepared"])
                for record in written:
                    self.assertEqual(record["previous"], older)
                    tool._validate_chain(record)

    def test_stock_refuses_an_incomplete_path_before_the_managed_rollback(self):
        _, newer = self.recovery_chain()
        tool, _ = self.stock_fixture(dict(newer, previous=None))
        with self.assertRaisesRegex(TransitionError, "does not reach the original managed commit"):
            tool.restore_stock()
        self.assert_no_stock_mutation(tool)

    def test_stock_checks_older_backup_before_mutating_newest_transition(self):
        older, newer = self.recovery_chain()
        tool, _ = self.stock_fixture(newer)
        tool._backup_config.side_effect = [b"newer backup", TransitionError("Old backup is missing.")]
        with self.assertRaisesRegex(TransitionError, "Old backup is missing"):
            tool.restore_stock()
        self.assertEqual(tool._backup_config.call_args_list, [
            call(newer, BASE_CONFIG), call(older, BASE_CONFIG),
        ])
        self.assert_no_stock_mutation(tool)

    def test_stock_replays_complete_chain_newest_first(self):
        older, newer = self.recovery_chain()
        tool, recovery = self.stock_fixture(newer)
        events = []
        original_config = render_config(BASE_CONFIG, V39)
        tool.installer.config_pin.return_value = original_config

        def verify_backup(record, _base):
            events.append(("verify", record["source"]))

        def roll_back(record):
            events.append(("rollback", record["source"]))
            tool._checkout.return_value = record["source"]
            tool.installer.CONFIG.read_bytes.return_value = render_config(BASE_CONFIG, record["source"])

        tool._backup_config.side_effect = verify_backup
        tool.rollback_managed.side_effect = roll_back
        tool.restore_stock()
        self.assertEqual(events, [
            ("verify", newer["source"]), ("verify", older["source"]),
            ("rollback", newer["source"]), ("rollback", older["source"]),
        ])
        tool.installer.rollback.assert_called_once_with(recovery)
        tool.installer.config_pin.assert_called_once_with(BASE_CONFIG)

    def test_stock_restore_accepts_v41_base_without_a_transition(self):
        tool, recovery = self.stock_fixture(None, base_commit=V41)
        tool.installer.CONFIG.read_bytes.return_value = render_config(BASE_CONFIG, V41)
        tool.restore_stock()
        tool.rollback_managed.assert_not_called()
        tool.installer.config_pin.assert_not_called()
        tool.installer.rollback.assert_called_once_with(recovery)

    def test_stock_restore_uses_v41_as_the_root_of_a_later_transition(self):
        record = transition_record(V41, DOCS_TARGET, AUTO_PROFILE, "1760000000000000001")
        tool, recovery = self.stock_fixture(record, base_commit=V41)

        def rollback_to_base(transition):
            self.assertEqual(transition["source"], V41)
            tool._checkout.return_value = V41
            tool.installer.CONFIG.read_bytes.return_value = render_config(BASE_CONFIG, V41)

        tool.rollback_managed.side_effect = rollback_to_base
        tool.restore_stock()
        tool.rollback_managed.assert_called_once_with(record)
        tool.installer.rollback.assert_called_once_with(recovery)

    def test_stock_restore_rejects_noncanonical_final_configuration(self):
        tool, _ = self.stock_fixture(None, base_commit=V41)
        tool.installer.CONFIG.read_bytes.side_effect = [render_config(BASE_CONFIG, V41),
                                                      render_config(BASE_CONFIG, V41) + b"\n"]
        with self.assertRaisesRegex(TransitionError, "managed section could not be removed safely"):
            tool.restore_stock()
        self.assert_no_stock_mutation(tool)


if __name__ == "__main__":
    unittest.main()
