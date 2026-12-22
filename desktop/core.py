"""统一注入 backend 到 sys.path，并暴露桌面端用到的数据访问函数。"""
import csv
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import database as db  # noqa: E402

def stats_summary(days: int = 30) -> dict:
    return db.stats_summary(days)

def list_sessions(limit: int = 8, offset: int = 0, days: int | None = None,
                  mode: str | None = "posture", include_active: bool = False):
    return db.list_sessions(limit, offset, mode=mode, days=days, include_active=include_active)

def session_detail(sid: int):
    return db.get_session(sid)


def export_history_csv(path: str, days: int | None = None) -> int:
    """导出与记录页相同口径的场次及异常摘要，utf-8-sig 便于 Excel 直接打开。"""
    rows, _total = db.list_sessions(100000, 0, mode="posture", days=days, include_active=False)
    with open(path, "w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.writer(handle)
        writer.writerow(["记录编号", "开始时间", "结束时间", "时长（秒）", "提醒次数", "标准率",
                         "有效帧", "全身帧", "上半身帧", "状态", "异常时段摘要"])
        for row in rows:
            _session, events = db.get_session(row["id"])
            event_text = "；".join(
                f"{e['error_type']}({float(e.get('duration_sec') or 0):.1f}秒)" for e in events)
            writer.writerow([row["id"], row["start_time"], row.get("end_time") or "",
                             row["duration_sec"], row["total_reps"], row["std_rate"],
                             row.get("valid_frames", 0), row.get("full_frames", 0),
                             row.get("upper_frames", 0), row["status"], event_text])
    return len(rows)
