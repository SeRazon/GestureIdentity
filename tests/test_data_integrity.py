import sqlite3
import csv

import pytest

import database
from desktop import core
from services.session_service import SessionService


@pytest.fixture
def temp_db(monkeypatch, tmp_path):
    path = tmp_path / "data.db"
    monkeypatch.setattr(database, "DB_PATH", path)
    monkeypatch.setattr(database, "_conn", None)
    database.init_db()
    yield path
    if getattr(database, "_conn", None) is not None:
        database._conn.close()
        database._conn = None


def test_old_database_is_migrated_without_losing_history(monkeypatch, tmp_path):
    path = tmp_path / "old.db"
    conn = sqlite3.connect(path)
    conn.executescript("""
    CREATE TABLE workout_sessions (
        id INTEGER PRIMARY KEY AUTOINCREMENT, mode TEXT NOT NULL, start_time TEXT NOT NULL,
        end_time TEXT, total_reps INTEGER DEFAULT 0, std_rate REAL DEFAULT 0,
        duration_sec REAL DEFAULT 0, status TEXT DEFAULT 'active');
    CREATE TABLE error_records (
        id INTEGER PRIMARY KEY AUTOINCREMENT, session_id INTEGER NOT NULL, ts TEXT NOT NULL,
        error_code TEXT NOT NULL, error_type TEXT NOT NULL, message TEXT NOT NULL,
        severity TEXT DEFAULT 'warn');
    """)
    conn.execute("INSERT INTO workout_sessions(mode,start_time,end_time,total_reps,std_rate,duration_sec,status) VALUES('posture','2026-01-01T10:00:00','2026-01-01T10:01:00',2,0.8,60,'finished')")
    conn.execute("INSERT INTO error_records(session_id,ts,error_code,error_type,message,severity) VALUES(1,'2026-01-01T10:00:20','slouch','背有点驼','挺一挺背','warn')")
    conn.commit()
    conn.close()
    monkeypatch.setattr(database, "DB_PATH", path)
    monkeypatch.setattr(database, "_conn", None)
    database.init_db()

    session, errors = database.get_session(1)
    assert session["total_reps"] == 2
    assert session["valid_frames"] == 0  # 旧数据没有有效帧，明确保留未知而不是伪造
    assert len(errors) == 1
    assert errors[0]["error_code"] == "slouch"
    assert database._get_conn().execute("PRAGMA user_version").fetchone()[0] >= 2


def test_statistics_are_filtered_and_weighted_by_valid_frames(temp_db):
    first = database.insert_session("posture")
    second = database.insert_session("posture")
    active = database.insert_session("posture")
    legacy = database.insert_session("squat")
    database.finish_session(first, 2, 1.0, 100, valid_frames=100, full_frames=100)
    database.finish_session(second, 4, 0.0, 300, valid_frames=300, upper_frames=300)
    database.finish_session(legacy, 9, 0.5, 20, valid_frames=20)

    summary = database.stats_summary(days=30)
    assert summary["total_sessions"] == 2
    assert summary["total_reps"] == 6
    assert summary["avg_std_rate"] == pytest.approx(0.25)
    rows, total = database.list_sessions(20, 0, mode="posture", days=30, include_active=False)
    assert total == 2
    assert {row["id"] for row in rows} == {first, second}
    with pytest.raises(RuntimeError, match="正在记录"):
        database.clear_history()


def test_empty_new_session_is_unrated_while_legacy_session_still_counts(temp_db):
    empty = database.insert_session("posture", app_version="3.0.0")
    database.finish_session(empty, 0, 0.0, 20, valid_frames=0)
    summary = database.stats_summary(days=30)
    assert summary["total_sessions"] == 1
    assert summary["rated_sessions"] == 0
    assert summary["avg_std_rate"] == 0
    assert summary["trend"][0]["std_rate"] is None

    legacy = database.insert_session("posture")
    database.finish_session(legacy, 0, 0.8, 20, valid_frames=0)
    database._get_conn().execute("UPDATE workout_sessions SET app_version='' WHERE id=?", (legacy,))
    summary = database.stats_summary(days=30)
    assert summary["rated_sessions"] == 1
    assert summary["avg_std_rate"] == pytest.approx(0.8)


def test_continuous_violation_becomes_one_timed_episode(temp_db):
    service = SessionService()
    service.start("posture")
    issue = {"code": "slouch", "type": "背有点驼", "text": "挺一挺背", "severity": "warn", "value": 25.0}
    service.track({"errors": [issue], "events": []}, ts=1.0)
    service.track({"errors": [dict(issue, value=30.0)], "events": []}, ts=2.0)
    service.track({"errors": [], "events": []}, ts=3.0)
    summary = service.end({"reps": 0, "std_rate": 0.5, "frames": 3, "good_frames": 1,
                           "full_frames": 2, "upper_frames": 1})
    session, errors = database.get_session(summary["session_id"])
    assert session["valid_frames"] == 3
    assert session["full_frames"] == 2
    assert session["upper_frames"] == 1
    assert len(errors) == 1
    assert errors[0]["error_code"] == "slouch"
    assert errors[0]["duration_sec"] == pytest.approx(2.0)
    assert errors[0]["max_value"] == pytest.approx(30.0)


def test_csv_export_uses_filtered_sessions_and_excel_friendly_encoding(temp_db, tmp_path):
    session_id = database.insert_session("posture")
    database.finish_session(session_id, 1, 0.75, 20, valid_frames=40)
    target = tmp_path / "监测记录.csv"
    assert core.export_history_csv(str(target), days=30) == 1
    with target.open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.reader(handle))
    assert rows[0][0] == "记录编号"
    assert rows[1][0] == str(session_id)
    assert rows[1][4] == "1"
    assert target.read_bytes().startswith(b"\xef\xbb\xbf")
