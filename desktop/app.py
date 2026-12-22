"""桌面端入口：python desktop/app.py 或 python -m desktop.app

启动顺序刻意如此：
1) 先创建 QApplication 并显示启动画面（这几步很轻，几十毫秒）；
2) 再导入 torch / mediapipe 等重依赖（约 4-5 秒），期间用户能看到反馈；
3) 构建主窗口后关闭启动画面。
所有异常都写入 desktop_error.log，避免 pythonw 静默退出。
"""
import os
import sys
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

LOG_DIR = Path(os.environ.get("GESTURE_LOG_DIR") or
               (Path(os.environ.get("APPDATA") or Path.home()) / "GestureIdentity" / "logs"))

def _log(name: str, text: str):
    try:
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        (LOG_DIR / name).write_text(text, encoding="utf-8")
    except OSError:
        pass

def _splash_pixmap(w: int = 460, h: int = 260):
    from PySide6.QtCore import QPointF, QRectF, Qt
    from PySide6.QtGui import QColor, QFont, QPainter, QPixmap
    from desktop import theme
    from desktop.widgets import icons

    pm = QPixmap(w, h)
    pm.fill(QColor(theme.BG))
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#FFFFFF"))
    p.drawRoundedRect(QRectF(10, 10, w - 20, h - 20), 14, 14)
    mark = icons.brand_mark(64)
    p.drawPixmap(QPointF(w / 2 - 32, 56), mark)
    f = QFont(theme.FONT_FAMILY)
    f.setFamilies([theme.FONT_FAMILY, "Segoe UI", theme.FONT_FALLBACK])
    f.setPixelSize(16)
    f.setWeight(QFont.DemiBold)
    p.setFont(f)
    p.setPen(QColor(theme.TEXT))
    p.drawText(QRectF(0, 136, w, 26), Qt.AlignHCenter, "坐姿监测")
    f.setPixelSize(11)
    f.setWeight(QFont.Normal)
    p.setFont(f)
    p.setPen(QColor(theme.TEXT3))
    p.drawText(QRectF(0, 164, w, 22), Qt.AlignHCenter, "正在加载推理引擎，请稍候…")
    p.end()
    return pm

def _selftest(runtime) -> int:
    """无 UI 自检：验证 backend 导入、模型可读、数据库可写。结果写 selftest.log。"""
    lines = [f"frozen={runtime.is_frozen()}"]
    ok = True
    try:
        from desktop import core
        import config
        lines.append(f"DB_PATH={config.DB_PATH}")
        lines.append(f"MODELS_DIR={config.MODELS_DIR}")
        core.db.init_db()
        # 只验证可写性：事务内插入后回滚，绝不改动真实历史
        conn = core.db._get_conn()
        with core.db._lock:
            conn.execute("BEGIN")
            conn.execute("INSERT INTO workout_sessions(mode, start_time, status) VALUES('posture', datetime('now'), 'running')")
            conn.execute("ROLLBACK")
        lines.append("db: write/rollback OK")
        from ml.infer import get_ml
        ml = get_ml()
        lines.append(f"inference={ml.inference} mlp={ml.mlp.available} lstm={ml.lstm.available}")
        import numpy as np
        from services.pose_estimator import PoseEstimator
        est = PoseEstimator()
        kp, _ = est.process(np.full((480, 640, 3), 200, dtype=np.uint8))
        est.close()
        lines.append(f"pose: landmarks={'none' if kp is None else len(kp)}")
        from services.object_detector import ObjectDetectorService
        ObjectDetectorService().close()
        lines.append("object detector: OK")
        from services.face_expression import FaceExpressionEstimator
        FaceExpressionEstimator(enable_expression=False).close()
        lines.append("face presence: OK")
        from model_manager import model_report
        lines.append("models=" + str({key: value["ready"] for key, value in model_report().items()}))
    except Exception:
        ok = False
        lines.append(traceback.format_exc())
    text = "\n".join(lines)
    _log("selftest.log", text)
    print(text)
    return 0 if ok else 1

def main() -> int:
    try:
        from desktop import runtime
        runtime_info = runtime.prepare()          # 先注入可写路径，供 selftest 与正常启动共用
        from desktop import diagnostics
        logger = diagnostics.configure_logging()
        logger.info("runtime_prepared", extra={"fields": {"frozen": runtime_info["frozen"]}})
        if "--selftest" in sys.argv:
            return _selftest(runtime)

        from PySide6.QtCore import Qt
        from PySide6.QtWidgets import QApplication, QMessageBox, QSplashScreen
        from desktop import theme

        QApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
        app = QApplication(sys.argv)
        app.setStyle("Fusion")
        app.setApplicationName("GestureIdentity")
        app.setFont(theme.app_font())
        app.setStyleSheet(theme.APP_QSS)

        # 先给用户反馈，再加载重依赖
        splash = QSplashScreen(_splash_pixmap(), Qt.WindowStaysOnTopHint)
        splash.show()
        app.processEvents()

        from desktop import core
        from desktop.main_window import MainWindow
        from desktop.widgets import icons

        app.setWindowIcon(icons.brand_icon(64))
        core.db.init_db()
        win = MainWindow()
        win.show()
        splash.finish(win)
        return app.exec()
    except Exception as exc:
        tb = traceback.format_exc()
        _log("desktop_error.log", tb)
        try:
            from desktop import diagnostics
            diagnostics.log_exception("startup_failed", exc)
        except Exception:
            pass
        try:
            if "--selftest" in sys.argv:
                print(tb, flush=True)
                return 1
            from PySide6.QtWidgets import QApplication, QMessageBox
            app = QApplication.instance() or QApplication([])
            QMessageBox.critical(None, "启动失败", tb[-1500:])
        except Exception:
            pass
        return 1

if __name__ == "__main__":
    sys.exit(main())
