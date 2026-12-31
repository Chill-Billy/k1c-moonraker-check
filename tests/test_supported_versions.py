from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch


CANDIDATE = Path(__file__).resolve().parents[1]
with patch.object(sys, "path", [str(CANDIDATE / "tools"), str(CANDIDATE), *sys.path]):
    import install as legacy
    from k1c_maintenance import transition
    from k1c_maintenance.automatic import DOCUMENTATION_DIFF_ARGS
    from k1c_maintenance.managed_config import render_config
    from k1c_maintenance.profiles import REQUIREMENTS_PATH, SYSTEM_DEPENDENCIES_PATH, load_profiles


V0 = "985c1d0bbeb90bc057d34a232c9dc3b05e0c6c8d"
V31 = "e0942594efb1c141ba2ff004257f5833aae21e28"
V35 = "43264ce144209740d7e6c6968f52f42cfacd74e6"
V39 = "44c800f5b01becb9d98e45ce5defc83baa16139f"
V41 = "c390c46f04149ca5960b5bc40f4576573e1b0e66"
DOCS_TARGET = "a" * 40
BRANCH = "refs/heads/master"
ORIGINAL_CONFIG = b"[server]\nport: 7125\n"
REQUIREMENTS = b"""# Python dependencies for Moonraker
--find-links=python_wheels
tornado>=6.2.0,<=6.6.2
pyserial==3.4
pillow>=9.5.0,<=13.0.0
streaming-form-data>=1.11.0, <=2.1.0
distro==1.9.0
inotify-simple==2.0.1
libnacl==2.1.0
paho-mqtt>=2.1.0, <=2.2.0
zeroconf>=0.131.0, <=0.151.1
preprocess-cancellation==0.2.1
jinja2==3.1.6
dbus-fast>=2.21.3, <=5.2.0
apprise>=1.9.3,<=2.4.0
ldap3==2.9.1
python-periphery==2.5.0
importlib_metadata>=6.7.0, <=10.2.0
"""
SYSTEM_DEPENDENCIES = b"""{
    "debian": [
        "python3-virtualenv",
        "python3-dev",
        "libopenjp2-7",
        "libsodium-dev",
        "zlib1g-dev",
        "libjpeg-dev",
        "packagekit",
        "wireless-tools; distro_id != 'ubuntu' or distro_version <= '24.04'",
        "iw; distro_id == 'ubuntu' and distro_version >= '24.10'",
        "python3-libcamera; vendor == 'raspberry-pi' and distro_version >= '11'",
        "curl",
        "build-essential"
    ]
}"""


def git_fixture(head):
    origin = transition.MOONRAKER_ORIGIN.encode("ascii")
    responses = {
        ("rev-parse", "HEAD"): head.encode("ascii") + b"\n",
        ("config", "--get", "remote.origin.url"): origin + b"\n",
        ("symbolic-ref", "HEAD"): BRANCH.encode("ascii") + b"\n",
        ("merge-base", "--is-ancestor", head, V39): b"",
        ("merge-base", "--is-ancestor", head, V41): b"",
        ("merge-base", "--is-ancestor", head, DOCS_TARGET): b"",
        ("cat-file", "-e", V41 + "^{commit}"): b"",
        ("cat-file", "-e", DOCS_TARGET + "^{commit}"): b"",
        ("ls-remote", "--get-url", transition.MOONRAKER_ORIGIN): origin + b"\n",
        ("-c", "http.sslVerify=true", "ls-remote", "--exit-code", transition.MOONRAKER_ORIGIN,
         "refs/heads/master"): DOCS_TARGET.encode("ascii") + b"\trefs/heads/master\n",
        (*DOCUMENTATION_DIFF_ARGS, head, DOCS_TARGET, "--"):
            b":100644 100644 " + b"b" * 40 + b" " + b"c" * 40 + b" M\0docs/index.md\0",
    }
    for rev in (V31, V35, V39, V41, DOCS_TARGET):
        responses["show", rev + ":" + REQUIREMENTS_PATH] = REQUIREMENTS
        responses["show", rev + ":" + SYSTEM_DEPENDENCIES_PATH] = SYSTEM_DEPENDENCIES
    return Mock(side_effect=lambda *args: responses[args])


