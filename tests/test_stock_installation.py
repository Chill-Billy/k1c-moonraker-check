import hashlib
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from contextlib import ExitStack, closing
from unittest.mock import Mock, patch

from k1c_maintenance.managed_config import TOOL_NAME, read_managed_config
from k1c_maintenance.setup import Setup
from k1c_maintenance.transition import MOONRAKER_ORIGIN

with patch.object(sys, "path", [str(Path(__file__).resolve().parents[1] / "tools"), *sys.path]):
    import install


V31 = "e0942594efb1c141ba2ff004257f5833aae21e28"
V35 = "43264ce144209740d7e6c6968f52f42cfacd74e6"
V39 = "44c800f5b01becb9d98e45ce5defc83baa16139f"
V41 = "c390c46f04149ca5960b5bc40f4576573e1b0e66"
V0 = "985c1d0bbeb90bc057d34a232c9dc3b05e0c6c8d"
V093_77 = "ccbfd6498941cb4d8b49d192c8dd34feacfbe84a"
V093_87 = "06cdffa169109f5ca1309903ad0ee7c2f7f62111"
V093_130 = "5b92e52e296d99ce43d1612ae83fb588ae47fc27"
V093_140 = "bac55c65f84315ff5a3ba2e02a8fb9aff461ec4b"
BRANCH = "refs/heads/master"
CONFIG = b"[server]\nport: 7125\n"
LAUNCHER = b"#!/bin/sh\ncase \"$1\" in\n" + install.OLD_BLOCK + b"esac\n"
REQUIREMENTS = b"pillow>=9.5.0,<=13.0.0\n"
SYSTEM_REQUIREMENTS = b'{"debian":[]}'
SCHEMA = {
    "namespace_store": """namespace_store (
    namespace TEXT NOT NULL,
    key TEXT NOT NULL,
    value record NOT NULL,
    PRIMARY KEY (namespace, key)
)""",
    "job_history": """job_history (
    job_id INTEGER PRIMARY KEY ASC,
    user TEXT NOT NULL,
    filename TEXT,
    status TEXT NOT NULL,
    start_time REAL NOT NULL,
    end_time REAL,
    print_duration REAL NOT NULL,
    total_duration REAL NOT NULL,
    filament_used REAL NOT NULL,
    metadata pyjson,
    auxiliary_data pyjson NOT NULL,
    instance_id TEXT NOT NULL
)""",
    "job_totals": """job_totals (
    provider TEXT NOT NULL,
    field TEXT NOT NULL,
    maximum REAL,
    total REAL,
    instance_id TEXT NOT NULL,
    PRIMARY KEY (provider, field, instance_id)
)""",
}


