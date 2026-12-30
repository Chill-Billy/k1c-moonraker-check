from contextlib import ExitStack
from io import BytesIO
import itertools
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from tools import restart_moonraker_v021 as worker


class RestartWorkerTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.proc = self.root / "proc"
        self.proc.mkdir()
        self.pidfile = self.root / "pid"
        patches = ExitStack()
        self.addCleanup(patches.close)
        patches.enter_context(patch.multiple(worker, PID_FILE=self.pidfile, PROC_ROOT=self.proc))
        patches.enter_context(patch.object(worker.os, "getsid", return_value=42, create=True))
        patches.enter_context(patch.object(worker.os, "getpid", return_value=42))
        self.sleep = patches.enter_context(patch.object(worker.time, "sleep"))
        clock = itertools.count()
        patches.enter_context(patch.object(worker.time, "monotonic", side_effect=lambda: next(clock)))
        self.run = patches.enter_context(patch.object(worker.subprocess, "run", return_value=Mock(returncode=0)))
        self.original_ready = worker.api_ready
        self.ready = patches.enter_context(patch.object(worker, "api_ready", return_value=True))
        self.report = Mock()
        self.moonraker = b"\x00".join([b"python3.13", worker.ENTRY_POINT, *worker.DATA_ARGUMENTS, b""])

    def process(self, pid=123, started=456, state=b"S", args=None):
        path = self.proc / str(pid)
        path.mkdir(exist_ok=True)
        fields = b" ".join([state] + [b"0"] * 18 + [str(started).encode("ascii")])
        (path / "stat").write_bytes(str(pid).encode("ascii") + b" (process) name) " + fields)
        (path / "cmdline").write_bytes(self.moonraker if args is None else args)
        self.pidfile.write_text(str(pid), encoding="ascii")

    def actions(self):
        return [call.args[0][1] for call in self.run.call_args_list]

    def test_waiting_for_original_exit_does_not_read_empty_cmdline(self):
        self.process()

        def action(args, **options):
            if args[1] == "stop":
                self.process(args=b"")
            else:
                self.assertIsNone(worker.process_start(123))
                self.process(pid=124, started=789)
            return Mock(returncode=0)

        self.run.side_effect = action
        self.sleep.side_effect = lambda _: self.process(state=b"Z", args=b"")
        worker.restart(self.report)
        self.assertEqual(self.actions(), ["stop", "start"])
        self.report.assert_called_with("outcome=ready")

    def test_still_running_times_out_without_sending_start(self):
        self.process()
        with self.assertRaisesRegex(worker.RestartError, "previous_exit_timeout"):
            worker.restart(self.report)
        self.assertEqual(self.actions(), ["stop"])
        self.ready.assert_not_called()

    def test_foreign_pid_is_never_passed_to_service_stop(self):
        self.process(args=b"another-service\0")
        with self.assertRaisesRegex(worker.RestartError, "foreign_pid"):
            worker.restart(self.report)
        self.run.assert_not_called()

    def test_reused_pid_with_foreign_process_prevents_start(self):
        self.process()

        def stop(*args, **kwargs):
            self.process(started=789, args=b"another-service\0")
            return Mock(returncode=0)

        self.run.side_effect = stop
        with self.assertRaisesRegex(worker.RestartError, "foreign_pid"):
            worker.restart(self.report)
        self.assertEqual(self.actions(), ["stop"])

    def test_reused_pid_with_new_moonraker_is_not_started_twice(self):
        self.process()

        def stop(*args, **kwargs):
            self.process(started=789)
            return Mock(returncode=1)

        self.run.side_effect = stop
        worker.restart(self.report)
        self.assertEqual(self.actions(), ["stop"])
        self.report.assert_any_call("stage=stop_returned_nonzero")
        self.report.assert_called_with("outcome=ready")

    def test_changing_identity_during_proc_inspection_is_retried(self):
        self.process(args=b"another-service\0")
        with patch.object(worker, "process_start", side_effect=[b"456", b"789"]):
            self.assertIs(worker.service_process(), worker.RETRY)
        self.run.assert_not_called()

    def test_startup_shim_is_not_mistaken_for_absent_service(self):
        self.process(args=b"/sbin/start-stop-daemon\0")
        self.assertIs(worker.service_process(), worker.RETRY)

    def test_live_process_with_empty_cmdline_cannot_trigger_start(self):
        self.process()

        def stop(*args, **kwargs):
            self.process(state=b"Z", args=b"")
            self.process(pid=124, started=789, args=b"")
            return Mock(returncode=0)

        self.run.side_effect = stop
        with self.assertRaisesRegex(worker.RestartError, "replacement_identity_timeout"):
            worker.restart(self.report)
        self.assertEqual(self.actions(), ["stop"])

    def test_pid_file_with_invalid_value_cannot_trigger_stop_or_start(self):
        self.pidfile.write_text("1", encoding="ascii")
        with self.assertRaisesRegex(worker.RestartError, "invalid_pid_file"):
            worker.restart(self.report)
        self.run.assert_not_called()

    def test_api_readiness_rejects_malformed_response_and_failed_components(self):
        result = b'{"result":{"klippy_connected":true,"klippy_state":"ready","failed_components":["test"]}}'
        with patch.object(worker.API, "open", side_effect=[BytesIO(b"invalid"), BytesIO(result)]):
            self.assertFalse(self.original_ready())
            self.assertFalse(self.original_ready())

    def test_failure_logs_the_stage_and_type_without_subprocess_output(self):
        class FakeFcntl:
            LOCK_EX = 2
            LOCK_NB = 4
            flock = Mock()

        def checked_output(path, flags):
            return os.open(path, flags | os.O_CREAT, 0o600)

        def fail(report):
            report("stage=start_service")
            raise subprocess.CalledProcessError(1, ["fixture"], stderr=b"private fixture payload")

        persistent = self.root / "persistent"
        ephemeral = self.root / "ephemeral"
        with patch.dict(sys.modules, {"fcntl": FakeFcntl}), \
                patch.multiple(worker, LOCK_FILE=self.root / "lock", LOG_FILE=ephemeral,
                               PERSISTENT_LOG_FILE=persistent), \
                patch.object(worker, "private_file", side_effect=checked_output), \
                patch.object(worker, "restart", side_effect=fail), \
                patch.object(worker.os, "umask"):
            self.assertEqual(worker.main(), 1)
        text = persistent.read_text(encoding="ascii")
        self.assertEqual(ephemeral.read_text(encoding="ascii"), text)
        self.assertIn("stage=start_service", text)
        self.assertIn("outcome=failed error_type=CalledProcessError", text)
        self.assertNotIn("fixture", text)


if __name__ == "__main__":
    unittest.main()
