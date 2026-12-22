"""真实字体 UI 审查与文档截图；识别效果仍以实机素材为准。"""
import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from desktop import theme
from desktop.main_window import MainWindow


def main():
    root = Path(__file__).resolve().parents[1]
    target = root / "build" / "ui_review"
    docs = root / "docs" / "screenshots"
    target.mkdir(parents=True, exist_ok=True)
    docs.mkdir(parents=True, exist_ok=True)
    app = QApplication([])
    app.setStyle("Fusion")
    app.setFont(theme.app_font())
    app.setStyleSheet(theme.APP_QSS)
    theme.ensure_check_icon()
    window = MainWindow()
    window.show()
    names = ["monitor", "objects", "history", "settings"]
    for width, height in [(980, 660), (1280, 800)]:
        for index, name in enumerate(names):
            window._switch_page(index)
            window.nav_buttons[name].setFocus()
            window.resize(width, height)
            app.processEvents()
            image = window.grab()
            image.save(str(target / f"{name}_{width}.png"))
            if width == 1280:
                image.save(str(docs / f"{name}.png"))
    window.close()
    app.processEvents()
    print(target)
    print(docs)


if __name__ == "__main__":
    main()