class StockVersionsTests(unittest.TestCase):
    def test_stock_preflight_accepts_v35_and_v39_as_direct_sources_for_v41(self):
        self.assertEqual(legacy.TARGET, V39)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            live = root / "stock-venv"
            stock_python = live / "bin/python"
            stock_python.parent.mkdir(parents=True)
            stock_python.touch()
            config, database, service = (root / name for name in ("moonraker.conf", "database", "service"))
            config.write_bytes(ORIGINAL_CONFIG)
            database.touch()
            launcher = b"#!/bin/sh\n" + legacy.OLD_BLOCK
            service.write_bytes(launcher)
            for commit in (V35, V39):
                with self.subTest(commit=commit):
                    git = git_fixture(commit)
                    with patch.multiple(
                        legacy, BASE=root / "managed", LIVE=live, CONFIG=config, DATABASE=database,
                        SERVICE=service, FIRMWARE_LAUNCHER_SHA=hashlib.sha256(launcher).hexdigest(),
                        installed_firmware=Mock(), process=Mock(return_value=(123, 1, stock_python)),
                        migration_history=Mock(),
                        git=git, api=Mock(return_value={"config": {"machine": {"provider": "supervisord_cli"}}}),
                        idle=Mock(return_value=({"components": ["machine"]}, {
                            "is_valid": True, "is_dirty": False, "current_hash": commit,
                        })),
                    ):
                        snapshot, base, original, patched = legacy.stock_preflight()
                        self.assertEqual(snapshot["commit"], commit)
                        self.assertEqual(snapshot["branch"], BRANCH)
                        self.assertEqual(base, ORIGINAL_CONFIG)
                        self.assertEqual(original, launcher)
                        self.assertEqual(patched, launcher.replace(legacy.OLD_BLOCK, legacy.HOOK_BLOCK))
                        self.assertEqual(legacy.stock_target(commit), V41)
                        self.assertEqual(legacy.config_pin(base, legacy.stock_target(commit)),
                                         base + b"\n[update_manager moonraker]\npinned_commit: "
                                         + V41.encode("ascii") + b"\n")
                        legacy.migration_history.assert_called_once_with(database)
                    git.assert_any_call("show", commit + ":" + REQUIREMENTS_PATH)
                    git.assert_any_call("show", commit + ":" + SYSTEM_DEPENDENCIES_PATH)
                    git.assert_any_call("show", V41 + ":" + REQUIREMENTS_PATH)
                    git.assert_any_call("show", V41 + ":" + SYSTEM_DEPENDENCIES_PATH)
                    git.assert_called_with("merge-base", "--is-ancestor", commit, V41)

    def test_upstream_accepts_exact_original_v41_and_checks_both_manifests(self):
        git = git_fixture(V41)
        with patch.object(legacy, "git", git):
            self.assertEqual(legacy.upstream(), (V41, BRANCH))
            self.assertEqual(legacy.stock_target(V41), V41)
        git.assert_any_call("show", V41 + ":" + REQUIREMENTS_PATH)
        git.assert_any_call("show", V41 + ":" + SYSTEM_DEPENDENCIES_PATH)

    def test_upstream_rejects_an_unreviewed_original_commit(self):
        git = git_fixture(DOCS_TARGET)
        with patch.object(legacy, "git", git):
            with self.assertRaisesRegex(legacy.InstallError, "outside this profile"):
                legacy.upstream()
        git.assert_called_once_with("rev-parse", "HEAD")


