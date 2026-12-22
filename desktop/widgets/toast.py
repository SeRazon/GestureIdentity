"""右下角浮层提示：优先级、长文换行、自动淡出。"""
from PySide6.QtCore import QEasingCurve, QPropertyAnimation, QRect, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter
from PySide6.QtWidgets import QGraphicsOpacityEffect, QWidget

from desktop import theme

KIND_DOT = {"info": theme.ACCENT, "success": theme.SUCCESS, "warn": theme.WARN, "danger": theme.DANGER}
PRIORITY = {"info": 1, "success": 2, "warn": 3, "danger": 4}


class Toast(QWidget):
    def __init__(self, parent):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self._text = ""
        self._kind = "info"
        self._priority = 0
        self._effect = QGraphicsOpacityEffect(self)
        self._effect.setOpacity(0.0)
        self.setGraphicsEffect(self._effect)
        self._anim = QPropertyAnimation(self._effect, b"opacity", self)
        self._anim.setDuration(160)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._fade_out)
        self.hide()

    @staticmethod
    def _font():
        font = QFont(theme.FONT_FAMILY)
        font.setFamilies([theme.FONT_FAMILY, "Segoe UI", theme.FONT_FALLBACK])
        font.setPixelSize(12)
        return font

    def show_message(self, text: str, kind: str = "info", msec: int = 3800):
        priority = PRIORITY.get(kind, 1)
        if self.isVisible() and priority < self._priority:
            return  # 普通消息不能覆盖尚未消失的摄像头/保存错误
        self._text = str(text)
        self._kind = kind
        self._priority = priority
        parent = self.parentWidget()
        available = max(280, parent.width() - 48) if parent else 560
        width = min(560, available)
        fm = QFontMetrics(self._font())
        bounds = fm.boundingRect(QRect(0, 0, width - 48, 240), Qt.TextWordWrap | Qt.AlignLeft, self._text)
        self.resize(width, max(42, bounds.height() + 24))
        self.reposition()
        self.show()
        self.raise_()
        self._anim.stop()
        self._anim.setStartValue(self._effect.opacity())
        self._anim.setEndValue(1.0)
        self._anim.start()
        self._timer.start(msec + max(0, len(self._text) - 40) * 35)
        self.update()

    def _fade_out(self):
        self._anim.stop()
        self._anim.setStartValue(self._effect.opacity())
        self._anim.setEndValue(0.0)
        self._anim.finished.connect(self._after_fade)
        self._anim.start()

    def _after_fade(self):
        try:
            self._anim.finished.disconnect(self._after_fade)
        except (TypeError, RuntimeError):
            pass
        if self._effect.opacity() < 0.05:
            self.hide()
            self._priority = 0

    def reposition(self):
        parent = self.parentWidget()
        if parent:
            self.move(max(16, parent.width() - self.width() - 24),
                      max(16, parent.height() - self.height() - 24))

    def paintEvent(self, _):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(17, 24, 39, 238))
        painter.drawRoundedRect(rect, 10, 10)
        painter.setBrush(QColor(KIND_DOT.get(self._kind, theme.ACCENT)))
        painter.drawEllipse(QRectF(16, 18, 6, 6))
        painter.setFont(self._font())
        painter.setPen(QColor("#F9FAFB"))
        painter.drawText(QRectF(32, 0, rect.width() - 44, rect.height()),
                         Qt.AlignVCenter | Qt.AlignLeft | Qt.TextWordWrap, self._text)
        painter.end()
