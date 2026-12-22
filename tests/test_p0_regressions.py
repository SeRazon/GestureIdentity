from pathlib import Path

import numpy as np
import pytest
from PySide6.QtCore import QRectF
from PySide6.QtGui import QImage

from backend.services.evaluator.posture import PostureEvaluator
from backend.services.pose_features import P_IDX
from desktop.pages.monitor_page import MonitorPage
from desktop.pages.object_page import ObjectPage
from desktop.widgets.camera_view import CameraView
from desktop.workers.object_worker import ObjectWorker


def test_monitor_reset_clears_expression_without_undefined_variable(qtbot):
    page = MonitorPage()
    qtbot.addWidget(page)
    page._reset_ui()
    assert page.expr_conf.text() == ""


def test_monitor_empty_tips_do_not_reference_missing_dot(qtbot):
    page = MonitorPage()
    qtbot.addWidget(page)
    page._render_tips([])
    assert page.tip_empty_wrap.isVisible() or not page.isVisible()


def test_preview_statistics_are_not_presented_as_current_session(qtbot):
    page = MonitorPage()
    qtbot.addWidget(page)
    payload = {"view": "ok", "count": 7, "stats": {"std_rate": 0.4, "frames": 10}}
    page._on_payload(payload)
    assert page.count_lb.text() == "0"
    assert page.rate_lb.text() == "标准率 —"
    page._session_active = True
    page._on_payload(payload)
    assert page.count_lb.text() == "7"
    assert page.rate_lb.text() == "标准率 40%"


def test_no_person_does_not_show_good_posture_advice(qtbot):
    page = MonitorPage()
    qtbot.addWidget(page)
    page._worker = object()
    page._view = "none"
    page._render_tips([])
    assert "未检测到有效人体" in page.tip_empty_lb.text()


class RecordingPainter:
    def __init__(self):
        self.draw_calls = []

    def setPen(self, *_):
        pass

    def setBrush(self, *_):
        pass

    def drawLine(self, *_):
        self.draw_calls.append("line")

    def drawEllipse(self, *_):
        self.draw_calls.append("ellipse")


def test_zero_visibility_landmarks_are_never_drawn(qtbot):
    view = CameraView()
    qtbot.addWidget(view)
    painter = RecordingPainter()
    landmarks = [{"x": 0.5, "y": 0.5, "v": 0.0} for _ in range(33)]
    view._paint_skeleton(painter, QRectF(0, 0, 640, 480), landmarks)
    assert painter.draw_calls == []


def make_keypoints():
    points = {name: np.array([0.5, 0.5], dtype=np.float64) for name in P_IDX}
    points["ear_l"] = np.array([0.45, 0.2])
    points["ear_r"] = np.array([0.55, 0.2])
    points["hip_l"] = np.array([0.45, 0.8])
    points["hip_r"] = np.array([0.55, 0.8])
    points["ank_l"] = np.array([0.45, 1.2])
    points["ank_r"] = np.array([0.55, 1.2])
    return points


class PersistentIssuePosture(PostureEvaluator):
    def _violations(self, _angles):
        return [{"code": "test_issue", "type": "测试问题", "text": "保持显示", "severity": "warn", "value": 1.0}]


def test_active_violation_does_not_disappear_during_notification_cooldown():
    evaluator = PersistentIssuePosture(None)
    first = evaluator.update(make_keypoints(), 10.0)
    second = evaluator.update(make_keypoints(), 11.0)
    assert [e["code"] for e in first["errors"]] == ["test_issue"]
    assert [e["code"] for e in second["errors"]] == ["test_issue"]


def test_object_cumulative_count_only_changes_on_inference_frames(qtbot):
    page = ObjectPage()
    qtbot.addWidget(page)
    image = QImage(4, 4, QImage.Format_RGB888)
    image.fill(0)
    detection = {"label": "杯子", "score": 0.9, "box": [0, 0, 1, 1]}
    base = {"image": image, "detections": [detection], "total": 4}
    page._on_frame({**base, "index": 1, "inferred": True})
    page._on_frame({**base, "index": 2, "inferred": False})
    assert page._det_frames == 1


