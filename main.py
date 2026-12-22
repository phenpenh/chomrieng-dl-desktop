from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from chomrieng import APP_NAME
from chomrieng.ui.main_window import MainWindow


def resource_path(relative: str) -> Path:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return base / relative


def main() -> int:
    # Crisp High-DPI rendering on Windows 10/11
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setOrganizationName("Chomrieng")

    icon_file = resource_path("assets/icon.ico" if sys.platform == "win32" else "assets/icon.png")
    if icon_file.is_file():
        app.setWindowIcon(QIcon(str(icon_file)))

    win = MainWindow(icon_path=icon_file if icon_file.is_file() else None)
    win.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
