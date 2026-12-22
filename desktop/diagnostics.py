"""结构化轮转日志与脱敏诊断包；绝不采集原始摄像头画面。"""
from __future__ import annotations

import importlib.metadata
import json
import logging
import logging.handlers
import os
import platform
import sys
import threading
import traceback
import zipfile
from datetime import datetime, timezone
from pathlib import Path

from desktop import runtime

LOGGER_NAME = "gesture_identity"


def log_dir() -> Path:
    return Path(os.environ.get("GESTURE_LOG_DIR") or (runtime.app_data_dir() / "logs"))


class JsonFormatter(logging.Formatter):
    def format(self, record):
        payload = {
            "ts": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
            "level": record.levelname,
            "event": record.getMessage(),
        }
        fields = getattr(record, "fields", None)
        if fields:
            payload.update(fields)
        if record.exc_info:
            payload["exception"] = "".join(traceback.format_exception(*record.exc_info))
        return json.dumps(payload, ensure_ascii=False)


def environment_report() -> dict:
    import config
    from model_manager import model_report

    packages = {}
    for name in ("mediapipe", "opencv-contrib-python-headless", "opencv-contrib-python",
                 "numpy", "PySide6", "PyInstaller"):
        try:
            packages[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            pass
    return {
        "app_version": config.APP_VERSION,
        "python": platform.python_version(),
        "platform": platform.platform(),
        "frozen": runtime.is_frozen(),
        "packages": packages,
        "models": model_report(),
        "raw_camera_frames_included": False,
    }


def _exception_hook(exc_type, exc_value, exc_traceback):
    logging.getLogger(LOGGER_NAME).critical(
        "unhandled_exception", exc_info=(exc_type, exc_value, exc_traceback))


def _thread_exception_hook(args):
    _exception_hook(args.exc_type, args.exc_value, args.exc_traceback)


def configure_logging():
    logger = logging.getLogger(LOGGER_NAME)
    logger.setLevel(logging.INFO)
    logger.propagate = False
    if any(getattr(handler, "_gesture_handler", False) for handler in logger.handlers):
        return logger
    target = log_dir()
    target.mkdir(parents=True, exist_ok=True)
    handler = logging.handlers.RotatingFileHandler(
        target / "gesture.log", maxBytes=2 * 1024 * 1024, backupCount=3, encoding="utf-8")
    handler._gesture_handler = True
    handler.setFormatter(JsonFormatter())
    logger.addHandler(handler)
    sys.excepthook = _exception_hook
    threading.excepthook = _thread_exception_hook
    logger.info("application_start", extra={"fields": environment_report()})
    return logger


def log_event(event: str, **fields):
    logging.getLogger(LOGGER_NAME).info(event, extra={"fields": fields})


def log_exception(event: str, exc: Exception):
    logging.getLogger(LOGGER_NAME).error(event, exc_info=(type(exc), exc, exc.__traceback__))


def _sanitized(text: str) -> str:
    replacements = [str(Path.home()), str(runtime.resource_dir())]
    result = text
    for value in replacements:
        if value:
            result = result.replace(value, "<LOCAL_PATH>")
    return result


def export_diagnostics(destination: str | Path) -> Path:
    target = Path(destination)
    target.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(target, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("environment.json", json.dumps(environment_report(), ensure_ascii=False, indent=2))
        for path in sorted(log_dir().glob("gesture.log*")):
            if path.is_file():
                archive.writestr(f"logs/{path.name}", _sanitized(path.read_text(encoding="utf-8", errors="replace")))
        archive.writestr("README.txt", "仅含环境、模型哈希和脱敏运行日志；不含数据库、视频或原始摄像头画面。\n")
    return target
