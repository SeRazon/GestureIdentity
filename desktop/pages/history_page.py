"""监测记录页：一句摘要 + 趋势 / 常见问题 + 全宽记录表。"""
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QAbstractItemView, QDialog, QFileDialog, QFrame, QHBoxLayout,
                               QHeaderView, QLabel, QPushButton, QScrollArea,
                               QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from desktop import core, theme
from desktop.widgets.base import Card, SectionHeader, Segmented, divider, muted
from desktop.widgets.charts import HBarChart, TrendChart

MODE_TEXT = {"squat": "深蹲", "pushup": "俯卧撑", "posture": "坐姿"}
PAGE_SIZE = 8

def fmt_time(t: str | None) -> str:
    s = (t or "").replace("T", " ")
    return s[5:16] if len(s) >= 16 else s

def fmt_time_full(t: str | None) -> str:
    return (t or "").replace("T", " ")[:16]

def fmt_dur(sec: float | None) -> str:
    s = int(round(sec or 0))
    if s >= 3600:
        return f"{s // 3600} 小时 {(s % 3600) // 60} 分"
    return f"{s // 60} 分 {s % 60} 秒" if s >= 60 else f"{s} 秒"


def has_valid_rate(session: dict) -> bool:
    """新版空场景没有标准率；旧记录缺少帧数时保留原统计口径。"""
    return int(session.get("valid_frames") or 0) > 0 or not session.get("app_version")


def fmt_rate(session: dict) -> str:
    return f"{round((session.get('std_rate') or 0) * 100)}%" if has_valid_rate(session) else "—"


class SessionDetailDialog(QDialog):
    def __init__(self, data: dict, parent=None):
        super().__init__(parent)
        s = data["session"]
        self.setWindowTitle("记录详情")
        self.setMinimumSize(500, 420)
        self.resize(540, 460)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(22, 20, 22, 16)
        lay.setSpacing(10)

        title = QLabel(f"{MODE_TEXT.get(s['mode'], s['mode'])} · {fmt_time_full(s['start_time'])}")
        title.setStyleSheet("font-size:16px; font-weight:600;")
        lay.addWidget(title)
        meta = muted(f"共 {s['total_reps']} 次提醒 · 时长 {fmt_dur(s['duration_sec'])} · "
                     f"标准率 {fmt_rate(s)}")
        lay.addWidget(meta)
        lay.addWidget(divider())

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        host = QWidget()
        v = QVBoxLayout(host)
        v.setContentsMargins(0, 4, 0, 0)
        v.setSpacing(6)
        errors = data.get("errors") or []
        if not errors:
            empty_text = ("本次没有有效人体画面，未参与标准率统计" if not has_valid_rate(s)
                          else "这次没有留下建议，坐得不错")
            empty = QLabel(empty_text)
            empty.setAlignment(Qt.AlignCenter)
            empty.setStyleSheet(f"color:{theme.TEXT3}; font-size:12.5px; padding:40px 0;")
            v.addWidget(empty)
        for e in errors:
            row = QFrame()
            row.setStyleSheet("background:#FAFBFC; border-radius:8px; border:1px solid #F0F2F6;")
            rl = QVBoxLayout(row)
            rl.setContentsMargins(12, 9, 12, 9)
            rl.setSpacing(3)
            head = QHBoxLayout()
            t = QLabel(e["error_type"])
            t.setStyleSheet("font-weight:600; font-size:12.5px; background:transparent; border:none;")
            tm = QLabel(f"{fmt_time(e.get('start_ts') or e.get('ts'))} · 持续 {fmt_dur(e.get('duration_sec'))}")
            tm.setToolTip(f"结束于 {fmt_time_full(e.get('end_ts'))}")
            tm.setStyleSheet(f"color:{theme.TEXT3}; font-size:11px; background:transparent; border:none;")
            head.addWidget(t)
            head.addStretch(1)
            head.addWidget(tm)
            msg = QLabel(e["message"])
            msg.setWordWrap(True)
            msg.setStyleSheet(f"color:{theme.TEXT2}; font-size:12px; background:transparent; border:none;")
            rl.addLayout(head)
            rl.addWidget(msg)
            v.addWidget(row)
        v.addStretch(1)
        scroll.setWidget(host)
        lay.addWidget(scroll, 1)

        btns = QHBoxLayout()
        btns.addStretch(1)
        close = QPushButton("关闭")
        close.setProperty("class", "secondary")
        close.clicked.connect(self.accept)
        btns.addWidget(close)
        lay.addLayout(btns)

