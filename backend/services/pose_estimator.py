"""MediaPipe 姿态估计与多人目标关联。"""
import base64
import time
from pathlib import Path

import cv2
import mediapipe as mp
import numpy as np
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision

from config import (FRAME_MAX_WIDTH, MIN_DETECTION_CONF, MIN_TRACKING_CONF,
                    POSE_MODEL_PATH, POSE_MODEL_URL)
from services.pose_features import keypoints_from_landmarks


def decode_frame(b64):
    try:
        buf = np.frombuffer(base64.b64decode(b64), dtype=np.uint8)
        return cv2.imdecode(buf, cv2.IMREAD_COLOR)
    except Exception:
        return None


def resize_frame(frame, max_w=FRAME_MAX_WIDTH):
    h, w = frame.shape[:2]
    if w > max_w:
        frame = cv2.resize(frame, (max_w, int(h * max_w / w)), interpolation=cv2.INTER_AREA)
    return frame


def ensure_pose_model():
    from model_manager import ensure_model
    return ensure_model("pose")


class PoseEstimator:
    def __init__(self, model_path=None):
        model = model_path or ensure_pose_model()
        opts = vision.PoseLandmarkerOptions(
            base_options=mp_python.BaseOptions(model_asset_buffer=Path(model).read_bytes()),
            running_mode=vision.RunningMode.VIDEO, num_poses=2,
            min_pose_detection_confidence=MIN_DETECTION_CONF,
            min_pose_presence_confidence=MIN_TRACKING_CONF,
            min_tracking_confidence=MIN_TRACKING_CONF)
        self._lm = vision.PoseLandmarker.create_from_options(opts)
        self._ts = 0
        self.people_count = 0
        self._target_signature = None
        self._target_misses = 0

    @staticmethod
    def _signature(pose):
        xs = np.array([p.x for p in pose], dtype=float)
        ys = np.array([p.y for p in pose], dtype=float)
        width = max(float(xs.max() - xs.min()), 1e-4)
        height = max(float(ys.max() - ys.min()), 1e-4)
        return np.array([(xs.max() + xs.min()) / 2, (ys.max() + ys.min()) / 2, width, height])

    @staticmethod
    def _association_cost(a, b):
        # 位置和尺度联合匹配；目标微小移动远小于换到另一人的代价。
        return float(np.linalg.norm(a[:2] - b[:2]) + 0.6 * np.linalg.norm(a[2:] - b[2:]))

    def _best_new_target(self, poses):
        best, best_score = poses[0], -1.0
        for pose in poses:
            cx, _cy, width, height = self._signature(pose)
            score = width * height * (1.0 - 0.9 * abs(cx - 0.5))
            if score > best_score:
                best, best_score = pose, score
        return best

    def _select_pose(self, poses):
        """关联上一目标；不确定时返回 None，暂停评分而不是静默换人。"""
        if not poses:
            self._target_misses += 1
            if self._target_misses > 5:
                self._target_signature = None
            return None
        signatures = [self._signature(p) for p in poses]
        if self._target_signature is None:
            index = poses.index(self._best_new_target(poses))
            self._target_signature = signatures[index]
            self._target_misses = 0
            return poses[index]

        costs = [self._association_cost(self._target_signature, sig) for sig in signatures]
        index = int(np.argmin(costs))
        if costs[index] > 0.42:
            self._target_misses += 1
            if self._target_misses <= 5:
                return None
            # 连续多帧找不到原目标后才允许重新捕获。
            index = poses.index(self._best_new_target(poses))
            self._target_signature = signatures[index]
            self._target_misses = 0
            return poses[index]

        self._target_signature = self._target_signature * 0.65 + signatures[index] * 0.35
        self._target_misses = 0
        return poses[index]

    def process(self, bgr):
        rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
        now = int(time.monotonic() * 1000)  # VIDEO 模式要求时间戳单调递增
        self._ts = now if now > self._ts else self._ts + 1
        img = mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(rgb))
        res = self._lm.detect_for_video(img, self._ts)
        poses = res.pose_landmarks or []
        self.people_count = len(poses)
        lms = self._select_pose(poses)
        if lms is None:
            return None, None
        h, w = bgr.shape[:2]
        kp = keypoints_from_landmarks(lms, w / h)
        ui = []
        for landmark in lms:
            visibility = getattr(landmark, "visibility", None)
            ui.append({"x": round(landmark.x, 4), "y": round(landmark.y, 4),
                       "v": round(float(visibility) if visibility is not None else 1.0, 3)})
        return kp, ui

    def close(self):
        self._lm.close()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()
