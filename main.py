"""PennyPilot 桌面应用入口。"""

import sys
from pathlib import Path

from PySide6.QtWidgets import QApplication

from ui.main_window import MainWindow


def main() -> None:
    """创建应用窗口，加载样式并进入 Qt 事件循环。"""
    app = QApplication(sys.argv)
    app.setApplicationName("PennyPilot")

    # 加载统一的界面样式。
    style_path = Path(__file__).resolve().parent / "ui" / "styles.qss"

    if style_path.exists():
        app.setStyleSheet(
            style_path.read_text(encoding="utf-8")
        )

    # 创建并显示主窗口。
    window = MainWindow()
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
