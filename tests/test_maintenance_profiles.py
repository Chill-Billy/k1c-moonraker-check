import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch


RUNTIME_DIRECTORY = Path(__file__).resolve().parents[1]
with patch.object(sys, "path", [str(RUNTIME_DIRECTORY), *sys.path]):
    from k1c_maintenance.profiles import CATALOG, CatalogError, evaluate_transition, load_profiles


V39 = "44c800f5b01becb9d98e45ce5defc83baa16139f"
V41 = "c390c46f04149ca5960b5bc40f4576573e1b0e66"
REQUIREMENTS = "1e347aac8a4bc04f24ad30b0d0b82f9f880be07b9fe47b0c85c084dde5b6756f"
SYSTEM_DEPENDENCIES = "0422dd77614c36cd0e1208ac2e9a7b23c1d7fc5f3367c2eccef80bb5f8e712de"
OBSERVATIONS = {
    "source_commit": V39,
    "target_commit": V41,
    "firmware_model": "K1C",
    "firmware_version": "1.3.3.46",
    "runtime_implementation": "CPython",
    "runtime_version": "3.13.18",
    "managed_runtime": True,
    "source_requirements_sha256": REQUIREMENTS,
    "target_requirements_sha256": REQUIREMENTS,
    "source_system_dependencies_sha256": SYSTEM_DEPENDENCIES,
    "target_system_dependencies_sha256": SYSTEM_DEPENDENCIES,
}


class MaintenanceProfileTests(unittest.TestCase):
    def setUp(self):
        self.profiles = load_profiles()

    def evaluate(self, **overrides):
        return evaluate_transition(self.profiles, **dict(OBSERVATIONS, **overrides))

    def load_text(self, text):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "profiles.json"
            path.write_text(text, encoding="utf-8")
            return load_profiles(path)

    def test_exact_v39_to_v41_catalog_entry(self):
        result = self.evaluate()
        self.assertEqual(result.status, "supported")
        self.assertEqual(result.reasons, ())
        self.assertEqual(result.profile.id, "k1c-1.3.3.46-moonraker-v39-v41")
        self.assertEqual(result.profile.requirements.path, "scripts/moonraker-requirements.txt")
        self.assertEqual(result.profile.system_dependencies.path, "scripts/system-dependencies.json")

    def test_unknown_target_waits_even_when_dependencies_match(self):
        result = self.evaluate(target_commit="a" * 40)
        self.assertEqual(result.status, "waiting_for_profile")
        self.assertIsNone(result.profile)
        self.assertEqual(result.reasons, ("target_commit",))

    def test_known_target_from_an_unlisted_source_is_unsupported(self):
        result = self.evaluate(source_commit="43264ce144209740d7e6c6968f52f42cfacd74e6")
        self.assertEqual(result.status, "unsupported_transition")
        self.assertIsNone(result.profile)
        self.assertEqual(result.reasons, ("source_commit",))

    def test_full_commit_ids_are_required(self):
        for field in ("source_commit", "target_commit"):
            for value in (None, "44c800f", V41.upper(), "g" * 40):
                with self.subTest(field=field, value=value):
                    result = self.evaluate(**{field: value})
                    self.assertEqual(result.status, "mismatch")
                    self.assertEqual(result.reasons, (field,))
                    self.assertIsNone(result.profile)

    def test_all_observed_environment_and_dependency_facts_are_required(self):
        wrong = {
            "firmware_model": "K1",
            "firmware_version": "1.3.3.47",
            "runtime_implementation": "PyPy",
            "runtime_version": "3.13.17",
            "managed_runtime": 1,
            "source_requirements_sha256": "0" * 64,
            "target_requirements_sha256": "0" * 64,
            "source_system_dependencies_sha256": "0" * 64,
            "target_system_dependencies_sha256": "0" * 64,
        }
        for field, value in wrong.items():
            for supplied in (value, None):
                with self.subTest(field=field, value=supplied):
                    result = self.evaluate(**{field: supplied})
                    self.assertEqual(result.status, "mismatch")
                    self.assertEqual(result.reasons, (field,))
                    self.assertEqual(result.profile, self.profiles[0])

    def test_rejects_duplicate_keys_and_invalid_values(self):
        with self.assertRaises(CatalogError):
            self.load_text('{"schema": 1, "schema": 2, "profiles": []}')
        catalog = json.loads(CATALOG.read_text(encoding="utf-8"))
        changes = (
            (("schema",), True),
            (("profiles",), []),
            (("profiles", 0, "source_commit"), V41),
            (("profiles", 0, "extra"), True),
            (("profiles", 0, "requirements", "path"), "../moonraker-requirements.txt"),
            (("profiles", 0, "system_dependencies", "sha256"), "0" * 63),
            (("profiles", 0, "runtime", "managed"), 1),
        )
        for keys, value in changes:
            with self.subTest(keys=keys):
                document = copy.deepcopy(catalog)
                location = document
                for key in keys[:-1]:
                    location = location[key]
                location[keys[-1]] = value
                with self.assertRaises(CatalogError):
                    self.load_text(json.dumps(document))

    def test_distinct_hardware_scopes_are_checked_independently(self):
        catalog = json.loads(CATALOG.read_text(encoding="utf-8"))
        sibling = copy.deepcopy(catalog["profiles"][0])
        sibling["id"] = "another-firmware-scope"
        catalog["profiles"].append(sibling)
        with self.assertRaises(CatalogError):
            self.load_text(json.dumps(catalog))

        sibling["firmware"]["version"] = "1.3.3.47"
        profiles = self.load_text(json.dumps(catalog))
        observations = dict(OBSERVATIONS, firmware_version="1.3.3.47")
        selected = evaluate_transition(profiles, **observations)
        self.assertEqual(selected.status, "supported")
        self.assertEqual(selected.profile.id, "another-firmware-scope")


if __name__ == "__main__":
    unittest.main()
