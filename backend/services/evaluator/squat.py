from services.evaluator.base import BaseEvaluator
UP_KNEE, DOWN_KNEE, DEPTH_KNEE = 155.0, 130.0, 110.0   # 屈曲 130° 进入下蹲，110° 为达标深度
VALGUS_MAX, TORSO_MAX = 0.12, 45.0
class SquatEvaluator(BaseEvaluator):
    mode = "squat"
    primary = "knee"
    DEPTH_CODES = frozenset({"depth_low"})
    def _primary_value(self, a):
        return (a["knee_l"] + a["knee_r"]) / 2               # 双膝均值作主角度
    def _rule_stage(self, a):
        v = self._primary_value(a)
        if v <= DOWN_KNEE:
            return "down"
        if v >= UP_KNEE:
            return "up"
        return "transition"
    def _violations(self, a):
        out = []
        kd = max(a["knee_dev_l"], a["knee_dev_r"])
        if kd > VALGUS_MAX and a["shoulder_width"] > 0.25:      # 仅正面视角判定内扣，侧视天然膝前凸
            out.append({"code": "knee_valgus", "type": "膝盖内扣", "text": "膝盖内扣：起身时将膝盖对准脚尖方向", "severity": "warn", "value": kd, "threshold": VALGUS_MAX})
        kv = self._primary_value(a)
        # 只在已进入下潜且接近最低点时判深度（进入瞬间与上升途中都不判）
        if self._side == "down" and self._rule_stage(a) == "down" and kv > DEPTH_KNEE and (self._rep_min is None or kv <= self._rep_min + 3.0):
            out.append({"code": "depth_low", "type": "下蹲深度不足", "text": "下蹲深度不足：蹲至大腿接近水平", "severity": "warn", "value": round(kv, 1), "threshold": DEPTH_KNEE})
        if a["torso_lean"] > TORSO_MAX:
            out.append({"code": "torso_forward", "type": "躯干过度前倾", "text": "躯干过度前倾：挺胸收腹，重心放在脚掌", "severity": "warn", "value": a["torso_lean"], "threshold": TORSO_MAX})
        return out
    def _rep_quality_ok(self, a):
        depth_ok = self._rep_min is not None and self._rep_min <= DEPTH_KNEE
        return depth_ok and not (self._rep_viol & {"knee_valgus", "torso_forward"})
    def _depth_short_text(self):
        if self._rep_min is not None and self._rep_min > DEPTH_KNEE:
            return f"下蹲深度不足（最低 {self._rep_min:.0f}°，需 ≤{DEPTH_KNEE:.0f}°）"
        return ""