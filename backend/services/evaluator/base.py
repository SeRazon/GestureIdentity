import time
from config import ERROR_COOLDOWN_SEC, LSTM_CONF_MIN, SEQ_LEN
from services.pose_features import compute_features, features_to_dict, upper_angles
class BaseEvaluator:
    mode = ""
    primary = ""
    DEPTH_CODES = frozenset()                          # 深度类提示只做实时提醒，不参与单次质量判定
    def __init__(self, ml):
        self.ml = ml
        self.count = 0
        self.stage = "up"
        self.good_reps = 0
        self.bad_reps = 0
        self.frames = 0
        self.good_frames = 0
        self.full_frames = 0
        self.upper_frames = 0
        self._side = "up"
        self._rep_min = None
        self._rep_viol = set()
        self._last_report = {}
        self._seq_buf = []
        self._rep_viol_types = {}
        self._pending_events = []
        self._score_ema = None                             # 规范度平滑值（规则评分 EMA）
    def _violations(self, a):
        return []
    def _rule_stage(self, a):
        return "up"
    def _primary_value(self, a):
        return float(a.get(self.primary, 0.0))
    def _rep_quality_ok(self, a):
        return not self._rep_viol
    def _std_rate(self):
        done = self.good_reps + self.bad_reps
        return round(self.good_reps / done, 4) if done else 1.0
    def _on_frame_end(self, result, ts):
        pass
    def _depth_short_text(self):
        return ""
    def _bad_rep_text(self):
        parts = [self._rep_viol_types[c] for c in sorted(self._rep_viol_types)]
        depth = self._depth_short_text()
        if depth:
            parts.append(depth)
        return "、".join(parts) or "动作不到位"
    def _report(self, e, ts):
        code = e["code"]                                   # 同类提示限流，避免刷屏
        if ts - self._last_report.get(code, 0.0) < ERROR_COOLDOWN_SEC:
            return None
        self._last_report[code] = ts
        return e
    def _track_rep(self, stage, ang, viol):
        if not self.primary:
            return
        p = self._primary_value(ang)
        if self._side == "down":
            self._rep_min = p if self._rep_min is None else min(self._rep_min, p)
            for v in viol:
                if v["code"] not in self.DEPTH_CODES:
                    self._rep_viol.add(v["code"])
                    self._rep_viol_types[v["code"]] = v["type"]
        if stage == "down" and self._side == "up":          # 进入屈曲：开始记录本次动作
            self._side = "down"
            self._rep_min = p
            self._rep_viol = {v["code"] for v in viol if v["code"] not in self.DEPTH_CODES}
            self._rep_viol_types = {v["code"]: v["type"] for v in viol if v["code"] not in self.DEPTH_CODES}
        elif stage == "up" and self._side == "down":        # 回到伸展：计一次
            self.count += 1
            if self._rep_quality_ok(ang):
                self.good_reps += 1
            else:
                self.bad_reps += 1
                self._pending_events.append({"code": "rep_unqualified", "type": f"第 {self.count} 次动作不达标", "text": f"第 {self.count} 次动作不达标：{self._bad_rep_text()}，请对照提示调整", "severity": "warn"})
            self._side = "up"
            self._rep_min = None
            self._rep_viol = set()
            self._rep_viol_types = {}
    def reset(self):
        self.count = 0
        self.stage = "up"
        self.good_reps = 0
        self.bad_reps = 0
        self.frames = 0
        self.good_frames = 0
        self.full_frames = 0
        self.upper_frames = 0
        self._side = "up"
        self._rep_min = None
        self._rep_viol = set()
        self._last_report = {}
        self._seq_buf = []
        self._rep_viol_types = {}
        self._pending_events = []
        self._score_ema = None
    def snapshot(self):
        return {"reps": self.count, "good_reps": self.good_reps, "bad_reps": self.bad_reps,
                "std_rate": self._std_rate(), "frames": self.frames, "good_frames": self.good_frames,
                "full_frames": self.full_frames, "upper_frames": self.upper_frames}
    def update(self, kp, ts, partial=False):
        if partial:
            ang = upper_angles(kp)                      # 仅上半身：不碰髋/腿，避免用预测关节算角度
            feats = None
        else:
            feats = compute_features(kp)
            ang = features_to_dict(feats)
        self.frames += 1
        if partial:
            self.upper_frames += 1
        else:
            self.full_frames += 1
        viol = self._violations(ang)
        stage = None
        if (not partial) and self.mode != "posture" and self.ml is not None and self.ml.lstm.available:   # 混合：LSTM 优先
            self._seq_buf.append(feats)
            if len(self._seq_buf) > SEQ_LEN:
                self._seq_buf.pop(0)
            st, conf = self.ml.lstm.predict_window(self._seq_buf)
            if st is not None and conf >= LSTM_CONF_MIN:
                stage = st
        if stage is None and self.mode != "posture":
            stage = self._rule_stage(ang)                    # 降级：角度阈值状态机
        if stage is not None:
            self._track_rep(stage, ang, viol)
            self.stage = stage
        if not viol:
            self.good_frames += 1
        # 规范度：由规则违规数量决定并做 EMA 平滑。
        # 说明：MLP 在合成数据上训练，对真人特征分布外样本会饱和输出 0/1 造成跳变，
        # 因此不参与评分；LSTM 仅用于深蹲/俯卧撑阶段识别。
        rule_score = max(0.0, 1.0 - 0.35 * len(viol))
        self._score_ema = rule_score if self._score_ema is None else self._score_ema * 0.85 + rule_score * 0.15
        form_score = self._score_ema
        form_ok = not viol                                 # 逻辑判定保持即时，展示分数用平滑值
        notifications = [x for x in (self._report(v, ts) for v in viol) if x]
        # errors 表示当前仍存在的违规，供 UI 持续展示；notifications 只承载限流后的新提示。
        # 两者必须分离，否则持续不良时建议会在冷却期消失，也会造成重复写库。
        result = {"mode": self.mode, "count": self.count, "stage": self.stage, "form_ok": form_ok,
                  "form_score": round(form_score, 3), "errors": viol, "notifications": notifications,
                  "events": self._pending_events, "stats": self.snapshot(), "angles": ang,
                  "thresholds": self.thresholds() if hasattr(self, "thresholds") else {},
                  "inference": self.ml.inference if self.ml is not None else "rule"}
        self._pending_events = []
        self._on_frame_end(result, ts)
        return result
def create_evaluator(mode, ml=None):
    from services.evaluator.squat import SquatEvaluator
    from services.evaluator.pushup import PushupEvaluator
    from services.evaluator.posture import PostureEvaluator
    cls = {"squat": SquatEvaluator, "pushup": PushupEvaluator, "posture": PostureEvaluator}[mode]
    return cls(ml)