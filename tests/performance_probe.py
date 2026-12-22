"""真实摄像头性能探针：只采集指标，不保存画面，不写入真实历史。"""
from __future__ import annotations

import argparse
import ctypes
import json
import statistics
import sys
import time
from pathlib import Path

import numpy as np
import psutil
from PySide6.QtCore import QCoreApplication, QTimer

from desktop import runtime


def keep_system_awake(enabled: bool):
    """仅长时探针使用；结束时立即恢复系统正常休眠策略。"""
    if sys.platform == "win32":
        flags = 0x80000000 | (0x00000001 if enabled else 0)
        ctypes.windll.kernel32.SetThreadExecutionState(flags)


def percentile(values, q):
    return round(float(np.percentile(values, q)), 3) if values else None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seconds", type=int, default=30)
    parser.add_argument("--warmup", type=int, default=5)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    isolated = args.output.parent / "isolated_data"
    isolated.mkdir(parents=True, exist_ok=True)
    import os
    os.environ["GESTURE_DATA_DIR"] = str(isolated)
    os.environ["GESTURE_LOG_DIR"] = str(args.output.parent / "logs")
    runtime.prepare()

    from desktop import diagnostics
    from desktop.workers.vision_worker import VisionWorker

    diagnostics.configure_logging()
    app = QCoreApplication([])
    process = psutil.Process()
    process.cpu_percent(interval=None)
    keep_system_awake(True)
    started = time.monotonic()
    stop_requested = {"at": None}
    fps_values, latency_values, cpu_values, memory_values, errors = [], [], [], [], []
    latest = {"captured_frames": 0, "dropped_frames": 0}
    finished = {"done": False}
    checkpoint_path = args.output.with_suffix(".checkpoint.json")

    def write_checkpoint():
        payload = {"status": "running", "elapsed_seconds": round(time.monotonic() - started, 3),
                   "sample_count": len(fps_values), "captured_frames": latest["captured_frames"],
                   "dropped_frames": latest["dropped_frames"], "errors": errors,
                   "memory_rss_mib_last": round(memory_values[-1], 3) if memory_values else None}
        temp = checkpoint_path.with_suffix(".tmp")
        temp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        temp.replace(checkpoint_path)

    worker = VisionWorker(enable_expression=False)

    def on_payload(payload):
        latest["captured_frames"] = payload.get("captured_frames", 0)
        latest["dropped_frames"] = payload.get("dropped_frames", 0)
        if time.monotonic() - started < args.warmup:
            return
        if payload.get("fps"):
            fps_values.append(float(payload["fps"]))
        if payload.get("latency_ms"):
            latency_values.append(float(payload["latency_ms"]))

    def on_failed(message):
        errors.append(str(message))

    def sample_resources():
        cpu_values.append(float(process.cpu_percent(interval=None)))
        memory_values.append(float(process.memory_info().rss / 1024 / 1024))

    def finish():
        if finished["done"]:
            return
        finished["done"] = True
        resource_timer.stop()
        checkpoint_timer.stop()
        elapsed = time.monotonic() - started
        keep_system_awake(False)
        stop_latency = ((time.monotonic() - stop_requested["at"]) * 1000
                        if stop_requested["at"] is not None else None)
        report = {
            "kind": "real_camera_benchmark",
            "requested_seconds": args.seconds,
            "elapsed_seconds": round(elapsed, 3),
            "warmup_excluded_seconds": args.warmup,
            "stop_latency_ms": round(stop_latency, 3) if stop_latency is not None else None,
            "sleep_prevention": "ES_SYSTEM_REQUIRED; restored before exit",
            "sample_count": len(fps_values),
            "preview_fps_median": round(statistics.median(fps_values), 3) if fps_values else 0,
            "inference_latency_p50_ms": percentile(latency_values, 50),
            "inference_latency_p95_ms": percentile(latency_values, 95),
            "cpu_percent_mean": round(statistics.mean(cpu_values), 3) if cpu_values else None,
            "cpu_percent_max": round(max(cpu_values), 3) if cpu_values else None,
            "memory_rss_mib_median": round(statistics.median(memory_values), 3) if memory_values else None,
            "memory_rss_mib_max": round(max(memory_values), 3) if memory_values else None,
            "memory_rss_mib_first": round(memory_values[0], 3) if memory_values else None,
            "memory_rss_mib_last": round(memory_values[-1], 3) if memory_values else None,
            "captured_frames": latest["captured_frames"],
            "dropped_frames": latest["dropped_frames"],
            "errors": errors,
            "environment": diagnostics.environment_report(),
        }
        report["targets"] = {
            "preview_median_at_least_25": report["preview_fps_median"] >= 25,
            "no_errors": not errors,
        }
        args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        checkpoint_path.unlink(missing_ok=True)
        print(json.dumps(report, ensure_ascii=False, indent=2), flush=True)
        worker.deleteLater()
        app.exit(1 if errors else 0)

    worker.payload.connect(on_payload)
    worker.failed.connect(on_failed)
    worker.finished.connect(finish)
    resource_timer = QTimer()
    resource_timer.setInterval(1000)
    resource_timer.timeout.connect(sample_resources)
    resource_timer.start()
    checkpoint_timer = QTimer()
    checkpoint_timer.setInterval(60000)
    checkpoint_timer.timeout.connect(write_checkpoint)
    checkpoint_timer.start()
    write_checkpoint()
    def request_stop():
        if finished["done"] or stop_requested["at"] is not None:
            return
        stop_requested["at"] = time.monotonic()
        worker.stop()
        QTimer.singleShot(15000, stop_timeout)

    def stop_timeout():
        if not finished["done"]:
            on_failed("worker stop timeout 15s after stop request")
            finish()

    QTimer.singleShot(args.seconds * 1000, request_stop)
    worker.start()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
