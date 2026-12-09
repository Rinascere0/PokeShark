"""Open the PokeShark window.

    python run.py

It is the same control that the lobby of Pokemon Battle Env shows on its page (``pokeshark/ui/page.py``), in a
window of its own.  Python 3.12 and PyQt5; it starts from any directory.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:                  # so that ``pokeshark`` is found from wherever this is started
    sys.path.insert(0, str(ROOT))

from PyQt5.QtWidgets import QApplication, QMainWindow  # noqa: E402

from pokeshark import __version__  # noqa: E402
from pokeshark.ui import theme  # noqa: E402
from pokeshark.ui.page import MINIMUM_SIZE, SharkPage  # noqa: E402

DEFAULT_SIZE = (1240, 820)


def build_window(data_dir=None, settings=None) -> QMainWindow:
    """A window with the page in it: 1240 by 820, and never smaller than the page's least size."""
    window = QMainWindow()
    window.setObjectName("SharkWindow")
    window.setCentralWidget(SharkPage(settings=settings, data_dir=data_dir))
    window.setWindowTitle(f"PokeShark {__version__}")
    window.setMinimumSize(*MINIMUM_SIZE)
    window.resize(*DEFAULT_SIZE)
    window.setStyleSheet(f"QMainWindow {{ background: {theme.TOKENS['background']}; }}")
    return window


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv if argv is None else argv
    app = QApplication(argv)
    app.setApplicationName("PokeShark")
    window = build_window()
    app.aboutToQuit.connect(window.centralWidget().shutdown)
    window.show()
    return app.exec_()


if __name__ == "__main__":
    raise SystemExit(main())
