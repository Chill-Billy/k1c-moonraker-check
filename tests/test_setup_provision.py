import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

from k1c_maintenance import transition
from k1c_maintenance.deployment import VERSION_DIRECTORY
from k1c_maintenance.transition import TransitionError
from tools import setup as launcher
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

    def test_setup_from_tool_checkout_checks_origin_and_keeps_versioned_recovery(self):
        installer = Mock(DATA=self.destination)
        with patch("k1c_maintenance.transition.TOOL_CHECKOUT", self.source), \
                patch("k1c_maintenance.transition.Maintenance") as maintenance, \
                patch("tools.setup.provision") as copy:
            provision_for_setup(self.source, installer)
        maintenance.return_value._tool_checkout.assert_called_once_with()
        copy.assert_called_once_with(self.source, self.destination / "k1c-moonraker-tool" / VERSION_DIRECTORY)

    def test_package_provisions_new_snapshot_without_changing_flat_or_previous_files(self):
        recovery_tools = self.destination / "k1c-moonraker-tool"
        for path in (recovery_tools / "tools/install.py", recovery_tools / "v0.2.1/tools/install.py"):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"old verified copy")
        provision_for_setup(self.source, Mock(DATA=self.destination))
        self.assertEqual((recovery_tools / "tools/install.py").read_bytes(), b"old verified copy")
        self.assertEqual((recovery_tools / "v0.2.1/tools/install.py").read_bytes(), b"old verified copy")
        self.assertEqual((recovery_tools / VERSION_DIRECTORY / "tools/install.py").read_bytes(), b"tools/install.py")

    def test_package_inspection_selects_the_extracted_installer_for_both_actions(self):
        for action in ("diagnose", "verify-bundle"):
            with self.subTest(action=action):
                args = Mock(action=action)
                python = Mock(flags=Mock(isolated=True), dont_write_bytecode=True)
                with patch("tools.setup.sys", python), patch("tools.setup.os.umask"), \
                        patch.dict(launcher.os.environ), \
                        patch("k1c_maintenance.setup.arguments", return_value=args), \
                        patch("k1c_maintenance.transition.load_installer") as load, \
                        patch("k1c_maintenance.setup.run", return_value=0) as run:
                    self.assertEqual(launcher.main(), 0)
                tools = Path(launcher.__file__).resolve().parent
                load.assert_called_once_with(tools, use_recovery=False)
                run.assert_called_once_with(load.return_value, None, args)


