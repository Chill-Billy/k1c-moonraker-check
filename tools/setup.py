#!/usr/bin/env python3
"""Check or install the complete K1C Moonraker package."""

import os
from pathlib import Path
import sys
import tempfile


LEGACY_FILES = (
    "profile.json",
    "tools/install.py",
    "tools/k1c_install_bundle.py",
    "tools/restart_moonraker.py",
)

INSTALLED_FILES = LEGACY_FILES + (
    "tools/restart_moonraker_v021.py",
    "tools/automatic_offer_service.py",
    "tools/k1c-moonraker-automatic.sh",
    "tools/setup.py",
    "tools/maintenance.py",
    "k1c_maintenance/automatic.py",
    "k1c_maintenance/deployment.py",
    "k1c_maintenance/diagnose.py",
    "k1c_maintenance/managed_config.py",
    "k1c_maintenance/profiles.json",
    "k1c_maintenance/profiles.py",
    "k1c_maintenance/setup.py",
    "k1c_maintenance/transition.py",
)


def provision(source, destination, names=INSTALLED_FILES):
    """Keep local recovery tools available without replacing changed files."""
    from k1c_maintenance.transition import require

    pending = {}
    for name in names:
        origin = source / name
        target = destination / name
        require(origin.resolve() == origin and origin.is_file(), "The setup package is incomplete.")
        require(target.resolve() == target and not target.is_symlink(), "Unexpected recovery tool path.")
        data = origin.read_bytes()
        if target.exists():
            require(target.is_file() and target.read_bytes() == data, "An existing recovery tool differs: " + name)
        else:
            require(not target.parent.exists() or target.parent.is_dir(), "A recovery tool directory is blocked.")
            pending[target] = data
    for target, data in pending.items():
        target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        require(target.parent.resolve() == target.parent, "Unexpected recovery tool directory.")
        fd, scratch = tempfile.mkstemp(prefix=".k1c-tool-", dir=target.parent)
        try:
            with os.fdopen(fd, "wb") as stream:
                stream.write(data)
                stream.flush()
                os.fsync(stream.fileno())
            try:
                if os.name == "nt":
                    os.rename(scratch, target)
                else:
                    os.link(scratch, target)
            except FileExistsError:
                require(not target.is_symlink() and target.is_file() and target.read_bytes() == data,
                        "A recovery tool changed during setup: " + target.name)
        finally:
            Path(scratch).unlink(missing_ok=True)


def provision_for_setup(package_root, installer):
    from k1c_maintenance.deployment import VERSION_DIRECTORY
    from k1c_maintenance.profiles import load_profiles
    from k1c_maintenance.transition import Maintenance, TOOL_CHECKOUT

    destination = installer.DATA / "k1c-moonraker-tool" / VERSION_DIRECTORY
    if package_root == TOOL_CHECKOUT:
        # The checkout may change later. Copy a separate recovery snapshot before installation.
        Maintenance(installer, load_profiles())._tool_checkout()
    provision(package_root, destination)


def main():
    if not sys.flags.isolated or not sys.dont_write_bytecode:
        print("Run this command with python3.8 -I -B.", file=sys.stderr)
        return 2
    package_root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(package_root))
    from k1c_maintenance.deployment import Deployment
    from k1c_maintenance.setup import arguments, run
    from k1c_maintenance.transition import load_installer

    os.umask(0o077)
    os.environ["GIT_NO_REPLACE_OBJECTS"] = "1"
    os.environ.pop("GIT_SSL_NO_VERIFY", None)
    try:
        args = arguments()
        inspect_package = args.action in {"diagnose", "verify-bundle"}
        installer = load_installer(package_root / "tools", use_recovery=not inspect_package)
        if inspect_package:
            return run(installer, None, args)

        def provision_recovery():
            provision_for_setup(package_root, installer)

        deployment = Deployment(installer, provision_recovery)
        return run(installer, provision_recovery, args, deployment=deployment)
    except (ValueError, KeyError) as error:
        print(f"Stopped: {error}", file=sys.stderr)
        return 1
    except OSError as error:
        print(f"Stopped: {type(error).__name__}. Check the documented file paths and available space.",
              file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
