"""主窗口：侧边导航 + 页头 + 页面栈 + 全局提示。"""
from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (QButtonGroup, QFrame, QHBoxLayout, QLabel,
                               QMainWindow, QPushButton, QSizePolicy, QStackedWidget,
                               QVBoxLayout, QWidget, QMessageBox)

from desktop import core, theme
from desktop.pages.history_page import HistoryPage
from desktop.pages.monitor_page import MonitorPage
from desktop.pages.object_page import ObjectPage
from desktop.pages.settings_page import SettingsPage
from desktop.widgets import icons
from desktop.widgets.base import StatusDot, divider, muted
from desktop.widgets.toast import Toast

# (key, 导航文字, 页头标题, 页头副标题, 图标)
PAGES = [
    ("monitor", "监测", "实时监测", "坐正，让面部和上半身进入画面", "activity"),
    ("objects", "识别", "物体识别", "导入一段视频，看看能认出什么", "scan"),
    ("history", "记录", "监测记录", "回顾每次坐姿监测的变化", "clock"),
]
SETTINGS_PAGE = ("settings", "设置", "设置", "调整摄像头、画面与数据", "gear")

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        theme.ensure_check_icon()      # QApplication 已存在后生成 QSS 所需图标
        self.setWindowTitle("坐姿监测 · GestureIdentity")
        self.resize(1280, 840)
        self.setMinimumSize(980, 660)
        self._build()
        self._apply_inference_status()
        self._closing = False
        self._close_ready = False
        self._close_pending: list[QWidget] = []
        self._record_was_active = False
        self._record_timer = QTimer(self)
        self._record_timer.setInterval(500)
        self._record_timer.timeout.connect(self._update_record_status)
        self._record_timer.start()

    def _build(self):
        root = QWidget()
        root.setObjectName("Root")
        self.setCentralWidget(root)
        lay = QHBoxLayout(root)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)

        lay.addWidget(self._build_sidebar())

        right = QWidget()
        rlay = QVBoxLayout(right)
        rlay.setContentsMargins(0, 0, 0, 0)
        rlay.setSpacing(0)
        rlay.addWidget(self._build_header())
        self.stack = QStackedWidget()
        self.monitor = MonitorPage()
        self.objects = ObjectPage()
        self.history = HistoryPage()
        self.settings = SettingsPage()
        for w in (self.monitor, self.objects, self.history, self.settings):
            self.stack.addWidget(w)
        rlay.addWidget(self.stack, 1)
        lay.addWidget(right, 1)

        self.toast = Toast(root)
        self.monitor.notify.connect(self.toast.show_message)
        self.objects.notify.connect(self.toast.show_message)
        self.settings.notify.connect(self.toast.show_message)
        self.history.notify.connect(self.toast.show_message)
        self.settings.camera_test_requested.connect(self._open_camera_preview)
        self.monitor.notify.connect(self._on_notify)

    def _build_sidebar(self) -> QWidget:
        side = QFrame()
        side.setObjectName("Sidebar")
        side.setMinimumWidth(156)
        side.setMaximumWidth(190)
        side.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Expanding)
        v = QVBoxLayout(side)
        v.setContentsMargins(14, 18, 14, 16)
        v.setSpacing(6)

        brand = QHBoxLayout()
        brand.setSpacing(10)
        mark = QLabel()
        mark.setPixmap(icons.brand_mark(34))
        brand.addWidget(mark)
        names = QVBoxLayout()
        names.setSpacing(0)
        t = QLabel("坐姿监测")
        t.setObjectName("BrandName")
        s = QLabel("GestureIdentity")
        s.setObjectName("BrandSub")
        names.addWidget(t)
        names.addWidget(s)
        brand.addLayout(names)
        brand.addStretch(1)
        v.addLayout(brand)
        v.addSpacing(14)

        self.nav_group = QButtonGroup(self)
        self.nav_group.setExclusive(True)
        self.nav_buttons: dict[str, QPushButton] = {}
        for i, (key, label, _title, _sub, icon_name) in enumerate(PAGES):
            b = QPushButton(label)
            b.setProperty("class", "nav")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.setIcon(getattr(icons, icon_name)(theme.TEXT2))
            b.setIconSize(QSize(18, 18))
            b.clicked.connect(lambda _=False, idx=i: self._switch_page(idx))
            self.nav_group.addButton(b, i)
            v.addWidget(b)
            self.nav_buttons[key] = b
        self.nav_buttons["monitor"].setChecked(True)
        v.addStretch(1)

        key, label, _title, _sub, icon_name = SETTINGS_PAGE
        sb = QPushButton(label)
        sb.setProperty("class", "nav")
        sb.setCheckable(True)
        sb.setCursor(Qt.PointingHandCursor)
        sb.setIcon(getattr(icons, icon_name)(theme.TEXT2))
        sb.setIconSize(QSize(18, 18))
        sb.clicked.connect(lambda _=False: self._switch_page(len(PAGES)))
        self.nav_group.addButton(sb, len(PAGES))
        v.addWidget(sb)
        self.nav_buttons[key] = sb

        v.addSpacing(8)
        v.addWidget(divider())
        v.addSpacing(6)
        self.local_dot = StatusDot("本地运行", "ok")
        v.addWidget(self.local_dot)
        v.addWidget(muted("画面不会离开这台电脑"))
        return side

    def _build_header(self) -> QWidget:
        header = QFrame()
        header.setFixedHeight(72)
        header.setStyleSheet(f"background:{theme.BG};")
        h = QHBoxLayout(header)
        h.setContentsMargins(24, 12, 24, 8)
        h.setSpacing(12)
        titles = QVBoxLayout()
        titles.setSpacing(2)
        self.page_title = QLabel("实时监测")
        self.page_title.setObjectName("PageTitle")
        self.page_sub = QLabel("坐正，让面部和上半身进入画面")
        self.page_sub.setObjectName("PageSubtitle")
        titles.addWidget(self.page_title)
        titles.addWidget(self.page_sub)
        h.addLayout(titles)
        h.addStretch(1)
        self.header_note = muted("")
        h.addWidget(self.header_note, 0, Qt.AlignVCenter)
        return header

    def _apply_inference_status(self):
        try:
            from ml.infer import get_ml
            ml = get_ml()
            self.local_dot.setToolTip("模型 + 规则" if ml.inference == "hybrid" else "规则判定")
        except Exception:
            self.local_dot.setToolTip("规则判定")

    def _switch_page(self, idx: int):
        if idx == self.stack.currentIndex():
            return
        prev = self.stack.currentIndex()
        if prev == 1:
            self.objects.on_hide()
        self.stack.setCurrentIndex(idx)
        key, _nav, title, sub, _icon = (PAGES + [SETTINGS_PAGE])[idx]
        self.nav_buttons[key].setChecked(True)
        self.page_title.setText(title)
        self.page_sub.setText(sub)
        if idx == 2:
            self.history.refresh()
        elif idx == 3:
            self.settings.refresh()

    def _open_camera_preview(self):
        self._switch_page(0)
        if not self.monitor.has_active_work():
            self.monitor._toggle_camera()

    def _update_record_status(self):
        if getattr(self, "_closing", False):
            return
        active = self.monitor._session_active
        if active:
            duration = self.monitor.dur_lb.text().replace("时长 ", "")
            self.header_note.setText(f"● 记录中 · {duration} · 切页不会中断")
            self._record_was_active = True
        elif self._record_was_active:
            self.header_note.setText("记录已保存，可在记录页查看")
            self._record_was_active = False

    def _on_notify(self, text: str, kind: str):
        # 仅把"当前是否在记录"这类状态显示到页头，其余交给底部提示
        if kind == "success" and "记录已保存" in text:
            self.header_note.setText("上次记录已保存")
        elif kind == "info" and "生效" in text:
            self.header_note.setText(text)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if hasattr(self, "toast"):
            self.toast.reposition()

    def closeEvent(self, e):
        if self._close_ready:
            super().closeEvent(e)
            return
        if self._closing:
            e.ignore()
            return
        if self.monitor._session_active:
            choice = QMessageBox.question(
                self, "保存并退出", "正在记录坐姿数据。退出时会自动保存本次记录，是否继续？",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.Yes)
            if choice != QMessageBox.Yes:
                e.ignore()
                return
        pages = [p for p in (self.monitor, self.objects) if p.has_active_work()]
        if not pages:
            super().closeEvent(e)
            return
        e.ignore()
        self._closing = True
        self._close_pending = pages
        self.header_note.setText("正在保存并安全退出…")
        for page in pages:
            page.stopped.connect(lambda p=page: self._on_page_stopped(p))
        for page in pages:
            page.shutdown()

    def _on_page_stopped(self, page: QWidget):
        if page in self._close_pending:
            self._close_pending.remove(page)
        if self._closing and not self._close_pending:
            QTimer.singleShot(0, self._finish_close)

    def _finish_close(self):
        self._close_ready = True
        self.close()
