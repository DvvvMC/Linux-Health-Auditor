"""Launch the Linux Health Auditor graphical interface."""

import sys

from PySide6.QtWidgets import QApplication

from .main_window import MainWindow
from .styles import DARK_STYLESHEET


def main(argv: list[str] | None = None) -> int:
    """Create the Qt application and run its event loop."""
    application = QApplication(argv if argv is not None else sys.argv)
    application.setApplicationName("Linux Health Auditor")
    application.setStyle("Fusion")
    application.setStyleSheet(DARK_STYLESHEET)

    window = MainWindow()
    window.show()
    return application.exec()


if __name__ == "__main__":
    raise SystemExit(main())
