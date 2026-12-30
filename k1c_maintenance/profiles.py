"""Read and compare local K1C maintenance profiles.

The caller supplies observed firmware, interpreter and Git facts. A supported
result identifies a catalog entry for those exact facts. The caller still
checks the wheelhouse, the device state and authorization before any action.
"""

from dataclasses import dataclass
import json
from pathlib import Path
import re
from typing import Optional, Tuple


CATALOG = Path(__file__).with_name("profiles.json")
REQUIREMENTS_PATH = "scripts/moonraker-requirements.txt"
SYSTEM_DEPENDENCIES_PATH = "scripts/system-dependencies.json"
COMMIT = re.compile(r"[0-9a-f]{40}")
SHA256 = re.compile(r"[0-9a-f]{64}")
FIRMWARE_VERSION = re.compile(r"(?:0|[1-9][0-9]*)(?:\.(?:0|[1-9][0-9]*)){3}")
PYTHON_VERSION = re.compile(r"(?:0|[1-9][0-9]*)(?:\.(?:0|[1-9][0-9]*)){2}")


class CatalogError(ValueError):
    """The maintenance profile catalog is unreadable, invalid or ambiguous."""


@dataclass(frozen=True)
class Firmware:
    model: str
    version: str


@dataclass(frozen=True)
class Runtime:
    implementation: str
    version: str
    managed: bool


@dataclass(frozen=True)
class Manifest:
    path: str
    sha256: str


@dataclass(frozen=True)
class MaintenanceProfile:
    id: str
    firmware: Firmware
    runtime: Runtime
    source_commit: str
    target_commit: str
    requirements: Manifest
    system_dependencies: Manifest


@dataclass(frozen=True)
class ProfileDecision:
    status: str
    profile: Optional[MaintenanceProfile] = None
    reasons: Tuple[str, ...] = ()


def _record(value, fields, label):
    if not isinstance(value, dict) or set(value) != set(fields):
        raise CatalogError("Unexpected fields in " + label + ".")
    return value


def _unique_pairs(pairs):
    row = {}
    for key, value in pairs:
        if key in row:
            raise CatalogError("Duplicate key in the maintenance profile catalog.")
        row[key] = value
    return row


def _text(value, pattern):
    return isinstance(value, str) and pattern.fullmatch(value) is not None


def _manifest(row, expected_path, label):
    value = _record(row, ("path", "sha256"), label)
    if value["path"] != expected_path or not _text(value["sha256"], SHA256):
        raise CatalogError("Invalid path or SHA-256 for " + label + ".")
    return Manifest(value["path"], value["sha256"])


def _profile(row):
    value = _record(row, ("id", "firmware", "runtime", "source_commit", "target_commit",
                          "requirements", "system_dependencies"), "maintenance profile")
    firmware = _record(value["firmware"], ("model", "version"), "firmware profile")
    runtime = _record(value["runtime"], ("implementation", "version", "managed"), "runtime profile")
    if not _text(value["id"], re.compile(r"[a-z0-9][a-z0-9.-]{0,79}")):
        raise CatalogError("Invalid maintenance profile identifier.")
    if (not _text(firmware["model"], re.compile(r"[A-Za-z0-9][A-Za-z0-9 .-]{0,31}"))
            or not _text(firmware["version"], FIRMWARE_VERSION)):
        raise CatalogError("Invalid firmware model or version.")
    if (runtime["implementation"] != "CPython" or runtime["managed"] is not True
            or not _text(runtime["version"], PYTHON_VERSION)):
        raise CatalogError("The runtime profile must describe a managed CPython release.")
    source, target = value["source_commit"], value["target_commit"]
    if not _text(source, COMMIT) or not _text(target, COMMIT) or source == target:
        raise CatalogError("A profile requires two distinct full lowercase Git commits.")
    return MaintenanceProfile(
        value["id"], Firmware(**firmware), Runtime(**runtime), source, target,
        _manifest(value["requirements"], REQUIREMENTS_PATH, "Python requirements"),
        _manifest(value["system_dependencies"], SYSTEM_DEPENDENCIES_PATH, "system dependencies"),
    )


