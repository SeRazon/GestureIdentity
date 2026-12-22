"""应用设置：QSettings 持久化（注册表），变更时发信号供页面实时响应。"""
from PySide6.QtCore import QObject, QSettings, Signal

class AppSettings(QObject):
    changed = Signal(str)

    DEFAULTS = {
        "camera_index": 0,
        "show_skeleton": True,
        "show_angles": True,
        "show_errors": True,
        "enable_expression": False,
        "posture_sensitivity": "standard",
        "reminder_sec": 10,
    }

    def __init__(self, parent=None):
        super().__init__(parent)
        self._s = QSettings("GestureIdentity", "Desktop")

    def get(self, key: str):
        return self._s.value(key, self.DEFAULTS.get(key))

    def get_bool(self, key: str) -> bool:
        v = self._s.value(key, self.DEFAULTS.get(key))
        if isinstance(v, bool):
            return v
        return str(v).strip().lower() in ("1", "true", "yes", "on")

    def get_int(self, key: str) -> int:
        try:
            return int(self._s.value(key, self.DEFAULTS.get(key)))
        except (TypeError, ValueError):
            return int(self.DEFAULTS.get(key, 0))

    def set(self, key: str, value):
        if self.get(key) == value:
            return
        self._s.setValue(key, value)
        self.changed.emit(key)

    def reset(self):
        self._s.clear()
        for key in self.DEFAULTS:
            self.changed.emit(key)

SETTINGS = AppSettings()
