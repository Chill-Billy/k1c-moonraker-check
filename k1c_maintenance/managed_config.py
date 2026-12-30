"""Recognize the exact Moonraker configuration appended by K1C maintenance."""

import configparser
import re
from typing import Tuple


TOOL_NAME = "k1c_moonraker_check"
TOOL_PATH = "/usr/data/k1c-moonraker-tool-source"
TOOL_ORIGIN = "https://github.com/Chill-Billy/k1c-moonraker-check.git"

_PIN_PREFIX = b"\n[update_manager moonraker]\npinned_commit: "
_TOOL_SECTION = (
    f"\n[update_manager {TOOL_NAME}]\n"
    "type: git_repo\n"
    f"path: {TOOL_PATH}\n"
    f"origin: {TOOL_ORIGIN}\n"
    "primary_branch: main\n"
    "channel: stable\n"
    "is_system_service: False\n"
).encode("ascii")
_SECTION = re.compile(r"^\s*\[([^\]]+)\]")
_COMMIT = re.compile(r"[0-9a-f]{40}")


def _validate_base(base_bytes: bytes) -> None:
    if not isinstance(base_bytes, bytes):
        raise ValueError("The original configuration must be bytes.")
    if b"\x00" in base_bytes:
        raise ValueError("The original configuration contains a null byte.")
    try:
        lines = base_bytes.decode("utf-8").splitlines()
    except UnicodeDecodeError:
        raise ValueError("The original configuration is not valid UTF-8.") from None

    for line in lines:
        # Inspect the first bracketed name even if a later comment has brackets.
        header = _SECTION.match(line)
        if header is None:
            continue
        name = " ".join(header.group(1).casefold().split())
        if name == "include" or name.startswith("include "):
            raise ValueError("The original configuration contains an include section.")
        if name in {
            "update_manager moonraker", "update_manager client moonraker",
            f"update_manager {TOOL_NAME}", f"update_manager client {TOOL_NAME}",
        }:
            raise ValueError("The original configuration already contains a managed updater.")

    parser = configparser.ConfigParser(interpolation=None)
    try:
        parser.read_string("\n".join(lines))
    except configparser.Error:
        raise ValueError("The original configuration has invalid section or option syntax.") from None
    if parser.defaults():
        raise ValueError("The original configuration has defaults inherited by new sections.")


def _validate_commit(commit: str) -> None:
    if not isinstance(commit, str) or _COMMIT.fullmatch(commit) is None:
        raise ValueError("A full lowercase commit hash is required.")


def render_config(base_bytes: bytes, commit: str, register_tool: bool = False) -> bytes:
    """Append the legacy pin and, optionally, the documented tool updater."""
    _validate_base(base_bytes)
    _validate_commit(commit)
    if not isinstance(register_tool, bool):
        raise ValueError("The tool registration flag must be a boolean.")
    pinned = base_bytes + _PIN_PREFIX + commit.encode("ascii") + b"\n"
    return pinned + _TOOL_SECTION if register_tool else pinned


def read_managed_config(base_bytes: bytes, actual_bytes: bytes) -> Tuple[str, bool]:
    """Read the exact managed shape for comparison with the recorded state."""
    _validate_base(base_bytes)
    prefix = base_bytes + _PIN_PREFIX
    if not isinstance(actual_bytes, bytes) or not actual_bytes.startswith(prefix):
        raise ValueError("The active configuration does not match the original and managed pin.")

    raw_commit, newline, remainder = actual_bytes[len(prefix):].partition(b"\n")
    if not newline or remainder not in (b"", _TOOL_SECTION):
        raise ValueError("The active configuration has unexpected managed content.")
    try:
        commit = raw_commit.decode("ascii")
    except UnicodeDecodeError:
        raise ValueError("A full lowercase commit hash is required.") from None
    _validate_commit(commit)
    return commit, remainder == _TOOL_SECTION