class HistoryPage(QWidget):
    notify = Signal(str, str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._days = 30
        self._page = 0
        self._total = 0
        self._build()
        self.refresh()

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
        lay = QVBoxLayout(host)
        lay.setContentsMargins(24, 16, 24, 24)
        lay.setSpacing(14)

        # 摘要
        summary = Card(padding=(20, 18, 20, 18))
        row = QHBoxLayout()
        row.setSpacing(16)
        left = QVBoxLayout()
        left.setSpacing(4)
        self.summary_title = QLabel("还没有监测记录")
        self.summary_title.setStyleSheet(f"font-size:19px; font-weight:600; color:{theme.TEXT};")
        self.summary_sub = muted("开始记录后，这里会显示你的坐姿变化")
        left.addWidget(self.summary_title)
        left.addWidget(self.summary_sub)
        row.addLayout(left, 1)
        self.seg_days = Segmented([("7", "近 7 天"), ("30", "近 30 天"), ("90", "近 90 天")])
        self.seg_days.set_value("30")
        self.seg_days.changed.connect(self._on_days)
        self.seg_days.setFixedWidth(230)
        row.addWidget(self.seg_days, 0, Qt.AlignVCenter)
        summary.body().addLayout(row)
        lay.addWidget(summary)

        # 趋势 + 常见问题
        row2 = QHBoxLayout()
        row2.setSpacing(14)
        trend_card = Card()
        trend_card.add(SectionHeader("监测趋势", muted("柱：提醒次数 · 线：标准率")))
        self.trend = TrendChart()
        trend_card.add(self.trend, 1)
        row2.addWidget(trend_card, 2)

        err_card = Card()
        err_card.add(SectionHeader("最常出现的问题"))
        self.err_chart = HBarChart()
        err_card.add(self.err_chart, 1)
        row2.addWidget(err_card, 1)
        lay.addLayout(row2, 1)

        # 记录表
        table_card = Card()
        head = SectionHeader("历史记录")
        self.export_btn = QPushButton("导出当前范围")
        self.export_btn.setProperty("class", "quiet")
        self.export_btn.clicked.connect(self._export_csv)
        head.layout().addWidget(self.export_btn)
        pager = QHBoxLayout()
        pager.setSpacing(6)
        self.page_lb = muted("")
        self.prev_btn = QPushButton("上一页")
        self.prev_btn.setProperty("class", "quiet")
        self.prev_btn.clicked.connect(lambda: self._change_page(-1))
        self.next_btn = QPushButton("下一页")
        self.next_btn.setProperty("class", "quiet")
        self.next_btn.clicked.connect(lambda: self._change_page(1))
        pager.addWidget(self.page_lb)
        pager.addWidget(self.prev_btn)
        pager.addWidget(self.next_btn)
        head.layout().addLayout(pager)
        table_card.add(head)

        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(["时间", "时长", "提醒", "标准率", "状态", ""])
        self.table.verticalHeader().setVisible(False)
        self.table.setShowGrid(False)
        self.table.setSelectionMode(QAbstractItemView.NoSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setFocusPolicy(Qt.NoFocus)
        self.table.verticalHeader().setDefaultSectionSize(42)
        hh = self.table.horizontalHeader()
        hh.setHighlightSections(False)
        hh.setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        for i, w in enumerate([0, 96, 64, 78, 78, 60]):
            if w:
                self.table.setColumnWidth(i, w)
                hh.setSectionResizeMode(i, QHeaderView.Fixed)
            else:
                hh.setSectionResizeMode(i, QHeaderView.Stretch)
        self.table.setMinimumHeight(8 * 42 + 40)
        table_card.add(self.table, 1)
        lay.addWidget(table_card, 2)

    # ---------- 数据 ----------
    def _on_days(self, key: str):
        self._days = int(key)
        self._page = 0
        self.refresh()

    def refresh(self):
        try:
            s = core.stats_summary(self._days)
        except Exception as exc:
            print("读取统计失败:", exc)
            s = {"total_sessions": 0, "total_reps": 0, "avg_std_rate": 0, "trend": [], "error_dist": [], "mode_dist": []}
        total = int(s.get("total_sessions", 0))
        reps = int(s.get("total_reps", 0))
        rate = round((s.get("avg_std_rate") or 0) * 100)
        if total:
            rate_text = f"{rate}%" if int(s.get("rated_sessions", total)) else "—"
            self.summary_title.setText(f"最近 {self._days} 天完成了 {total} 次监测")
            self.summary_sub.setText(f"累计 {reps} 次提醒 · 平均标准率 {rate_text}")
        else:
            self.summary_title.setText(f"最近 {self._days} 天还没有监测记录")
            self.summary_sub.setText("去「监测」页坐正，点一下开始记录就好")
        self.trend.set_data(s.get("trend") or [])
        self.err_chart.set_data(s.get("error_dist") or [])
        self._load_table()

    def _load_table(self):
        items, total = core.list_sessions(PAGE_SIZE, self._page * PAGE_SIZE,
                                          days=self._days, mode="posture", include_active=False)
        self._total = total
        pages = max(1, (total + PAGE_SIZE - 1) // PAGE_SIZE)
        self.page_lb.setText(f"{self._page + 1} / {pages}" if total else "")
        self.prev_btn.setEnabled(self._page > 0)
        self.next_btn.setEnabled((self._page + 1) * PAGE_SIZE < total)
        self.table.clearSpans()
        self.table.clearContents()
        if not items:
            self.table.setRowCount(1)
            self.table.setSpan(0, 0, 1, 6)
            cell = QTableWidgetItem("还没有记录，先去监测页坐一会儿吧")
            cell.setTextAlignment(Qt.AlignCenter)
            cell.setForeground(Qt.gray)
            self.table.setItem(0, 0, cell)
            return
        self.table.setRowCount(len(items))
        for r, it in enumerate(items):
            self._fill_row(r, it)

    def _fill_row(self, r: int, it: dict):
        def put(col: int, v: str, align=Qt.AlignVCenter | Qt.AlignLeft):
            cell = QTableWidgetItem(v)
            cell.setTextAlignment(align)
            self.table.setItem(r, col, cell)
        put(0, fmt_time(it["start_time"]))
        put(1, fmt_dur(it["duration_sec"]))
        put(2, str(it["total_reps"]))
        put(3, fmt_rate(it))
        status = {"finished": "已完成", "interrupted": "已中断"}.get(it["status"], "未结束")
        cell = QTableWidgetItem(status)
        cell.setForeground(Qt.darkGray if it["status"] == "finished" else Qt.darkYellow)
        self.table.setItem(r, 4, cell)
        btn = QPushButton("详情")
        btn.setProperty("class", "quiet")
        btn.setCursor(Qt.PointingHandCursor)
        btn.clicked.connect(lambda _=False, sid=it["id"]: self._open_detail(sid))
        self.table.setCellWidget(r, 5, btn)

    def _open_detail(self, sid: int):
        data = core.session_detail(sid)
        if not data or not data[0]:
            return
        SessionDetailDialog({"session": data[0], "errors": data[1]}, self).exec()

    def _export_csv(self):
        path, _ = QFileDialog.getSaveFileName(self, "导出监测记录", f"近{self._days}天监测记录.csv", "CSV 文件 (*.csv)")
        if not path:
            return
        try:
            count = core.export_history_csv(path, days=self._days)
            self.notify.emit(f"已导出 {count} 次监测记录", "success")
        except Exception as exc:
            self.notify.emit(f"导出失败：{exc}", "danger")

    def _change_page(self, delta: int):
        np = self._page + delta
        if np < 0 or np * PAGE_SIZE >= self._total:
            return
        self._page = np
        self._load_table()
