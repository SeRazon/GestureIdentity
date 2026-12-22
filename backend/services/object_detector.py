"""物体检测：MediaPipe ObjectDetector（EfficientDet-Lite0，COCO 80 类）。"""
import threading
import time

import cv2
import mediapipe as mp
import numpy as np
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision

from config import OBJECT_MODEL_PATH, OBJECT_MODEL_URL, OBJECT_SCORE_TH

COCO_ZH = {
    "person": "人", "bicycle": "自行车", "car": "汽车", "motorcycle": "摩托车", "airplane": "飞机",
    "bus": "公交车", "train": "火车", "truck": "卡车", "boat": "船", "traffic light": "红绿灯",
    "fire hydrant": "消防栓", "stop sign": "停止标志", "parking meter": "停车计时器", "bench": "长椅",
    "bird": "鸟", "cat": "猫", "dog": "狗", "horse": "马", "sheep": "羊", "cow": "牛",
    "elephant": "大象", "bear": "熊", "zebra": "斑马", "giraffe": "长颈鹿", "backpack": "背包",
    "umbrella": "雨伞", "handbag": "手提包", "tie": "领带", "suitcase": "行李箱", "frisbee": "飞盘",
    "skis": "滑雪板", "snowboard": "单板滑雪", "sports ball": "球", "kite": "风筝", "baseball bat": "球棒",
    "baseball glove": "棒球手套", "skateboard": "滑板", "surfboard": "冲浪板", "tennis racket": "网球拍",
    "bottle": "瓶子", "wine glass": "酒杯", "cup": "杯子", "fork": "叉子", "knife": "刀",
    "spoon": "勺子", "bowl": "碗", "banana": "香蕉", "apple": "苹果", "sandwich": "三明治",
    "orange": "橙子", "broccoli": "西兰花", "carrot": "胡萝卜", "hot dog": "热狗", "pizza": "披萨",
    "donut": "甜甜圈", "cake": "蛋糕", "chair": "椅子", "couch": "沙发", "potted plant": "盆栽",
    "bed": "床", "dining table": "餐桌", "toilet": "马桶", "tv": "电视", "laptop": "笔记本电脑",
    "mouse": "鼠标", "remote": "遥控器", "keyboard": "键盘", "cell phone": "手机", "microwave": "微波炉",
    "oven": "烤箱", "toaster": "烤面包机", "sink": "水槽", "refrigerator": "冰箱", "book": "书",
    "clock": "时钟", "vase": "花瓶", "scissors": "剪刀", "teddy bear": "玩具熊", "hair drier": "吹风机",
    "toothbrush": "牙刷",
}

def _valid_tflite(path) -> bool:
    try:
        if path.stat().st_size < 1_000_000:
            return False
        with open(path, "rb") as f:
            head = f.read(8)
        return b"TFL3" in head
    except OSError:
        return False

def ensure_object_model():
    from model_manager import ensure_model
    return ensure_model("object")

class ObjectDetectorService:
    def __init__(self, score_threshold: float = OBJECT_SCORE_TH, max_results: int = 8):
        model = ensure_object_model()
        opts = vision.ObjectDetectorOptions(
            base_options=mp_python.BaseOptions(model_asset_buffer=model.read_bytes()),
            running_mode=vision.RunningMode.VIDEO,
            score_threshold=score_threshold,
            max_results=max_results,
        )
        self._det = vision.ObjectDetector.create_from_options(opts)
        self._ts = 0
    def process(self, bgr) -> list[dict]:
        h, w = bgr.shape[:2]
        rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
        now = int(time.time() * 1000)
        self._ts = now if now > self._ts else self._ts + 1
        img = mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(rgb))
        res = self._det.detect_for_video(img, self._ts)
        out = []
        for d in res.detections:
            if not d.categories:
                continue
            cat = d.categories[0]
            bb = d.bounding_box
            out.append({
                "label": COCO_ZH.get(cat.category_name, cat.category_name),
                "raw": cat.category_name,
                "score": round(float(cat.score), 3),
                # 归一化坐标，前端按画面尺寸映射，避免缩放错位
                "box": [bb.origin_x / w, bb.origin_y / h, bb.width / w, bb.height / h],
            })
        out.sort(key=lambda x: x["score"], reverse=True)
        return out

    def close(self):
        self._det.close()

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()


# 进程内共享一个检测器：MediaPipe 在同一进程反复创建/销毁 ObjectDetector 会触发
# 原生层崩溃（0xC0000409），而连续播放本就会重复进入识别页。
_shared = None
_shared_lock = threading.Lock()


def shared_object_detector() -> ObjectDetectorService:
    global _shared
    with _shared_lock:
        if _shared is None:
            _shared = ObjectDetectorService()
        return _shared


def close_shared_detector():
    global _shared
    with _shared_lock:
        if _shared is not None:
            try:
                _shared.close()
            finally:
                _shared = None
