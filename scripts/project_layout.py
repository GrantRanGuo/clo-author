#!/usr/bin/env python3
"""Show configured manuscript paths or compile an explicitly requested draft."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from framework.project_layout import checked_path, load_layout, relative


def compile_command(root, layout, filename=None, talks=False):
    directory = layout.path(layout.talks) if talks else layout.directory
    if talks and filename is None:
        raise ValueError("Specify --file for a talk")
    filename = relative(filename or layout.main)
    if not filename.endswith(".tex"):
        raise ValueError("Compile target must end in .tex")
    path = checked_path(root, directory + "/" + filename)
    if not path.is_file():
        raise ValueError("Compile target does not exist: " + directory + "/" + filename)
    return checked_path(root, directory), ["latexmk", filename]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=".")
    parser.add_argument("command", choices=("show", "compile"), nargs="?", default="show")
    parser.add_argument("--relative-to", metavar="DIR", help="Show paths from an existing project directory")
    parser.add_argument("--file")
    parser.add_argument("--talks", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    try:
        root = Path(args.root).resolve(strict=True)
        layout = load_layout(root)
        if args.relative_to is not None and args.command != "show":
            raise ValueError("--relative-to only applies to show")
        if args.command == "show":
            report = {"config": "project-layout.json", "paths": layout.paths(), "layout_sha256": layout.fingerprint}
            if args.relative_to is not None:
                directory = checked_path(root, args.relative_to)
                if not directory.is_dir():
                    raise ValueError("Expected an existing project directory: " + args.relative_to)
                report["relative_to"] = args.relative_to
                report["paths"] = {key: Path(os.path.relpath(root / value, directory)).as_posix()
                                   for key, value in layout.paths().items()}
            print(json.dumps(report, indent=2))
            return 0
        cwd, command = compile_command(root, layout, args.file, args.talks)
        if args.dry_run:
            print(json.dumps({"cwd": str(cwd), "command": command}, indent=2))
            return 0
        return subprocess.run(command, cwd=cwd, check=False).returncode
    except (OSError, ValueError) as exc:
        print("Project layout refused: " + str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
