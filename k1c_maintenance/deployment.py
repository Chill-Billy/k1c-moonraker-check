"""Install and control the local automatic-offer service on a managed K1C."""

import json
from pathlib import Path
import stat


VERSION_DIRECTORY = "v0.2.2"
INIT = Path("/etc/init.d/S57k1c_moonraker_offer")
INIT_FILE = "k1c-moonraker-automatic.sh"
WORKER_FILE = "restart_moonraker_v021.py"
INIT_SHA = "168dedd8cd253364b6501133aedec82d259babecd27dd11e11a36a58c5b44855"
V021_INIT_SHA = "5696696529a6414226b591952ac97de913a52d83a280a83b94d3d7e6c3c81ce5"
INIT_HASHES = {INIT_SHA, V021_INIT_SHA}
WORKER_SHA = "ada6097d9346e4bc660e6ca0d9d7de2baadece9267bdb9d871ff7f9ba736422e"
STATUS_FILE = "automatic-offer-status.json"


def _read_known(path, hashes):
    from .transition import digest, require

    require(path.is_file() and path.resolve() == path,
            "An automatic-offer file is missing or is a link.")
    metadata = path.stat()
    require(metadata.st_uid == 0 and not metadata.st_mode & 0o022 and metadata.st_size <= 64 * 1024,
            "An automatic-offer file has unexpected ownership, permissions or size.")
    contents = path.read_bytes()
    require(digest(contents) in hashes, "An automatic-offer file differs from the verified release.")
    return contents


def automatic_enabled():
    if not INIT.exists() and not INIT.is_symlink():
        return False
    _read_known(INIT, INIT_HASHES)
    return bool(INIT.stat().st_mode & stat.S_IXUSR)


def stop_automatic(installer):
    """Disable the persistent trigger after any ongoing preparation has finished."""
    if not INIT.exists() and not INIT.is_symlink():
        return False
    _read_known(INIT, INIT_HASHES)
    # Keep the service disabled across boots even if stopping the worker is interrupted.
    INIT.chmod(0o600)
    installer.command(["/bin/sh", INIT, "stop"], "Automatic offer service stop", timeout=380)
    return True


class Deployment:
    def __init__(self, installer, provision):
        self.installer = installer
        self.provision = provision
        self.root = installer.DATA / "k1c-moonraker-tool" / VERSION_DIRECTORY

    def install_worker(self):
        """Switch only from the verified legacy worker. Keep the original in recovery."""
        from .transition import LEGACY_HASHES, digest, require

        i = self.installer
        legacy = LEGACY_HASHES["restart_moonraker.py"]
        source = self.root / "tools" / WORKER_FILE
        self.provision()
        fixed = _read_known(source, {WORKER_SHA})
        with i.device_lock(i.RESTART_LOCK):
            i.idle()
            current = _read_known(i.WORKER, {legacy, WORKER_SHA})
            saved = i.RECOVERY / "restart-moonraker-legacy.py"
            if saved.exists() or saved.is_symlink():
                _read_known(saved, {legacy})
            elif digest(current) == legacy:
                require(i.RECOVERY.resolve() == i.RECOVERY, "Unexpected recovery folder.")
                i.replace(saved, current, i.WORKER)
            if current != fixed:
                i.replace(i.WORKER, fixed, i.WORKER)
            _read_known(i.WORKER, {WORKER_SHA})

    def enable(self):
        from .transition import require

        i = self.installer
        contents = _read_known(self.root / "tools" / INIT_FILE, {INIT_SHA})
        require(INIT.parent.resolve() == INIT.parent, "The service directory is unexpected.")
        if INIT.exists() or INIT.is_symlink():
            previous = _read_known(INIT, INIT_HASHES)
            if previous != contents:
                # Both versions share the worker lock. Drain the old one before switching its launcher.
                stop_automatic(i)
                require(_read_known(INIT, {V021_INIT_SHA}) == previous,
                        "The previous automatic offer service changed during shutdown.")
                i.replace(INIT, contents)
        else:
            i.replace(INIT, contents)
        INIT.chmod(0o700)
        try:
            i.command(["/bin/sh", INIT, "start"], "Automatic offer service start", timeout=20)
        except Exception:
            INIT.chmod(0o600)
            raise

    def require_ready(self):
        from .transition import require

        require(automatic_enabled(), "Automatic offers are disabled.")
        _read_known(self.installer.WORKER, {WORKER_SHA})

    def status(self):
        path = self.installer.RECOVERY / STATUS_FILE
        enabled = automatic_enabled()
        if not path.is_file() or path.resolve() != path or path.stat().st_size > 8192:
            return {"enabled": enabled}
        try:
            last = json.loads(path.read_text(encoding="ascii"))
        except (OSError, ValueError):
            return {"enabled": enabled}
        return {"enabled": enabled, "last": last} if isinstance(last, dict) else {"enabled": enabled}
