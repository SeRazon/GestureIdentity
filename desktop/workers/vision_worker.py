"""推理工作线程：摄像头采集、姿态/表情推理、评估与会话落库。

UI 线程只发送命令并接收最新结果。停止采用事件通知，资源释放和会话结账完成后再
通过 QThread.finished 通知页面，禁止在 UI 线程阻塞等待或强制 terminate。
"""
import threading
import time
from collections import deque

import cv2
from PySide6.QtCore import QThread, Signal
from PySide6.QtGui import QImage

from desktop import core  # noqa: F401  确保 backend 已注入 sys.path
from desktop.workers.latest_frame import LatestFrameCapture  # noqa: E402
from config import FACE_EVERY_N  # noqa: E402
from ml.infer import get_ml  # noqa: E402
from services.evaluator.base import create_evaluator  # noqa: E402
from services.face_expression import FaceExpressionEstimator  # noqa: E402
from services.pose_estimator import PoseEstimator, resize_frame  # noqa: E402
from services.pose_features import view_state  # noqa: E402
from services.session_service import SessionService  # noqa: E402

DISPLAY_MAX_WIDTH = 880


class VisionWorker(QThread):
    payload = Signal(dict)
    session_started = Signal(dict)
    session_ended = Signal(dict)
    failed = Signal(str)

    def __init__(self, camera_index: int = 0, enable_expression: bool = True,
                 sensitivity: str = "standard", reminder_sec: int = 10, parent=None):
        super().__init__(parent)
        self.camera_index = camera_index
        self.enable_expression = enable_expression
        self.sensitivity = sensitivity
        self.reminder_sec = reminder_sec
        self._cmd: str | None = None
        self._lock = threading.Lock()
        self._stop_event = threading.Event()
        self._session = SessionService()
        self._frame_idx = 0
        self._last_latency = 0.0
        self._expr_state = {"last": None, "miss": 0, "face_present": False, "face_misses": 0}

    # ---------- 供 UI 线程调用 ----------
    def request_start_session(self):
        with self._lock:
            self._cmd = "start"

    def request_end_session(self):
        with self._lock:
            self._cmd = "end"

    def stop(self):
        """仅发出停止请求；实际资源清理由 run/finally 完成。"""
        self._stop_event.set()

    # ---------- 线程主体 ----------
    def run(self):
        cap = None
        reader = None
        est = None
        face = None
        ev = None
        abnormal = False
        try:
            cap = cv2.VideoCapture(self.camera_index, cv2.CAP_DSHOW)
            if not cap.isOpened():
                cap.release()
                cap = cv2.VideoCapture(self.camera_index)
            if not cap.isOpened():
                self.failed.emit("无法打开摄像头，请检查设备占用或系统隐私设置")
                return
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
            cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
            reader = LatestFrameCapture(cap)
            reader.start()
            cap = None                 # 采集线程接管释放

            ml = get_ml()
            est = PoseEstimator()
            face = FaceExpressionEstimator(self.enable_expression)
            ev = create_evaluator("posture", ml)
            if hasattr(ev, "configure"):
                ev.configure(self.sensitivity, self.reminder_sec)
            state = {"detected": False, "landmarks": None, "angles": None, "errors": [], "events": [],
                     "notifications": [], "count": 0, "stage": "hold", "form_ok": None,
                     "form_score": None, "stats": None, "view": "none", "people": 0,
                     "thresholds": ev.thresholds() if hasattr(ev, "thresholds") else {}}
            stamps = deque(maxlen=30)
            sequence = 0

            while not self._stop_event.is_set():
                frame, sequence, read_error = reader.get(sequence, timeout=0.5)
                if read_error:
                    abnormal = True
                    self.failed.emit(read_error)
                    break
                if frame is None:
                    continue
                frame = resize_frame(frame, DISPLAY_MAX_WIDTH)
                self._frame_idx += 1
                self._handle_cmd(ev)
                # 开始新记录后，即使下一帧无人，也不能继续展示预览阶段的旧统计。
                state["count"] = ev.count
                state["stats"] = ev.snapshot()

                if self._frame_idx % 2 == 0:
                    t0 = time.perf_counter()
                    if face is not None and (self._frame_idx // 2) % FACE_EVERY_N == 0:
                        expression = face.process(frame)
                        if face.last_present:
                            self._expr_state["face_present"] = True
                            self._expr_state["face_misses"] = 0
                        else:
                            self._expr_state["face_misses"] += 1
                            if self._expr_state["face_misses"] >= 3:
                                self._expr_state["face_present"] = False
                        if self.enable_expression:
                            if expression is None:
                                self._expr_state["miss"] += 1
                                if self._expr_state["miss"] >= 4:
                                    self._expr_state["last"] = None
                            else:
                                self._expr_state["miss"] = 0
                                self._expr_state["last"] = expression

                    kp, ui = est.process(frame)
                    view = view_state(ui) if kp is not None else "none"
                    if not self._expr_state["face_present"]:
                        # 正面坐姿产品要求真实人脸入场，过滤椅背衣物等姿态模型误检。
                        view = "none"
                    state["face_present"] = self._expr_state["face_present"]
                    state["people"] = getattr(est, "people_count", 0)
                    state["view"] = view
                    if kp is not None and view in ("ok", "upper"):
                        res = ev.update(kp, time.monotonic(), partial=(view == "upper"))
                        shown = ui
                        if view == "upper":  # 不显示模型预测的髋/腿关节
                            shown = [dict(d, v=0.0) if i >= 23 else d for i, d in enumerate(ui)]
                        state.update({"detected": True, "landmarks": shown, "angles": res["angles"],
                                      "errors": res["errors"], "events": res["events"],
                                      "notifications": res.get("notifications", []),
                                      "count": res["count"], "stage": res["stage"],
                                      "form_ok": res["form_ok"], "form_score": res["form_score"],
                                      "stats": res["stats"], "thresholds": res.get("thresholds", {})})
                        if self._session.active_id is not None:
                            self._session.track(res, time.monotonic())
                    elif kp is not None:
                        state.update({"detected": False, "landmarks": None, "angles": None,
                                      "errors": [], "events": [], "notifications": [],
                                      "form_ok": None, "form_score": None})
                    else:
                        state.update({"detected": False, "landmarks": None, "angles": None,
                                      "errors": [], "events": [], "notifications": [],
                                      "form_ok": None, "form_score": None, "view": "none"})

                    if kp is None or view not in ("ok", "upper"):
                        if hasattr(ev, "on_no_detection"):
                            ev.on_no_detection()
                        if self._session.active_id is not None:
                            # 无有效人体也会闭合正在持续的异常时段，避免把离席时间算进去。
                            self._session.track({"errors": []}, time.monotonic())

                    self._last_latency = round((time.perf_counter() - t0) * 1000, 1)

                now = time.monotonic()
                stamps.append(now)
                fps = int(round(len(stamps) / (now - stamps[0] + 1e-6))) if len(stamps) > 1 else 0
                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                h, w, _ = rgb.shape
                img = QImage(rgb.data, w, h, 3 * w, QImage.Format_RGB888).copy()
                payload = dict(state)
                payload.update({
                    "image": img, "fps": min(fps, 60), "latency_ms": self._last_latency,
                    "captured_frames": reader.captured_frames, "dropped_frames": reader.dropped_frames,
                    "mode": "posture", "inference": ml.inference,
                    "expression": self._expr_state["last"] if face is not None and self.enable_expression else None,
                    "session_active": self._session.active_id is not None,
                })
                self.payload.emit(payload)
        except Exception as exc:
            abnormal = True
            self.failed.emit(f"推理线程异常：{exc}")
        finally:
            if self._session.active_id is not None and ev is not None:
                try:
                    summary = self._session.end(ev.snapshot(), status="interrupted" if abnormal else "finished")
                    if summary:
                        self.session_ended.emit(summary)
                except Exception as exc:
                    self.failed.emit(f"会话保存失败：{exc}")
            if face is not None:
                try:
                    face.close()
                except Exception:
                    pass
            if est is not None:
                try:
                    est.close()
                except Exception:
                    pass
            if reader is not None:
                reader.close()
            if cap is not None:
                cap.release()

    def _handle_cmd(self, ev):
        with self._lock:
            cmd = self._cmd
            self._cmd = None
        if cmd == "start":
            if self._session.active_id is not None:
                return
            ev.reset()
            self.session_started.emit(self._session.start("posture"))
        elif cmd == "end":
            if self._session.active_id is None:
                return
            summary = self._session.end(ev.snapshot())
            if summary:
                self.session_ended.emit(summary)
