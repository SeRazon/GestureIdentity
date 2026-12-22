from config import BAD_POSTURE_HOLD_SEC
from services.evaluator.base import BaseEvaluator
HEAD_FWD_MAX, NECK_MAX, TORSO_MAX, SH_DROP_MAX = 0.25, 18.0, 20.0, 0.09
SH_DROP_MAX_UPPER = SH_DROP_MAX                 # 两种模式均按肩宽归一，使用同一阈值
class PostureEvaluator(BaseEvaluator):
    mode = "posture"
    def __init__(self, ml):
        super().__init__(ml)
        self.stage = "hold"
        self.reminders = 0
        self._bad_since = None
        self.configure()

    def configure(self, sensitivity="standard", reminder_sec=BAD_POSTURE_HOLD_SEC):
        scale = {"relaxed": 1.20, "standard": 1.0, "strict": 0.85}.get(sensitivity, 1.0)
        self.head_fwd_max = HEAD_FWD_MAX * scale
        self.neck_max = NECK_MAX * scale
        self.torso_max = TORSO_MAX * scale
        self.shoulder_max = SH_DROP_MAX * scale
        self.reminder_hold_sec = max(5, min(120, int(reminder_sec)))

    def thresholds(self):
        return {"head_forward": self.head_fwd_max, "neck_tilt": self.neck_max,
                "torso_lean": self.torso_max, "shoulder_drop": self.shoulder_max}
    def _rule_stage(self, a):
        return "hold"
    def reset(self):
        super().reset()
        self.stage = "hold"
        self.reminders = 0
        self._bad_since = None
    def _violations(self, a):
        out = []
        hf = a.get("head_forward")
        if (hf is not None and hf > self.head_fwd_max) or a.get("neck_tilt", 0.0) > self.neck_max:
            out.append({"code": "head_forward", "type": "头有点低", "text": "把头抬起来一点，让耳朵回到肩膀上方", "severity": "warn", "value": hf, "threshold": self.head_fwd_max})
        if a.get("torso_lean", 0.0) > self.torso_max:
            out.append({"code": "slouch", "type": "背有点驼", "text": "挺一挺背，让腰背自然贴住椅背", "severity": "warn", "value": a["torso_lean"], "threshold": self.torso_max})
        sd_limit = self.shoulder_max
        if a.get("shoulder_drop", 0.0) > sd_limit:
            out.append({"code": "shoulder_drop", "type": "肩膀不平", "text": "放松一下肩膀，让两侧坐稳、受力均匀", "severity": "warn", "value": a["shoulder_drop"], "threshold": SH_DROP_MAX})
        return out
    def on_no_detection(self):
        """无人或关键点无效时中断持续异常，不能把空档累计成不良坐姿。"""
        self._bad_since = None

    def _on_frame_end(self, result, ts):
        # 用原始判定(form_ok)而不是限流后的 errors，否则限流空档会把计时清零
        bad = (result["form_ok"] is False) or bool(result["errors"])
        if not bad:
            self._bad_since = None                          # 姿势恢复则重新计时
            return
        if self._bad_since is None:
            self._bad_since = ts
            return
        hold = ts - self._bad_since
        if hold >= self.reminder_hold_sec:                  # 持续超阈值才提醒
            self.reminders += 1
            self.count = self.reminders
            result["events"].append({"code": "bad_posture_hold", "type": "该活动一下了", "text": f"这个姿势保持 {int(hold)} 秒了，起来动一动，或者重新坐好", "severity": "alert", "value": round(hold, 1), "threshold": self.reminder_hold_sec})
            self._bad_since = None
    def _std_rate(self):
        return round(self.good_frames / self.frames, 4) if self.frames else 0.0