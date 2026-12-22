"""自绘图表：趋势（柱+线）、横向条形、环形占比。"""
import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QWidget

from desktop import theme

def _font(px: int, weight=QFont.Normal) -> QFont:
    f = QFont(theme.FONT_FAMILY)
    f.setFamilies([theme.FONT_FAMILY, "Segoe UI", theme.FONT_FALLBACK])
    f.setPixelSize(px)
    f.setWeight(weight)
    return f

def _nice_max(v: float) -> int:
    if 4 < v <= 40:            # 小数值优先取 4 的倍数，刻度更整齐
        return int(math.ceil(v / 4.0) * 4)
    if v <= 4:
        return 4
    step = 10 ** int(math.log10(v))
    for m in (1, 2, 2.5, 5, 10):
        if v <= m * step:
            return int(m * step)
    return int(10 * step)

class TrendChart(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(240)
        self._data: list[dict] = []

    def set_data(self, data: list[dict]):
        self._data = data or []
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect())
        if not self._data:
            p.setFont(_font(12))
            p.setPen(QColor(theme.TEXT3))
            p.drawText(r, Qt.AlignCenter, "暂无监测数据，完成一次记录后这里会出现趋势")
            p.end()
            return

        ml, mr, mt, mb = 42, 46, 30, 26
        plot = r.adjusted(ml, mt, -mr, -mb)
        data = self._data
        max_rep = _nice_max(max(d["reps"] for d in data))
        n = len(data)

        # 网格 + 左轴（次数）
        p.setFont(_font(11))
        fm = QFontMetrics(_font(11))
        for i in range(5):
            y = plot.bottom() - plot.height() * i / 4
            p.setPen(QPen(QColor(theme.GRID), 1))
            p.drawLine(QPointF(plot.left(), y), QPointF(plot.right(), y))
            p.setPen(QColor(theme.TEXT3))
            p.drawText(QRectF(0, y - 8, ml - 8, 16), Qt.AlignRight | Qt.AlignVCenter,
                       str(round(max_rep * i / 4)))
        # 右轴（标准率）
        for i in range(5):
            y = plot.bottom() - plot.height() * i / 4
            p.setPen(QColor(theme.TEXT3))
            p.drawText(QRectF(plot.right() + 8, y - 8, mr - 10, 16), Qt.AlignLeft | Qt.AlignVCenter,
                       f"{i * 25}%")

        # 柱
        step = plot.width() / max(n, 1)
        bw = min(26.0, step * 0.42)
        p.setPen(Qt.NoPen)
        for i, d in enumerate(data):
            cx = plot.left() + step * (i + 0.5)
            h = plot.height() * (d["reps"] / max_rep) if max_rep else 0
            bar = QRectF(cx - bw / 2, plot.bottom() - h, bw, h)
            p.setBrush(QColor(46, 124, 246, 56))
            p.drawRoundedRect(bar, 4, 4)

        # 折线（标准率）；无有效人体画面的日期留空，不伪装成 0% 或 100%。
        segments = []
        pts = []
        for i, d in enumerate(data):
            rate = d.get("std_rate")
            if rate is None:
                if pts:
                    segments.append(pts)
                    pts = []
                continue
            cx = plot.left() + step * (i + 0.5)
            cy = plot.bottom() - plot.height() * float(rate)
            pts.append(QPointF(cx, cy))
        if pts:
            segments.append(pts)
        for pts in segments:
            if len(pts) >= 2:
                path = QPainterPath(pts[0])
                for pt in pts[1:]:
                    path.lineTo(pt)
                p.setBrush(Qt.NoBrush)
                p.setPen(QPen(QColor(18, 183, 106), 2.2))
                p.drawPath(path)
            p.setBrush(QColor("#FFFFFF"))
            p.setPen(QPen(QColor(18, 183, 106), 2.0))
            for pt in pts:
                p.drawEllipse(pt, 3.2, 3.2)

        # X 轴日期
        p.setFont(_font(11))
        p.setPen(QColor(theme.TEXT3))
        every = max(1, math.ceil(n / 7))
        for i, d in enumerate(data):
            if i % every != 0 and i != n - 1:
                continue
            cx = plot.left() + step * (i + 0.5)
            label = (d.get("date") or "")[5:]
            p.drawText(QRectF(cx - 30, plot.bottom() + 6, 60, 16), Qt.AlignHCenter, label)

        # 图例
        p.setFont(_font(11))
        lx = plot.left()
        ly = 8.0
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(46, 124, 246, 120))
        p.drawRoundedRect(QRectF(lx, ly + 3, 10, 10), 3, 3)
        p.setPen(QColor(theme.TEXT2))
        p.drawText(QRectF(lx + 16, ly, 60, 16), Qt.AlignVCenter, "提醒次数")
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(18, 183, 106))
        p.drawEllipse(QPointF(lx + 92, ly + 8), 4, 4)
        p.setPen(QColor(theme.TEXT2))
        p.drawText(QRectF(lx + 100, ly, 60, 16), Qt.AlignVCenter, "标准率")
        p.end()

