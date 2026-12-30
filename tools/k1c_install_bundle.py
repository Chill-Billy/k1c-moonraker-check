"""Verify and unpack the installer's fixed offline package set."""

import hashlib
import json
from pathlib import Path, PurePosixPath
import posixpath
import re
import shutil
import tarfile


RUNTIME_NAME = "python-3.13.18"
NAME = re.compile(r"[A-Za-z0-9._+-]+\.whl")
LOCK = re.compile(r"([A-Za-z0-9._-]+==[A-Za-z0-9.+!_-]+) --hash=sha256:([a-f0-9]{64})")
MAX_BYTES = 192 * 1024 * 1024
MAX_ENTRIES = 6500
ARTIFACTS = {
    "runtime": "k1c-moonraker-runtime.tar.gz",
    "wheels": "k1c-moonraker-wheels.tar.gz",
    "lock": "requirements-cp313-linux-mips.txt",
}


class InstallError(Exception):
    """A prerequisite, integrity check or installation step failed."""


def require(condition, message):
    if not condition:
        raise InstallError(message)


def sha(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def artifact_paths(directory):
    profile = Path(__file__).resolve().parents[1] / "profile.json"
    expected = json.loads(profile.read_text(encoding="utf-8"))
    require(expected.get("schema") == 1, "The offline profile version is unsupported.")
    paths = {key: directory / name for key, name in ARTIFACTS.items()}
    for key, path in paths.items():
        require(path.is_file() and not path.is_symlink() and path.stat().st_size <= MAX_BYTES,
                f"Missing or invalid asset {path.name}.")
        require(sha(path) == expected["artifacts"][key], f"SHA-256 mismatch for {path.name}.")
    return paths


def canonical_name(value):
    path = PurePosixPath(value)
    require(path.parts and path.parts[0] == RUNTIME_NAME and ".." not in path.parts
            and "\\" not in value and value == path.as_posix(), "Invalid runtime archive path.")
    return path


def runtime_members(archive):
    entries = {}
    size = 0
    for member in archive:
        path = canonical_name(member.name)
        require(path not in entries and len(entries) < MAX_ENTRIES,
                "Duplicate or excessive runtime entries.")
        if member.isfile():
            size += member.size
            require(size <= MAX_BYTES, "The expanded runtime is too large.")
        elif member.issym():
            require(not posixpath.isabs(member.linkname), "Absolute runtime link.")
            canonical_name(posixpath.normpath(posixpath.join(str(path.parent), member.linkname)))
        else:
            require(member.isdir(), "Unsupported member type in the runtime archive.")
        entries[path] = member
    for name in ("bin/python3.13", "BUILDINFO", "lib/libpython3.13.so.1.0"):
        member = entries.get(PurePosixPath(RUNTIME_NAME, name))
        require(member and member.isfile(), "Essential runtime files are missing.")
    for path in entries:
        require(all(parent not in entries or entries[parent].isdir() for parent in path.parents),
                "A runtime entry writes through a non-directory.")
    return entries, size


def stage_runtime(archive_path, destination=None):
    with tarfile.open(archive_path, "r:gz") as archive:
        entries, size = runtime_members(archive)
        if destination is None:
            return size
        for path, member in entries.items():
            target = destination / str(path)
            if member.isdir():
                target.mkdir(parents=True, exist_ok=True)
            elif member.isfile():
                target.parent.mkdir(parents=True, exist_ok=True)
                with archive.extractfile(member) as source, target.open("xb") as stream:
                    shutil.copyfileobj(source, stream)
                target.chmod(0o755 if member.mode & 0o111 else 0o644)
        for path, member in entries.items():
            if member.issym():
                target = destination / str(path)
                target.parent.mkdir(parents=True, exist_ok=True)
                target.symlink_to(member.linkname)
        for path, member in entries.items():
            if member.issym():
                target = (destination / str(path)).resolve(strict=True)
                require(destination / RUNTIME_NAME in target.parents,
                        "A runtime link resolves outside the runtime.")
        return size


def read_lock(lock):
    pins = {}
    hashes = set()
    for line in lock.read_text(encoding="ascii").splitlines():
        match = LOCK.fullmatch(line)
        require(match, "The lock requires pinned versions and SHA-256.")
        pin, digest = match.groups()
        name = re.sub(r"[-_.]+", "-", pin.split("==")[0].lower())
        require(name not in pins and digest not in hashes, "Duplicate entry in the lock.")
        pins[name] = pin
        hashes.add(digest)
    require(len(pins) == 34, "Unexpected number of pinned packages.")
    return "\n".join(pins.values()) + "\n", hashes


def stage_wheels(archive_path, lock, destination=None):
    constraints, hashes = read_lock(lock)
    if destination:
        destination.mkdir(mode=0o700)
    names = set()
    size = 0
    with tarfile.open(archive_path, "r:gz") as archive:
        for member in archive:
            require(member.isfile() and NAME.fullmatch(member.name)
                    and member.name not in names and 0 < member.size <= 16 * 1024 * 1024,
                    "Invalid wheel archive member.")
            size += member.size
            require(size <= MAX_BYTES, "The expanded wheel set is too large.")
            names.add(member.name)
            data = archive.extractfile(member).read()
            digest = hashlib.sha256(data).hexdigest()
            require(digest in hashes, "A wheel is missing from the hash lock.")
            hashes.remove(digest)
            if destination:
                with (destination / member.name).open("xb") as stream:
                    stream.write(data)
    require(not hashes, "The wheel archive does not contain every locked package.")
    return constraints, size


def verify_bundle(directory):
    paths = artifact_paths(directory)
    runtime_bytes = stage_runtime(paths["runtime"])
    _, wheel_bytes = stage_wheels(paths["wheels"], paths["lock"])
    return paths, runtime_bytes, wheel_bytes
