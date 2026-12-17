"""Optional desktop interface. The CLI has no Qt dependency."""

import argparse
import sys
from pathlib import Path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="emendator-gui", description="Preview and apply code refinements."
    )
    parser.add_argument("path", nargs="?", type=Path, help="Source file to open")
    args = parser.parse_args(argv)
    try:
        from PySide6.QtWidgets import QApplication

        from .window import MainWindow
    except ImportError as exc:
        print(
            f"Cannot load the desktop interface ({exc}). "
            'Install it with python -m pip install -e ".[gui]".',
            file=sys.stderr,
        )
        return 1

    app = QApplication([sys.argv[0]])
    app.setApplicationName("Emendator")
    app.setStyle("Fusion")
    window = MainWindow()
    window.show()
    if args.path:
        window.open_path(args.path)
    return app.exec()
