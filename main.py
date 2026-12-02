"""FocusRAM entry point."""

from __future__ import annotations

import argparse
import sys

from PySide6.QtWidgets import QApplication

from focusram.constants import APP_NAME
from focusram.ui.main_window import MainWindow


def main() -> int:
    parser = argparse.ArgumentParser(description=f"{APP_NAME} — Smart RAM Guard")
    parser.add_argument(
        "--minimized",
        action="store_true",
        help="Start minimized to the Windows system tray",
    )
    args, qt_args = parser.parse_known_args()

    app = QApplication([sys.argv[0], *qt_args])
    app.setApplicationName(APP_NAME)
    app.setQuitOnLastWindowClosed(False)

    window = MainWindow(start_minimized=args.minimized)
    if not args.minimized:
        window.show()

    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
