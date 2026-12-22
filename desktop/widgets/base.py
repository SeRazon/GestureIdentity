"""通用容器与控件：卡片、区块标题、KPI 卡、分段控件。"""
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QButtonGroup, QFrame, QHBoxLayout, QLabel,
                               QPushButton, QSizePolicy, QVBoxLayout, QWidget)

from desktop import theme

class Card(QFrame):
    """白底细边框圆角卡片。"""
    def __init__(self, parent=None, padding=(18, 16, 18, 16), shadow=False):
        super().__init__(parent)
        self.setProperty("class", "card")
        self._lay = QVBoxLayout(self)
        self._lay.setContentsMargins(*padding)
        self._lay.setSpacing(12)
        if shadow:
            theme.apply_shadow(self)

    def body(self) -> QVBoxLayout:
        return self._lay

    def add(self, w: QWidget, stretch: int = 0):
        self._lay.addWidget(w, stretch)
        return w

class SectionHeader(QWidget):
    """卡片内标题行：左标题、右侧可挂状态或操作。"""
    def __init__(self, title: str, right: QWidget | None = None, parent=None):
        super().__init__(parent)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(8)
        self.title = QLabel(title)
        self.title.setProperty("class", "section")
        lay.addWidget(self.title)
        lay.addStretch(1)
        if right is not None:
            lay.addWidget(right)

class StatCard(Card):
    def __init__(self, label: str, value: str = "—", suffix: str = "", parent=None):
        super().__init__(parent, padding=(18, 16, 18, 16))
        row = QHBoxLayout()
        row.setSpacing(6)
        self.value = QLabel(value)
        self.value.setProperty("class", "kpiValue")
        row.addWidget(self.value, 0, Qt.AlignBottom)
        if suffix:
            sfx = QLabel(suffix)
            sfx.setProperty("class", "muted")
            row.addWidget(sfx, 0, Qt.AlignBottom)
        row.addStretch(1)
        self._lay.addLayout(row)
        lb = QLabel(label)
        lb.setProperty("class", "kpiLabel")
        self.label = lb
        self._lay.addWidget(lb)

    def set_value(self, text: str):
        self.value.setText(text)

class Segmented(QFrame):
    """iOS / Windows 风格分段控件。"""
    changed = Signal(str)
    def __init__(self, options: list[tuple[str, str]], parent=None):
        super().__init__(parent)
        self.setProperty("class", "segWrap")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(3, 3, 3, 3)
        lay.setSpacing(2)
        self._group = QButtonGroup(self)
        self._group.setExclusive(True)
        self._buttons: dict[str, QPushButton] = {}
        self._value = options[0][0]
        for key, label in options:
            b = QPushButton(label)
            b.setProperty("class", "seg")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            b.clicked.connect(lambda _=False, k=key: self._on_click(k))
            self._group.addButton(b)
            lay.addWidget(b, 1)
            self._buttons[key] = b
        self._buttons[self._value].setChecked(True)

    def _on_click(self, key: str):
        if key == self._value:
            return
        self._value = key
        self.changed.emit(key)

    def value(self) -> str:
        return self._value

    def set_value(self, key: str, silent: bool = True):
        if key not in self._buttons or key == self._value:
            return
        self._value = key
        self._buttons[key].setChecked(True)
        if not silent:
            self.changed.emit(key)

def divider() -> QFrame:
    d = QFrame()
    d.setProperty("class", "divider")
    return d

def muted(text: str) -> QLabel:
    lb = QLabel(text)
    lb.setProperty("class", "muted")
    return lb

class StatusDot(QWidget):
    """状态圆点 + 文字，比彩色胶囊更克制。"""
    TONES = {"muted": theme.TEXT3, "ok": theme.SUCCESS, "warn": theme.WARN,
             "danger": theme.DANGER, "info": theme.ACCENT}

    def __init__(self, text: str = "", tone: str = "muted", parent=None):
        super().__init__(parent)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(6)
        self._dot = QLabel()
        self._dot.setFixedSize(7, 7)
        self._text = QLabel(text)
        self._text.setStyleSheet(f"color:{theme.TEXT2}; font-size:12px;")
        lay.addWidget(self._dot)
        lay.addWidget(self._text)
        self.set_status(text, tone)

    def set_status(self, text: str, tone: str = "muted"):
        self._text.setText(text)
        color = self.TONES.get(tone, theme.TEXT3)
        self._dot.setStyleSheet(f"background:{color}; border-radius:3px;")

class SettingRow(QWidget):
    """设置页的一行：左侧标题/说明，右侧控件，底部细分割线。"""
    def __init__(self, title: str, subtitle: str | None = None,
                 control: QWidget | None = None, parent=None):
        super().__init__(parent)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        row = QWidget()
        lay = QHBoxLayout(row)
        lay.setContentsMargins(0, 11, 0, 11)
        lay.setSpacing(16)
        left = QVBoxLayout()
        left.setSpacing(2)
        t = QLabel(title)
        t.setStyleSheet(f"color:{theme.TEXT}; font-size:13px;")
        left.addWidget(t)
        if subtitle:
            s = QLabel(subtitle)
            s.setStyleSheet(f"color:{theme.TEXT3}; font-size:12px;")
            s.setWordWrap(True)
            left.addWidget(s)
        lay.addLayout(left, 1)
        if control is not None:
            control.setAccessibleName(title)
            control.setToolTip(subtitle or title)
            t.setBuddy(control)
            lay.addWidget(control, 0, Qt.AlignVCenter)
        outer.addWidget(row)
        outer.addWidget(divider())

class InfoRow(QWidget):
    """关于页的键值行。"""
    def __init__(self, key: str, value: str, parent=None):
        super().__init__(parent)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 9, 0, 9)
        k = QLabel(key)
        k.setStyleSheet(f"color:{theme.TEXT3}; font-size:12.5px;")
        self.v = QLabel(value)
        self.v.setStyleSheet(f"color:{theme.TEXT2}; font-size:12.5px;")
        self.v.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        lay.addWidget(k)
        lay.addStretch(1)
        lay.addWidget(self.v)

    def set_value(self, text: str):
        self.v.setText(text)