@unittest.skipUnless(os.name == "posix", "requires POSIX recovery files and symlinks")
class StockInstallationTests(unittest.TestCase):
    def setUp(self):
        contexts = ExitStack()
        self.addCleanup(contexts.close)
        area = contexts.enter_context(tempfile.TemporaryDirectory())
        root = Path(area).resolve()
        base = root / "managed"
        recovery = base / "recovery"
        self.repo = root / "moonraker" / "moonraker"
        self.live = root / "moonraker" / "moonraker-env"
        self.config = root / "moonraker.conf"
        self.launcher = root / "moonraker-service"
        self.database = root / "printer_data/database/moonraker-sql.db"
        self.database.parent.mkdir(parents=True)
        self.venv = base / "moonraker-env"
        self.recovery = recovery
        self.repo.mkdir(parents=True)
        (self.live / "bin").mkdir(parents=True)
        (self.live / "bin/python").write_bytes(b"stock runtime")
        self.config.write_bytes(CONFIG)
        self.launcher.write_bytes(LAUNCHER)
        with closing(sqlite3.connect(self.database)) as db, db:
            db.execute("CREATE TABLE table_registry (name TEXT NOT NULL PRIMARY KEY, prototype TEXT NOT NULL, version INT)")
            for name, prototype in SCHEMA.items():
                db.execute("CREATE TABLE " + prototype)
                db.execute("INSERT INTO table_registry VALUES (?, ?, 1)", (name, prototype))
            db.execute("INSERT INTO namespace_store VALUES ('fixture', 'settings', X'0173657474696e6773')")
            db.execute("INSERT INTO job_totals VALUES ('fixture', 'total_jobs', 0, 0, 'test-device')")
        self.append_job("before.gcode")

        self.contexts = contexts
        self.source = self.head = V35
        self.target = install.TARGET
        self.manifests = {
            V35: (REQUIREMENTS, SYSTEM_REQUIREMENTS),
            install.TARGET: (REQUIREMENTS, SYSTEM_REQUIREMENTS),
            V41: (REQUIREMENTS, SYSTEM_REQUIREMENTS),
        }
        self.fail_target_start = False
        self.job_written_on_failed_start = None
        self.pid = 101
        self.python = self.live / "bin/python"
        self.starts = []
        self.updates = []
        self.resets = []
        history = install.history
        requirements_hash = hashlib.sha256(REQUIREMENTS).hexdigest()
        system_requirements_hash = hashlib.sha256(SYSTEM_REQUIREMENTS).hexdigest()
        shared_manifests = dict.fromkeys((V35, V39, V41), (requirements_hash, system_requirements_hash))
        self.assertLessEqual(shared_manifests.keys(), install.DIRECT_SOURCES.keys())
        contexts.enter_context(patch.dict(install.DIRECT_SOURCES, shared_manifests))
        contexts.enter_context(patch.multiple(
            install, DATA=root, BASE=base, REPO=self.repo, LIVE=self.live,
            CONFIG=self.config, DATABASE=self.database, SERVICE=self.launcher,
            RECOVERY=recovery, STATE=recovery / "state.json", VENV=self.venv,
            WHEELS=base / "wheels", RUNTIME=base / "runtime", STAGED_ASSETS=base / "assets",
            WORKER=base / "restart-moonraker.py", RESTART_LOCK=root / "restart.lock",
            FIRMWARE_LAUNCHER_SHA=hashlib.sha256(LAUNCHER).hexdigest(),
            REQUIREMENTS_SHA=requirements_hash, SYSTEM_REQUIREMENTS_SHA=system_requirements_hash,
            installed_firmware=Mock(), process=self.process, stop=self.stop, start=self.start,
            offline_idle=Mock(),
            verify_bundle=Mock(return_value=({}, 0, 0)), stage=self.stage, pip_probe=Mock(),
            api=self.api, command=Mock(return_value=b""), git=self.git,
            history=lambda path=None: history(self.database if path is None else path),
        ))
        contexts.enter_context(patch.object(os, "sync"))
        contexts.enter_context(patch.object(install.shutil, "disk_usage", return_value=Mock(free=2**30)))
        contexts.enter_context(patch("k1c_maintenance.deployment.INIT", root / "automatic-init"))
        self.setup = Setup(install, Mock(), root / "bundle")
        contexts.enter_context(patch.object(self.setup.maintenance, "_post", side_effect=self.post))

    def append_job(self, filename):
        with closing(sqlite3.connect(self.database)) as db, db:
            db.execute(
                "INSERT INTO job_history VALUES (NULL, 'fixture', ?, 'completed', "
                "1, 2, 1, 1, 2, '{}', '[]', 'test-device')",
                (filename,),
            )
            db.execute("UPDATE job_totals SET total = total + 1")

    def prepare_direct_source(self, source):
        self.source = self.head = source
        self.target = V41
        self.manifests[source] = (
            self.manifests[V41] if source in (V31, V35, V39)
            else (b"pillow<=11.1.0\n", b'{"debian":["fixture-old-package"]}')
        )
        self.assertIn(source, install.DIRECT_SOURCES)
        hashes = tuple(hashlib.sha256(data).hexdigest() for data in self.manifests[source])
        self.contexts.enter_context(patch.dict(install.DIRECT_SOURCES, {source: hashes}))

    def stage(self, _paths):
        (self.venv / "bin").mkdir(parents=True)
        (self.venv / "bin/python").write_bytes(b"shared runtime")

    def git(self, *args):
        if args == ("rev-parse", "HEAD"):
            return self.head.encode("ascii")
        if args == ("symbolic-ref", "HEAD"):
            return BRANCH.encode("ascii")
        if args == ("config", "--get", "remote.origin.url"):
            return MOONRAKER_ORIGIN.encode("ascii")
        if args[:2] == ("reset", "--keep"):
            self.resets.append(args[2])
            self.head = args[2]
            return b""
        if args[:1] == ("show",):
            commit, path = args[1].split(":", 1)
            member = (install.BUILTIN_REQUIREMENTS, "scripts/system-dependencies.json").index(path)
            return self.manifests[commit][member]
        if args[:2] == ("merge-base", "--is-ancestor"):
            self.assertIn(args[2], (self.source, self.target))
            self.assertEqual(args[3], self.target)
            return b""
        if args == ("status", "--porcelain=v1", "--untracked-files=all", "-z"):
            return b""
        if args[:4] == ("ls-tree", "-r", "--name-only", "-z"):
            self.assertIn(args[4], (self.source, self.target))
            return b""
        self.fail(f"Unexpected Git fixture call: {args!r}")

    def process(self, strict=True):
        return (self.pid, str(self.pid), self.python) if self.python else None

    def stop(self):
        self.python = None

    def start(self, commit, python):
        self.assertIsNone(self.process())
        self.assertEqual(self.head, commit)
        self.assertTrue(python.is_file())
        if self.fail_target_start and commit == self.target and python.samefile(self.venv / "bin/python"):
            if self.job_written_on_failed_start:
                self.append_job(self.job_written_on_failed_start)
            raise install.InstallError("Fixture target unable to start.")
        self.pid += 1
        self.python = python
        self.starts.append((commit, python.read_bytes()))
        return self.api("/server/info")

    def api(self, endpoint):
        if endpoint == "/server/info":
            return {"moonraker_version": "fixture-g" + self.head[:7], "klippy_connected": True,
                    "klippy_state": "ready", "components": ["machine"], "failed_components": []}
        if endpoint == "/server/config":
            config = {"machine": {"provider": "supervisord_cli"}}
            actual = self.config.read_bytes()
            if actual != CONFIG:
                pin, registered = read_managed_config(CONFIG, actual)
                config["update_manager moonraker"] = {"pinned_commit": pin}
                if registered:
                    config["update_manager " + TOOL_NAME] = {}
            return {"config": config}
        if endpoint == install.OBJECTS:
            return {"status": {"print_stats": {"state": "standby"}, "pause_resume": {"is_paused": False},
                               "virtual_sdcard": {"is_active": False}, "heater_bed": {"target": 0},
                               "extruder": {"target": 0}}}
        if endpoint == "/server/job_queue/status":
            return {"queued_jobs": []}
        if endpoint == "/machine/update/status":
            return {"busy": False, "version_info": {"moonraker": {
                "current_hash": self.head, "remote_hash": self.target, "is_valid": True, "is_dirty": False,
            }}}
        self.fail(f"Unexpected API fixture call: {endpoint}")

    def post(self, path, name, _timeout):
        self.assertEqual(name, "moonraker")
        self.updates.append(path)
        if path == "/machine/update/refresh":
            return
        self.assertEqual(path, "/machine/update/upgrade")
        requested = json.loads(self.setup.initial_journal.read_bytes())
        self.assertEqual((requested["source"], requested["target"], requested["phase"]),
                         (self.source, install.TARGET, "requested"))
        self.stop()
        self.head = install.TARGET
        self.start(self.head, self.venv / "bin/python")

    def install_earlier_v39_base(self, source):
        self.prepare_direct_source(source)
        self.target = V39
        before = install.history()
        with patch.object(install, "stock_target", return_value=self.target):
            install.install(self.setup.bundle)
        previous = install.read_state()
        self.assertEqual(previous.pop("base_commit"), V39)
        self.assertNotIn("original_history", previous)
        install.save_state(previous)
        return before

    def test_existing_v35_journal_without_base_keeps_the_native_v39_path(self):
        before = self.install_earlier_v39_base(V35)
        self.assert_native_roundtrip(V35, before)

    def test_existing_v31_journal_without_base_keeps_the_native_v39_path(self):
        before = self.install_earlier_v39_base(V31)
        self.assert_native_roundtrip(V31, before)

    def test_existing_v39_journal_without_base_restores_original_v39(self):
        before = self.install_earlier_v39_base(V39)
        managed = self.setup._snapshot()
        self.assertEqual((managed.kind, managed.current, managed.pin), ("managed", V39, V39))
        self.assertEqual(install.history(self.recovery / self.database.name), before)
        self.append_job("after.gcode")

        self.setup.maintenance.restore_stock()
        self.assert_stock_restored(V39)
        self.assertEqual(self.resets, [])
        self.assertEqual(self.starts, [(V39, b"shared runtime"), (V39, b"stock runtime")])
        self.assert_history("before.gcode", "after.gcode")

    def test_earlier_direct_v39_journal_retains_the_original_legacy_rollback(self):
        self.prepare_direct_source(V093_77)
        self.target = V39
        before = install.migration_history(self.database)
        with patch.object(install, "DIRECT_TARGET", V39):
            install.install(self.setup.bundle)
        previous = install.read_state()
        self.assertEqual(previous.pop("base_commit"), V39)
        self.assertEqual(previous["original_history"], before)
        self.assertTrue(previous["migration_verified"])
        install.save_state(previous)
        self.append_job("after.gcode")

        self.setup.maintenance.restore_stock()
        self.assert_stock_restored(V093_77)
        self.assertEqual(self.resets, [V39, V093_77])
        self.assertEqual(self.starts, [(V39, b"shared runtime"), (V093_77, b"stock runtime")])
        self.assert_history("before.gcode", "after.gcode")

    def assert_native_roundtrip(self, source, before):
        initial = self.setup._snapshot()
        self.assertEqual((initial.kind, initial.current), ("initial", source))
        managed = self.setup._finish_initial(initial)
        self.assertEqual((managed.kind, managed.current, managed.initial["phase"]),
                         ("managed", install.TARGET, "complete"))
        self.assertEqual(self.updates, ["/machine/update/refresh", "/machine/update/upgrade"])
        self.assertEqual(install.history(), before)
        self.assertTrue(self.live.samefile(self.venv))
        self.assertEqual(install.history(self.recovery / self.database.name), before)

        self.append_job("after.gcode")
        after = install.history()
        self.setup.maintenance.restore_stock()
        self.assertEqual(install.read_state()["phase"], "rolled-back")
        self.assertEqual(self.resets, [source])
        self.assertEqual(self.head, source)
        self.assertFalse(self.live.is_symlink())
        self.assertFalse(self.venv.exists())
        self.assertEqual(self.config.read_bytes(), CONFIG)
        self.assertEqual(self.launcher.read_bytes(), LAUNCHER)
        self.assertEqual(self.starts, [(source, b"shared runtime"), (install.TARGET, b"shared runtime"),
                                      (source, b"stock runtime")])
        self.assertNotEqual(before, after)
        self.assertEqual(install.history(), after)
        self.assert_history("before.gcode", "after.gcode")

    def assert_history(self, *filenames):
        with closing(sqlite3.connect(self.database)) as db:
            self.assertEqual(db.execute("PRAGMA integrity_check").fetchall(), [("ok",)])
            self.assertEqual(db.execute("SELECT filename FROM job_history ORDER BY job_id").fetchall(),
                             [(name,) for name in filenames])
            self.assertEqual(db.execute("SELECT total FROM job_totals").fetchall(), [(float(len(filenames)),)])
            self.assertEqual(db.execute("SELECT value FROM namespace_store").fetchone()[0], b"\x01settings")

    def exercise_direct_migration(self, source):
        self.prepare_direct_source(source)
        before = install.history()
        stock = self.setup.check()
        self.assertEqual((stock["status"], stock["current"], stock["target"], stock["strategy"]),
                         ("stock", source, V41, "direct_to_v41"))
        install.install(self.setup.bundle)
        managed = self.setup._snapshot()
        self.assertEqual((managed.kind, managed.current, managed.initial), ("managed", V41, None))
        self.assertEqual(install.read_state()["base_commit"], V41)
        self.assertEqual(self.resets, [V41])
        self.assertTrue(self.live.samefile(self.venv))
        self.assertEqual(install.history(self.recovery / self.database.name), before)
        self.assert_history("before.gcode")
        self.append_job("after.gcode")

        self.setup.maintenance.restore_stock()
        self.assert_stock_restored(source)
        self.assertEqual(self.resets, [V41, source])
        self.assertEqual(self.starts, [(V41, b"shared runtime"), (source, b"stock runtime")])
        self.assert_history("before.gcode", "after.gcode")

    def assert_stock_restored(self, source):
        self.assertEqual(self.updates, [])
        self.assertEqual(install.read_state()["phase"], "rolled-back")
        self.assertEqual(self.head, source)
        self.assertFalse(self.live.is_symlink())
        self.assertFalse(self.venv.exists())
        self.assertEqual((self.live / "bin/python").read_bytes(), b"stock runtime")
        self.assertEqual(self.config.read_bytes(), CONFIG)
        self.assertEqual(self.launcher.read_bytes(), LAUNCHER)

    def test_v31_moves_directly_to_v41_and_restores_stock(self):
        self.exercise_direct_migration(V31)

    def test_v35_moves_directly_to_v41_and_restores_stock(self):
        self.exercise_direct_migration(V35)

    def test_v39_moves_directly_to_v41_and_restores_stock(self):
        self.exercise_direct_migration(V39)

    def test_v0_11_0_0_moves_directly_to_v41_and_restores_stock(self):
        self.exercise_direct_migration(V0)

    def test_v0_9_3_77_moves_directly_to_v41_and_restores_stock(self):
        self.exercise_direct_migration(V093_77)

    def test_v0_9_3_87_moves_directly_to_v41_and_restores_stock(self):
        self.exercise_direct_migration(V093_87)

    def test_v0_9_3_130_moves_directly_to_v41_and_restores_stock(self):
        self.exercise_direct_migration(V093_130)

    def test_v0_9_3_140_moves_directly_to_v41_and_restores_stock(self):
        self.exercise_direct_migration(V093_140)

    def test_original_v41_installs_and_restores_without_switching_git_commits(self):
        self.source = self.head = self.target = V41
        before = install.migration_history(self.database)
        stock = self.setup.check()
        self.assertEqual((stock["status"], stock["current"], stock["target"], stock["strategy"]),
                         ("stock", V41, V41, "adopt_v41"))
        with patch.object(self.setup.maintenance, "_tool_checkout"), patch.object(
            self.setup.maintenance, "_latest", return_value=V41,
        ), patch.object(install, "replace", wraps=install.replace) as replace:
            result = self.setup.install()
            self.assertEqual((result["status"], result["current"], result["pin"], result["tool_entry"]),
                             ("already_current", V41, V41, True))
            state = install.read_state()
            self.assertEqual((state["commit"], state["base_commit"], state["phase"]), (V41, V41, "active"))
            self.assertEqual(state["original_history"], before)
            self.assertEqual(install.migration_history(self.recovery / self.database.name), before)
            self.assertTrue(self.live.samefile(self.venv))
            self.assertEqual(self.launcher.read_bytes(), LAUNCHER.replace(install.OLD_BLOCK, install.HOOK_BLOCK))
            self.assert_history("before.gcode")

            self.stop()
            self.start(V41, self.live / "bin/python")
            restarted = self.setup.check()
            self.assertEqual((restarted["status"], restarted["current"], restarted["pin"], restarted["tool_entry"]),
                             ("managed", V41, V41, True))
            self.append_job("after.gcode")
            self.setup.maintenance.restore_stock()
            guards = [item for item in replace.call_args_list if item.args[:2] == (self.launcher, install.START_GUARD)]
            self.assertEqual(len(guards), 2)

        self.assert_stock_restored(V41)
        self.assertEqual(self.resets, [])
        self.assertEqual(self.starts, [(V41, b"shared runtime")] * 4 + [(V41, b"stock runtime")])
        self.assert_history("before.gcode", "after.gcode")

    def test_failed_managed_start_recovers_original_v41_runtime_and_history(self):
        self.source = self.head = self.target = V41
        self.fail_target_start = True
        with self.assertRaisesRegex(install.InstallError, "Fixture target unable to start"):
            install.install(self.setup.bundle)
        self.assert_stock_restored(V41)
        self.assertEqual(self.resets, [])
        self.assertEqual(self.starts, [(V41, b"stock runtime")])
        self.assert_history("before.gcode")

    def test_failed_v41_start_restores_the_original_legacy_checkout_and_history(self):
        self.prepare_direct_source(V093_77)
        self.fail_target_start = True
        with self.assertRaisesRegex(install.InstallError, "Fixture target unable to start"):
            install.install(self.setup.bundle)
        self.assert_stock_restored(V093_77)
        self.assertEqual(self.resets, [V41, V093_77])
        self.assertEqual(self.starts, [(V093_77, b"stock runtime")])
        self.assert_history("before.gcode")

    def test_incompatible_legacy_database_schema_stops_before_changing_service_or_git(self):
        self.prepare_direct_source(V093_77)
        with closing(sqlite3.connect(self.database)) as db, db:
            db.execute("UPDATE table_registry SET version=2 WHERE name='job_history'")
        with self.assertRaisesRegex(install.InstallError, "requires a separate migration profile"):
            install.install(self.setup.bundle)
        install.verify_bundle.assert_not_called()
        self.assertEqual(self.resets, [])
        self.assertEqual(self.starts, [])
        self.assertEqual(self.head, V093_77)
        self.assertEqual(self.config.read_bytes(), CONFIG)
        self.assertEqual(self.launcher.read_bytes(), LAUNCHER)
        self.assertFalse(install.BASE.exists())
        self.assert_history("before.gcode")

    def test_failed_start_with_new_job_keeps_live_and_recovery_history_for_inspection(self):
        self.prepare_direct_source(V093_77)
        self.fail_target_start = True
        self.job_written_on_failed_start = "during-start.gcode"
        original = install.history()
        with self.assertRaisesRegex(install.InstallError, "Fixture target unable to start"):
            install.install(self.setup.bundle)
        self.assertEqual(install.read_state()["phase"], "switching")
        self.assertEqual(self.resets, [V41])
        self.assertEqual(self.starts, [])
        self.assertTrue(self.live.samefile(self.venv))
        self.assertEqual((self.recovery / self.live.name / "bin/python").read_bytes(), b"stock runtime")
        self.assertEqual(install.history(self.recovery / self.database.name), original)
        self.assert_history("before.gcode", "during-start.gcode")
