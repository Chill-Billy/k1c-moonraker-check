import io
from pathlib import Path
import sys
import tarfile
import tempfile
import unittest


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

import install
from k1c_install_bundle import InstallError, RUNTIME_NAME, runtime_members, stage_runtime


class RuntimeArchiveTests(unittest.TestCase):
    def archive(self, path, extra):
        names = ("bin/python3.13", "BUILDINFO", "lib/libpython3.13.so.1.0")
        with tarfile.open(path, "w:gz") as archive:
            for name in names:
                member = tarfile.TarInfo(f"{RUNTIME_NAME}/{name}")
                member.size = 1
                member.mode = 0o755
                archive.addfile(member, io.BytesIO(b"x"))
            for name, target in extra:
                member = tarfile.TarInfo(name)
                member.type = tarfile.SYMTYPE
                member.linkname = target
                archive.addfile(member)

    def test_accepts_a_contained_link(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            path = root / "runtime.tar.gz"
            self.archive(path, [(f"{RUNTIME_NAME}/bin/python", "python3.13")])
            with tarfile.open(path, "r:gz") as archive:
                self.assertEqual(runtime_members(archive)[1], 3)

    def test_rejects_traversal_and_escaping_symlinks(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "runtime.tar.gz"
            for item in (("../outside", "target"), (f"{RUNTIME_NAME}/bad", "../../outside"),
                         (f"{RUNTIME_NAME}/bad", "/tmp/outside")):
                with self.subTest(item=item):
                    self.archive(path, [item])
                    with self.assertRaises(InstallError):
                        stage_runtime(path)


class DeviceGuardTests(unittest.TestCase):
    def test_idle_only_when_print_and_heaters_are_inactive(self):
        data = {"print_stats": {"state": "standby"}, "pause_resume": {"is_paused": False},
                "virtual_sdcard": {"is_active": False}, "extruder": {"target": 0},
                "heater_bed": {"target": 0}}
        install.idle_objects(data)
        for field, key, value in (("print_stats", "state", "printing"),
                                  ("pause_resume", "is_paused", True),
                                  ("virtual_sdcard", "is_active", True),
                                  ("extruder", "target", 185),
                                  ("heater_bed", "target", 60)):
            with self.subTest(field=field):
                active = dict(data, **{field: {key: value}})
                with self.assertRaises(InstallError):
                    install.idle_objects(active)

    def test_existing_target_override_is_rejected(self):
        original = b"[server]\nport: 7125\n"
        self.assertEqual(install.base_config(original), original)
        for changed in (install.config_pin(original), original + b"\n[include local.cfg]\n"):
            with self.assertRaises(InstallError):
                install.base_config(changed)


if __name__ == "__main__":
    unittest.main()
