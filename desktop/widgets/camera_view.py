"""摄像头视图：绘制视频帧 + 骨架叠加 + 状态浮层（全自绘，无 Web 依赖）。"""
from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import (QColor, QFont, QFontMetrics, QImage, QPainter,
                           QPainterPath, QPen)
from PySide6.QtWidgets import QSizePolicy, QWidget

from desktop import theme
from desktop.widgets import icons

CONNECTIONS = [
    (0, 7), (0, 8), (7, 9), (8, 10),
    (11, 12), (11, 13), (13, 15), (12, 14), (14, 16),
    (11, 23), (12, 24), (23, 24),
    (23, 25), (25, 27), (24, 26), (26, 28),
]
IDX = {"nose": 0, "earL": 7, "earR": 8, "shL": 11, "shR": 12, "elL": 13, "elR": 14,
       "wrL": 15, "wrR": 16, "hipL": 23, "hipR": 24, "kneeL": 25, "kneeR": 26, "ankL": 27, "ankR": 28}
ANGLE_ANCHOR = {"knee_l": "kneeL", "knee_r": "kneeR", "hip_l": "hipL", "hip_r": "hipR",
                "elbow_l": "elL", "elbow_r": "elR", "arm_torso_l": "elL", "arm_torso_r": "elR",
                "torso_lean": "hipL", "body_line": "hipR", "neck_tilt": "earL",
                "knee_dev_l": "kneeL", "knee_dev_r": "kneeR", "shoulder_drop": "shL",
                "head_forward": "nose", "hip_line_dev": "hipR"}
MODE_ANGLES = {"posture": ["neck_tilt", "torso_lean", "head_forward"]}
# 标签布局：side=left/right，dy=相对锚点的纵向偏移，避免多个标签在头部重叠
ANGLE_LAYOUT = {"neck_tilt": ("left", -34), "head_forward": ("right", -4), "torso_lean": ("right", 14)}
ANGLE_LABEL = {"knee_l": "左膝", "knee_r": "右膝", "hip_l": "左髋", "hip_r": "右髋",
               "elbow_l": "左肘", "elbow_r": "右肘", "torso_lean": "躯干", "body_line": "直线",
               "neck_tilt": "颈", "shoulder_drop": "肩", "head_forward": "头前移", "hip_line_dev": "髋偏移"}
DEG_KEYS = {"knee_l", "knee_r", "hip_l", "hip_r", "elbow_l", "elbow_r", "torso_lean", "body_line", "neck_tilt"}
ERROR_POINTS = {"knee_valgus": ["kneeL", "kneeR"], "depth_low": ["hipL", "hipR"],
                "torso_forward": ["shL", "shR"], "hip_sag": ["hipL", "hipR"],
                "hip_pike": ["hipL", "hipR"], "elbow_depth": ["elL", "elR"],
                "head_forward": ["nose", "earL", "earR"], "slouch": ["shL", "shR"],
                "shoulder_drop": ["shL", "shR"], "bad_posture_hold": ["shL", "shR", "nose"]}
MODE_TEXT = {"posture": "坐姿"}
STAGE_TEXT = {"up": "伸展", "down": "屈曲", "transition": "过渡", "hold": "监测"}

