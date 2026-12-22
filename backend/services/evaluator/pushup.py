from services.evaluator.base import BaseEvaluator
UP_ELBOW, DOWN_ELBOW, DEPTH_ELBOW = 155.0, 115.0, 100.0   # 屈曲 115° 进入下放，100° 为达标深度
SAG_MAX, PIKE_MAX, BODY_MIN = 0.06, -0.06, 160.0
class PushupEvaluator(BaseEvaluator):
    mode = "pushup"
    primary = "elbow"
    DEPTH_CODES = frozenset({"elbow_depth"})
    def _primary_value(self, a):
        return (a["elbow_l"] + a["elbow_r"]) / 2             # 双肘均值作主角度
    def _rule_stage(self, a):
        v = self._primary_value(a)
        if v <= DOWN_ELBOW:
            return "down"
        if v >= UP_ELBOW:
            return "up"
        return "transition"
    def _violations(self, a):
        out = []
        dev = a["hip_line_dev"]                               # >0 髋低于肩-踝线(塌腰向)，<0 高于(撅臀向)
        body_bad = a["body_line"] < BODY_MIN
        if dev > SAG_MAX or (body_bad and dev >= PIKE_MAX):
            out.append({"code": "hip_sag", "type": "塌腰", "text": "塌腰：收紧核心，肩髋踝保持一条直线", "severity": "warn", "value": round(dev, 3), "threshold": SAG_MAX})
        elif dev < PIKE_MAX:
            out.append({"code": "hip_pike", "type": "撅臀", "text": "撅臀：臀部下沉，与躯干成一条直线", "severity": "warn", "value": round(dev, 3), "threshold": PIKE_MAX})
        ev = self._primary_value(a)
        # 同样只在已进入下放且接近最低点时判屈肘深度
        if self._side == "down" and self._rule_stage(a) == "down" and ev > DEPTH_ELBOW and (self._rep_min is None or ev <= self._rep_min + 3.0):
            out.append({"code": "elbow_depth", "type": "手肘弯曲不足", "text": "手肘弯曲不足：下放到胸部接近地面", "severity": "warn", "value": round(ev, 1), "threshold": DEPTH_ELBOW})
        return out
    def _rep_quality_ok(self, a):
        depth_ok = self._rep_min is not None and self._rep_min <= DEPTH_ELBOW
        return depth_ok and not (self._rep_viol & {"hip_sag", "hip_pike"})
    def _depth_short_text(self):
        if self._rep_min is not None and self._rep_min > DEPTH_ELBOW:
            return f"手肘弯曲不足（最低 {self._rep_min:.0f}°，需 ≤{DEPTH_ELBOW:.0f}°）"
        return ""