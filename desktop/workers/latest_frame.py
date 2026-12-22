"""摄像头最新帧采集：采集与推理解耦，过期帧直接丢弃而不是排队。"""
from __future__ import annotations

import threading


class LatestFrameCapture:
    def __init__(self, capture):
        self._capture = capture
        self._condition = threading.Condition()
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._read_loop, name="camera-capture", daemon=True)
        self._latest = None
        self._sequence = 0
        self._error = None
        self.captured_frames = 0
        self.dropped_frames = 0

    def start(self):
        self._thread.start()

    def _read_loop(self):
        try:
            while not self._stop.is_set():
                ok, frame = self._capture.read()
                if not ok:
                    with self._condition:
                        self._error = "摄像头读取中断，请检查连接后重新打开"
                        self._condition.notify_all()
                    break
                with self._condition:
                    if self._latest is not None:
                        self.dropped_frames += 1
                    self._latest = frame
                    self._sequence += 1
                    self.captured_frames += 1
                    self._condition.notify_all()
        except Exception as exc:
            with self._condition:
                self._error = f"摄像头读取异常：{exc}"
                self._condition.notify_all()
        finally:
            self._capture.release()
            with self._condition:
                self._condition.notify_all()

    def get(self, last_sequence: int = 0, timeout: float = 0.5):
        """优先返回尚未消费的最新帧；消费后才报告随后的断流。"""
        with self._condition:
            self._condition.wait_for(
                lambda: self._sequence != last_sequence or self._error is not None or self._stop.is_set(), timeout)
            if self._sequence != last_sequence and self._latest is not None:
                frame = self._latest
                self._latest = None        # 消费后清空，后续覆盖才计为真正丢帧
                return frame, self._sequence, None
            return None, self._sequence, self._error

    def close(self):
        self._stop.set()
        with self._condition:
            self._condition.notify_all()
        if self._thread.is_alive() and threading.current_thread() is not self._thread:
            self._thread.join(timeout=1.5)