class HBarChart(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(220)
        self._data: list[dict] = []

    def set_data(self, data: list[dict]):
        self._data = (data or [])[:6]
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect())
        if not self._data:
            p.setFont(_font(12))
            p.setPen(QColor(theme.TEXT3))
            p.drawText(r, Qt.AlignCenter, "暂无错误记录")
            p.end()
            return
        data = self._data
        label_w = 86
        row_h = min(34.0, r.height() / max(len(data), 1))
        max_v = max(d["count"] for d in data) or 1
        shades = ["#2E7CF6", "#5C9AF8", "#7FAEF9", "#A3C6FB", "#C4D9FC", "#D6E4FD"]
        p.setFont(_font(12))
        fm = QFontMetrics(_font(12))
        for i, d in enumerate(data):
            y = r.top() + i * row_h
            p.setPen(QColor(theme.TEXT2))
            p.drawText(QRectF(r.left(), y, label_w, row_h), Qt.AlignVCenter | Qt.AlignLeft,
                       fm.elidedText(d["label"], Qt.ElideRight, label_w - 6))
            track = QRectF(r.left() + label_w + 8, y + row_h / 2 - 5, r.width() - label_w - 62, 10)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(theme.BORDER_SOFT))
            p.drawRoundedRect(track, 5, 5)
            w = max(6.0, track.width() * d["count"] / max_v)
            p.setBrush(QColor(shades[i % len(shades)]))
            p.drawRoundedRect(QRectF(track.left(), track.top(), w, track.height()), 5, 5)
            p.setPen(QColor(theme.TEXT3))
            p.drawText(QRectF(track.right() + 6, y, 40, row_h), Qt.AlignVCenter | Qt.AlignRight,
                       str(d["count"]))
        p.end()

class DonutChart(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(220)
        self._data: list[dict] = []
        self._use_reps = True

    def set_data(self, data: list[dict]):
        data = data or []
        self._data = data
        # 次数全为 0 时退回按场次占比展示，避免"有数据但图是空的"
        self._use_reps = sum(max(d.get("reps", 0), 0) for d in data) > 0
        self.update()

    def _value(self, d: dict) -> int:
        return int(d.get("reps", 0) if self._use_reps else d.get("sessions", 0))

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect())
        if not self._data:
            p.setFont(_font(12))
            p.setPen(QColor(theme.TEXT3))
            p.drawText(r, Qt.AlignCenter, "暂无模式分布")
            p.end()
            return
        data = self._data
        total = sum(max(self._value(d), 0) for d in data)
        colors = ["#2E7CF6", "#12B76A", "#F79009", "#7C3AED", "#F04438"]
        size = min(r.width() * 0.52, r.height() - 24)
        box = QRectF(r.left() + 8, r.center().y() - size / 2, size, size)
        start = 90 * 16
        p.setPen(Qt.NoPen)
        if total <= 0:
            p.setBrush(QColor(theme.BORDER_SOFT))
            p.drawEllipse(box)
        else:
            for i, d in enumerate(data):
                span = int(-360 * 16 * (max(self._value(d), 0) / total))
                if span == 0:
                    continue
                p.setBrush(QColor(colors[i % len(colors)]))
                p.drawPie(box, start, span)
                start += span
        inner = box.adjusted(size * 0.30, size * 0.30, -size * 0.30, -size * 0.30)
        p.setBrush(QColor("#FFFFFF"))
        p.drawEllipse(inner)
        p.setPen(QColor(theme.TEXT))
        p.setFont(_font(18, QFont.DemiBold))
        p.drawText(inner, Qt.AlignCenter, str(total))
        p.setFont(_font(10))
        p.setPen(QColor(theme.TEXT3))
        p.drawText(QRectF(inner.left(), inner.center().y() + 10, inner.width(), 14),
                   Qt.AlignHCenter, "总动作" if self._use_reps else "总场次")

        # 图例
        lx = box.right() + 18
        ly = r.center().y() - len(data) * 13
        mode_text = {"squat": "深蹲", "pushup": "俯卧撑", "posture": "坐姿"}
        p.setFont(_font(12))
        for i, d in enumerate(data):
            y = ly + i * 26
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(colors[i % len(colors)]))
            p.drawEllipse(QPointF(lx + 4, y + 8), 4, 4)
            p.setPen(QColor(theme.TEXT2))
            name = mode_text.get(d.get("mode"), d.get("mode", "?"))
            unit = "次" if self._use_reps else "场"
            p.drawText(QRectF(lx + 14, y, r.right() - lx - 20, 16), Qt.AlignVCenter,
                       f"{name} · {self._value(d)} {unit}")
        p.end()
