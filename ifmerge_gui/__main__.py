"""IFmerge GUI 程序入口。

启动方式：
    python -m ifmerge_gui
    或:
    ifmerge-gui   (通过 pyproject scripts)
"""

import sys

from PyQt6.QtWidgets import QApplication

from ifmerge_gui.config.settings import Settings
from ifmerge_gui.ui.main_window import MainWindow
from ifmerge_gui.utils.logger import setup_logger


def main():
    settings = Settings.load()
    setup_logger(level=settings.log_level)

    app = QApplication(sys.argv)
    app.setApplicationName("IFmerge GUI")
    app.setApplicationVersion("1.0.0")

    window = MainWindow(settings)
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
