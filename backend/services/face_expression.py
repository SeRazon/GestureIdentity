import time
import cv2
import mediapipe as mp
import numpy as np
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision
from config import EXPR_SWITCH_HOLD, FACE_EVERY_N, FACE_MIN_CONF, FACE_MODEL_PATH, FACE_MODEL_URL
EMOJIS = {"happy": "😊", "sad": "😢", "angry": "😠", "surprised": "😲", "neutral": "😐"}
LABELS = {"happy": "开心", "sad": "伤心", "angry": "生气", "surprised": "惊讶", "neutral": "平静"}
CLASS_TH = 0.32                    # 低于此分归为平静
def ensure_face_model():
    from model_manager import ensure_model
    return ensure_model("face")
def _g(b, *names):
    return sum(b.get(n, 0.0) for n in names) / len(names)
def raw_emotion_scores(b):
    # 52 个 ARKit 风格 blendshape -> 五类情绪的原生打分
    happy = 0.55 * _g(b, "mouthSmileLeft", "mouthSmileRight") + 0.25 * _g(b, "cheekSquintLeft", "cheekSquintRight") + 0.20 * _g(b, "eyeSquintLeft", "eyeSquintRight")
    sad = 0.45 * _g(b, "mouthFrownLeft", "mouthFrownRight") + 0.35 * b.get("browInnerUp", 0.0) + 0.20 * _g(b, "mouthShrugLower", "mouthShrugUpper")
    angry = 0.45 * _g(b, "browDownLeft", "browDownRight") + 0.30 * _g(b, "mouthPressLeft", "mouthPressRight") + 0.25 * _g(b, "noseSneerLeft", "noseSneerRight")
    surprised = 0.55 * b.get("jawOpen", 0.0) + 0.25 * b.get("browInnerUp", 0.0) + 0.20 * _g(b, "eyeWideLeft", "eyeWideRight")
    strongest = max(happy, sad, angry, surprised)
    neutral = max(0.0, 1.0 - strongest)          # 越没有夸张表情越接近平静
    return {"happy": round(happy, 3), "sad": round(sad, 3), "angry": round(angry, 3), "surprised": round(surprised, 3), "neutral": round(neutral, 3)}
class FaceExpressionEstimator:
    def __init__(self, enable_expression=True):
        self.enable_expression = enable_expression
        self.last_present = False
        model = ensure_face_model()
        opts = vision.FaceLandmarkerOptions(base_options=mp_python.BaseOptions(model_asset_buffer=model.read_bytes()), running_mode=vision.RunningMode.VIDEO, num_faces=1, output_face_blendshapes=enable_expression, output_facial_transformation_matrixes=False, min_face_detection_confidence=FACE_MIN_CONF, min_face_presence_confidence=FACE_MIN_CONF, min_tracking_confidence=FACE_MIN_CONF)
        self._lm = vision.FaceLandmarker.create_from_options(opts)
        self._ts = 0
        self._ema = {}
        self._label = "neutral"
        self._candidate = "neutral"
        self._cand_count = 0
    def _smooth(self, scores, alpha=0.45):
        if not self._ema:
            self._ema = dict(scores)
            return dict(scores)
        for k, v in scores.items():
            self._ema[k] = self._ema.get(k, v) * (1 - alpha) + v * alpha
        return dict(self._ema)
    def _decide(self, scores):
        best = max(("happy", "sad", "angry", "surprised"), key=lambda k: scores[k])
        label = best if scores[best] >= CLASS_TH and scores[best] >= scores["neutral"] else "neutral"
        if label == self._label:
            self._candidate, self._cand_count = label, 0
            return self._label
        if label == self._candidate:                 # 需连续命中才切换
            self._cand_count += 1
        else:
            self._candidate, self._cand_count = label, 1
        if self._cand_count >= EXPR_SWITCH_HOLD:
            self._label = label
            self._cand_count = 0
        return self._label
    def process(self, bgr):
        rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
        now = int(time.time() * 1000)
        self._ts = now if now > self._ts else self._ts + 1
        img = mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(rgb))
        res = self._lm.detect_for_video(img, self._ts)
        self.last_present = bool(res.face_landmarks)
        if not self.enable_expression or not res.face_blendshapes:
            return None                              # 只校验入场，或未检测到人脸
        b = {c.category_name: float(c.score) for c in res.face_blendshapes[0]}
        scores = self._smooth(raw_emotion_scores(b))
        label = self._decide(scores)
        return {"label": label, "emoji": EMOJIS[label], "text": LABELS[label], "score": round(scores[label], 3), "scores": {k: round(v, 3) for k, v in scores.items()}}
    def close(self):
        self._lm.close()
    def __enter__(self):
        return self
    def __exit__(self, *a):
        self.close()
