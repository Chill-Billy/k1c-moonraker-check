#!/usr/bin/env python3
"""Run the maintenance module from the installer's tools directory."""

import sys
from pathlib import Path


def main():
    if not sys.flags.isolated or not sys.dont_write_bytecode:
        print("Run this command with python3.8 -I -B.", file=sys.stderr)
        return 2
    package_root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(package_root))
    from k1c_maintenance.transition import run
    return run()


if __name__ == "__main__":
    sys.exit(main())
