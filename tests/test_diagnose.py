from contextlib import closing, redirect_stderr, redirect_stdout
import hashlib
import io
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import Mock, patch

from k1c_maintenance.diagnose import diagnose


V41 = "c390c46f04149ca5960b5bc40f4576573e1b0e66"
PRIVATE = b"/private/workspace token=example-private-token address=192.0.2.41 serial=example-private-serial"
OLD_BLOCK = b"  restart|reload)\n        restart\n        ;;\n"
HOOK_BLOCK = b"  restart|reload)\n        managed_restart\n        ;;\n"
LAUNCHER = b'#!/bin/sh\ncase "$1" in\n' + OLD_BLOCK + b"esac\n"
START_GUARD = b"#!/bin/sh\nexit 1\n"


class FixtureInstallError(Exception):
    pass


class DiagnoseTests(unittest.TestCase):
    def setUp(self):
        area = tempfile.TemporaryDirectory(prefix="diagnose-private-home-")
        self.addCleanup(area.cleanup)
        self.root = Path(area.name).resolve()
        data = self.root / "data"
        base = data / "managed"
        recovery = base / "recovery"
        live = data / "moonraker/stock-venv"
        repo = data / "moonraker/moonraker"
        database = data / "printer_data/database/moonraker-sql.db"
        service = self.root / "moonraker-service"
        self.firmware = self.root / "ota_info"
        self.firmware.write_bytes(b"ota_version=1.3.3.46\n" + PRIVATE + b"\n")
        self.lmdb = database.parent / "data.mdb"
        (repo / ".git").mkdir(parents=True)
        (live / "bin").mkdir(parents=True)
        (live / "bin/python").write_bytes(b"stock runtime")
        database.parent.mkdir(parents=True)
        with closing(sqlite3.connect(database)) as connection, connection:
            connection.execute("CREATE TABLE fixture (value TEXT)")
            connection.execute("INSERT INTO fixture VALUES (?)", (PRIVATE.decode("ascii"),))
        service.write_bytes(LAUNCHER)
        self.installer = Mock(
            DATA=data, BASE=base, REPO=repo, LIVE=live, VENV=base / "moonraker-env",
            DATABASE=database, SERVICE=service, STATE=recovery / "state.json", RECOVERY=recovery,
            PID_FILE=self.root / "moonraker.pid", InstallError=FixtureInstallError,
            OLD_BLOCK=OLD_BLOCK, HOOK_BLOCK=HOOK_BLOCK, START_GUARD=START_GUARD,
            FIRMWARE_LAUNCHER_SHA=hashlib.sha256(LAUNCHER).hexdigest(),
            STOCK_SOURCES=(V41,), DIRECT_SOURCES={V41: ("requirements", "system")},
            DIRECT_TARGET=V41,
        )
        self.installer.command.side_effect = self.read_head
        self.installer.process.return_value = None
        self.installer.launcher_hook.side_effect = self.launcher_hook
        self.forbidden = (
            "api", "git", "installed_firmware", "idle", "offline_idle", "device_lock",
            "stock_preflight", "verify_bundle", "pip_probe", "replace", "save_state",
            "stage", "start", "stop", "install", "rollback",
        )
        for action in self.forbidden:
            getattr(self.installer, action).side_effect = AssertionError(action)

    def read_head(self, args, _label, *, timeout, env):
        self.assertEqual(args, ["git", "-C", self.installer.REPO, "rev-parse", "--verify", "HEAD"])
        self.assertEqual(timeout, 5)
        self.assertEqual(env["GIT_OPTIONAL_LOCKS"], "0")
        self.assertEqual(env["GIT_ALLOW_PROTOCOL"], "")
        self.assertEqual(env["GIT_NO_LAZY_FETCH"], "1")
        return V41.encode("ascii") + b"\n"

    def launcher_hook(self, launcher):
        if launcher != LAUNCHER:
            raise FixtureInstallError(PRIVATE.decode("ascii"))
        return launcher.replace(OLD_BLOCK, HOOK_BLOCK)

    def snapshot(self):
        files = {}
        for path in self.root.rglob("*"):
            metadata = path.lstat()
            if path.is_symlink():
                contents = os.readlink(path)
            elif path.is_file():
                contents = path.read_bytes()
            else:
                contents = None
            files[path.relative_to(self.root)] = (metadata.st_mode, metadata.st_mtime_ns, contents)
        return files

    def report(self, *, unavailable_path=None):
        before = self.snapshot()
        stdout, stderr = io.StringIO(), io.StringIO()
        real_open = os.open

        def guarded_open(path, flags, *args, **kwargs):
            if path == unavailable_path:
                raise PermissionError(PRIVATE.decode("ascii"))
            self.assertFalse(flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND))
            return real_open(path, flags, *args, **kwargs)

        with redirect_stdout(stdout), redirect_stderr(stderr), patch.object(os, "open", guarded_open):
            result = diagnose(self.installer, firmware_path=self.firmware)

        self.assertEqual(self.snapshot(), before)
        for action in self.forbidden:
            getattr(self.installer, action).assert_not_called()
        output = json.dumps(result) + stdout.getvalue() + stderr.getvalue()
        for secret in (*PRIVATE.decode("ascii").split(), self.root.name):
            self.assertNotIn(secret, output)
        self.assertEqual(stdout.getvalue() + stderr.getvalue(), "")
        self.assertEqual(result["status"], "diagnosed")
        self.assertRegex(result["next_step"], r"^[a-z_]+$")
        return result

    def test_running_api_is_not_needed_to_report_stopped_stock_v41(self):
        report = self.report()
        self.assertEqual(report["firmware"], "1.3.3.46")
        self.assertEqual(report["commit"], V41)
        self.assertIs(report["reviewed_commit"], True)
        self.assertEqual(report["service"], "not_detected")
        self.assertEqual(report["launcher"], "stock")
        self.assertEqual(report["environment"], "stock")
        self.assertEqual(report["database"], "sqlite")
        self.assertEqual(report["recovery"], "none")
        self.assertEqual(report["next_step"], "review_stopped_service")
        self.installer.command.assert_called_once()
        self.installer.process.assert_not_called()

    def test_missing_files_remain_diagnosable_without_running_git_or_moonraker(self):
        self.firmware.unlink()
        self.installer.SERVICE.unlink()
        self.installer.DATABASE.unlink()
        (self.installer.LIVE / "bin/python").unlink()
        (self.installer.LIVE / "bin").rmdir()
        self.installer.LIVE.rmdir()
        (self.installer.REPO / ".git").rmdir()

        report = self.report()
        self.assertIsNone(report["commit"])
        self.assertEqual(report["firmware"], "unavailable")
        self.assertEqual(report["service"], "not_detected")
        self.assertEqual(report["launcher"], "unverified")
        self.assertEqual(report["environment"], "missing")
        self.assertEqual(report["database"], "missing")
        self.installer.command.assert_not_called()
        self.installer.process.assert_not_called()

    def test_malformed_and_unreadable_values_cannot_leak_into_output(self):
        self.installer.command.side_effect = None
        self.installer.command.return_value = V41.encode("ascii") + b"\n" + PRIVATE
        self.installer.PID_FILE.write_bytes(b"1842\n")
        self.installer.process.side_effect = FixtureInstallError(PRIVATE.decode("ascii"))
        self.installer.SERVICE.write_bytes(PRIVATE)
        self.installer.DATABASE.write_bytes(PRIVATE)
        self.installer.RECOVERY.mkdir(parents=True)
        self.installer.STATE.write_bytes(PRIVATE)
        self.installer.read_state.side_effect = ValueError(PRIVATE.decode("ascii"))

        report = self.report(unavailable_path=self.firmware)
        self.assertIsNone(report["commit"])
        self.assertIs(report["reviewed_commit"], False)
        self.assertEqual(report["firmware"], "unavailable")
        self.assertEqual(report["service"], "unverified")
        self.assertEqual(report["launcher"], "unverified")
        self.assertEqual(report["database"], "unverified")
        self.assertEqual(report["recovery"], "unverified")
        self.assertEqual(report["next_step"], "review_recovery")

    def test_interrupted_switch_reports_recovery_before_stopped_service(self):
        self.installer.SERVICE.write_bytes(START_GUARD)
        self.installer.RECOVERY.mkdir(parents=True)
        self.installer.STATE.write_bytes(b'{"phase":"switching"}')
        self.installer.read_state.return_value = {"phase": "switching"}
        report = self.report()
        self.assertEqual(report["service"], "not_detected")
        self.assertEqual(report["launcher"], "start_guard")
        self.assertEqual(report["recovery"], "switching")
        self.assertEqual(report["next_step"], "review_recovery")

    def test_lmdb_and_mixed_database_are_reported_without_reading_print_data(self):
        self.lmdb.write_bytes(PRIVATE)
        self.assertEqual(self.report()["database"], "mixed")
        self.installer.DATABASE.unlink()
        self.assertEqual(self.report()["database"], "lmdb")

    def test_valid_unreviewed_commit_is_reported_without_suggesting_setup(self):
        unknown = "a" * 40
        self.installer.command.side_effect = FixtureInstallError(PRIVATE.decode("ascii"))
        failed = self.report()
        self.assertIsNone(failed["commit"])
        self.assertIs(failed["reviewed_commit"], False)

        self.installer.command.side_effect = None
        self.installer.command.return_value = unknown.encode("ascii") + b"\n"
        self.installer.PID_FILE.write_bytes(b"1842\n")
        self.installer.process.return_value = (1842, "1234", self.installer.LIVE / "bin/python")
        known_format = self.report()
        self.assertEqual(known_format["commit"], unknown)
        self.assertIs(known_format["reviewed_commit"], False)
        self.assertEqual(known_format["next_step"], "review_setup")

    @unittest.skipUnless(os.name == "posix", "requires POSIX symlinks")
    def test_parent_pid_directory_alias_is_allowed_but_pid_file_link_is_not(self):
        run = self.root / "run"
        run.mkdir()
        alias = self.root / "run-alias"
        alias.symlink_to(run, target_is_directory=True)
        self.installer.PID_FILE = alias / "moonraker.pid"
        actual = run / "moonraker.pid"
        actual.write_bytes(b"1842\n")
        self.installer.process.return_value = (1842, "1234", self.installer.LIVE / "bin/python")
        report = self.report()
        self.assertEqual((report["service"], report["next_step"]), ("detected", "run_setup_check"))
        self.installer.process.assert_called_once()

        self.installer.process.reset_mock()
        other_file = run / "other.pid"
        actual.rename(other_file)
        actual.symlink_to(other_file)
        report = self.report()
        self.assertEqual((report["service"], report["next_step"]), ("unverified", "review_stopped_service"))
        self.installer.process.assert_not_called()

    @unittest.skipUnless(os.name == "posix", "requires POSIX symlinks")
    def test_active_managed_layout_runs_no_changes_or_secret_process_output(self):
        installer = self.installer
        installer.RECOVERY.mkdir(parents=True)
        installer.LIVE.rename(installer.VENV)
        installer.LIVE.symlink_to(installer.VENV, target_is_directory=True)
        (installer.RECOVERY / installer.SERVICE.name).write_bytes(LAUNCHER)
        installer.SERVICE.write_bytes(LAUNCHER.replace(OLD_BLOCK, HOOK_BLOCK))
        installer.PID_FILE.write_bytes(b"1842\n")
        installer.process.return_value = (1842, "1234", Path(PRIVATE.decode("ascii")))
        installer.STATE.write_bytes(b'{"phase":"active"}')
        installer.read_state.return_value = {"phase": "active", "details": PRIVATE.decode("ascii")}

        report = self.report()
        self.assertEqual(report["service"], "detected")
        self.assertEqual(report["launcher"], "managed")
        self.assertEqual(report["environment"], "managed")
        self.assertEqual(report["recovery"], "active")
        self.assertEqual(report["next_step"], "run_setup_check")