def parse_profiles(data: bytes) -> Tuple[MaintenanceProfile, ...]:
    """Validate the bounded catalog bytes supplied by a trusted local source."""
    try:
        if len(data) > 64 * 1024:
            raise CatalogError("The maintenance profile catalog is too large.")
        content = json.loads(data.decode("utf-8"), object_pairs_hook=_unique_pairs)
    except (UnicodeError, json.JSONDecodeError):
        raise CatalogError("The maintenance profile catalog could not be read.") from None
    document = _record(content, ("schema", "profiles"), "maintenance profile catalog")
    if type(document["schema"]) is not int or document["schema"] != 1:
        raise CatalogError("Unsupported maintenance profile catalog schema.")
    rows = document["profiles"]
    if not isinstance(rows, list) or not rows:
        raise CatalogError("The maintenance profile catalog has no profiles.")
    profiles = tuple(_profile(row) for row in rows)
    ids = {profile.id for profile in profiles}
    scopes = {
        (profile.source_commit, profile.target_commit, profile.firmware, profile.runtime)
        for profile in profiles
    }
    if len(ids) != len(profiles) or len(scopes) != len(profiles):
        raise CatalogError("Duplicate maintenance profile identifiers or transition scopes.")
    return profiles


def load_profiles(path=None) -> Tuple[MaintenanceProfile, ...]:
    """Load a checked JSON catalog. The optional argument selects a local file."""
    catalog = CATALOG if path is None else Path(path)
    try:
        with catalog.open("rb") as stream:
            return parse_profiles(stream.read(64 * 1024 + 1))
    except OSError:
        raise CatalogError("The maintenance profile catalog could not be read.") from None


def evaluate_transition(
    profiles, *, source_commit, target_commit, firmware_model, firmware_version,
    runtime_implementation, runtime_version, managed_runtime, source_requirements_sha256,
    target_requirements_sha256, source_system_dependencies_sha256, target_system_dependencies_sha256
) -> ProfileDecision:
    """Match one exact transition. Evidence values can be None when unavailable.

    An unknown target waits for a new catalog entry when the commits are valid.
    A known target from another source is an unsupported transition. A mismatch
    lists the field names that disagree with the closest matching transition.
    """
    invalid_commits = tuple(
        name for name, value in (("source_commit", source_commit), ("target_commit", target_commit))
        if not _text(value, COMMIT)
    )
    if invalid_commits:
        return ProfileDecision("mismatch", reasons=invalid_commits)
    targets = tuple(profile for profile in profiles if profile.target_commit == target_commit)
    if not targets:
        return ProfileDecision("waiting_for_profile", reasons=("target_commit",))
    transitions = tuple(profile for profile in targets if profile.source_commit == source_commit)
    if not transitions:
        return ProfileDecision("unsupported_transition", reasons=("source_commit",))

    observations = {
        "firmware_model": firmware_model,
        "firmware_version": firmware_version,
        "runtime_implementation": runtime_implementation,
        "runtime_version": runtime_version,
        "managed_runtime": managed_runtime,
        "source_requirements_sha256": source_requirements_sha256,
        "target_requirements_sha256": target_requirements_sha256,
        "source_system_dependencies_sha256": source_system_dependencies_sha256,
        "target_system_dependencies_sha256": target_system_dependencies_sha256,
    }
    closest = None
    for profile in transitions:
        expected = {
            "firmware_model": profile.firmware.model,
            "firmware_version": profile.firmware.version,
            "runtime_implementation": profile.runtime.implementation,
            "runtime_version": profile.runtime.version,
            "managed_runtime": profile.runtime.managed,
            "source_requirements_sha256": profile.requirements.sha256,
            "target_requirements_sha256": profile.requirements.sha256,
            "source_system_dependencies_sha256": profile.system_dependencies.sha256,
            "target_system_dependencies_sha256": profile.system_dependencies.sha256,
        }
        differences = tuple(
            name for name, value in observations.items()
            if type(value) is not type(expected[name]) or value != expected[name]
        )
        if not differences:
            return ProfileDecision("supported", profile)
        if closest is None or len(differences) < len(closest.reasons):
            closest = ProfileDecision("mismatch", profile, differences)
    return closest
