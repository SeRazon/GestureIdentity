import hashlib
from dataclasses import replace
from unittest.mock import Mock, patch

import pytest

import model_manager


class Response:
    def __init__(self, data):
        self.data = data

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self):
        return self.data


def test_packaged_production_models_match_manifest():
    report = model_manager.model_report()
    assert set(report) == {"pose", "face", "object"}
    assert all(item["ready"] for item in report.values())


def test_all_real_models_load_from_unicode_path(tmp_path, monkeypatch):
    import shutil
    import config
    import services.face_expression as face_module
    import services.object_detector as object_module
    from services.face_expression import FaceExpressionEstimator
    from services.object_detector import ObjectDetectorService
    from services.pose_estimator import PoseEstimator

    target = tmp_path / "中文用户目录" / "models"
    target.mkdir(parents=True)
    for path in (config.POSE_MODEL_PATH, config.FACE_MODEL_PATH, config.OBJECT_MODEL_PATH):
        shutil.copy2(path, target / path.name)
    monkeypatch.setattr(face_module, "ensure_face_model", lambda: target / config.FACE_MODEL_PATH.name)
    monkeypatch.setattr(object_module, "ensure_object_model", lambda: target / config.OBJECT_MODEL_PATH.name)
    PoseEstimator(model_path=target / config.POSE_MODEL_PATH.name).close()
    FaceExpressionEstimator(enable_expression=False).close()
    ObjectDetectorService().close()


def test_latest_frame_capture_releases_device_and_reports_drops():
    import time
    import numpy as np
    from desktop.workers.latest_frame import LatestFrameCapture

    class Capture:
        def __init__(self):
            self.released = False
            self.count = 0

        def read(self):
            time.sleep(0.001)
            self.count += 1
            if self.count > 20:
                return False, None
            return True, np.full((2, 2, 3), self.count, dtype=np.uint8)

        def release(self):
            self.released = True

    capture = Capture()
    reader = LatestFrameCapture(capture)
    reader.start()
    time.sleep(0.02)
    frame, sequence, _error = reader.get(timeout=0.2)
    reader.close()
    assert frame is not None and sequence > 0
    assert capture.released
    assert reader.captured_frames > 0


def test_diagnostic_export_has_no_database_or_camera_frames(tmp_path, monkeypatch):
    import zipfile
    from desktop import diagnostics

    monkeypatch.setenv("GESTURE_LOG_DIR", str(tmp_path / "logs"))
    logger = diagnostics.configure_logging()
    diagnostics.log_event("test_event", safe_value=1)
    target = diagnostics.export_diagnostics(tmp_path / "diagnostic.zip")
    with zipfile.ZipFile(target) as archive:
        names = archive.namelist()
        environment = archive.read("environment.json").decode("utf-8")
        assert "environment.json" in names
        assert not any(name.endswith((".db", ".png", ".jpg", ".mp4")) for name in names)
        assert '"raw_camera_frames_included": false' in environment
    for handler in list(logger.handlers):
        handler.close()
        logger.removeHandler(handler)


def test_missing_model_never_downloads_implicitly(tmp_path, monkeypatch):
    target = tmp_path / "missing.task"
    monkeypatch.setattr(model_manager, "model_path", lambda _key: target)
    with patch("model_manager.urllib.request.urlopen") as request:
        with pytest.raises(RuntimeError, match="缺失或校验失败"):
            model_manager.ensure_model("pose")
    request.assert_not_called()


def test_explicit_download_replaces_atomically_and_bad_download_preserves_old(tmp_path, monkeypatch):
    target = tmp_path / "model.task"
    target.write_bytes(b"old-good-content")
    payload = b"new-verified-model"
    spec = replace(model_manager.MODEL_SPECS["pose"], sha256=hashlib.sha256(payload).hexdigest())
    monkeypatch.setitem(model_manager.MODEL_SPECS, "pose", spec)
    monkeypatch.setattr(model_manager, "model_path", lambda _key: target)
    with patch("model_manager.urllib.request.urlopen", return_value=Response(payload)):
        assert model_manager.ensure_model("pose", allow_download=True) == target
    assert target.read_bytes() == payload
    assert not list(tmp_path.glob("*.download"))

    with patch("model_manager.urllib.request.urlopen", return_value=Response(b"corrupt")):
        with pytest.raises(RuntimeError, match="下载失败"):
            model_manager.download_model("pose", retries=1)
    assert target.read_bytes() == payload