class MaintenanceSourceVersionsTests(unittest.TestCase):
    @contextmanager
    def fixture(self, head, pin, *, completed_v41=False, stock=False, base_commit=None):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            recovery = root / "recovery"
            recovery.mkdir()
            config, database, service, worker = (
                root / name for name in ("moonraker.conf", "database", "service", "worker")
            )
            config.write_bytes(ORIGINAL_CONFIG if stock else render_config(ORIGINAL_CONFIG, pin))
            database.touch()
            service.write_bytes(b"managed launcher")
            worker.write_bytes(b"restart worker fixture")
            (recovery / config.name).write_bytes(ORIGINAL_CONFIG)
            (recovery / service.name).write_bytes(b"stock launcher")
            original_python = recovery / "moonraker-env/bin/python"
            original_python.parent.mkdir(parents=True)
            original_python.touch()
            venv = root / "managed-venv"
            live = Mock()
            live.name = "moonraker-env"
            live.is_symlink.return_value = not stock
            live.resolve.return_value = root / live.name if stock else venv
            installer = Mock(
                DATA=root, RECOVERY=recovery, CONFIG=config, DATABASE=database, SERVICE=service,
                WORKER=worker, LIVE=live, VENV=venv, REPO=root / "moonraker", TARGET=V39,
                InstallError=legacy.InstallError, git=git_fixture(head),
            )
            recovery_state = {"phase": "active", "branch": BRANCH}
            if base_commit is not None:
                recovery_state.update({
                    "commit": V31, "base_commit": base_commit,
                    "installer_version": "v0.2.2", "migration_verified": True,
                })
            installer.read_state.return_value = recovery_state
            installer.launcher_hook.return_value = service.read_bytes()
            installer.command.return_value = b"CPython\n3.13.18\n"
            installer.python_env.return_value = {}
            profiles = load_profiles()
            tool = transition.Maintenance(installer, profiles)
            tool._packages = Mock()
            tool._local_files = Mock(return_value={})
            if completed_v41:
                profile = next(p for p in profiles if (p.source_commit, p.target_commit) == (V39, V41))
                tool.directory.mkdir()
                tool.journal.write_text(json.dumps({
                    "phase": "complete", "profile": profile.id, "source": V39, "target": V41,
                    "previous": None, "tool_entry": False, "previous_tool": False, "local_files": {},
                    "backup_id": "1760000000000000001",
                }), encoding="ascii")
            with patch.dict(transition.LEGACY_HASHES, {"restart_moonraker.py": transition.digest(worker.read_bytes())}):
                yield tool

    def test_managed_v39_admits_the_exact_v41_profile(self):
        with self.fixture(V39, V39) as tool:
            result = tool.check(V41)
            self.assertEqual((result["current"], result["pin"], result["target"]), (V39, V39, V41))
            self.assertEqual(result["decision"], "supported")
            self.assertEqual(result["profile"], "k1c-1.3.3.46-moonraker-v39-v41")
            tool._packages.assert_called_once_with(REQUIREMENTS)

    def test_managed_v41_is_a_source_after_the_completed_transition(self):
        with self.fixture(V41, V41, completed_v41=True) as tool:
            self.assertEqual(tool.check(V41)["decision"], "already_current")
            result = tool.check(DOCS_TARGET)
            self.assertEqual((result["current"], result["pin"]), (V41, V41))
            self.assertEqual((result["decision"], result["profile"]), ("supported", transition.AUTO_PROFILE))

    def test_managed_v41_without_its_completed_journal_is_rejected(self):
        with self.fixture(V41, V41) as tool:
            with self.assertRaisesRegex(transition.TransitionError, "differ from the recorded profile"):
                tool.check(V41)
            tool.installer.command.assert_not_called()

    def test_managed_v41_from_a_recorded_direct_install_needs_no_transition_journal(self):
        with self.fixture(V41, V41, base_commit=V41) as tool:
            result = tool.check(V41)
            self.assertEqual((result["current"], result["pin"], result["decision"]),
                             (V41, V41, "already_current"))
            self.assertIsNone(tool._record())

    def test_managed_v35_must_reach_the_v39_pin_before_maintenance(self):
        with self.fixture(V35, V39) as tool:
            with self.assertRaisesRegex(transition.TransitionError, "differ from the recorded profile"):
                tool.check(V41)
            tool.installer.command.assert_not_called()
            tool._packages.assert_not_called()

    def test_stock_v39_is_rejected_even_with_legacy_recovery_files(self):
        with self.fixture(V39, V39, stock=True) as tool:
            with self.assertRaisesRegex(transition.TransitionError, "active v0.1.0 managed runtime"):
                tool.check(V41)
            tool.installer.git.assert_not_called()
            tool.installer.command.assert_not_called()


if __name__ == "__main__":
    unittest.main()
