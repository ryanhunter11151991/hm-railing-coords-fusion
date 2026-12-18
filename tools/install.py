#!/usr/bin/env python3
"""Install the HM Railing Coords Export add-in into Autodesk Fusion.

Standard library only. Copies fusion/HMRailingCoordsExport into Fusion's
AddIns folder.

Usage:
    python tools/install.py              install (replaces an older copy)
    python tools/install.py --dry-run    show what would be done
    python tools/install.py --dest DIR   install into DIR instead (DIR is the
                                         AddIns folder, or the add-in folder)
    python tools/install.py --uninstall  remove the installed add-in
"""

import argparse
import os
import platform
import shutil
import sys

ADDIN_NAME = "HMRailingCoordsExport"
HERE = os.path.dirname(os.path.abspath(__file__))
SOURCE = os.path.normpath(os.path.join(HERE, os.pardir, "fusion", ADDIN_NAME))
IGNORE = shutil.ignore_patterns("__pycache__", "*.pyc", "*.pyo", ".DS_Store")


def default_addins_dir(system=None, env=None, home=None):
    system = system or platform.system()
    env = os.environ if env is None else env
    home = home or os.path.expanduser("~")
    tail = os.path.join("Autodesk", "Autodesk Fusion 360", "API", "AddIns")
    if system == "Windows":
        base = env.get("APPDATA") or os.path.join(home, "AppData", "Roaming")
        return os.path.join(base, tail)
    if system == "Darwin":
        return os.path.join(home, "Library", "Application Support", tail)
    # Fusion is not supported on Linux; allow a sensible location for testing.
    return os.path.join(home, ".local", "share", tail)


def resolve_target(dest=None):
    base = dest if dest else default_addins_dir()
    base = os.path.abspath(os.path.expanduser(base))
    if os.path.basename(base.rstrip(os.sep)) == ADDIN_NAME:
        return base
    return os.path.join(base, ADDIN_NAME)


def _remove_pycache(root):
    for dirpath, dirnames, _ in os.walk(root, topdown=False):
        for d in dirnames:
            if d == "__pycache__":
                shutil.rmtree(os.path.join(dirpath, d), ignore_errors=True)


def install(dest=None, dry_run=False, out=print):
    if not os.path.isdir(SOURCE):
        out("ERROR: add-in source folder not found: %s" % SOURCE)
        out("Make sure you extracted the whole download, then try again.")
        return 1
    target = resolve_target(dest)
    out("Source:      %s" % SOURCE)
    out("Destination: %s" % target)
    if dry_run:
        out("Dry run: nothing was copied.")
        return 0
    parent = os.path.dirname(target)
    try:
        os.makedirs(parent, exist_ok=True)
        if os.path.isdir(target):
            shutil.rmtree(target)
        elif os.path.exists(target):
            os.remove(target)
        shutil.copytree(SOURCE, target, ignore=IGNORE)
        _remove_pycache(target)
    except OSError as exc:
        out("ERROR: could not install the add-in: %s" % exc)
        return 1
    out("")
    out("Installed %s successfully." % ADDIN_NAME)
    out("")
    out("Next steps:")
    out("  1. Start (or restart) Autodesk Fusion.")
    out("  2. Open the Utilities tab and click Scripts and Add-Ins (or press Shift+S).")
    out("  3. Open the Add-Ins tab, select %s, and click Run." % ADDIN_NAME)
    out("     Optional: tick 'Run on Startup' so it loads every time.")
    out("  4. Click 'Railing Coords Export' in the Utilities > ADD-INS panel.")
    return 0


def uninstall(dest=None, dry_run=False, out=print):
    target = resolve_target(dest)
    if not os.path.exists(target):
        out("Nothing to remove: %s is not installed." % target)
        return 0
    if dry_run:
        out("Dry run: would remove %s" % target)
        return 0
    shutil.rmtree(target)
    out("Removed %s" % target)
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description="Install the HM Railing Coords Export Fusion add-in.")
    parser.add_argument("--dest", help="AddIns folder (or add-in folder) to install into")
    parser.add_argument("--dry-run", action="store_true", help="show what would happen without changing anything")
    parser.add_argument("--uninstall", action="store_true", help="remove the installed add-in")
    args = parser.parse_args(argv)
    if args.uninstall:
        return uninstall(args.dest, args.dry_run)
    return install(args.dest, args.dry_run)


if __name__ == "__main__":
    sys.exit(main())
