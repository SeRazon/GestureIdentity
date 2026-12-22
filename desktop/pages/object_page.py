"""物体识别页：导入本地视频，逐帧检测并展示物体框与类别。"""
from PySide6.QtCore import QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter
from PySide6.QtWidgets import (QFileDialog, QHBoxLayout, QLabel, QPushButton,
                               QScrollArea, QSizePolicy, QSlider, QVBoxLayout,
                               QWidget)

from desktop import theme
from desktop.widgets.base import Card, SectionHeader, divider, muted
from desktop.widgets.object_view import ObjectView
from desktop.workers.object_worker import ObjectWorker

class DetectionRow(QWidget):
    """一行检测结果：类别 + 置信度条 + 百分比。"""
    def __init__(self, parent=None):
        super().__init__(parent)
        self._label = ""
        self._score = 0.0
        self.setFixedHeight(26)

    def set_data(self, label: str, score: float):
        self._label = label
        self._score = score
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        font = QFont(theme.FONT_FAMILY)
        font.setFamilies([theme.FONT_FAMILY, "Segoe UI", theme.FONT_FALLBACK])
        font.setPixelSize(12)
        p.setFont(font)
        fm = QFontMetrics(font)
        label_w = 78.0
        val_w = 40.0
        p.setPen(QColor(theme.TEXT2))
        p.drawText(QRectF(0, 0, label_w, self.height()), Qt.AlignVCenter,
                   fm.elidedText(self._label, Qt.ElideRight, int(label_w) - 4))
        track = QRectF(label_w + 6, self.height() / 2 - 3, self.width() - label_w - val_w - 12, 6)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(theme.BORDER_SOFT))
        p.drawRoundedRect(track, 3, 3)
        p.setBrush(QColor(theme.ACCENT))
        p.drawRoundedRect(QRectF(track.left(), track.top(), max(4.0, track.width() * self._score), track.height()), 3, 3)
        p.setPen(QColor(theme.TEXT3))
        p.drawText(QRectF(self.width() - val_w, 0, val_w, self.height()),
                   Qt.AlignVCenter | Qt.AlignRight, f"{int(round(self._score * 100))}%")
        p.end()

