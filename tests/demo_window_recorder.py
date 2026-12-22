"""课程演示素材录制：仅抓取 GestureIdentity 的 Qt 窗口，不抓取桌面。

用法：python tests/demo_window_recorder.py --seconds 70 --output docs/video/raw/object_demo.mp4
启动后仍可正常用鼠标操作软件；到时自动停止并退出。
"""
from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from desktop import runtime  # noqa: E402

runtime.prepare()

import cv2  # noqa: E402
import numpy as np  # noqa: E402
from PySide6.QtCore import QTimer, Qt  # noqa: E402
from PySide6.QtGui import QImage  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from desktop import core, theme  # noqa: E402
from desktop.main_window import MainWindow  # noqa: E402
from desktop.widgets import icons  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--seconds", type=float, default=70.0)
    parser.add_argument("--scenario", choices=["none", "object", "profile", "camera_live", "camera_empty"], default="none")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output = args.output if args.output.is_absolute() else ROOT / args.output
    output.parent.mkdir(parents=True, exist_ok=True)

    QApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setApplicationName("GestureIdentityDemoRecorder")
    app.setFont(theme.app_font())
    app.setStyleSheet(theme.APP_QSS)
    app.setWindowIcon(icons.brand_icon(64))
    core.db.init_db()
    if args.scenario == "profile":
        demo_dir = Path(os.environ.get("GESTURE_DATA_DIR", ""))
        if demo_dir != ROOT / "build" / "video_demo_profile":
            raise RuntimeError("profile 录制必须使用 build/video_demo_profile 隔离数据目录")
        # 仅构造界面演示数据，不写入真实用户库；视频字幕会明确标注“示例数据”。
        samples = [
            (1, 312, 0.88, 2, 1600, 1200, 400),
            (2, 425, 0.76, 4, 2200, 900, 1300),
            (4, 368, 0.93, 1, 1800, 1400, 400),
            (6, 514, 0.81, 3, 2600, 1100, 1500),
            (9, 296, 0.90, 1, 1500, 1000, 500),
        ]
        for days, duration, rate, reminders, valid, full, upper in samples:
            sid = core.db.insert_session("posture", "3.0.0-demo")
            start = datetime.now() - timedelta(days=days, hours=2)
            end = start + timedelta(seconds=duration)
            core.db.finish_session(sid, reminders, rate, duration, valid_frames=valid,
                                   full_frames=full, upper_frames=upper)
            events = []
            for i in range(reminders):
                es = start + timedelta(seconds=50 + i * 70)
                ee = es + timedelta(seconds=18 + i * 3)
                events.append({"code": "neck" if i % 2 == 0 else "shoulder",
                               "type": "颈前倾" if i % 2 == 0 else "高低肩",
                               "text": "把下巴轻轻收回，让耳朵回到肩膀上方" if i % 2 == 0 else "放松双肩，保持左右等高",
                               "severity": "warn", "start_ts": es.isoformat(timespec="milliseconds"),
                               "end_ts": ee.isoformat(timespec="milliseconds"), "duration_sec": (ee - es).total_seconds()})
            core.db.save_events(sid, events)
            with sqlite3.connect(core.db.DB_PATH) as conn:
                conn.execute("UPDATE workout_sessions SET start_time=?, end_time=? WHERE id=?",
                             (start.isoformat(timespec="milliseconds"), end.isoformat(timespec="milliseconds"), sid))
    if args.scenario == "camera_empty":
        demo_dir = Path(os.environ.get("GESTURE_DATA_DIR", ""))
        if demo_dir != ROOT / "build" / "video_demo_empty":
            raise RuntimeError("camera_empty 录制必须使用 build/video_demo_empty 隔离数据目录")
    win = MainWindow()
    win.showMaximized()

    writer: cv2.VideoWriter | None = None
    frames = 0
    started = time.perf_counter()
    timer = QTimer(win)
    timer.setTimerType(Qt.PreciseTimer)

    finished = False

    def finish() -> None:
        nonlocal writer, finished
        if finished:
            return
        finished = True
        timer.stop()
        if writer is not None:
            writer.release()
            writer = None
        elapsed = time.perf_counter() - started
        report = {
            "frames": frames,
            "elapsed_seconds": round(elapsed, 3),
            "average_capture_fps": round(frames / elapsed, 3) if elapsed > 0 else 0,
            "width": win.width(),
            "height": win.height(),
            "scenario": args.scenario,
            "source": "Qt MainWindow.grab(); desktop and other windows excluded",
        }
        if args.scenario == "camera_empty":
            with sqlite3.connect(core.db.DB_PATH) as conn:
                row = conn.execute("""
                    SELECT id, total_reps, valid_frames, duration_sec, status
                    FROM workout_sessions
                    WHERE mode='posture' AND status IN ('finished', 'interrupted')
                    ORDER BY id DESC LIMIT 1
                """).fetchone()
                event_count = conn.execute(
                    "SELECT COUNT(*) FROM posture_events WHERE session_id=?", (row[0],)
                ).fetchone()[0] if row else None
            evidence = None if row is None else {
                "session_id": row[0], "reminders": row[1], "valid_frames": row[2],
                "duration_seconds": row[3], "status": row[4], "posture_events": event_count,
                "database": str(core.db.DB_PATH),
            }
            report["empty_camera_evidence"] = evidence
            report["acceptable"] = bool(
                evidence and evidence["valid_frames"] == 0 and evidence["reminders"] == 0
                and evidence["posture_events"] == 0 and evidence["status"] == "finished"
            )
        output.with_suffix(".json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        win.monitor.shutdown()
        win.objects.shutdown()
        close_deadline = time.perf_counter() + 10.0

        def close_when_ready() -> None:
            if not win.monitor.has_active_work() and not win.objects.has_active_work():
                win._close_ready = True
                win.close()
                app.quit()
            elif time.perf_counter() < close_deadline:
                QTimer.singleShot(100, close_when_ready)
            else:
                output.with_suffix(".error.txt").write_text("录制结束时后台线程未在 10 秒内停止。", encoding="utf-8")
                app.exit(2)

        close_when_ready()

    def capture() -> None:
        nonlocal writer, frames
        if time.perf_counter() - started >= args.seconds:
            finish()
            return
        image = win.grab().toImage().convertToFormat(QImage.Format_BGR888)
        width, height = image.width(), image.height()
        if writer is None:
            writer = cv2.VideoWriter(str(output), cv2.VideoWriter_fourcc(*"mp4v"), 10.0, (width, height))
            if not writer.isOpened():
                raise RuntimeError(f"无法创建录屏文件：{output}")
        stride = image.bytesPerLine()
        raw = np.frombuffer(image.constBits(), dtype=np.uint8, count=stride * height)
        frame = raw.reshape(height, stride)[:, :width * 3].reshape(height, width, 3)
        writer.write(np.ascontiguousarray(frame))
        frames += 1

    if args.scenario == "object":
        sample = ROOT / "assets" / "demo" / "person-bicycle-car-detection.mp4"

        def later(seconds: float, action) -> None:
            QTimer.singleShot(int(seconds * 1000), action)

        def pause() -> None:
            if win.objects._worker is not None and not win.objects._paused:
                win.objects._toggle_play()

        def resume() -> None:
            if win.objects._worker is not None and win.objects._paused:
                win.objects._toggle_play()

        def seek(fraction: float) -> None:
            if win.objects._total > 0:
                win.objects.slider.setValue(int(win.objects._total * fraction))

        later(1.0, lambda: win.nav_buttons["objects"].click())
        later(2.0, lambda: win.objects._start(str(sample)))
        later(10.0, pause)
        later(12.0, lambda: seek(0.20))
        later(15.0, resume)
        later(25.0, pause)
        later(27.0, lambda: seek(0.55))
        later(30.0, resume)
        later(40.0, pause)
        later(42.0, lambda: seek(0.78))
        later(45.0, resume)
        later(56.0, pause)
        later(58.0, lambda: seek(0.33))
        later(61.0, resume)
        later(66.0, pause)

    if args.scenario == "profile":
        def later(seconds: float, action) -> None:
            QTimer.singleShot(int(seconds * 1000), action)

        later(2.0, lambda: win.nav_buttons["history"].click())
        later(7.0, lambda: win.history.seg_days.set_value("7"))
        later(11.0, lambda: win.history.seg_days.set_value("30"))
        later(16.0, lambda: win.nav_buttons["settings"].click())
        later(24.0, lambda: win.nav_buttons["history"].click())
        later(28.0, lambda: win.nav_buttons["monitor"].click())

    if args.scenario == "camera_live":
        def later(seconds: float, action) -> None:
            QTimer.singleShot(int(seconds * 1000), action)

        def start_record():
            if win.monitor._ready and not win.monitor._session_active:
                win.monitor._toggle_session()
            else:
                win.toast.show_message("摄像头尚未就绪，请正对镜头", "warn")

        def stop_record():
            if win.monitor._session_active:
                win.monitor._toggle_session()

        later(1.0, lambda: win.monitor._toggle_camera())
        later(7.0, start_record)
        later(10.0, lambda: win.toast.show_message("第一步：保持自然坐正，面部和双肩进入画面", "success"))
        later(20.0, lambda: win.toast.show_message("第二步：缓慢低头前倾，观察指标与建议变化", "warn"))
        later(32.0, lambda: win.toast.show_message("第三步：重新坐正，确认指标恢复", "success"))
        later(44.0, stop_record)
        later(49.0, lambda: win.monitor._toggle_camera() if win.monitor._worker is not None and not win.monitor._session_active else None)

    if args.scenario == "camera_empty":
        def later(seconds: float, action) -> None:
            QTimer.singleShot(int(seconds * 1000), action)

        def start_record():
            if win.monitor._ready and not win.monitor._session_active:
                win.monitor._toggle_session()
            else:
                win.toast.show_message("摄像头尚未就绪", "warn")

        later(1.0, lambda: win.monitor._toggle_camera())
        later(7.0, start_record)
        later(10.0, lambda: win.toast.show_message("空房间实录：无人不生成评分或有效帧", "success"))
        later(22.0, lambda: win.monitor._toggle_session() if win.monitor._session_active else None)
        later(27.0, lambda: win.monitor._toggle_camera() if win.monitor._worker is not None and not win.monitor._session_active else None)

    timer.timeout.connect(capture)
    timer.start(100)
    QTimer.singleShot(int((args.seconds + 2) * 1000), finish)
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
