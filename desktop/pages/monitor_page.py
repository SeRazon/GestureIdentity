"""实时监测页（坐姿）：视频为视觉主体，操作用视频底部工具条承载。

信息层级：主数值（提醒次数）> 当前评分 > 单项指标 > 建议；技术细节不进入界面文案。
"""
import time

from PySide6.QtCore import QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QPainter
from PySide6.QtWidgets import (QHBoxLayout, QLabel, QProgressBar, QPushButton,
                               QScrollArea, QSizePolicy, QVBoxLayout, QWidget)

from desktop import theme
from desktop.settings import SETTINGS
from desktop.widgets.base import Card, SectionHeader, StatusDot, divider, muted
from desktop.widgets.camera_view import CameraView
from desktop.workers.vision_worker import VisionWorker

# (键, 展示名, 单位, 是否正常)
METRICS = [
    ("neck_tilt", "颈前倾", "°", lambda v: v <= 18.0),
    ("torso_lean", "躯干前倾", "°", lambda v: v <= 20.0),
    ("shoulder_drop", "高低肩", "", lambda v: v <= 0.09),
    ("head_forward", "头前移", "", lambda v: v <= 0.25),
    ("body_line", "坐姿直线（参考）", "°", lambda v: v >= 160.0),
    ("hip_line_dev", "骨盆偏移（参考）", "", lambda v: abs(v) <= 0.05),
]
DEG_KEYS = {"neck_tilt", "torso_lean", "body_line"}
EXPR_ORDER = [("happy", "开心"), ("sad", "低落"), ("angry", "烦躁"), ("surprised", "惊讶"), ("neutral", "平静")]

class EmotionStrip(QWidget):
    """一条情绪分布细带：中性灰为主，当前情绪用强调色标出。"""
    ORDER = ["happy", "sad", "angry", "surprised", "neutral"]

    def __init__(self, parent=None):
        super().__init__(parent)
        self._scores: dict = {}
        self._active = ""
        self.setFixedHeight(18)

    def set_data(self, scores: dict, active: str):
        self._scores = scores or {}
        self._active = active
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        track = QRectF(0, 5, self.width(), 7)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#EFF1F5"))
        p.drawRoundedRect(track, 3.5, 3.5)
        total = sum(float(self._scores.get(k, 0)) for k in self.ORDER)
        if total <= 0:
            p.end()
            return
        x = track.left()
        order = sorted(self.ORDER, key=lambda k: k != self._active)
        for key in order:
            v = float(self._scores.get(key, 0))
            w = track.width() * v / total
            if w < 1:
                continue
            p.setBrush(QColor(theme.ACCENT) if key == self._active else QColor("#C3CCDA"))
            p.drawRoundedRect(QRectF(x, track.top(), max(w - 1.5, 1.5), track.height()), 3, 3)
            x += w
        p.end()

class MetricRow(QWidget):
    def __init__(self, label: str, unit: str, parent=None):
        super().__init__(parent)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 6, 0, 6)
        lay.setSpacing(8)
        self.dot = QLabel()
        self.dot.setFixedSize(6, 6)
        self.name = QLabel(label)
        self.name.setStyleSheet(f"color:{theme.TEXT2}; font-size:12.5px;")
        self.value = QLabel("—")
        self.value.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.value.setStyleSheet(f"color:{theme.TEXT}; font-size:15px; font-weight:600;")
        self.unit = QLabel(unit)
        self.unit.setStyleSheet(f"color:{theme.TEXT3}; font-size:11px;")
        self.unit.setFixedWidth(12)
        lay.addWidget(self.dot)
        lay.addWidget(self.name)
        lay.addStretch(1)
        lay.addWidget(self.value)
        lay.addWidget(self.unit)
        self._set_dot(None)

    def _set_dot(self, ok: bool | None):
        if ok is None:
            color = "#D5DAE2"
        else:
            color = theme.SUCCESS if ok else theme.WARN
        self.dot.setStyleSheet(f"background:{color}; border-radius:3px;")

    def set_metric(self, text: str, ok: bool | None):
        if self.value.text() != text:
            self.value.setText(text)
        self._set_dot(ok)