def test_slider_value_change_requests_seek_without_worker(qtbot):
    from unittest.mock import Mock
    page = ObjectPage()
    qtbot.addWidget(page)
    page._total = 1104
    page._fps = 24.0
    page._worker = type("Worker", (), {"request_seek": Mock()})()
    page.slider.setRange(0, 1103)
    page.slider.setValue(200)
    page._worker.request_seek.assert_called_once_with(200)
    assert page.time_lb.text().startswith("00:08")


class FakeCapture:
    def __init__(self, _path):
        self.pos = 0

    def isOpened(self):
        return True

    def get(self, prop):
        import cv2
        return {cv2.CAP_PROP_FRAME_COUNT: 4, cv2.CAP_PROP_FPS: 25.0,
                cv2.CAP_PROP_FRAME_WIDTH: 4, cv2.CAP_PROP_FRAME_HEIGHT: 4}.get(prop, 0)

    def set(self, prop, value):
        import cv2
        if prop == cv2.CAP_PROP_POS_FRAMES:
            self.pos = int(value)
        return True

    def read(self):
        if self.pos >= 4:
            return False, None
        self.pos += 1
        return True, np.zeros((4, 4, 3), dtype=np.uint8)

    def release(self):
        pass


class FakeDetector:
    def process(self, _frame):
        return []

    def close(self):
        pass


def test_paused_seek_emits_the_requested_frame(qtbot, monkeypatch):
    monkeypatch.setattr("desktop.workers.object_worker.cv2.VideoCapture", FakeCapture)
    monkeypatch.setattr("desktop.workers.object_worker.shared_object_detector", FakeDetector)
    worker = ObjectWorker("dummy.mp4")
    worker.set_paused(True)
    worker.opened.connect(lambda _info: worker.request_seek(1))
    try:
        with qtbot.waitSignal(worker.frame, timeout=800) as signal:
            worker.start()
        assert signal.args[0]["index"] == 2
    finally:
        worker.stop()


def test_object_detector_is_shared_across_playbacks(monkeypatch):
    import services.object_detector as object_module

    class Counting:
        created = 0
        closed = 0

        def __init__(self):
            Counting.created += 1

        def close(self):
            Counting.closed += 1

    monkeypatch.setattr(object_module, "ObjectDetectorService", Counting)
    monkeypatch.setattr(object_module, "_shared", None)
    first = object_module.shared_object_detector()
    second = object_module.shared_object_detector()
    assert first is second
    assert Counting.created == 1
    object_module.close_shared_detector()
    assert Counting.closed == 1
    assert object_module.shared_object_detector() is not first
    assert Counting.created == 2
    object_module.close_shared_detector()


def test_packaged_selftest_failure_must_fail_build():
    root = Path(__file__).parents[1]
    script = (root / "packaging" / "build_exe.bat").read_text(encoding="utf-8")
    release = (root / "packaging" / "release.py").read_text(encoding="utf-8")
    assert "packaging\\release.py" in script
    assert "if errorlevel 1 exit /b 1" in script
    assert '"4/7 打包后隔离 selftest"' in release
    assert 'if result.returncode:' in release
    assert 'raise RuntimeError(f"{name}失败' in release


def test_degree_metrics_display_one_decimal_and_reference_labels(qtbot):
    page = MonitorPage()
    qtbot.addWidget(page)
    page._on_payload({
        "view": "ok",
        "angles": {"neck_tilt": 18.4, "torso_lean": 12.0, "body_line": 168.5, "hip_line_dev": 0.02},
        "thresholds": {"neck_tilt": 18.0, "torso_lean": 20.0},
    })
    assert page._metrics["neck_tilt"].value.text() == "18.4"
    assert "参考" in page._metrics["body_line"].name.text()
    assert "参考" in page._metrics["hip_line_dev"].name.text()
