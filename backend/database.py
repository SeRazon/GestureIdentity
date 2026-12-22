"""SQLite 数据层：可迁移、可统计、按异常时段记录的本地存储。"""
import sqlite3
import threading
from datetime import datetime, timedelta
from pathlib import Path

from config import DB_PATH

_lock = threading.RLock()
_conn = None
_SCHEMA_VERSION = 2
_CLOSED = "('finished', 'interrupted')"

_SCHEMA = """
CREATE TABLE IF NOT EXISTS workout_sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    mode TEXT NOT NULL,
    start_time TEXT NOT NULL,
    end_time TEXT,
    total_reps INTEGER DEFAULT 0,
    std_rate REAL DEFAULT 0,
    duration_sec REAL DEFAULT 0,
    status TEXT DEFAULT 'active',
    valid_frames INTEGER DEFAULT 0,
    full_frames INTEGER DEFAULT 0,
    upper_frames INTEGER DEFAULT 0,
    app_version TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS error_records (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id INTEGER NOT NULL,
    ts TEXT NOT NULL,
    error_code TEXT NOT NULL,
    error_type TEXT NOT NULL,
    message TEXT NOT NULL,
    severity TEXT DEFAULT 'warn',
    FOREIGN KEY (session_id) REFERENCES workout_sessions(id)
);
CREATE TABLE IF NOT EXISTS posture_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id INTEGER NOT NULL,
    error_code TEXT NOT NULL,
    error_type TEXT NOT NULL,
    message TEXT NOT NULL,
    severity TEXT DEFAULT 'warn',
    start_ts TEXT NOT NULL,
    end_ts TEXT NOT NULL,
    duration_sec REAL NOT NULL DEFAULT 0,
    max_value REAL,
    FOREIGN KEY (session_id) REFERENCES workout_sessions(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_err_session ON error_records(session_id);
CREATE INDEX IF NOT EXISTS idx_event_session ON posture_events(session_id);
CREATE INDEX IF NOT EXISTS idx_event_start ON posture_events(start_ts);
CREATE INDEX IF NOT EXISTS idx_sess_start ON workout_sessions(start_time);
CREATE INDEX IF NOT EXISTS idx_sess_filter ON workout_sessions(mode, status, start_time);
"""


def now_iso() -> str:
    return datetime.now().isoformat(timespec="milliseconds")


def _get_conn():
    global _conn
    if _conn is None:
        DB_PATH.parent.mkdir(parents=True, exist_ok=True)
        _conn = sqlite3.connect(DB_PATH, timeout=5.0, check_same_thread=False)
        _conn.row_factory = sqlite3.Row
        _conn.execute("PRAGMA foreign_keys=ON")
        _conn.execute("PRAGMA busy_timeout=5000")
        _conn.execute("PRAGMA journal_mode=WAL")
        _conn.execute("PRAGMA synchronous=NORMAL")
    return _conn


def close_db():
    global _conn
    with _lock:
        if _conn is not None:
            _conn.close()
            _conn = None


def _migrate(conn):
    columns = {row[1] for row in conn.execute("PRAGMA table_info(workout_sessions)")}
    additions = {
        "valid_frames": "INTEGER DEFAULT 0",
        "full_frames": "INTEGER DEFAULT 0",
        "upper_frames": "INTEGER DEFAULT 0",
        "app_version": "TEXT DEFAULT ''",
    }
    for name, definition in additions.items():
        if name not in columns:
            conn.execute(f"ALTER TABLE workout_sessions ADD COLUMN {name} {definition}")
    version = int(conn.execute("PRAGMA user_version").fetchone()[0])
    if version < 2:
        # 旧数据没有起止时间：每条保留为一个 0 秒历史事件，不虚构持续时间。
        conn.execute("""
            INSERT INTO posture_events(session_id, error_code, error_type, message, severity,
                                       start_ts, end_ts, duration_sec)
            SELECT e.session_id, e.error_code, e.error_type, e.message, e.severity, e.ts, e.ts, 0
            FROM error_records e
            WHERE NOT EXISTS (SELECT 1 FROM posture_events p WHERE p.session_id = e.session_id)
        """)
    # 上次进程异常留下的 active/running 记录只能标记中断，不能伪装正常完成。
    conn.execute("UPDATE workout_sessions SET status='interrupted' WHERE status IN ('active','running')")
    conn.execute(f"PRAGMA user_version={_SCHEMA_VERSION}")


