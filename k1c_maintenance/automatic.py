"""Classify complete Git tree changes for the documentation-only policy.

The caller supplies the raw comparison of two verified commit trees and
checks origin, ancestry, manifests and the device before updating.
"""

from dataclasses import dataclass
import re
from typing import Tuple


DOCUMENTATION_DIFF_ARGS = (
    "diff", "--raw", "-z", "--no-abbrev", "--no-renames", "--no-ext-diff",
    "--no-textconv", "--no-relative", "--ignore-submodules=none", "--no-color",
)
_HEADER = re.compile(rb":([0-7]{6}) ([0-7]{6}) ([0-9a-f]{40}) ([0-9a-f]{40}) ([A-Z][0-9]{0,3})")
_DOCUMENTATION_PATH = re.compile(rb"docs/(?:[A-Za-z0-9][A-Za-z0-9_.-]*/)*[A-Za-z0-9][A-Za-z0-9_.-]*\.md")
_NULL_OBJECT = b"0" * 40
_MISSING = b"000000"
_REGULAR = b"100644"
_EXPECTED_MODES = {
    b"A": (_MISSING, _REGULAR),
    b"D": (_REGULAR, _MISSING),
    b"M": (_REGULAR, _REGULAR),
}


@dataclass(frozen=True)
class DocumentationDecision:
    allowed: bool
    reason: str
    paths: Tuple[str, ...] = ()


def classify_documentation_diff(raw: bytes) -> DocumentationDecision:
    """Compare Git raw output for two commits, obtained using the exported flags.

    The command must receive both commits followed by `--` with no pathspec.
    A nonempty diff can qualify for documented regular Markdown additions,
    removals and content changes under docs/. A denial exposes only its reason.
    """
    if not isinstance(raw, bytes):
        return DocumentationDecision(False, "malformed_diff")
    if not raw:
        return DocumentationDecision(False, "empty_diff")
    if not raw.endswith(b"\0"):
        return DocumentationDecision(False, "malformed_diff")
    fields = raw[:-1].split(b"\0")
    if len(fields) % 2:
        return DocumentationDecision(False, "malformed_diff")

    paths = set()
    for index in range(0, len(fields), 2):
        header, path = fields[index:index + 2]
        match = _HEADER.fullmatch(header)
        if not match or not path or path in paths:
            return DocumentationDecision(False, "malformed_diff")
        old_mode, new_mode, old_id, new_id, status = match.groups()
        if status not in _EXPECTED_MODES:
            return DocumentationDecision(False, "unsupported_change")
        if (old_mode, new_mode) != _EXPECTED_MODES[status]:
            return DocumentationDecision(False, "unsupported_mode")
        if ((old_id == _NULL_OBJECT) != (old_mode == _MISSING)
                or (new_id == _NULL_OBJECT) != (new_mode == _MISSING)
                or old_id == new_id):
            return DocumentationDecision(False, "malformed_diff")
        if not _DOCUMENTATION_PATH.fullmatch(path):
            return DocumentationDecision(False, "outside_documentation")
        paths.add(path)

    return DocumentationDecision(True, "documentation_only", tuple(path.decode("ascii") for path in sorted(paths)))
