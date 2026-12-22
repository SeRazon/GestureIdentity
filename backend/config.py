import os
from pathlib import Path

APP_VERSION = "3.0.0"
BASE_DIR = Path(__file__).resolve().parent
# 打包为 exe 后资源目录只读、数据需可写：由 desktop/runtime.py 通过环境变量注入
DATA_DIR = Path(os.environ.get("GESTURE_DATA_DIR") or (BASE_DIR / "data"))
MODELS_DIR = Path(os.environ.get("GESTURE_MODELS_DIR") or (BASE_DIR / "models"))
DATA_DIR.mkdir(parents=True, exist_ok=True)
MODELS_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH = DATA_DIR / "pose.db"
JPEG_QUALITY = 70                  # 前端抽帧建议质量
FRAME_MAX_WIDTH = 640              # 送推理前按最长边缩放
POSE_MODEL_PATH = MODELS_DIR / "pose_landmarker_full.task"
POSE_MODEL_URL = "https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_full/float16/latest/pose_landmarker_full.task"
FACE_MODEL_PATH = MODELS_DIR / "face_landmarker.task"
FACE_MODEL_URL = "https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/latest/face_landmarker.task"
OBJECT_MODEL_PATH = MODELS_DIR / "efficientdet_lite0.tflite"
OBJECT_MODEL_URL = "https://storage.googleapis.com/mediapipe-models/object_detector/efficientdet_lite0/float32/latest/efficientdet_lite0.tflite"
OBJECT_SCORE_TH = 0.40             # 物体检测置信度阈值
OBJECT_EVERY_N = 2                 # 每 N 帧做一次检测
FACE_EVERY_N = 3                   # 每 N 帧跑一次表情识别（约 4.3Hz），控制 CPU 开销
FACE_MIN_CONF = 0.5
EXPR_SWITCH_HOLD = 2               # 连续 N 次同标签才切换，抑制抖动
MIN_DETECTION_CONF = 0.5
MIN_TRACKING_CONF = 0.5
MLP_WEIGHTS = MODELS_DIR / "mlp_static.pt"
LSTM_WEIGHTS = MODELS_DIR / "lstm_stage.pt"
SEQ_LEN = 16                       # LSTM 时序窗口长度
LSTM_CONF_MIN = 0.5                # 置信度低于此值回退规则判定
ERROR_COOLDOWN_SEC = 2.0           # 同类纠错提示最小间隔
BAD_POSTURE_HOLD_SEC = 10.0        # 持续不良坐姿提醒阈值