def init_db():
    conn = _get_conn()
    with _lock:
        conn.executescript(_SCHEMA)
        _migrate(conn)
        conn.commit()


def insert_session(mode, app_version=""):
    conn = _get_conn()
    with _lock:
        cur = conn.execute(
            "INSERT INTO workout_sessions(mode, start_time, status, app_version) VALUES(?, ?, 'active', ?)",
            (mode, now_iso(), app_version))
        conn.commit()
        return int(cur.lastrowid)


def finish_session(sid, total_reps, std_rate, duration_sec, *, valid_frames=0,
                   full_frames=0, upper_frames=0, status="finished"):
    if status not in ("finished", "interrupted"):
        raise ValueError(f"unsupported session status: {status}")
    conn = _get_conn()
    with _lock:
        conn.execute("""
            UPDATE workout_sessions
            SET end_time=?, total_reps=?, std_rate=?, duration_sec=?, status=?,
                valid_frames=?, full_frames=?, upper_frames=?
            WHERE id=?
        """, (now_iso(), int(total_reps), float(std_rate), max(0.0, float(duration_sec)), status,
              int(valid_frames), int(full_frames), int(upper_frames), int(sid)))
        conn.commit()


def save_events(session_id, events):
    """批量保存已闭合异常时段，调用方负责维护连续状态。"""
    if not events:
        return
    rows = []
    for e in events:
        rows.append((
            int(session_id), e.get("code") or e.get("error_code", ""),
            e.get("type") or e.get("error_type", ""),
            e.get("text") or e.get("message", ""), e.get("severity", "warn"),
            e["start_ts"], e["end_ts"], max(0.0, float(e.get("duration_sec", 0.0))),
            e.get("max_value")))
    conn = _get_conn()
    with _lock, conn:
        conn.executemany("""
            INSERT INTO posture_events(session_id, error_code, error_type, message, severity,
                                       start_ts, end_ts, duration_sec, max_value)
            VALUES(?,?,?,?,?,?,?,?,?)
        """, rows)


def insert_error(session_id, error_code, error_type, message, severity):
    """兼容旧调用：单条提示写为一个零时长事件，不再重复写旧表。"""
    ts = now_iso()
    save_events(session_id, [{"code": error_code, "type": error_type, "text": message,
                              "severity": severity, "start_ts": ts, "end_ts": ts,
                              "duration_sec": 0.0}])


def _rows(rows):
    return [dict(row) for row in rows]


def list_sessions(limit=20, offset=0, mode=None, days=None, include_active=False):
    clauses = []
    params: list = []
    if mode:
        clauses.append("mode=?")
        params.append(mode)
    if days is not None:
        clauses.append("start_time>=?")
        params.append((datetime.now() - timedelta(days=days)).isoformat(timespec="milliseconds"))
    clauses.append(f"status IN {_CLOSED}" if not include_active else "1=1")
    where = " WHERE " + " AND ".join(clauses) if clauses else ""
    conn = _get_conn()
    with _lock:
        total = conn.execute("SELECT COUNT(*) n FROM workout_sessions" + where, params).fetchone()["n"]
        rows = conn.execute(
            "SELECT * FROM workout_sessions" + where + " ORDER BY id DESC LIMIT ? OFFSET ?",
            (*params, int(limit), int(offset))).fetchall()
    return _rows(rows), int(total)