class CameraView(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(420, 300)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self._image: QImage | None = None
        self._state: dict = {}
        self._pulse = 0.0
        self.show_skeleton = True
        self.show_angles = True
        self.show_errors = True
        self._timer = QTimer(self)
        self._timer.setInterval(55)
        self._timer.timeout.connect(self._tick)

    def set_display_flags(self, skeleton: bool | None = None, angles: bool | None = None, errors: bool | None = None):
        if skeleton is not None:
            self.show_skeleton = skeleton
        if angles is not None:
            self.show_angles = angles
        if errors is not None:
            self.show_errors = errors
        self.update()

    def set_payload(self, payload: dict):
        self._image = payload.get("image")
        self._state = payload
        if payload.get("errors"):
            if not self._timer.isActive():
                self._timer.start()
        elif self._timer.isActive():
            self._timer.stop()
        self.update()

    def clear(self):
        self._image = None
        self._state = {}
        self._timer.stop()
        self.update()

    def _tick(self):
        self._pulse = (self._pulse + 0.16) % 6.283
        self.update()

    # ---------- 绘制 ----------
    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        clip = QPainterPath()
        clip.addRoundedRect(rect, 12, 12)
        p.setClipPath(clip)
        p.fillRect(rect, QColor(theme.VIDEO_BG))

        target = self._image_rect()
        if self._image is None or self._image.isNull():
            self._paint_placeholder(p, rect)
            p.end()
            return

        p.drawImage(target, self._image.mirrored(True, False))
        lm = self._state.get("landmarks")
        if lm and len(lm) >= 33:
            if self.show_skeleton:
                self._paint_skeleton(p, target, lm)
            if self.show_angles:
                self._paint_angle_labels(p, target, lm)
        self._paint_overlay(p, target)
        p.end()

    def _image_rect(self) -> QRectF:
        r = QRectF(self.rect())
        if self._image is None or self._image.isNull():
            return r
        iw, ih = self._image.width(), self._image.height()
        scale = min(r.width() / iw, r.height() / ih)
        w, h = iw * scale, ih * scale
        return QRectF(r.left() + (r.width() - w) / 2, r.top() + (r.height() - h) / 2, w, h)

    def _pt(self, target: QRectF, lm_item: dict) -> QPointF:
        x = 1.0 - float(lm_item.get("x", 0.5))          # 镜像显示
        y = float(lm_item.get("y", 0.5))
        return QPointF(target.left() + x * target.width(), target.top() + y * target.height())

    def _paint_skeleton(self, p: QPainter, target: QRectF, lm):
        pen = QPen(QColor(46, 124, 246, 225))
        pen.setWidthF(3.0)
        pen.setCapStyle(Qt.RoundCap)
        p.setPen(pen)
        for a, b in CONNECTIONS:
            if a >= len(lm) or b >= len(lm):
                continue
            pa, pb = lm[a], lm[b]
            pa_visible = float(pa["v"]) if pa.get("v") is not None else 1.0
            pb_visible = float(pb["v"]) if pb.get("v") is not None else 1.0
            if pa_visible < 0.3 or pb_visible < 0.3:
                continue
            p.drawLine(self._pt(target, pa), self._pt(target, pb))

        for item in lm:
            visibility = float(item["v"]) if item.get("v") is not None else 1.0
            if visibility < 0.3:
                continue
            c = self._pt(target, item)
            p.setPen(QPen(QColor(46, 124, 246, 235), 1.6))
            p.setBrush(QColor(255, 255, 255, 242))
            p.drawEllipse(c, 3.6, 3.6)

        # 错误高亮：呼吸圆环（受"错误关节高亮"开关控制）
        keys = set()
        if self.show_errors:
            for e in self._state.get("errors") or []:
                keys.update(ERROR_POINTS.get(e.get("code"), []))
        if keys:
            alpha = int(140 + 100 * abs(__import__("math").sin(self._pulse)))
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(QColor(240, 68, 56, alpha), 2.2))
            for k in keys:
                c = self._pt(target, lm[IDX[k]])
                p.drawEllipse(c, 13, 13)

    def _paint_angle_labels(self, p: QPainter, target: QRectF, lm):
        angles = self._state.get("angles")
        mode = self._state.get("mode", "squat")
        if not angles:
            return
        font = QFont(theme.FONT_FAMILY)
        font.setFamilies([theme.FONT_FAMILY, "Segoe UI", theme.FONT_FALLBACK])
        font.setPixelSize(11)
        font.setWeight(QFont.DemiBold)
        p.setFont(font)
        fm = QFontMetrics(font)
        for name in MODE_ANGLES.get(mode, []):
            v = angles.get(name)
            if v is None:
                continue
            anchor = lm[IDX[ANGLE_ANCHOR[name]]]
            c = self._pt(target, anchor)
            val = f"{v:.0f}°" if name in DEG_KEYS else f"{v:.2f}"
            text = f"{ANGLE_LABEL.get(name, name)} {val}"
            w = fm.horizontalAdvance(text) + 14
            side, dy = ANGLE_LAYOUT.get(name, ("right", -26))
            x = c.x() + 12 if side == "right" else c.x() - 12 - w
            box = QRectF(x, c.y() + dy, w, 20)
            # 贴边回弹，避免超出画面
            if box.right() > target.right() - 6:
                box.moveLeft(target.right() - 6 - w)
            if box.left() < target.left() + 6:
                box.moveLeft(target.left() + 6)
            if box.top() < target.top() + 6:
                box.moveTop(target.top() + 6)
            if box.bottom() > target.bottom() - 6:
                box.moveTop(target.bottom() - 6 - box.height())
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(255, 255, 255, 238))
            p.drawRoundedRect(box, 6, 6)
            p.setPen(QColor(42, 51, 66))
            p.drawText(box, Qt.AlignCenter, text)

    def _chip(self, p: QPainter, x: float, y: float, text: str,
              dot: QColor | None = None, bg=(13, 18, 26, 150)) -> float:
        font = QFont(theme.FONT_FAMILY)
        font.setFamilies([theme.FONT_FAMILY, "Segoe UI", theme.FONT_FALLBACK])
        font.setPixelSize(11)
        font.setWeight(QFont.DemiBold)
        p.setFont(font)
        fm = QFontMetrics(font)
        w = fm.horizontalAdvance(text) + (30 if dot else 18)
        h = 24
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(*bg))
        p.drawRoundedRect(QRectF(x, y, w, h), 12, 12)
        if dot:
            p.setBrush(dot)
            p.drawEllipse(QPointF(x + 11, y + h / 2), 3.2, 3.2)
        p.setPen(QColor(255, 255, 255, 235))
        p.drawText(QRectF(x + (22 if dot else 9), y, w - (24 if dot else 12), h), Qt.AlignVCenter, text)
        return w

    def _paint_overlay(self, p: QPainter, target: QRectF):
        st = self._state
        x, y = target.left() + 12, target.top() + 12
        detected = st.get("detected")
        view = st.get("view") or ("ok" if detected else "none")
        people = int(st.get("people") or 0)
        amber = QColor(193, 120, 27)
        if view == "upper":
            x += self._chip(p, x, y, "上半身模式", dot=amber) + 8
        elif people > 1:
            x += self._chip(p, x, y, f"{people} 人同框", dot=amber) + 8
        else:
            dot = QColor(29, 154, 108) if detected else amber
            label = "未检测到有效人体" if view == "none" else ("画面正常" if detected else "请正对镜头")
            x += self._chip(p, x, y, label, dot=dot) + 8
        if st.get("session_active"):
            x += self._chip(p, x, y, "记录中", dot=QColor(43, 99, 217)) + 8

        # 右侧状态：只保留帧率，延迟属于调试信息
        errors = st.get("errors") or []
        if errors:
            font = QFont(theme.FONT_FAMILY)
            font.setFamilies([theme.FONT_FAMILY, "Segoe UI", theme.FONT_FALLBACK])
            font.setPixelSize(12)
            p.setFont(font)
            fm = QFontMetrics(font)
            text = errors[0].get("text", "")
            if len(errors) > 1:
                text += f"，还有 {len(errors) - 1} 条建议"
            h = fm.height() + 18
            box = QRectF(target.left() + 12, target.bottom() - h - 12, target.width() - 24, h)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(23, 27, 35, 226))
            p.drawRoundedRect(box, 9, 9)
            p.setBrush(QColor(200, 68, 60))
            p.drawRoundedRect(QRectF(box.left(), box.top() + 7, 3.5, box.height() - 14), 2, 2)
            p.setPen(QColor(244, 246, 249))
            p.drawText(QRectF(box.left() + 14, box.top(), box.width() - 26, box.height()),
                       Qt.AlignVCenter, text)

    def _paint_placeholder(self, p: QPainter, rect: QRectF):
        icon = icons.camera("#6B7586").pixmap(30, 30)
        p.drawPixmap(int(rect.center().x() - 15), int(rect.center().y() - 52), icon)
        font = QFont(theme.FONT_FAMILY)
        font.setFamilies([theme.FONT_FAMILY, "Segoe UI", theme.FONT_FALLBACK])
        font.setPixelSize(13)
        p.setFont(font)
        p.setPen(QColor("#A7AFBC"))
        p.drawText(QRectF(rect.left(), rect.center().y() - 4, rect.width(), 24),
                   Qt.AlignHCenter | Qt.AlignTop, "摄像头还没打开")
        font.setPixelSize(12)
        p.setFont(font)
        p.setPen(QColor("#6B7586"))
        p.drawText(QRectF(rect.left(), rect.center().y() + 22, rect.width(), 22),
                   Qt.AlignHCenter | Qt.AlignTop, "打开后，坐正让面部和上半身进入画面就好")
