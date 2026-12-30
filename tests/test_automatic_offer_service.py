"""Exercise the background runner without the printer or any network access."""

import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock


SOURCE = Path(__file__).resolve().parents[1] / "tools" / "automatic_offer_service.py"
SPEC = importlib.util.spec_from_file_location("automatic_offer_service", SOURCE)
service = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(service)


class ResultTests(unittest.TestCase):
    def test_only_status_codes_and_commit_hashes_are_retained(self):
        source = "a" * 40
        target = "b" * 40
        raw = json.dumps({
            "status": "waiting_for_profile", "current": source, "target": target,
            "pin": "/secret/private", "gui_ready": False, "reason": "target_not_supported",
            "reasons": ["outside_documentation", "/secret/detail", ["nested"]],
            "next_action": "Raw diagnostics should never be persisted.",
        }).encode("ascii")
        self.assertEqual(service.public_result(raw, 0), {
            "status": "waiting_for_profile", "current": source, "target": target, "gui_ready": False,
            "reason": "target_not_supported", "reasons": ["outside_documentation"],
        })

    def test_failed_or_unparseable_command_has_a_fixed_result(self):
        self.assertEqual(service.public_result(b'{"status":"prepared"}', 1), {"status": "offer_failed"})
        for raw in (b"private log", b"\x80", b"[]", b'{"status":[]}', b"[" * 2000):
            with self.subTest(raw=raw[:32]):
                self.assertEqual(service.public_result(raw, 0), {"status": "invalid_offer_result"})

    def test_pending_transition_is_reported_with_the_setup_pending_exit_code(self):
        self.assertEqual(service.public_result(b'{"status":"transition_pending"}', 3),
                         {"status": "transition_pending"})
        self.assertEqual(service.public_result(b'{"status":"prepared"}', 3), {"status": "offer_failed"})

    def test_ready_offer_requires_a_consistent_exact_transition(self):
        prepared = {"status": "prepared", "gui_ready": True, "current": "a" * 40,
                    "pin": "b" * 40, "target": "b" * 40}
        self.assertEqual(service.public_result(json.dumps(prepared), 0), prepared)
        prepared["pin"] = "c" * 40
        self.assertEqual(service.public_result(json.dumps(prepared), 0), {"status": "invalid_offer_result"})

    def test_launcher_runs_only_the_installed_snapshot_offer(self):
        with tempfile.TemporaryDirectory() as folder:
            setup = Path(folder).resolve() / "tools" / "setup.py"
            setup.parent.mkdir()
            setup.touch()
            with mock.patch.object(service, "SETUP", setup), mock.patch.object(service, "TOOLS", setup.parent):
                with mock.patch.object(service.subprocess, "Popen") as launch:
                    service._spawn_offer(7)
            self.assertEqual(launch.call_args.args[0], [service.PYTHON, "-I", "-B", str(setup), "offer"])
            self.assertEqual(launch.call_args.kwargs["pass_fds"], (7,))


@unittest.skipUnless(sys.platform == "linux", "The service uses Linux flock and pipe polling.")
class LinuxServiceTests(unittest.TestCase):
    def test_status_is_atomic_bounded_and_identical_results_are_not_rewritten(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder).resolve() / "automatic-offer-status.json"
            with mock.patch.object(service, "STATUS", path):
                service._publish({"status": "waiting"})
                self.assertEqual(json.loads(path.read_text())["status"], "waiting")
                initial = path.stat()
                self.assertEqual(initial.st_mode & 0o777, 0o600)
                service._publish({"status": "waiting"})
                self.assertEqual(path.stat().st_ino, initial.st_ino)
                service._publish({"status": "prepared"})
                self.assertNotEqual(path.stat().st_ino, initial.st_ino)
                self.assertEqual(set(path.parent.iterdir()), {path})

    def test_overdue_process_finishes_and_oversized_output_is_discarded(self):
        script = "import time; time.sleep(1.2); print('x' * 32768)"
        with subprocess.Popen([sys.executable, "-c", script], stdout=subprocess.PIPE) as child:
            overdue = []

            def publish(result):
                overdue.append(result)
                self.assertIsNone(child.poll())

            with mock.patch.object(service, "OFFER_TIMEOUT_SECONDS", 0.01):
                result = service._read_result(child, publish)
            self.assertEqual(overdue, [{"status": "offer_overdue"}])
            self.assertEqual(result, {"status": "invalid_offer_result"})
            self.assertEqual(child.returncode, 0)

    def test_stop_drains_inherited_lock_instead_of_terminating_child(self):
        with tempfile.TemporaryDirectory() as folder:
            control = Path(folder).resolve()
            with mock.patch.object(service, "CONTROL", control):
                script = "import time; time.sleep(10)"
                with service._lock("worker.lock") as fd:
                    child = subprocess.Popen([sys.executable, "-c", script], pass_fds=(fd,))
                with child:
                    try:
                        with mock.patch.object(service, "STOP_WAIT_SECONDS", 0):
                            self.assertEqual(service._stop(), 1)
                        self.assertTrue(service._stopping())
                        self.assertIsNone(child.poll())
                    finally:
                        child.terminate()
                self.assertEqual(service._stop(), 0)


if __name__ == "__main__":
    unittest.main()