class InstallerSelectionTests(unittest.TestCase):
    def setUp(self):
        area = tempfile.TemporaryDirectory()
        self.addCleanup(area.cleanup)
        root = Path(area.name).resolve()
        self.old = root / "old/tools"
        self.previous = root / "safe/v0.2.1/tools"
        self.installed = root / "safe" / VERSION_DIRECTORY / "tools"
        self.package = root / "package/tools"
        self.record = root / "state.json"
        common_files = {"k1c_install_bundle.py": b"BUNDLE_ORIGIN = 'verified'\n", "restart_moonraker.py": b"worker"}
        code = ("import json\nfrom pathlib import Path\nfrom k1c_install_bundle import BUNDLE_ORIGIN\n"
                "def read_state():\n    return json.loads(Path({!r}).read_text())\n")
        old = code.format(str(self.record)).encode("ascii") + b"OLD_STANDALONE = True\n"
        updated = code.format(str(self.record)).encode("ascii") + b"OLD_STANDALONE = False\n"
        for tools, installer in ((self.old, old), (self.previous, old), (self.installed, updated), (self.package, updated)):
            tools.mkdir(parents=True)
            for name, contents in {**common_files, "install.py": installer}.items():
                (tools / name).write_bytes(contents)
        hashes = {name: transition.digest(contents) for name, contents in {**common_files, "install.py": old}.items()}
        config = patch.multiple(transition, LEGACY_TOOLS=self.old, PREVIOUS_TOOLS=self.previous, UPDATED_TOOLS=self.installed,
                                INSTALLER_STATE=self.record, LEGACY_HASHES=hashes,
                                UPDATED_INSTALLER_SHA=transition.digest(updated))
        config.start()
        self.addCleanup(config.stop)
        state_reader = patch.object(transition, "_installer_record", side_effect=self.read_record)
        state_reader.start()
        self.addCleanup(state_reader.stop)

    def read_record(self):
        return json.loads(self.record.read_text()) if self.record.exists() else None

    def set_record(self, **record):
        self.record.write_text(json.dumps(record), encoding="ascii")

    def test_active_legacy_record_uses_verified_old_module_even_from_new_package(self):
        self.set_record(phase="active")
        (self.package / "install.py").write_bytes(b"unverified package installer")
        loaded = transition.load_installer(self.package)
        self.assertTrue(loaded.OLD_STANDALONE)
        self.assertEqual(Path(loaded.__file__).parent, self.old)
        self.assertEqual(loaded.read_state(), {"phase": "active"})

    def test_current_recovery_always_uses_the_installed_snapshot(self):
        for phase in ("staging", "switching", "active", "rolling-back"):
            with self.subTest(phase=phase):
                self.set_record(phase=phase, installer_version=VERSION_DIRECTORY)
                for tools in (None, self.package):
                    loaded = transition.load_installer(tools)
                    self.assertFalse(loaded.OLD_STANDALONE)
                    self.assertEqual(Path(loaded.__file__).parent, self.installed)
                    self.assertEqual(loaded.read_state()["phase"], phase)

    def test_existing_recovery_can_use_the_verified_previous_snapshot_when_flat_tools_are_absent(self):
        self.set_record(phase="active")
        with patch.object(transition, "LEGACY_TOOLS", self.old.with_name("missing")):
            loaded = transition.load_installer(self.package)
        self.assertTrue(loaded.OLD_STANDALONE)
        self.assertEqual(Path(loaded.__file__).parent, self.previous)

    def test_fresh_setup_uses_package_and_reading_rolled_back_legacy_is_supported(self):
        self.assertEqual(Path(transition.load_installer(self.package).__file__).parent, self.package)
        self.set_record(phase="rolled-back")
        loaded = transition.load_installer(self.package)
        self.assertEqual(Path(loaded.__file__).parent, self.package)
        self.assertEqual(loaded.read_state(), {"phase": "rolled-back"})
        self.assertEqual(Path(transition.load_installer().__file__).parent, self.old)

    def test_current_recovery_does_not_fall_back_if_versioned_installer_changed(self):
        self.set_record(phase="active", installer_version=VERSION_DIRECTORY)
        (self.installed / "install.py").write_bytes(b"unverified")
        with self.assertRaisesRegex(TransitionError, "verified base installer files"):
            transition.load_installer(self.package)

    def test_diagnosis_selects_verified_package_even_when_recovery_is_unreadable(self):
        self.record.write_bytes(b"corrupt recovery record")
        with self.assertRaises(ValueError):
            transition.load_installer(self.package)
        loaded = transition.load_installer(self.package, use_recovery=False)
        self.assertEqual(Path(loaded.__file__).parent, self.package)
        (self.package / "install.py").write_bytes(b"unverified package installer")
        with self.assertRaisesRegex(TransitionError, "verified base installer files"):
            transition.load_installer(self.package, use_recovery=False)

    def test_state_changes_cannot_reuse_previously_selected_legacy_installer(self):
        self.set_record(phase="active")
        loaded = transition.load_installer(self.package)
        self.set_record(phase="active", installer_version=VERSION_DIRECTORY)
        with self.assertRaisesRegex(TransitionError, "recovery version changed"):
            loaded.read_state()

    def test_selected_installer_uses_the_verified_bundle_module(self):
        unrelated = Mock(BUNDLE_ORIGIN="unrelated")
        with patch.dict(sys.modules, {"k1c_install_bundle": unrelated}):
            self.assertEqual(transition.load_installer(self.package).BUNDLE_ORIGIN, "verified")
            self.assertIs(sys.modules["k1c_install_bundle"], unrelated)
