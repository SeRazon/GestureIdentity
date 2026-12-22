import numpy as np

from services.evaluator.posture import PostureEvaluator
from services.pose_features import P_IDX, view_state


def keypoints():
    kp = {name: np.array([0.5, 0.5], dtype=float) for name in P_IDX}
    kp.update(ear_l=np.array([0.45, 0.2]), ear_r=np.array([0.55, 0.2]),
              sh_l=np.array([0.4, 0.5]), sh_r=np.array([0.6, 0.5]),
              hip_l=np.array([0.4, 1.0]), hip_r=np.array([0.6, 1.0]),
              ank_l=np.array([0.4, 1.6]), ank_r=np.array([0.6, 1.6]))
    return kp


def test_no_person_has_no_evaluable_view():
    assert view_state(None) == "none"
    assert view_state([]) == "none"
    assert PostureEvaluator(None).snapshot()["std_rate"] == 0.0


def test_upper_mode_exposes_only_valid_neck_and_shoulder_metrics():
    evaluator = PostureEvaluator(None)
    result = evaluator.update(keypoints(), 1.0, partial=True)
    assert set(result["angles"]) == {"neck_tilt", "shoulder_drop"}
    assert result["stats"]["upper_frames"] == 1
    assert result["stats"]["full_frames"] == 0
    assert "torso_lean" not in result["angles"]
    assert "head_forward" not in result["angles"]


def test_full_and_upper_frames_are_counted_separately():
    evaluator = PostureEvaluator(None)
    evaluator.update(keypoints(), 1.0, partial=False)
    evaluator.update(keypoints(), 2.0, partial=True)
    stats = evaluator.snapshot()
    assert stats["frames"] == 2
    assert stats["full_frames"] == 1
    assert stats["upper_frames"] == 1


def test_no_detection_breaks_bad_posture_hold():
    evaluator = PostureEvaluator(None)
    evaluator.configure(reminder_sec=5)
    kp = keypoints()
    kp["ear_l"] = np.array([0.70, 0.50])
    kp["ear_r"] = np.array([0.80, 0.50])
    evaluator.update(kp, 1.0, partial=True)
    evaluator.on_no_detection()
    result = evaluator.update(kp, 30.0, partial=True)
    assert result["events"] == []
    assert result["count"] == 0
