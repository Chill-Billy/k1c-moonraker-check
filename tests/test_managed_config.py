import importlib.util
from pathlib import Path
import unittest


SPEC = importlib.util.spec_from_file_location(
    "managed_config", Path(__file__).resolve().parents[1] / "k1c_maintenance/managed_config.py"
)
CONFIG = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(CONFIG)

V39 = "44c800f5b01becb9d98e45ce5defc83baa16139f"
V41 = "c390c46f04149ca5960b5bc40f4576573e1b0e66"
BASE = b"# Existing user config\n[server]\n\n[update_manager]\nenable_auto_refresh: True\n"
LEGACY_V39 = BASE + b"\n[update_manager moonraker]\npinned_commit: " + V39.encode("ascii") + b"\n"
TOOL_SECTION = (
    b"\n[update_manager k1c_moonraker_check]\n"
    b"type: git_repo\n"
    b"path: /usr/data/k1c-moonraker-tool-source\n"
    b"origin: https://github.com/Chill-Billy/k1c-moonraker-check.git" b"\n"
    b"primary_branch: main\n"
    b"channel: stable\n"
    b"is_system_service: False\n"
)


class ManagedConfigTests(unittest.TestCase):
    def test_reads_and_reproduces_legacy_bytes(self):
        self.assertEqual(CONFIG.render_config(BASE, V39), LEGACY_V39)
        self.assertEqual(CONFIG.read_managed_config(BASE, LEGACY_V39), (V39, False))

    def test_v41_migration_and_optional_registration_round_trip(self):
        for original in (BASE, BASE.replace(b"\n", b"\r\n"), BASE.rstrip(b"\n")):
            for commit in (V39, V41):
                for registered in (False, True):
                    with self.subTest(original=original, commit=commit, registered=registered):
                        rendered = CONFIG.render_config(original, commit, register_tool=registered)
                        expected = original + b"\n[update_manager moonraker]\npinned_commit: "
                        expected += commit.encode("ascii") + b"\n"
                        if registered:
                            expected += TOOL_SECTION
                        self.assertEqual(rendered, expected)
                        self.assertEqual(CONFIG.read_managed_config(original, rendered), (commit, registered))

    def test_unrelated_sections_and_utf8_are_preserved(self):
        original = BASE + (
            "# [include example.cfg]\n[update_manager mainsail]\ntype: web\n"
            "# Druckergröße während Wartung\n"
        ).encode("utf-8")
        rendered = CONFIG.render_config(original, V41, register_tool=True)
        self.assertTrue(rendered.startswith(original))
        self.assertEqual(CONFIG.read_managed_config(original, rendered), (V41, True))

    def test_edited_configuration_is_rejected(self):
        registered = LEGACY_V39 + TOOL_SECTION
        cases = (
            BASE,
            LEGACY_V39.replace(b"enable_auto_refresh: True", b"enable_auto_refresh: False"),
            LEGACY_V39 + b"\n",
            LEGACY_V39 + b"# change by user\n",
            LEGACY_V39.replace(b"pinned_commit: ", b"pinned_commit = "),
            LEGACY_V39.replace(V39.encode("ascii"), b"e" * 39),
            LEGACY_V39.replace(V39.encode("ascii"), V39.upper().encode("ascii")),
            LEGACY_V39.replace(V39.encode("ascii"), b"\xff" * 40),
            registered.replace(b"channel: stable", b"channel: dev"),
            registered.replace(b"primary_branch: main", b"primary_branch: testing"),
            registered + TOOL_SECTION,
        )
        for actual in cases:
            with self.subTest(actual=actual):
                with self.assertRaises(ValueError):
                    CONFIG.read_managed_config(BASE, actual)

    def test_original_configuration_collisions_are_rejected(self):
        for section in (
                b"include extra.cfg", b" INCLUDE   other.cfg ", b"include",
                b"update_manager Moonraker", b" UPDATE_MANAGER\tMOONRAKER ",
                b"update_manager client moonraker", b"update_manager k1c_moonraker_check",
                b"UPDATE_MANAGER CLIENT K1C_MOONRAKER_CHECK"):
            with self.subTest(section=section):
                original = BASE + b"\n[" + section + b"]  # [comment]\n"
                with self.assertRaises(ValueError):
                    CONFIG.render_config(original, V41)
                with self.assertRaises(ValueError):
                    CONFIG.read_managed_config(original, original)

    def test_invalid_inputs_fail_without_echoing_configuration(self):
        for original in (b"\xff", b"[server]\x00", b"sensitive-config-token\n",
                         b"[DEFAULT]\nmanaged_services: moonraker\n"):
            with self.subTest(original=original):
                with self.assertRaises(ValueError) as error:
                    CONFIG.render_config(original, V41)
                self.assertNotIn("sensitive-config-token", str(error.exception))
        for commit in ("", V39[:8], V39.upper(), "g" * 40, V39 + "\n"):
            with self.subTest(commit=commit):
                with self.assertRaises(ValueError):
                    CONFIG.render_config(BASE, commit)
        with self.assertRaises(ValueError):
            CONFIG.render_config(BASE, V41, register_tool="True")


if __name__ == "__main__":
    unittest.main()
