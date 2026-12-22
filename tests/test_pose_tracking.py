from types import SimpleNamespace

import numpy as np
import pytest

from services.pose_estimator import PoseEstimator
from services.pose_features import P_IDX, compute_features, upper_angles


def person(cx: float, width: float = 0.2):
    points = []
    for i in range(33):
        x = cx + ((i % 3) - 1) * width / 3
        y = 0.2 + (i // 3) * 0.04
        points.append(SimpleNamespace(x=x, y=y, visibility=1.0))
    return points


def bare_estimator():
    est = PoseEstimator.__new__(PoseEstimator)
    est._target_signature = None
    est._target_misses = 0
    return est


def test_locked_person_does_not_jump_when_other_person_becomes_larger():
    est = bare_estimator()
    first = est._select_pose([person(0.30, 0.30), person(0.70, 0.20)])
    assert first[0].x < 0.5
    # 交换模型返回顺序，并放大另一人；目标仍应保持在左侧原人物。
    second = est._select_pose([person(0.70, 0.40), person(0.30, 0.18)])
    assert second[0].x < 0.5


def test_uncertain_replacement_pauses_instead_of_silently_switching():
    est = bare_estimator()
    est._select_pose([person(0.30)])
    result = est._select_pose([person(0.90)])
    assert result is None


def make_keypoints():
    kp = {name: np.array([0.5, 0.5], dtype=float) for name in P_IDX}
    kp.update(sh_l=np.array([0.25, 0.3]), sh_r=np.array([0.75, 0.4]),
              ear_l=np.array([0.45, 0.1]), ear_r=np.array([0.55, 0.1]),
              hip_l=np.array([0.4, 1.3]), hip_r=np.array([0.6, 1.3]),
              ank_l=np.array([0.4, 2.0]), ank_r=np.array([0.6, 2.0]))
    return kp


def test_full_and_upper_shoulder_drop_use_same_normalization():
    kp = make_keypoints()
    full = compute_features(kp)
    from services.pose_features import FEATURE_NAMES
    full_drop = full[FEATURE_NAMES.index("shoulder_drop")]
    upper_drop = upper_angles(kp)["shoulder_drop"]
    assert full_drop == pytest.approx(upper_drop, abs=1e-6)
