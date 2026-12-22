"""设置页：真实设备、监测偏好、画面、本地数据与版本信息。"""
from pathlib import Path
import subprocess
import sys

from PySide6.QtCore import QUrl, Qt, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QCheckBox, QComboBox, QFileDialog, QHBoxLayout, QLabel,
                               QMessageBox, QPushButton, QScrollArea, QSpinBox,
                               QVBoxLayout, QWidget)

import config
from desktop import core, theme
from desktop.settings import SETTINGS
from desktop.widgets.base import Card, InfoRow, SettingRow, divider


def camera_device_names(max_index=4):
    """读取 Windows 相机名称；索引仍按 OpenCV 约定，失败时保留编号选项。"""
    names = []
    if sys.platform == "win32":
        try:
            result = subprocess.run([
                "powershell.exe", "-NoProfile", "-NonInteractive", "-Command",
                "Get-PnpDevice -Class CAMERA -Status OK | Select-Object -ExpandProperty FriendlyName"
            ], capture_output=True, text=True, timeout=3, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            if result.returncode == 0:
                names = [line.strip() for line in result.stdout.splitlines() if line.strip()]
        except (OSError, subprocess.SubprocessError):
            pass
    return [(i, f"摄像头 {i}" + (f" · {names[i]}" if i < len(names) else "")) for i in range(max_index)]


class SettingsPage(QWidget):
    notify = Signal(str, str)
    camera_test_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._build()
        self._refresh_camera_names()
        SETTINGS.changed.connect(self._on_setting_changed)

    def _build(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        outer.addWidget(scroll)
        host = QWidget()
        host.setObjectName("ScrollHost")
        scroll.setWidget(host)
        center = QHBoxLayout(host)
        center.setContentsMargins(24, 16, 24, 24)
        content = QWidget()
        content.setMaximumWidth(760)
        content.setMinimumWidth(0)
        center.setAlignment(Qt.AlignHCenter)
        center.addWidget(content, 1)
        lay = QVBoxLayout(content)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(18)
        lay.setAlignment(Qt.AlignTop)

        # 摄像头与预览
        self.cam_combo = QComboBox()
        self.cam_combo.setMinimumWidth(230)
        self.cam_combo.currentIndexChanged.connect(self._camera_changed)
        refresh_btn = QPushButton("刷新")
        refresh_btn.setProperty("class", "quiet")
        refresh_btn.clicked.connect(self._refresh_camera_names)
        camera_control = QWidget()
        camera_row = QHBoxLayout(camera_control)
        camera_row.setContentsMargins(0, 0, 0, 0)
        camera_row.setSpacing(4)
        camera_row.addWidget(self.cam_combo)
        camera_row.addWidget(refresh_btn)
        preview_btn = QPushButton("打开预览")
        preview_btn.setProperty("class", "secondary")
        preview_btn.clicked.connect(self.camera_test_requested.emit)
        lay.addWidget(self._section("摄像头", [
            SettingRow("摄像头", "刷新读取设备名称；预览统一在监测页打开，避免重复占用", camera_control),
            SettingRow("取景检查", "正对镜头坐下，双肩入镜；需要躯干评估时露出髋部", preview_btn),
        ]))

        # 监测偏好
        self.sensitivity_combo = QComboBox()
        for label, key in [("宽松", "relaxed"), ("标准", "standard"), ("严格", "strict")]:
            self.sensitivity_combo.addItem(label, key)
        current = self.sensitivity_combo.findData(SETTINGS.get("posture_sensitivity"))
        self.sensitivity_combo.setCurrentIndex(max(0, current))
        self.sensitivity_combo.currentIndexChanged.connect(
            lambda i: SETTINGS.set("posture_sensitivity", self.sensitivity_combo.itemData(i)))
        self.reminder_spin = QSpinBox()
        self.reminder_spin.setRange(5, 120)
        self.reminder_spin.setSuffix(" 秒")
        self.reminder_spin.setValue(SETTINGS.get_int("reminder_sec"))
        self.reminder_spin.valueChanged.connect(lambda v: SETTINGS.set("reminder_sec", v))
        self.cb_expr = QCheckBox()
        self.cb_expr.setChecked(SETTINGS.get_bool("enable_expression"))
        self.cb_expr.toggled.connect(lambda v: SETTINGS.set("enable_expression", v))
        lay.addWidget(self._section("监测偏好", [
            SettingRow("判断灵敏度", "宽松更少提醒，严格更容易提示；重新开启摄像头后生效", self.sensitivity_combo),
            SettingRow("提醒间隔", "不良坐姿持续达到该时间才提醒", self.reminder_spin),
            SettingRow("识别表情", "可选辅助功能，不参与坐姿评分；重新开启摄像头后生效", self.cb_expr),
        ]))

        # 画面显示
        self.cb_skeleton = self._toggle("show_skeleton")
        self.cb_angles = self._toggle("show_angles")
        self.cb_errors = self._toggle("show_errors")
        lay.addWidget(self._section("画面显示", [
            SettingRow("骨架线条", "在画面上标出关节点和连线", self.cb_skeleton),
            SettingRow("角度提示", "在关节旁显示当前角度", self.cb_angles),
            SettingRow("问题部位高亮", "姿势不标准时圈出相关部位", self.cb_errors),
        ]))

        # 本地数据
        open_btn = QPushButton("打开文件夹")
        open_btn.setProperty("class", "quiet")
        open_btn.clicked.connect(self._open_data_dir)
        export_btn = QPushButton("导出 CSV")
        export_btn.setProperty("class", "quiet")
        export_btn.clicked.connect(self._export_csv)
        backup_btn = QPushButton("备份数据")
        backup_btn.setProperty("class", "quiet")
        backup_btn.clicked.connect(self._backup_db)
        clear_btn = QPushButton("清空…")
        clear_btn.setProperty("class", "dangerSoft")
        clear_btn.setFixedHeight(30)
        clear_btn.clicked.connect(self._clear_history)
        diagnostic_btn = QPushButton("导出诊断")
        diagnostic_btn.setProperty("class", "quiet")
        diagnostic_btn.clicked.connect(self._export_diagnostics)
        path_text = str(Path(core.db.DB_PATH).parent)
        row_store = SettingRow("存储位置", "监测记录与设置都保存在本机", open_btn)
        row_store.setToolTip(path_text)
        lay.addWidget(self._section("本地数据", [
            row_store,
            SettingRow("导出记录", "导出已完成监测及异常时段摘要", export_btn),
            SettingRow("备份数据库", "使用在线备份保留当前完整数据", backup_btn),
            SettingRow("诊断信息", "导出脱敏日志、依赖与模型哈希，不含原始画面", diagnostic_btn),
            SettingRow("监测记录", "删除全部已结束历史，正在记录时不可清空", clear_btn),
        ]))

        about = Card(padding=(18, 14, 18, 6))
        about.body().setSpacing(0)
        title = QLabel("关于")
        title.setProperty("class", "section")
        about.add(title)
        self.row_ver = InfoRow("版本", f"{config.APP_VERSION} · 桌面版")
        self.row_mode = InfoRow("识别方式", "关键点模型 + 可解释规则")
        self.row_model = InfoRow("模型", "姿态 · 表情（可选） · 物体")
        about.add(self.row_ver)
        about.add(divider())
        about.add(self.row_mode)
        about.add(divider())
        about.add(self.row_model)
        about.add(divider())
        about.add(InfoRow("数据", "仅保存在本机，默认不保存原始画面"))
        lay.addWidget(about)

    def _toggle(self, key: str) -> QCheckBox:
        checkbox = QCheckBox()
        checkbox.setChecked(SETTINGS.get_bool(key))
        checkbox.toggled.connect(lambda value, k=key: SETTINGS.set(k, value))
        return checkbox

    def _section(self, title: str, rows: list[QWidget]) -> Card:
        card = Card(padding=(18, 14, 18, 2))
        card.body().setSpacing(0)
        label = QLabel(title)
        label.setProperty("class", "section")
        card.add(label)
        for row in rows:
            card.add(row)
        return card

    def _refresh_camera_names(self):
        selected = SETTINGS.get_int("camera_index")
        self.cam_combo.blockSignals(True)
        self.cam_combo.clear()
        for index, name in camera_device_names():
            self.cam_combo.addItem(name, index)
        index = self.cam_combo.findData(selected)
        self.cam_combo.setCurrentIndex(max(0, index))
        self.cam_combo.blockSignals(False)

    def _camera_changed(self, index: int):
        if index >= 0:
            SETTINGS.set("camera_index", int(self.cam_combo.itemData(index)))

    def _on_setting_changed(self, key: str):
        if key == "camera_index":
            index = self.cam_combo.findData(SETTINGS.get_int("camera_index"))
            if index >= 0 and self.cam_combo.currentIndex() != index:
                self.cam_combo.blockSignals(True)
                self.cam_combo.setCurrentIndex(index)
                self.cam_combo.blockSignals(False)

    def refresh(self):
        self.row_model.set_value(
            "姿态" + (" · 表情" if SETTINGS.get_bool("enable_expression") else "") + " · 物体")

    def _open_data_dir(self):
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(Path(core.db.DB_PATH).parent)))

    def _export_csv(self):
        path, _ = QFileDialog.getSaveFileName(self, "导出监测记录", "监测记录.csv", "CSV 文件 (*.csv)")
        if not path:
            return
        try:
            count = core.export_history_csv(path)
            self.notify.emit(f"已导出 {count} 次监测记录", "success")
        except Exception as exc:
            self.notify.emit(f"导出失败：{exc}", "danger")

    def _backup_db(self):
        path, _ = QFileDialog.getSaveFileName(self, "备份数据库", "GestureIdentity_备份.db", "SQLite 数据库 (*.db)")
        if not path:
            return
        try:
            core.db.backup_database(path)
            self.notify.emit("数据库备份完成", "success")
        except Exception as exc:
            self.notify.emit(f"备份失败：{exc}", "danger")

    def _export_diagnostics(self):
        path, _ = QFileDialog.getSaveFileName(self, "导出诊断信息", "GestureIdentity_诊断.zip", "ZIP 压缩包 (*.zip)")
        if not path:
            return
        try:
            from desktop import diagnostics
            diagnostics.export_diagnostics(path)
            self.notify.emit("诊断包已导出，不含原始摄像头画面", "success")
        except Exception as exc:
            self.notify.emit(f"诊断导出失败：{exc}", "danger")

    def _clear_history(self):
        ret = QMessageBox.question(
            self, "清空监测记录", "将删除全部已结束监测记录与异常时段，无法恢复。确定继续吗？",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if ret != QMessageBox.Yes:
            return
        try:
            core.db.clear_history()
            self.notify.emit("监测记录已清空", "success")
        except Exception as exc:
            self.notify.emit(f"清空失败：{exc}", "danger")
