from types import SimpleNamespace
import time

import numpy as np

import database
from desktop.workers.vision_worker import VisionWorker
from services.pose_features import P_IDX


class LoopbackCapture:
    def __init__(self, *_args):
        self.released = False

    def isOpened(self):
        return True

    def set(self, *_args):
        return True

    def read(self):
        time.sleep(1 / 60)  # 模拟真实摄像头，避免无限帧淹没 Qt 事件队列
        return True, np.zeros((48, 64, 3), dtype=np.uint8)

    def release(self):
        self.released = True


class NoPersonPose:
    people_count = 0

    def process(self, _frame):
        return None, None

    def close(self):
        pass


class NoFace:
    last_present = False

    def __init__(self, *_args):
        pass

    def process(self, _frame):
        return None

    def close(self):
        pass


def test_twenty_camera_record_end_cycles_leave_no_open_session(qtbot, monkeypatch, tmp_path):
    db_path = tmp_path / "lifecycle.db"
    monkeypatch.setattr(database, "DB_PATH", db_path)
    monkeypatch.setattr(database, "_conn", None)
    database.init_db()
    monkeypatch.setattr("desktop.workers.vision_worker.cv2.VideoCapture", LoopbackCapture)
    monkeypatch.setattr("desktop.workers.vision_worker.PoseEstimator", NoPersonPose)
    monkeypatch.setattr("desktop.workers.vision_worker.FaceExpressionEstimator", NoFace)
    monkeypatch.setattr("desktop.workers.vision_worker.get_ml", lambda: SimpleNamespace(inference="rule"))

    for cycle in range(20):
        worker = VisionWorker(enable_expression=False)
        errors = []
        worker.failed.connect(errors.append)
        with qtbot.waitSignal(worker.payload, timeout=2000):
            worker.start()
        with qtbot.waitSignal(worker.session_started, timeout=2000):
            worker.request_start_session()
        with qtbot.waitSignal(worker.session_ended, timeout=2000):
            worker.request_end_session()
        with qtbot.waitSignal(worker.finished, timeout=2000):
            worker.stop()
        worker.deleteLater()
        assert not errors, f"第 {cycle + 1} 轮出现错误：{errors}"

    sessions, total = database.list_sessions(limit=30)
    assert total == 20
    assert all(row["duration_sec"] is not None for row in sessions)
    assert all(row["status"] == "finished" for row in sessions)


class FalsePositivePose:
    people_count = 1

    def process(self, _frame):
        kp = {name: np.array([0.5, 0.5], dtype=float) for name in P_IDX}
        ui = [{"x": 0.5, "y": 0.5, "v": 1.0} for _ in range(33)]
        return kp, ui

    def close(self):
        pass


def test_pose_false_positive_without_real_face_is_not_an_effective_frame(qtbot, monkeypatch):
    monkeypatch.setattr("desktop.workers.vision_worker.cv2.VideoCapture", LoopbackCapture)
    monkeypatch.setattr("desktop.workers.vision_worker.PoseEstimator", FalsePositivePose)
    monkeypatch.setattr("desktop.workers.vision_worker.FaceExpressionEstimator", NoFace)
    monkeypatch.setattr("desktop.workers.vision_worker.get_ml", lambda: SimpleNamespace(inference="rule"))
    worker = VisionWorker(enable_expression=False)
    try:
        with qtbot.waitSignal(worker.payload, timeout=2000) as signal:
            worker.start()
        payload = signal.args[0]
        assert payload["view"] == "none"
        assert payload["stats"]["frames"] == 0
    finally:
        with qtbot.waitSignal(worker.finished, timeout=2000):
            worker.stop()
        worker.deleteLater()
