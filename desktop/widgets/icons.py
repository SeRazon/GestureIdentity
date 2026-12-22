"""用 QPainter 画一组极简线性图标与品牌标，避免引入图标库。"""
import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QColor, QIcon, QLinearGradient, QPainter,
                           QPainterPath, QPen, QPixmap, QPolygonF)

from desktop import theme

def _icon(draw, size: int = 20, color: str = theme.TEXT2, dpr: int = 2) -> QIcon:
    """按 2 倍物理像素绘制但不声明 DPR，交由 QIcon 缩放到目标尺寸。"""
    pm = QPixmap(size * dpr, size * dpr)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.scale(dpr, dpr)
    pen = QPen(QColor(color))
    pen.setWidthF(1.6)
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)
    draw(p, size)
    p.end()
    return QIcon(pm)

def activity(color: str = theme.TEXT2) -> QIcon:
    def d(p: QPainter, s: int):
        path = QPainterPath()
        path.moveTo(3, s * 0.55)
        path.lineTo(s * 0.32, s * 0.55)
        path.lineTo(s * 0.44, s * 0.28)
        path.lineTo(s * 0.58, s * 0.74)
        path.lineTo(s * 0.68, s * 0.55)
        path.lineTo(s - 3, s * 0.55)
        p.drawPath(path)
    return _icon(d, color=color)

def clock(color: str = theme.TEXT2) -> QIcon:
    def d(p: QPainter, s: int):
        r = s * 0.36
        p.drawEllipse(QPointF(s / 2, s / 2), r, r)
        p.drawLine(QPointF(s / 2, s / 2 - r * 0.62), QPointF(s / 2, s / 2))
        p.drawLine(QPointF(s / 2, s / 2), QPointF(s / 2 + r * 0.48, s / 2 + r * 0.18))
    return _icon(d, color=color)

def camera(color: str = theme.TEXT2) -> QIcon:
    def d(p: QPainter, s: int):
        body = QRectF(s * 0.12, s * 0.32, s * 0.76, s * 0.42)
        p.drawRoundedRect(body, 3, 3)
        p.drawEllipse(QPointF(s / 2, s * 0.53), s * 0.11, s * 0.11)
        p.drawPoint(QPointF(s * 0.78, s * 0.39))
    return _icon(d, color=color)

def scan(color: str = theme.TEXT2) -> QIcon:
    """扫描框：四角括号 + 中心点。"""
    def d(p: QPainter, s: int):
        m = s * 0.22
        L = s * 0.14
        for (x, y, dx, dy) in ((m, m, 1, 1), (s - m, m, -1, 1), (m, s - m, 1, -1), (s - m, s - m, -1, -1)):
            p.drawLine(QPointF(x, y), QPointF(x + dx * L, y))
            p.drawLine(QPointF(x, y), QPointF(x, y + dy * L))
        p.drawEllipse(QPointF(s / 2, s / 2), s * 0.07, s * 0.07)
    return _icon(d, color=color)

def gear(color: str = theme.TEXT2) -> QIcon:
    """设置：圆环 + 八根短齿。"""
    def d(p: QPainter, s: int):
        c = QPointF(s / 2, s / 2)
        r = s * 0.20
        p.drawEllipse(c, r, r)
        for i in range(8):
            a = math.radians(i * 45)
            p.drawLine(QPointF(c.x() + math.cos(a) * (r + s * 0.06), c.y() + math.sin(a) * (r + s * 0.06)),
                       QPointF(c.x() + math.cos(a) * (r + s * 0.14), c.y() + math.sin(a) * (r + s * 0.14)))
    return _icon(d, color=color)

def check(color: str = theme.SUCCESS) -> QIcon:
    def d(p: QPainter, s: int):
        path = QPainterPath()
        path.moveTo(s * 0.28, s * 0.53)
        path.lineTo(s * 0.44, s * 0.68)
        path.lineTo(s * 0.74, s * 0.34)
        p.drawPath(path)
    return _icon(d, color=color)

def _squircle(size: float, exp: float = 3.6, inset: float = 0.02) -> QPainterPath:
    """超椭圆（squircle）：比圆角矩形更接近系统级图标轮廓。"""
    path = QPainterPath()
    pts = []
    n = 160
    c = size / 2
    a = c * (1 - inset)
    for i in range(n + 1):
        t = 2 * math.pi * i / n
        ct, st = math.cos(t), math.sin(t)
        x = c + a * math.copysign(abs(ct) ** (2.0 / exp), ct)
        y = c + a * math.copysign(abs(st) ** (2.0 / exp), st)
        pts.append(QPointF(x, y))
    path.addPolygon(QPolygonF(pts))
    path.closeSubpath()
    return path

def _draw_seated(p: QPainter, s: float):
    """坐姿剪影：实心头部 + 厚笔画躯干/腿 + 一条品牌蓝"坐线"。

    设计意图：用"人坐在一条线上"的单一比喻表达坐姿监测，而不是把线稿塞进色块。
    """
    white = QColor("#FFFFFF")
    p.setPen(Qt.NoPen)
    p.setBrush(white)
    p.drawEllipse(QPointF(s * 0.305, s * 0.270), s * 0.088, s * 0.088)
    pen = QPen(white)
    pen.setWidthF(s * 0.105)                     # 厚笔画 = 剪影感，小尺寸不糊
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)
    path = QPainterPath()
    path.moveTo(s * 0.320, s * 0.395)
    path.cubicTo(s * 0.382, s * 0.462, s * 0.432, s * 0.515, s * 0.424, s * 0.585)
    path.cubicTo(s * 0.500, s * 0.610, s * 0.585, s * 0.610, s * 0.655, s * 0.596)
    path.lineTo(s * 0.655, s * 0.760)
    p.drawPath(path)
    floor = QPen(QColor(theme.ACCENT))
    floor.setWidthF(s * 0.030)
    floor.setCapStyle(Qt.RoundCap)
    p.setPen(floor)
    p.drawLine(QPointF(s * 0.150, s * 0.828), QPointF(s * 0.845, s * 0.828))

def brand_mark(size: int = 34) -> QPixmap:
    """品牌图标：超椭圆 + 对角渐变 + 坐姿侧影。

    注意：带 DPR 的 QPixmap 上 QPainter 已自动按 DPR 缩放，必须用逻辑坐标绘制。
    """
    dpr = 2
    pm = QPixmap(size * dpr, size * dpr)
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    grad = QLinearGradient(0, 0, size * 0.95, size)
    grad.setColorAt(0.0, QColor("#24405F"))
    grad.setColorAt(1.0, QColor("#101F33"))
    p.setPen(Qt.NoPen)
    p.setBrush(grad)
    p.drawPath(_squircle(size))
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(QColor(255, 255, 255, 46), max(1.0, size * 0.009)))
    p.drawPath(_squircle(size, inset=0.030))
    _draw_seated(p, size)
    p.end()
    return pm

def brand_icon(size: int = 64) -> QIcon:
    """应用/窗口图标（不声明 DPR，交给系统缩放）。"""
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    grad = QLinearGradient(0, 0, size * 0.95, size)
    grad.setColorAt(0.0, QColor("#24405F"))
    grad.setColorAt(1.0, QColor("#101F33"))
    p.setPen(Qt.NoPen)
    p.setBrush(grad)
    p.drawPath(_squircle(size))
    _draw_seated(p, size)
    p.end()
    return QIcon(pm)
