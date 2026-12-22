"""会话生命周期与异常 episode 聚合。"""
import time

import config
from database import finish_session, insert_error, insert_session, now_iso, save_events


class SessionService:
    def __init__(self):
        self.active_id = None
        self.mode = None
        self.start_ts = None
        self._active: dict[str, dict] = {}
        self._closed: list[dict] = []
        self._last_flush = None

    def start(self, mode):
        if self.active_id is not None:
            return {"session_id": self.active_id, "mode": self.mode}
        self.active_id = insert_session(mode, app_version=getattr(config, "APP_VERSION", ""))
        self.mode = mode
        self.start_ts = time.time()
        self._active = {}
        self._closed = []
        self._last_flush = None
        return {"session_id": self.active_id, "mode": mode}

    def track(self, result: dict, ts: float):
        """每帧接收持续违规；通知限流不影响 episode 的开始与结束。"""
        if self.active_id is None:
            return
        current: dict[str, dict] = {}
        for error in result.get("errors") or []:
            code = error.get("code", "")
            if not code:
                continue
            current[code] = error
            if code not in self._active:
                self._active[code] = {
                    "code": code, "type": error.get("type", ""), "text": error.get("text", ""),
                    "severity": error.get("severity", "warn"), "start_mono": float(ts),
                    "last_mono": float(ts), "start_ts": now_iso(), "max_value": None,
                }
            episode = self._active[code]
            episode["last_mono"] = float(ts)
            value = error.get("value")
            if isinstance(value, (int, float)):
                magnitude = abs(float(value))
                episode["max_value"] = magnitude if episode["max_value"] is None else max(episode["max_value"], magnitude)

        for code in list(self._active):
            if code not in current:
                self._close_episode(code, float(ts))
        if self._last_flush is None:
            self._last_flush = float(ts)
        if self._closed and (len(self._closed) >= 20 or float(ts) - self._last_flush >= 2.0):
            self._flush()

    def _close_episode(self, code: str, end_mono: float):
        episode = self._active.pop(code)
        episode.update(end_ts=now_iso(), duration_sec=round(max(0.0, end_mono - episode["start_mono"]), 3))
        episode.pop("start_mono", None)
        episode.pop("last_mono", None)
        self._closed.append(episode)

    def _flush(self):
        if self.active_id is None or not self._closed:
            return
        save_events(self.active_id, self._closed)
        self._closed = []
        self._last_flush = time.monotonic()

    def log_error(self, e):
        """兼容旧调用；新流程应使用 track，避免逐帧重复记录。"""
        if self.active_id is not None:
            insert_error(self.active_id, e.get("code", ""), e.get("type", ""),
                         e.get("text", ""), e.get("severity", "warn"))

    def end(self, stats, status="finished"):
        if self.active_id is None:
            return None
        now_mono = time.monotonic()
        for code in list(self._active):
            self._close_episode(code, now_mono)
        self._flush()
        duration = round(time.time() - self.start_ts, 1) if self.start_ts else 0.0
        session_id = self.active_id
        finish_session(session_id, stats.get("reps", 0), stats.get("std_rate", 0.0), duration,
                       valid_frames=stats.get("frames", 0), full_frames=stats.get("full_frames", 0),
                       upper_frames=stats.get("upper_frames", 0), status=status)
        out = {"session_id": session_id, "mode": self.mode, "duration_sec": duration, **stats}
        self.active_id = None
        self.mode = None
        self.start_ts = None
        self._active = {}
        self._closed = []
        self._last_flush = None
        return out
