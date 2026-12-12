"""Command-line entry point."""

import argparse
import sys
from pathlib import Path

from . import EmendatorError
from .workflow import refine


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="emendator",
        description="Refactor one source file with local Llama and Qwen models.",
        epilog="Changed files are backed up beside the source as <stem>_backup<suffix>.",
    )
    parser.add_argument(
        "path", type=Path, help="Python (.py) or JavaScript (.js, .mjs) file"
    )
    path = parser.parse_args(argv).path
    try:
        backup = refine(path)
    except (EmendatorError, OSError, ValueError, LookupError, RecursionError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    if backup is None:
        print(f"No changes: {path}")
    else:
        print(f"Updated: {path}")
        print(f"Original: {backup}")
    return 0