class MonitorPage(QWidget):
    notify = Signal(str, str)
    stopped = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._worker: VisionWorker | None = None
        self._session_active = False
        self._ready = False
        self._session_start = 0.0
        self._last_fps_ts = 0.0
        self._metrics: dict[str, MetricRow] = {}
        self._tips: list[tuple[QWidget, QLabel]] = []
        self._feedback_sig = None
        self._view = "none"
        self._people = 0
        self._fps = None
        self._duration_timer = QTimer(self)
        self._duration_timer.setInterval(1000)
        self._duration_timer.timeout.connect(self._tick_duration)
        self._build()
        SETTINGS.changed.connect(self._on_setting_changed)
        self._apply_display_settings()

    # ---------- 布局 ----------
    def _build(self):
        root = QHBoxLayout(self)
        root.setContentsMargins(24, 16, 24, 20)
        root.setSpacing(18)

        video_card = Card(padding=(10, 10, 10, 6))
        video_card.body().setSpacing(6)
        self.camera = CameraView()
        video_card.add(self.camera, 1)

        bar = QHBoxLayout()
        bar.setContentsMargins(6, 4, 4, 6)
        bar.setSpacing(10)
        self.status = StatusDot("摄像头未开启", "muted")
        bar.addWidget(self.status)
        bar.addStretch(1)
        self.cam_btn = QPushButton("开启摄像头")
        self.cam_btn.setProperty("class", "secondary")
        self.cam_btn.setCursor(Qt.PointingHandCursor)
        self.cam_btn.clicked.connect(self._toggle_camera)
        bar.addWidget(self.cam_btn)
        self.record_btn = QPushButton("开始记录")
        self.record_btn.setProperty("class", "primary")
        self.record_btn.setCursor(Qt.PointingHandCursor)
        self.record_btn.setEnabled(False)
        self.record_btn.clicked.connect(self._toggle_session)
        bar.addWidget(self.record_btn)
        video_card.body().addLayout(bar)
        root.addWidget(video_card, 1)

        right = QWidget()
        right.setObjectName("ScrollHost")
        col = QVBoxLayout(right)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(8)
        col.addWidget(self._build_record_card())
        col.addWidget(self._build_metrics_card())
        col.addWidget(self._build_expression_card())
        col.addWidget(self._build_tips_card())
        col.addStretch(1)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setWidget(right)
        scroll.setMinimumWidth(264)
        scroll.setMaximumWidth(340)
        scroll.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Expanding)
        root.addWidget(scroll)

    def _build_record_card(self) -> Card:
        card = Card(padding=(16, 12, 16, 10))
        card.body().setSpacing(10)
        head = QHBoxLayout()
        title = QLabel("本次记录")
        title.setProperty("class", "section")
        head.addWidget(title)
        head.addStretch(1)
        self.state_lb = muted("未开始")
        head.addWidget(self.state_lb)
        card.body().addLayout(head)

        num = QHBoxLayout()
        num.setSpacing(6)
        self.count_lb = QLabel("0")
        self.count_lb.setStyleSheet(f"font-size:34px; font-weight:600; color:{theme.TEXT};")
        nm = QLabel("次提醒")
        nm.setStyleSheet(f"color:{theme.TEXT3}; font-size:12px;")
        num.addWidget(self.count_lb, 0, Qt.AlignBottom)
        num.addWidget(nm, 0, Qt.AlignBottom)
        num.addStretch(1)
        card.body().addLayout(num)

        score_row = QHBoxLayout()
        score_row.setSpacing(8)
        score_label = muted("当前评分")
        score_label.setToolTip("根据当前帧的有效指标计算；上半身模式只使用颈肩指标")
        score_row.addWidget(score_label)
        self.score_bar = QProgressBar()
        self.score_bar.setRange(0, 100)
        self.score_bar.setTextVisible(False)
        self.score_bar.setFixedHeight(6)
        self.score_bar.setProperty("class", "score")
        score_row.addWidget(self.score_bar, 1)
        self.score_val = QLabel("—")
        self.score_val.setStyleSheet(f"color:{theme.TEXT2}; font-size:12px; font-weight:600;")
        self.score_val.setFixedWidth(34)
        self.score_val.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        score_row.addWidget(self.score_val)
        card.body().addLayout(score_row)

        foot = QHBoxLayout()
        self.dur_lb = muted("时长 00:00")
        self.rate_lb = muted("标准率 —")
        self.rate_lb.setToolTip("本次记录中无异常有效帧占全部有效帧的比例；无人或无法判断时不计入")
        foot.addWidget(self.dur_lb)
        foot.addStretch(1)
        foot.addWidget(self.rate_lb)
        card.body().addLayout(foot)
        return card

    def _build_metrics_card(self) -> Card:
        card = Card(padding=(16, 14, 16, 8))
        card.body().setSpacing(0)
        card.add(SectionHeader("身体指标", muted("实时")))
        for i, (key, label, unit, _) in enumerate(METRICS):
            row = MetricRow(label, unit)
            self._metrics[key] = row
            card.add(row)
            if i < len(METRICS) - 1:
                card.add(divider())
        return card

    def _build_expression_card(self) -> Card:
        card = Card(padding=(16, 12, 16, 8))
        card.body().setSpacing(8)
        self.expr_toggle = QPushButton("展开" if not SETTINGS.get_bool("enable_expression") else "收起")
        self.expr_toggle.setProperty("class", "link")
        self.expr_toggle.clicked.connect(self._toggle_expression_card)
        card.add(SectionHeader("面部表情 · 辅助", self.expr_toggle))
        self.expr_content = QWidget()
        content = QVBoxLayout(self.expr_content)
        content.setContentsMargins(0, 0, 0, 0)
        content.setSpacing(8)
        top = QHBoxLayout()
        self.expr_text = QLabel("未检测到")
        self.expr_text.setStyleSheet(f"color:{theme.TEXT2}; font-size:15px; font-weight:600;")
        self.expr_conf = muted("")
        top.addWidget(self.expr_text)
        top.addStretch(1)
        top.addWidget(self.expr_conf)
        content.addLayout(top)
        self.expr_bars = EmotionStrip()
        content.addWidget(self.expr_bars)
        card.add(self.expr_content)
        self.expr_content.setVisible(SETTINGS.get_bool("enable_expression"))
        return card

    def _toggle_expression_card(self):
        visible = not self.expr_content.isVisible()
        self.expr_content.setVisible(visible)
        self.expr_toggle.setText("收起" if visible else "展开")

    def _build_tips_card(self) -> Card:
        card = Card(padding=(16, 12, 16, 10))
        card.body().setSpacing(8)
        card.add(SectionHeader("小建议"))
        empty = QHBoxLayout()
        dot = QLabel()
        dot.setFixedSize(6, 6)
        dot.setStyleSheet(f"background:{theme.SUCCESS}; border-radius:3px;")
        self.tip_dot = dot
        lb = QLabel("开启摄像头后，这里会显示坐姿建议")
        self.tip_empty_lb = lb
        lb.setWordWrap(True)
        lb.setStyleSheet(f"color:{theme.TEXT2}; font-size:12.5px;")
        empty.addWidget(dot, 0, Qt.AlignTop)
        empty.addWidget(lb, 1)
        self.tip_empty_wrap = QWidget()
        self.tip_empty_wrap.setLayout(empty)
        card.add(self.tip_empty_wrap)

        for _ in range(2):
            row = QWidget()
            lay = QHBoxLayout(row)
            lay.setContentsMargins(0, 4, 0, 4)
            lay.setSpacing(8)
            dot = QLabel()
            dot.setFixedSize(6, 6)
            dot.setStyleSheet(f"background:{theme.WARN}; border-radius:3px;")
            text = QLabel("")
            text.setWordWrap(True)
            text.setStyleSheet(f"color:{theme.TEXT2}; font-size:12.5px;")
            lay.addWidget(dot, 0, Qt.AlignTop)
            lay.addWidget(text, 1)
            row.hide()
            card.add(row)
            self._tips.append((row, text))
        return card

    # ---------- 设置联动 ----------
    def _apply_display_settings(self):
        self.camera.set_display_flags(
            skeleton=SETTINGS.get_bool("show_skeleton"),
            angles=SETTINGS.get_bool("show_angles"),
            errors=SETTINGS.get_bool("show_errors"),
        )

    def _apply_status(self):
        """状态栏优先级：画面不全 > 多人 > 记录中/识别中 > 请正对镜头。"""
        if self._worker is None:
            self.status.set_status("摄像头未开启", "muted")
            return
        if not self._ready:
            self.status.set_status("正在打开摄像头", "warn")
            return
        fps = f" · {self._fps} 帧/秒" if self._fps else ""
        if self._view == "upper":
            self.status.set_status("上半身模式：只判断颈肩", "warn")
        elif self._people > 1:
            self.status.set_status(f"{self._people} 人同框，保持当前目标", "warn")
        elif self._view == "none":
            self.status.set_status("未检测到有效人体", "warn")
        elif self._session_active:
            self.status.set_status(f"记录中{fps}", "info")
        elif self._view == "ok":
            self.status.set_status(f"识别中{fps}", "ok")
        else:
            self.status.set_status("请正对镜头", "warn")

    def _on_setting_changed(self, key: str):
        if key.startswith("show_"):
            self._apply_display_settings()
        if key == "enable_expression":
            self.expr_content.setVisible(SETTINGS.get_bool("enable_expression"))
            self.expr_toggle.setText("收起" if SETTINGS.get_bool("enable_expression") else "展开")
        if key in ("camera_index", "enable_expression", "posture_sensitivity", "reminder_sec") and self._worker is not None:
            self.notify.emit("重新开启摄像头后生效", "info")

    # ---------- 摄像头 / 记录 ----------
    def _toggle_camera(self):
        if self._worker is not None:
            self._stop_camera()
            return
        self.cam_btn.setEnabled(False)
        self.cam_btn.setText("正在启动…")
        self.status.set_status("正在打开摄像头", "warn")
        self._ready = False
        self._worker = VisionWorker(
            camera_index=SETTINGS.get_int("camera_index"),
            enable_expression=SETTINGS.get_bool("enable_expression"),
            sensitivity=SETTINGS.get("posture_sensitivity"),
            reminder_sec=SETTINGS.get_int("reminder_sec"),
        )
        self._worker.payload.connect(self._on_payload)
        self._worker.session_started.connect(self._on_session_started)
        self._worker.session_ended.connect(self._on_session_ended)
        self._worker.failed.connect(self._on_failed)
        self._worker.finished.connect(self._on_worker_finished)
        self._worker.start()

    def _stop_camera(self):
        """请求停止，保留对象直到工作线程释放资源并发出 finished。"""
        if self._worker is None:
            return
        self.cam_btn.setEnabled(False)
        self.cam_btn.setText("正在关闭…")
        self.record_btn.setEnabled(False)
        self._worker.stop()

    def _on_worker_finished(self):
        worker = self._worker
        self._worker = None
        if worker is not None:
            worker.deleteLater()
        self._ready = False
        self.camera.clear()
        self._duration_timer.stop()
        self._reset_ui()
        self.cam_btn.setText("开启摄像头")
        self.cam_btn.setEnabled(True)
        self.status.set_status("摄像头未开启", "muted")
        self.stopped.emit()

    def _reset_ui(self):
        self._session_active = False
        self.record_btn.setText("开始记录")
        self.record_btn.setProperty("class", "primary")
        self.record_btn.setEnabled(False)
        self.record_btn.style().unpolish(self.record_btn)
        self.record_btn.style().polish(self.record_btn)
        self.state_lb.setText("未开始")
        self.count_lb.setText("0")
        self.score_bar.setValue(0)
        self.score_val.setText("—")
        self.dur_lb.setText("时长 00:00")
        self.rate_lb.setText("标准率 —")
        for row in self._metrics.values():
            row.set_metric("—", None)
        self.expr_text.setText("未检测到")
        self.expr_conf.clear()
        self.expr_bars.set_data({}, "")
        self._render_tips([])

    def _toggle_session(self):
        if not self._ready or self._worker is None:
            self.notify.emit("先开启摄像头", "warn")
            return
        if self._session_active:
            self._worker.request_end_session()
            self.record_btn.setEnabled(False)
            self.record_btn.setText("正在保存…")
        else:
            self._worker.request_start_session()
            self.record_btn.setEnabled(False)
            self.record_btn.setText("正在开始…")

    def _on_session_started(self, _info: dict):
        self._session_active = True
        self._session_start = time.time()
        self.state_lb.setText("记录中")
        self.count_lb.setText("0")
        self.rate_lb.setText("标准率 —")
        self.record_btn.setEnabled(True)
        self.record_btn.setText("结束记录")
        self.record_btn.setProperty("class", "dangerSoft")
        self.record_btn.style().unpolish(self.record_btn)
        self.record_btn.style().polish(self.record_btn)
        self._apply_status()
        self.cam_btn.setEnabled(False)
        self.cam_btn.setToolTip("结束后才能关闭摄像头")
        self._duration_timer.start()
        self._tick_duration()

    def _on_session_ended(self, summary: dict):
        self._session_active = False
        self._duration_timer.stop()
        self.state_lb.setText("已结束")
        self.record_btn.setText("开始记录")
        self.record_btn.setProperty("class", "primary")
        self.record_btn.setEnabled(self._ready)
        self.record_btn.style().unpolish(self.record_btn)
        self.record_btn.style().polish(self.record_btn)
        self._apply_status()
        n = summary.get("reps", 0)
        frames = int(summary.get("frames") or 0)
        rate = round((summary.get("std_rate") or 0) * 100)
        duration = int(summary.get("duration_sec") or 0)
        self.count_lb.setText(str(n))
        self.rate_lb.setText(f"标准率 {rate}%" if frames else "标准率 —")
        self.dur_lb.setText(f"时长 {duration // 60:02d}:{duration % 60:02d}")
        self.notify.emit(f"本次记录已保存 · {n} 次提醒 · " + (f"标准率 {rate}%" if frames else "无有效人体画面"), "success")

    def _on_failed(self, msg: str):
        self.notify.emit(msg, "danger")
        self.status.set_status("摄像头不可用", "danger")
        self._stop_camera()

    def _tick_duration(self):
        sec = int(time.time() - self._session_start)
        self.dur_lb.setText(f"时长 {sec // 60:02d}:{sec % 60:02d}")

    # ---------- 数据渲染 ----------
    def _on_payload(self, p: dict):
        self.camera.set_payload(p)
        if not self._ready:
            self._ready = True
            self.cam_btn.setEnabled(True)
            self.cam_btn.setText("关闭摄像头")
            self.record_btn.setEnabled(True)
            self._apply_status()
        self._view = p.get("view") or ("ok" if p.get("detected") else "none")
        self._people = int(p.get("people") or 0)
        now = time.time()
        if now - self._last_fps_ts > 1.0 and p.get("fps"):
            self._last_fps_ts = now
            self._fps = int(p["fps"])
        self._apply_status()

        if self._session_active:
            self.count_lb.setText(str(int(p.get("count") or 0)))
            stats = p.get("stats") or {}
            rate = stats.get("std_rate")
            frames = int(stats.get("frames") or 0)
            self.rate_lb.setText(f"标准率 {round(rate * 100)}%" if rate is not None and frames else "标准率 —")

        score = p.get("form_score")
        if score is None:
            self.score_val.setText("—")
            self.score_bar.setValue(0)
        else:
            val = int(round(score * 100))
            self.score_bar.setValue(val)
            self.score_val.setText(f"{val}%")

        angles = p.get("angles") or {}
        thresholds = p.get("thresholds") or {}
        for key, _, _, ok_fn in METRICS:
            v = angles.get(key)
            if v is None:
                self._metrics[key].set_metric("—", None)
            elif key in DEG_KEYS:
                ok = v <= thresholds[key] if key in thresholds else ok_fn(v)
                self._metrics[key].set_metric(f"{v:.1f}", ok)
            else:
                ok = v <= thresholds[key] if key in thresholds else ok_fn(v)
                self._metrics[key].set_metric(f"{v:.2f}", ok)

        expr = p.get("expression")
        if expr:
            self.expr_text.setText(expr.get("text", "—"))
            self.expr_conf.setText(f"{round((expr.get('score') or 0) * 100)}%")
            self.expr_bars.set_data(expr.get("scores") or {}, expr.get("label", ""))
        else:
            enabled = SETTINGS.get_bool("enable_expression")
            self.expr_text.setText("未检测到")
            self.expr_conf.setText("人脸入镜后自动识别" if enabled else "已在设置中关闭")
            self.expr_bars.set_data({}, "")

        self._render_tips(p.get("errors") or [])
        for ev in p.get("events") or []:
            self.notify.emit(ev.get("text", ""), "warn")

    def _render_tips(self, errors: list):
        sig = (self._view, self._worker is not None, tuple(e.get("text") for e in errors))
        if sig == self._feedback_sig:
            return
        self._feedback_sig = sig
        if not errors:
            self.tip_empty_wrap.show()
            partial = self._view == "upper"
            if self._worker is None:
                self.tip_empty_lb.setText("开启摄像头后，这里会显示坐姿建议")
            elif self._view == "none":
                self.tip_empty_lb.setText("未检测到有效人体，请让面部和双肩清楚进入画面")
            else:
                self.tip_empty_lb.setText("只看到上半身：颈肩可以判断，想评估躯干请退后露出髋部" if partial
                                          else "坐姿保持得不错，继续保持")
            dot_color = theme.TEXT3 if self._worker is None else (theme.WARN if partial or self._view == "none" else theme.SUCCESS)
            self.tip_dot.setStyleSheet(f"background:{dot_color}; border-radius:3px;")
            for row, _ in self._tips:
                row.hide()
            return
        self.tip_empty_wrap.hide()
        for i, (row, text) in enumerate(self._tips):
            if i < len(errors):
                text.setText(errors[i].get("text", ""))
                row.show()
            else:
                row.hide()

    # ---------- 生命周期 ----------
    def on_hide(self):
        """切页不停止监测，记录会在后台继续。"""

    def has_active_work(self) -> bool:
        return self._worker is not None

    def shutdown(self):
        if self._worker is not None:
            self._stop_camera()
        else:
            QTimer.singleShot(0, self.stopped.emit)