def get_session(sid):
    conn = _get_conn()
    with _lock:
        session = conn.execute("SELECT * FROM workout_sessions WHERE id=?", (sid,)).fetchone()
        events = conn.execute("""
            SELECT id, session_id, error_code, error_type, message, severity,
                   start_ts AS ts, start_ts, end_ts, duration_sec, max_value
            FROM posture_events WHERE session_id=? ORDER BY start_ts, id
        """, (sid,)).fetchall()
    if session is None:
        return None, []
    return dict(session), _rows(events)


def _weighted_avg_select():
    # 旧数据没有版本和有效帧信息时按场次兼容；新版空场景不参与标准率。
    weight = "CASE WHEN valid_frames>0 THEN valid_frames WHEN app_version='' THEN 1 ELSE 0 END"
    return f"COALESCE(SUM(std_rate*{weight})*1.0/NULLIF(SUM({weight}),0),0)"


_RATED_SESSION = "CASE WHEN valid_frames>0 OR app_version='' THEN 1 ELSE 0 END"


def stats_summary(days=30):
    since = (datetime.now() - timedelta(days=days)).isoformat(timespec="milliseconds")
    base = f"FROM workout_sessions WHERE mode='posture' AND status IN {_CLOSED} AND start_time>=?"
    conn = _get_conn()
    with _lock:
        agg = conn.execute(
            f"SELECT COUNT(*) n, COALESCE(SUM(total_reps),0) r, {_weighted_avg_select()} s, "
            f"COALESCE(SUM({_RATED_SESSION}),0) rated {base}",
            (since,)).fetchone()
        trend = conn.execute(f"""
            SELECT date(start_time) d, COUNT(*) n, COALESCE(SUM(total_reps),0) r,
                   {_weighted_avg_select()} s, COALESCE(SUM({_RATED_SESSION}),0) rated {base} GROUP BY d ORDER BY d
        """, (since,)).fetchall()
        errors = conn.execute(f"""
            SELECT e.error_code, e.error_type, COUNT(*) c
            FROM posture_events e JOIN workout_sessions s ON s.id=e.session_id
            WHERE s.mode='posture' AND s.status IN {_CLOSED} AND s.start_time>=?
            GROUP BY e.error_code, e.error_type ORDER BY c DESC
        """, (since,)).fetchall()
        mode = conn.execute(f"SELECT mode, COUNT(*) n, COALESCE(SUM(total_reps),0) r {base} GROUP BY mode", (since,)).fetchall()
    return {
        "days": days,
        "total_sessions": int(agg["n"]),
        "total_reps": int(agg["r"]),
        "rated_sessions": int(agg["rated"]),
        "avg_std_rate": round(float(agg["s"]), 4),
        "trend": [{"date": r["d"], "sessions": int(r["n"]), "reps": int(r["r"]),
                   "rated_sessions": int(r["rated"]),
                   "std_rate": round(float(r["s"]), 4) if int(r["rated"]) else None} for r in trend],
        "error_dist": [{"code": r["error_code"], "label": r["error_type"], "count": int(r["c"])} for r in errors],
        "mode_dist": [{"mode": r["mode"], "sessions": int(r["n"]), "reps": int(r["r"])} for r in mode],
    }


def clear_history():
    """清空已结束历史；存在正在写入的会话时拒绝删除。"""
    conn = _get_conn()
    with _lock:
        active = conn.execute("SELECT COUNT(*) n FROM workout_sessions WHERE status IN ('active','running')").fetchone()["n"]
        if active:
            raise RuntimeError("正在记录，请先结束记录再清空历史")
        with conn:
            conn.execute("DELETE FROM posture_events")
            conn.execute("DELETE FROM error_records")
            conn.execute("DELETE FROM workout_sessions")


def backup_database(destination):
    """使用 SQLite 在线备份，避免 WAL 下直接复制得到不完整文件。"""
    target = Path(destination)
    target.parent.mkdir(parents=True, exist_ok=True)
    source = _get_conn()
    with _lock:
        dest = sqlite3.connect(target)
        try:
            source.backup(dest)
        finally:
            dest.close()
    return target
