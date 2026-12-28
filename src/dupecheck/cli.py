"""Command-line interface for dupecheck."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Sequence

from .core import ScanResult, scan_duplicates


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="dupecheck",
        description="Find duplicate files by content without changing or deleting them.",
    )
    parser.add_argument("path", nargs="?", default=".", help="directory to scan (default: current directory)")
    parser.add_argument(
        "--follow-symlinks",
        action="store_true",
        help="include symbolic links and follow linked directories",
    )
    parser.add_argument("--json", action="store_true", help="print results as JSON")
    return parser


def _as_json(root: Path, result: ScanResult) -> str:
    return json.dumps(
        {
            "root": str(root),
            "duplicate_groups": [
                {
                    "size_bytes": group.size_bytes,
                    "copies": len(group.paths),
                    "reclaimable_bytes": group.reclaimable_bytes,
                    "paths": list(group.paths),
                }
                for group in result.groups
            ],
            "errors": [
                {"path": error.path, "message": error.message}
                for error in result.errors
            ],
        },
        indent=2,
    )


def _print_text(result: ScanResult) -> None:
    if not result.groups:
        print("No duplicate files found.")
    else:
        total_reclaimable = 0
        for index, group in enumerate(result.groups, start=1):
            total_reclaimable += group.reclaimable_bytes
            print(
                f"Group {index}: {group.size_bytes} bytes each; "
                f"{len(group.paths)} copies; "
                f"{group.reclaimable_bytes} bytes reclaimable"
            )
            for path in group.paths:
                print(f"  {path}")
        print(f"Total estimated reclaimable space: {total_reclaimable} bytes")

    for error in result.errors:
        print(f"dupecheck: {error.path}: {error.message}", file=sys.stderr)


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    root = Path(args.path).expanduser().resolve()
    try:
        result = scan_duplicates(root, follow_symlinks=args.follow_symlinks)
    except ValueError as error:
        print(f"dupecheck: {error}", file=sys.stderr)
        return 2

    if args.json:
        print(_as_json(root, result))
    else:
        _print_text(result)
    return 1 if result.errors else 0
