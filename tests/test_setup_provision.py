from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from k1c_maintenance.transition import TransitionError
from tools.setup import INSTALLED_FILES, provision, provision_for_setup


class RecoveryToolsTests(unittest.TestCase):
    def setUp(self):
        area = tempfile.TemporaryDirectory()
        self.addCleanup(area.cleanup)
        root = Path(area.name).resolve()
        self.source = root / "package"
        self.destination = root / "installed"
        for name in INSTALLED_FILES:
            path = self.source / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(name.encode("ascii"))

    def test_existing_base_files_and_new_helpers_are_kept_on_repeat(self):
        already_installed = self.destination / "tools/install.py"
        already_installed.parent.mkdir(parents=True)
        already_installed.write_bytes((self.source / "tools/install.py").read_bytes())
        before = already_installed.stat()
        provision(self.source, self.destination)
        provision(self.source, self.destination)
        for name in INSTALLED_FILES:
            self.assertEqual((self.destination / name).read_bytes(), (self.source / name).read_bytes())
        self.assertEqual(already_installed.stat().st_ino, before.st_ino)
        self.assertEqual(len([item for item in self.destination.rglob("*") if item.is_file()]),
                         len(INSTALLED_FILES))

    def test_differing_existing_files_are_detected_before_copying(self):
        existing = self.destination / "tools/k1c_install_bundle.py"
        existing.parent.mkdir(parents=True)
        existing.write_bytes(b"local existing content")
        with self.assertRaisesRegex(TransitionError, "existing recovery tool differs"):
            provision(self.source, self.destination)
        self.assertEqual(existing.read_bytes(), b"local existing content")
        self.assertFalse((self.destination / "profile.json").exists())

    def test_setup_from_tool_checkout_checks_origin_and_reuses_recovery_files(self):
        installer = Mock()
        with patch("k1c_maintenance.transition.TOOL_CHECKOUT", self.source), \
                patch("k1c_maintenance.transition.load_installer") as load, \
                patch("k1c_maintenance.transition.Maintenance") as maintenance, \
                patch("tools.setup.provision") as copy:
            provision_for_setup(self.source, installer)
        load.assert_called_once_with()
        maintenance.return_value._tool_checkout.assert_called_once_with()
        copy.assert_not_called()
