"""Check migration of the persistent offer service without starting a printer process."""

import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from k1c_maintenance import deployment
from k1c_maintenance.transition import TransitionError


SOURCE = Path(__file__).resolve().parents[1] / "tools" / deployment.INIT_FILE


class DeploymentTests(unittest.TestCase):
    def setUp(self):
        area = tempfile.TemporaryDirectory()
        self.addCleanup(area.cleanup)
        root = Path(area.name).resolve()
        self.init = root / "S57k1c_moonraker_offer"
        self.legacy = b"verified v0.2.1 launcher"
        self.current = SOURCE.read_bytes()
        self.init.write_bytes(self.legacy)
        self.installer = Mock(DATA=root, RECOVERY=root / "recovery")
        self.service = deployment.Deployment(self.installer, Mock())
        source = self.service.root / "tools" / deployment.INIT_FILE
        source.parent.mkdir(parents=True)
        source.write_bytes(self.current)
        self.events = []

        def verify(path, hashes):
            contents = path.read_bytes()
            observed = deployment.V021_INIT_SHA if contents == self.legacy else hashlib.sha256(contents).hexdigest()
            if observed not in hashes:
                raise TransitionError("Unverified launcher")
            return contents

        def command(args, _action, **_kwargs):
            self.assertEqual(args[:2], ["/bin/sh", self.init])
            self.events.append((args[2], self.init.read_bytes()))

        def replace(path, contents):
            self.events.append(("replace", contents))
            path.write_bytes(contents)

        def chmod(path, mode):
            self.assertEqual(path, self.init)
            self.events.append(("chmod", mode))

        self.installer.command.side_effect = command
        self.installer.replace.side_effect = replace
        for config in (patch.object(deployment, "INIT", self.init), patch.object(deployment, "_read_known", verify),
                       patch.object(Path, "chmod", chmod)):
            config.start()
            self.addCleanup(config.stop)

    def test_release_init_hash_matches_fixed_runner_path(self):
        self.assertEqual(hashlib.sha256(self.current).hexdigest(), deployment.INIT_SHA)
        self.assertIn(b"/v0.2.2/tools/automatic_offer_service.py", self.current)

    def test_old_service_can_be_inspected_and_disabled_without_rewriting(self):
        self.assertIn("enabled", self.service.status())
        self.assertTrue(deployment.stop_automatic(self.installer))
        self.assertEqual(self.events, [("chmod", 0o600), ("stop", self.legacy)])
        self.assertEqual(self.init.read_bytes(), self.legacy)

    def test_enable_drains_legacy_worker_before_replacing_its_init(self):
        self.service.enable()
        self.assertEqual(self.events, [("chmod", 0o600), ("stop", self.legacy), ("replace", self.current),
                                       ("chmod", 0o700), ("start", self.current)])
        self.events.clear()
        self.service.enable()
        self.assertEqual(self.events, [("chmod", 0o700), ("start", self.current)])

    def test_failed_legacy_stop_leaves_old_launcher_disabled_for_retry(self):
        working = self.installer.command.side_effect
        self.installer.command.side_effect = OSError("active offer has not completed")
        with self.assertRaises(OSError):
            self.service.enable()
        self.assertEqual(self.events, [("chmod", 0o600)])
        self.assertEqual(self.init.read_bytes(), self.legacy)
        self.installer.command.side_effect = working
        self.service.enable()
        self.assertEqual(self.init.read_bytes(), self.current)

    def test_failed_new_start_keeps_the_verified_new_launcher_disabled(self):
        working = self.installer.command.side_effect

        def fail_start(args, action, **kwargs):
            working(args, action, **kwargs)
            if args[2] == "start":
                raise OSError("start failed")

        self.installer.command.side_effect = fail_start
        with self.assertRaises(OSError):
            self.service.enable()
        self.assertEqual(self.events[-1], ("chmod", 0o600))
        self.assertEqual(self.init.read_bytes(), self.current)

    def test_unknown_init_is_neither_stopped_nor_replaced(self):
        self.init.write_bytes(b"unverified launcher")
        with self.assertRaises(TransitionError):
            self.service.enable()
        self.assertEqual(self.events, [])
        self.assertEqual(self.init.read_bytes(), b"unverified launcher")
