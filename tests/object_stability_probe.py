"""物体识别连续循环压力测试；不保存视频帧，明确标注循环素材。"""
from __future__ import annotations

import argparse
import ctypes
import json
import os
import statistics
import sys
import time
from pathlib import Path

import numpy as np
import psutil
from PySide6.QtCore import QCoreApplication, QTimer

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from desktop import runtime


def keep_system_awake(enabled: bool):
    if sys.platform == "win32":
        flags = 0x80000000 | (0x00000001 if enabled else 0)
        ctypes.windll.kernel32.SetThreadExecutionState(flags)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seconds", type=int, default=7200)
    parser.add_argument("--video", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    os.environ["GESTURE_LOG_DIR"] = str(args.output.parent / "object_logs")
    runtime.prepare()
    from desktop import diagnostics
    from desktop.workers.object_worker import ObjectWorker
    diagnostics.configure_logging()

    app = QCoreApplication([])
    process = psutil.Process()
    process.cpu_percent(interval=None)
    keep_system_awake(True)
    started = time.monotonic()
    stop_requested = {"at": None}
    stopping = False
    state = {"worker": None, "frames": 0, "inferred": 0, "detections": 0, "loops": 0,
             "errors": [], "latency": [], "cpu": [], "memory": [], "finished": False}
    checkpoint_path = args.output.with_suffix(".checkpoint.json")

    def write_checkpoint():
        payload = {"status": "running", "elapsed_seconds": round(time.monotonic() - started, 3),
                   "completed_loops": state["loops"], "displayed_frames": state["frames"],
                   "inferred_frames": state["inferred"], "detection_instances": state["detections"],
                   "errors": state["errors"],
                   "memory_rss_mib_last": round(state["memory"][-1], 3) if state["memory"] else None}
        temp = checkpoint_path.with_suffix(".tmp")
        temp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        temp.replace(checkpoint_path)

    def on_frame(data):
        state["frames"] += 1
        if data.get("inferred", True):
            state["inferred"] += 1
            state["detections"] += len(data.get("detections") or [])
            state["latency"].append(float(data.get("latency_ms") or 0))

    def on_failed(message):
        state["errors"].append(str(message))

    def on_playback_finished():
        if not stopping:
            state["loops"] += 1

    def on_worker_finished():
        worker = state["worker"]
        if worker is not None:
            worker.deleteLater()
            state["worker"] = None
        if not stopping and not state["finished"]:
            # 必须等上一轮 QThread 真正退出后再创建下一轮，否则会在原生层崩溃。
            QTimer.singleShot(0, start_worker)

    def start_worker():
        if stopping:
            return
        worker = ObjectWorker(str(args.video))
        state["worker"] = worker
        worker.frame.connect(on_frame)
        worker.failed.connect(on_failed)
        worker.finished_playback.connect(on_playback_finished)
        worker.finished.connect(on_worker_finished)
        worker.start()

    def sample_resources():
        state["cpu"].append(float(process.cpu_percent(interval=None)))
        state["memory"].append(float(process.memory_info().rss / 1024 / 1024))

    def finish():
        if state["finished"]:
            return
        state["finished"] = True
        resource_timer.stop()
        checkpoint_timer.stop()
        keep_system_awake(False)
        latency = state["latency"]
        memory = state["memory"]
        report = {
            "kind": "looped_short_video_stability",
            "source_video_name": args.video.name,
            "requested_seconds": args.seconds,
            "elapsed_seconds": round(time.monotonic() - started, 3),
            "stop_latency_ms": round((time.monotonic() - stop_requested["at"]) * 1000, 3) if stop_requested["at"] is not None else None,
            "sleep_prevention": "ES_SYSTEM_REQUIRED; restored before exit",
            "completed_loops": state["loops"],
            "displayed_frames": state["frames"],
            "inferred_frames": state["inferred"],
            "detection_instances": state["detections"],
            "inference_latency_p50_ms": round(float(np.percentile(latency, 50)), 3) if latency else None,
            "inference_latency_p95_ms": round(float(np.percentile(latency, 95)), 3) if latency else None,
            "cpu_percent_mean": round(statistics.mean(state["cpu"]), 3) if state["cpu"] else None,
            "memory_rss_mib_first": round(memory[0], 3) if memory else None,
            "memory_rss_mib_last": round(memory[-1], 3) if memory else None,
            "memory_rss_mib_max": round(max(memory), 3) if memory else None,
            "errors": state["errors"],
            "environment": diagnostics.environment_report(),
        }
        args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        checkpoint_path.unlink(missing_ok=True)
        print(json.dumps(report, ensure_ascii=False, indent=2), flush=True)
        app.exit(1 if state["errors"] else 0)

    def stop():
        nonlocal stopping
        if state["finished"] or stopping:
            return
        stopping = True
        stop_requested["at"] = time.monotonic()
        worker = state["worker"]
        if worker is None:
            finish()
        else:
            worker.stop()
            worker.finished.connect(finish)
            QTimer.singleShot(20000, stop_timeout)

    def stop_timeout():
        if not state["finished"]:
            on_failed("object stop timeout 20s after stop request")
            finish()

    resource_timer = QTimer()
    resource_timer.setInterval(1000)
    resource_timer.timeout.connect(sample_resources)
    resource_timer.start()
    checkpoint_timer = QTimer()
    checkpoint_timer.setInterval(60000)
    checkpoint_timer.timeout.connect(write_checkpoint)
    checkpoint_timer.start()
    write_checkpoint()
    QTimer.singleShot(args.seconds * 1000, stop)
    start_worker()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