class ObjectPage(QWidget):
    notify = Signal(str, str)
    stopped = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._worker: ObjectWorker | None = None
        self._path = ""
        self._total = 0
        self._fps = 25.0
        self._paused = True
        self._finished = False
        self._det_frames = 0
        self._pending_path: str | None = None
        self._cancelled = False
        self.setAcceptDrops(True)
        self._build()

    def _build(self):
        root = QHBoxLayout(self)
        root.setContentsMargins(24, 18, 24, 20)
        root.setSpacing(16)

        left = Card(padding=(14, 14, 14, 12))
        left.body().setSpacing(10)
        self.view = ObjectView()
        left.add(self.view, 1)
        foot = QHBoxLayout()
        foot.setSpacing(8)
        self.file_lb = muted("未选择视频")
        self.file_lb.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        foot.addWidget(self.file_lb, 1)
        self.state_lb = muted("等待导入")
        foot.addWidget(self.state_lb)
        left.body().addLayout(foot)
        root.addWidget(left, 1)

        host = QWidget()
        host.setObjectName("ScrollHost")
        col = QVBoxLayout(host)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(14)
        col.addWidget(self._build_source_card())
        col.addWidget(self._build_result_card())
        col.addWidget(self._build_tip_card())
        col.addStretch(1)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setWidget(host)
        scroll.setMinimumWidth(264)
        scroll.setMaximumWidth(360)
        root.addWidget(scroll)

    def _build_source_card(self) -> Card:
        card = Card()
        card.body().setSpacing(10)
        card.add(SectionHeader("视频"))
        self.open_btn = QPushButton("打开视频")
        self.open_btn.setProperty("class", "primary")
        self.open_btn.setCursor(Qt.PointingHandCursor)
        self.open_btn.clicked.connect(self._choose_file)
        actions = QHBoxLayout()
        actions.setSpacing(8)
        actions.addWidget(self.open_btn, 0, Qt.AlignLeft)
        self.cancel_btn = QPushButton("取消")
        self.cancel_btn.setProperty("class", "quiet")
        self.cancel_btn.setEnabled(False)
        self.cancel_btn.clicked.connect(self._cancel)
        actions.addWidget(self.cancel_btn)
        actions.addStretch(1)
        card.body().addLayout(actions)

        ctrl = QHBoxLayout()
        ctrl.setSpacing(8)
        self.play_btn = QPushButton("播放")
        self.play_btn.setProperty("class", "secondary")
        self.play_btn.setEnabled(False)
        self.play_btn.setCursor(Qt.PointingHandCursor)
        self.play_btn.clicked.connect(self._toggle_play)
        ctrl.addWidget(self.play_btn)
        self.time_lb = muted("00:00 / 00:00")
        self.time_lb.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        ctrl.addWidget(self.time_lb, 1)
        card.body().addLayout(ctrl)

        self.slider = QSlider(Qt.Horizontal)
        self.slider.setRange(0, 0)
        self.slider.setEnabled(False)
        # 拖动手柄、点击凹槽、键盘和无障碍设置都统一触发目标帧读取。
        self.slider.valueChanged.connect(self._on_seek)
        card.add(self.slider)
        card.add(divider())
        self.meta_lb = muted("支持 mp4、avi、mov、mkv")
        card.add(self.meta_lb)
        return card

    def _build_result_card(self) -> Card:
        card = Card()
        card.body().setSpacing(8)
        self.count_lb = muted("0 个物品")
        card.add(SectionHeader("识别结果", self.count_lb))
        self.rows: list[DetectionRow] = []
        for _ in range(6):
            row = DetectionRow()
            row.hide()
            card.add(row)
            self.rows.append(row)
        self.empty_lb = muted("打开一段视频开始识别")
        card.add(self.empty_lb)
        card.add(divider())
        self.stat_lb = muted("")
        card.add(self.stat_lb)
        return card

    def _build_tip_card(self) -> Card:
        card = Card()
        card.body().setSpacing(6)
        card.add(SectionHeader("小提示"))
        tip = muted("能认出日常常见的物品，例如人、杯子、椅子、手机、书。\n"
                    "识别全部在本机完成，视频不会上传。")
        tip.setWordWrap(True)
        card.add(tip)
        return card

    # ---------- 视频控制 ----------
    def _choose_file(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "选择视频文件", "",
            "视频文件 (*.mp4 *.avi *.mov *.mkv *.wmv *.flv);;所有文件 (*.*)")
        if path:
            self._start(path)

    def _start(self, path: str):
        if self._worker is not None:
            self._pending_path = path
            self.state_lb.setText("正在停止当前视频…")
            self._stop_worker()
            return
        self._path = path
        self._paused = False
        self._finished = False
        self._det_frames = 0
        self._cancelled = False
        self.cancel_btn.setEnabled(True)
        self.view.clear()
        self.file_lb.setText(path.split("\\")[-1].split("/")[-1])
        self.state_lb.setText("加载中…")
        self._worker = ObjectWorker(path)
        self._worker.opened.connect(self._on_opened)
        self._worker.frame.connect(self._on_frame)
        self._worker.finished_playback.connect(self._on_finished)
        self._worker.failed.connect(self._on_failed)
        self._worker.finished.connect(self._on_worker_finished)
        self._worker.start()

    def _cancel(self):
        self._pending_path = None
        self._cancelled = True
        self.state_lb.setText("正在取消…")
        self._stop_worker()

    def _stop_worker(self):
        if self._worker is not None:
            self.open_btn.setEnabled(False)
            self.play_btn.setEnabled(False)
            self._worker.stop()

    def _on_worker_finished(self):
        worker = self._worker
        self._worker = None
        if worker is not None:
            worker.deleteLater()
        self.open_btn.setEnabled(True)
        self.cancel_btn.setEnabled(False)
        if self._cancelled:
            self._path = ""
            self._total = 0
            self._det_frames = 0
            self.view.clear()
            self.file_lb.setText("未选择视频")
            self.state_lb.setText("已取消")
            self.time_lb.setText("00:00 / 00:00")
            self.slider.setRange(0, 0)
            self.play_btn.setEnabled(False)
            self.stat_lb.clear()
            self.count_lb.setText("0 个物品")
            for row in self.rows:
                row.hide()
            self._cancelled = False
        if self._pending_path:
            path = self._pending_path
            self._pending_path = None
            QTimer.singleShot(0, lambda: self._start(path))
        self.stopped.emit()

    def _on_opened(self, info: dict):
        self._total = int(info.get("total") or 0)
        self._fps = float(info.get("fps") or 25.0)
        self.slider.setRange(0, max(self._total - 1, 0))
        self.slider.setEnabled(self._total > 0)
        self.play_btn.setEnabled(True)
        self.play_btn.setText("暂停")
        self.state_lb.setText("检测中")
        self.meta_lb.setText(f"时长 {self._fmt(self._total)} · 本地文件，不会上传")

    def _on_frame(self, data: dict):
        self.view.set_frame(data["image"], data["detections"])
        idx, total = data["index"], data["total"]
        if total > 0:
            self.slider.blockSignals(True)
            self.slider.setValue(min(idx, total - 1))
            self.slider.blockSignals(False)
        self.time_lb.setText(f"{self._fmt(idx)} / {self._fmt(total)}")
        dets = data["detections"]
        self.count_lb.setText(f"{len(dets)} 个物品")
        self.empty_lb.setVisible(not dets)
        self.empty_lb.setText("这一帧没有认出物品" if not dets else "")
        for i, row in enumerate(self.rows):
            if i < len(dets):
                row.set_data(dets[i]["label"], dets[i]["score"])
                row.show()
            else:
                row.hide()
        if data.get("inferred", True):
            self._det_frames += len(dets)
        self.stat_lb.setText(f"累计检测 {self._det_frames} 个目标 · 已播放 {idx}/{total} 帧")

    def _on_finished(self):
        self._finished = True
        self._paused = True
        self.play_btn.setText("重新播放")
        self.state_lb.setText("播放完成")

    def _on_failed(self, msg: str):
        self.notify.emit(msg, "danger")
        self._stop_worker()
        self.state_lb.setText("加载失败")
        self.play_btn.setEnabled(False)
        self.view.clear()

    def _toggle_play(self):
        if self._finished and self._path:
            self._start(self._path)
            return
        if self._worker is None:
            return
        self._paused = not self._paused
        self._worker.set_paused(self._paused)
        self.play_btn.setText("继续" if self._paused else "暂停")
        self.state_lb.setText("已暂停" if self._paused else "检测中")

    def _on_seek(self, value: int):
        if self._worker is not None:
            self._worker.request_seek(value)
            self.time_lb.setText(f"{self._fmt(value)} / {self._fmt(self._total)}")

    def _fmt(self, idx: int) -> str:
        sec = int(idx / max(self._fps, 1))
        return f"{sec // 60:02d}:{sec % 60:02d}"

    def dragEnterEvent(self, event):
        urls = event.mimeData().urls()
        if urls and urls[0].isLocalFile():
            event.acceptProposedAction()

    def dropEvent(self, event):
        urls = event.mimeData().urls()
        if urls:
            self._start(urls[0].toLocalFile())
            event.acceptProposedAction()

    def on_hide(self):
        if self._worker is not None and not self._paused:
            self._paused = True
            self._worker.set_paused(True)
            self.play_btn.setText("继续")
            self.state_lb.setText("已暂停")

    def has_active_work(self) -> bool:
        return self._worker is not None

    def shutdown(self):
        self._pending_path = None
        if self._worker is not None:
            self._stop_worker()
        else:
            QTimer.singleShot(0, self.stopped.emit)
            