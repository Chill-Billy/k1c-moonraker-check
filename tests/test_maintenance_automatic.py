from pathlib import Path
import sys
import unittest
from unittest.mock import patch


RUNTIME_DIRECTORY = Path(__file__).resolve().parents[1]
with patch.object(sys, "path", [str(RUNTIME_DIRECTORY), *sys.path]):
    from k1c_maintenance.automatic import classify_documentation_diff


ZERO = b"0" * 40
OLD = b"a" * 40
NEW = b"b" * 40


def entry(path, *, status=b"M", old_mode=b"100644", new_mode=b"100644",
          old_id=OLD, new_id=NEW):
    return b":" + b" ".join((old_mode, new_mode, old_id, new_id, status)) + b"\0" + path + b"\0"


class AutomaticDocumentationTests(unittest.TestCase):
    def test_regular_markdown_changes_can_be_automatically_classified(self):
        diff = (
            entry(b"docs/external_api/server.md")
            + entry(b"docs/user_changes.md", status=b"A", old_mode=b"000000", old_id=ZERO)
            + entry(b"docs/archive/release-0.8.md", status=b"D", new_mode=b"000000", new_id=ZERO)
        )
        result = classify_documentation_diff(diff)
        self.assertTrue(result.allowed)
        self.assertEqual(result.reason, "documentation_only")
        self.assertEqual(result.paths, (
            "docs/archive/release-0.8.md", "docs/external_api/server.md", "docs/user_changes.md",
        ))

    def test_changes_outside_allowlist_deny_entire_diff(self):
        paths = (
            b"moonraker/components/machine.py",
            b"moonraker/components/database.py",
            b"scripts/moonraker-requirements.txt",
            b"scripts/system-dependencies.json",
            b"scripts/install-moonraker.sh",
            b"pyproject.toml",
            b"README.md",
            b".github/workflows/docs.md",
            b"docs/scripts/generate.py",
        )
        for path in paths:
            with self.subTest(path=path):
                result = classify_documentation_diff(entry(b"docs/index.md") + entry(path))
                self.assertFalse(result.allowed)
                self.assertEqual(result.reason, "outside_documentation")
                self.assertEqual(result.paths, ())

    def test_executables_symlinks_submodules_and_type_changes_are_denied(self):
        path = b"docs/index.md"
        variants = (
            entry(path, old_mode=b"100755"),
            entry(path, new_mode=b"100755"),
            entry(path, status=b"A", old_mode=b"000000", old_id=ZERO, new_mode=b"120000"),
            entry(path, status=b"D", old_mode=b"120000", new_mode=b"000000", new_id=ZERO),
            entry(path, old_mode=b"160000", new_mode=b"160000"),
            entry(path, status=b"T", new_mode=b"120000"),
        )
        for diff in variants:
            with self.subTest(diff=diff):
                self.assertFalse(classify_documentation_diff(diff).allowed)

    def test_path_must_be_unambiguous_and_inside_documentation(self):
        paths = (
            b"/docs/index.md",
            b"docs//index.md",
            b"docs/../index.md",
            b"docs/./index.md",
            b"docs\\index.md",
            b"docs/.config/index.md",
            b"docs/index.md\na.py",
            b"docs/index\tletter.md",
        )
        for path in paths:
            with self.subTest(path=path):
                self.assertFalse(classify_documentation_diff(entry(path)).allowed)

    def test_empty_or_malformed_diff_does_not_authorize_an_update(self):
        result = classify_documentation_diff(b"")
        self.assertEqual((result.allowed, result.reason), (False, "empty_diff"))
        row = entry(b"docs/index.md")
        variants = (
            row[:-1],
            row + row,
            row + b"\0",
            row.decode("ascii"),
            entry(b"docs/index.md", old_id=OLD[:7]),
            entry(b"docs/index.md", old_id=ZERO),
            entry(b"docs/index.md", old_id=NEW),
            entry(b"docs/index.md", status=b"A", old_mode=b"000000"),
            entry(b"docs/index.md", status=b"D", new_mode=b"000000"),
            entry(b"docs/index.md", status=b"R100") + b"docs/new.md\0",
            entry(b"docs/index.md", status=b"C100") + b"docs/new.md\0",
        )
        for diff in variants:
            with self.subTest(diff=diff):
                self.assertFalse(classify_documentation_diff(diff).allowed)


if __name__ == "__main__":
    unittest.main()
