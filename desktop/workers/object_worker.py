"""物体识别工作线程：读取本地视频、逐帧检测与播放控制。"""
import threading
import time

import cv2
from PySide6.QtCore import QThread, Signal
from PySide6.QtGui import QImage

from desktop import core  # noqa: F401
from config import OBJECT_EVERY_N  # noqa: E402
from services.object_detector import shared_object_detector  # noqa: E402
from services.pose_estimator import resize_frame  # noqa: E402

DISPLAY_MAX_WIDTH = 960


class ObjectWorker(QThread):
    opened = Signal(dict)              # {total, fps, width, height, name}
    frame = Signal(dict)               # {image, detections, index, total, fps, inferred}
    finished_playback = Signal()
    failed = Signal(str)

    def __init__(self, path: str, parent=None):
        super().__init__(parent)
        self.path = path
        self._paused = False
        self._seek: int | None = None
        self._lock = threading.Lock()
        self._stop_event = threading.Event()

    # ---------- 控制 ----------
    def set_paused(self, paused: bool):
        with self._lock:
            self._paused = bool(paused)

    def request_seek(self, idx: int):
        with self._lock:
            self._seek = max(0, int(idx))

    def stop(self):
        """仅请求停止，不在 UI 线程 wait；finished 由 QThread 发出。"""
        self._stop_event.set()

    def run(self):
        cap = None
        det = None
        try:
            cap = cv2.VideoCapture(self.path)
            if not cap.isOpened():
                self.failed.emit("无法打开视频文件，请确认格式受支持")
                return
            total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
            fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
            fps = fps if 5.0 <= fps <= 120.0 else 25.0
            w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
            h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
            self.opened.emit({"total": total, "fps": round(fps, 2), "width": w, "height": h,
                              "name": self.path.split("\\")[-1].split("/")[-1]})
            det = shared_object_detector()
            idx = 0
            last_dets: list[dict] = []

            while not self._stop_event.is_set():
                with self._lock:
                    seek = self._seek
                    self._seek = None
                    paused = self._paused
                if seek is not None:
                    cap.set(cv2.CAP_PROP_POS_FRAMES, seek)
                    idx = seek
                    last_dets = []
                # 暂停时不继续播放；一次 seek 仍需读取并显示目标帧。
                if paused and seek is None:
                    time.sleep(0.03)
                    continue

                t0 = time.perf_counter()
                ok, frame = cap.read()
                if not ok:
                    if not paused:
                        self.finished_playback.emit()
                    else:
                        self.failed.emit("无法读取目标帧，视频可能已损坏或编码不受支持")
                    break
                idx += 1
                frame = resize_frame(frame, DISPLAY_MAX_WIDTH)
                inferred = idx % OBJECT_EVERY_N == 0 or not last_dets
                if inferred:
                    last_dets = det.process(frame)
                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                fh, fw, _ = rgb.shape
                img = QImage(rgb.data, fw, fh, 3 * fw, QImage.Format_RGB888).copy()
                self.frame.emit({"image": img, "detections": last_dets, "index": idx,
                                 "total": total, "fps": round(fps, 2), "inferred": inferred,
                                 "latency_ms": round((time.perf_counter() - t0) * 1000, 2)})
                if not paused:
                    delay = max(0.0, 1.0 / fps - (time.perf_counter() - t0))
                    if delay:
                        time.sleep(delay)
        except Exception as exc:
            self.failed.emit(f"视频识别异常：{exc}")
        finally:
            # 检测器为进程内共享实例，由应用退出时统一关闭，避免反复创建导致原生崩溃。
            if cap is not None:
                cap.release()
