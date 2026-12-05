"""Capture crisp 1366x768 Microsoft Store screenshots of FocusRAM."""

from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ["QT_QPA_PLATFORM"] = "offscreen"

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from PySide6.QtWidgets import QApplication
from focusram.ui.main_window import MainWindow


def main() -> None:
    out_dir = ROOT / "msix" / "Screenshots"
    out_dir.mkdir(parents=True, exist_ok=True)

    app = QApplication(sys.argv)
    win = MainWindow(start_minimized=False)
    win.resize(1366, 768)
    win.show()

    # Seed sparkline with a realistic curve and run one poll so real RAM metrics appear
    for val in [44, 46, 48, 52, 57, 61, 64, 68, 72, 75, 73, 54, 49, 47, 46, 48, 50]:
        win.sparkline.push(val)
    result = win.engine.poll_once()
    win._on_polled(result)
    app.processEvents()

    pages = [
        (0, "01_dashboard.png"),
        (1, "02_triggers.png"),
        (2, "03_background_rules.png"),
        (4, "04_settings.png"),
    ]
    for idx, filename in pages:
        win._switch_page(idx)
        app.processEvents()
        pixmap = win.grab()
        pixmap.save(str(out_dir / filename), "PNG")
        print(f"Saved {out_dir / filename}")

    win._quit_app()


if __name__ == "__main__":
    main()
