"""物体识别视图：视频帧 + 检测框叠加（QPainter 自绘）。"""
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontMetrics, QImage, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget

from desktop import theme
from desktop.widgets import icons

class ObjectView(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(420, 300)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self._image: QImage | None = None
        self._dets: list[dict] = []

    def set_frame(self, image: QImage | None, detections: list[dict]):
        self._image = image
        self._dets = detections or []
        self.update()

    def clear(self):
        self._image = None
        self._dets = []
        self.update()

    def _image_rect(self) -> QRectF:
        r = QRectF(self.rect())
        if self._image is None or self._image.isNull():
            return r
        iw, ih = self._image.width(), self._image.height()
        scale = min(r.width() / iw, r.height() / ih)
        w, h = iw * scale, ih * scale
        return QRectF(r.left() + (r.width() - w) / 2, r.top() + (r.height() - h) / 2, w, h)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        clip = QPainterPath()
        clip.addRoundedRect(rect, 12, 12)
        p.setClipPath(clip)
        p.fillRect(rect, QColor(theme.VIDEO_BG) if self._image is not None and not self._image.isNull() else QColor("#F1F4F8"))
        if self._image is None or self._image.isNull():
            self._paint_placeholder(p, rect)
            p.end()
            return
        target = self._image_rect()
        p.drawImage(target, self._image)

        font = QFont(theme.FONT_FAMILY)
        font.setFamilies([theme.FONT_FAMILY, "Segoe UI", theme.FONT_FALLBACK])
        font.setPixelSize(11)
        font.setWeight(QFont.DemiBold)
        p.setFont(font)
        fm = QFontMetrics(font)
        for d in self._dets:
            x, y, w, h = d["box"]
            box = QRectF(target.left() + x * target.width(), target.top() + y * target.height(),
                         w * target.width(), h * target.height())
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(QColor(46, 124, 246, 235), 2.0))
            p.drawRoundedRect(box, 4, 4)
            text = f"{d['label']} {int(round(d['score'] * 100))}%"
            tw = fm.horizontalAdvance(text) + 14
            th = 20.0
            tag = QRectF(box.left(), max(target.top() + 2, box.top() - th - 4), tw, th)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(17, 24, 39, 214))
            p.drawRoundedRect(tag, 5, 5)
            p.setPen(QColor("#F9FAFB"))
            p.drawText(tag, Qt.AlignCenter, text)
        p.end()

    def _paint_placeholder(self, p: QPainter, rect: QRectF):
        icon = icons.scan(theme.TEXT2).pixmap(34, 34)
        p.drawPixmap(int(rect.center().x() - 17), int(rect.center().y() - 52), icon)
        font = QFont(theme.FONT_FAMILY)
        font.setFamilies([theme.FONT_FAMILY, "Segoe UI", theme.FONT_FALLBACK])
        font.setPixelSize(13)
        p.setFont(font)
        p.setPen(QColor(theme.TEXT2))
        p.drawText(QRectF(rect.left(), rect.center().y() - 6, rect.width(), 24),
                   Qt.AlignHCenter | Qt.AlignTop, "还没有选中视频")
        font.setPixelSize(12)
        p.setFont(font)
        p.setPen(QColor(theme.TEXT3))
        p.drawText(QRectF(rect.left(), rect.center().y() + 20, rect.width(), 22),
                   Qt.AlignHCenter | Qt.AlignTop, "打开右侧的「打开视频」，挑一段本地文件试试")
