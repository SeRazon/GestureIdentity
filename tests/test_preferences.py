from services.evaluator.posture import PostureEvaluator


def angles(neck=16.0):
    return {"neck_tilt": neck, "torso_lean": 0.0, "shoulder_drop": 0.0, "head_forward": 0.0}


def test_sensitivity_profile_changes_actual_violation():
    evaluator = PostureEvaluator(None)
    evaluator.configure("standard", 10)
    assert evaluator._violations(angles()) == []
    evaluator.configure("strict", 5)
    assert [e["code"] for e in evaluator._violations(angles())] == ["head_forward"]
    assert evaluator.thresholds()["neck_tilt"] < 18.0
    assert evaluator.reminder_hold_sec == 5


def test_relaxed_profile_requires_larger_deviation():
    evaluator = PostureEvaluator(None)
    evaluator.configure("relaxed", 12)
    assert evaluator.thresholds()["neck_tilt"] > 18.0
    assert evaluator._violations(angles(20.0)) == []
    assert evaluator.reminder_hold_sec == 12
