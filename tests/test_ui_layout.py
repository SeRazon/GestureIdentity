from PySide6.QtGui import QColor

from desktop import theme
from desktop.main_window import MainWindow
from desktop.pages.history_page import fmt_rate


def luminance(color):
    values = []
    for channel in QColor(color).getRgbF()[:3]:
        values.append(channel / 12.92 if channel <= 0.04045 else ((channel + 0.055) / 1.055) ** 2.4)
    return values[0] * 0.2126 + values[1] * 0.7152 + values[2] * 0.0722


def contrast(a, b):
    high, low = sorted((luminance(a), luminance(b)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def test_muted_text_meets_contrast_target():
    assert contrast(theme.TEXT3, "#FFFFFF") >= 4.5
    assert contrast(theme.TEXT3, theme.BG) >= 4.5


def test_window_supports_declared_small_sizes(qtbot):
    window = MainWindow()
    qtbot.addWidget(window)
    window.show()
    for width, height in [(980, 660), (1120, 720), (1280, 800)]:
        for page in range(4):
            window._switch_page(page)
            window.resize(width, height)
            qtbot.wait(30)
            assert window.width() == width, (page, window.size(), window.minimumSizeHint())
            assert window.height() == height, (page, window.size(), window.minimumSizeHint())


def test_business_language_and_accessible_camera_control(qtbot):
    window = MainWindow()
    qtbot.addWidget(window)
    assert window.history.summary_title.text().find("练习") < 0
    assert window.settings.cam_combo.parentWidget().accessibleName() == "摄像头"
    assert "监测记录" in window.nav_buttons["history"].text() or window.nav_buttons["history"].text() == "记录"


def test_empty_new_session_rate_is_not_shown_as_zero_or_one_hundred():
    empty = {"valid_frames": 0, "app_version": "3.0.0", "std_rate": 0.0}
    legacy = {"valid_frames": 0, "app_version": "", "std_rate": 0.8}
    assert fmt_rate(empty) == "—"
    assert fmt_rate(legacy) == "80%"
