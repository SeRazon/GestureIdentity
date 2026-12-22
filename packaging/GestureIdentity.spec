# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller 打包配置。

用法（项目根目录）：
    .venv\\Scripts\\python -m PyInstaller packaging\\GestureIdentity.spec --noconfirm --clean
可选环境变量：
    GESTURE_ONEFILE=1     打成单文件（启动需解压，较慢）
    GESTURE_WITH_TORCH=1  打包 PyTorch（体积 +数百 MB，仅 ML 演示需要）
"""
import os
import sys
import importlib.util
from pathlib import Path

from PyInstaller.utils.hooks import collect_submodules

ROOT = Path(SPECPATH).resolve().parent          # noqa: F821  (SPECPATH 由 PyInstaller 注入)
WITH_TORCH = os.environ.get("GESTURE_WITH_TORCH") == "1"
ONEFILE = os.environ.get("GESTURE_ONEFILE") == "1"

model_dir = ROOT / "backend" / "models"
required_models = ("pose_landmarker_full.task", "face_landmarker.task", "efficientdet_lite0.tflite")
datas = [(str(model_dir / name), "backend/models") for name in required_models]
if WITH_TORCH:
    datas += [(str(model_dir / name), "backend/models") for name in
              ("mlp_static.pt", "lstm_stage.pt") if (model_dir / name).exists()]

# mediapipe.tasks.c 是运行时用 importlib.resources 动态加载的原生包（含 libmediapipe.dll），
# 静态分析看不到，必须显式作为包 + 数据收集。
_mpc = importlib.util.find_spec("mediapipe.tasks.c")
if _mpc and _mpc.submodule_search_locations:
    mpc_dir = Path(list(_mpc.submodule_search_locations)[0])
    datas += [(str(mpc_dir / "libmediapipe.dll"), "mediapipe/tasks/c")]

hiddenimports = [
    "config",
    "database",
    "model_manager",
    "desktop.diagnostics",
    "desktop.workers.latest_frame",
    "ml.infer",
    "ml.model_defs",
    "services.pose_estimator",
    "services.pose_features",
    "services.face_expression",
    "services.object_detector",
    "services.session_service",
    "services.evaluator.base",
    "services.evaluator.posture",
    "services.evaluator.squat",
    "services.evaluator.pushup",
    "mediapipe.tasks.c",
] + collect_submodules("mediapipe.tasks.python")

excludes = [
    "tkinter", "matplotlib", "pandas", "IPython", "notebook",
    "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.QtWebEngineQuick",
    "PySide6.QtQml", "PySide6.QtQuick", "PySide6.QtQuick3D", "PySide6.QtMultimedia",
    "PySide6.Qt3DCore", "PySide6.QtCharts", "PySide6.QtDataVisualization",
    "sklearn", "scipy", "PIL",
]
if not WITH_TORCH:
    excludes += ["torch", "torchvision", "torchaudio"]

a = Analysis(
    [str(ROOT / "desktop" / "app.py")],
    pathex=[str(ROOT), str(ROOT / "backend")],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[str(ROOT / "packaging" / "stubs" / "runtime_no_matplotlib.py")],
    excludes=excludes,
    noarchive=False,
)
pyz = PYZ(a.pure)

icon = ROOT / "packaging" / "app.ico"

if ONEFILE:
    exe = EXE(
        pyz, a.scripts, a.binaries, a.datas, [],
        name="GestureIdentity",
        debug=False,
        bootloader_ignore_signals=False,
        strip=False,
        upx=False,
        runtime_tmpdir=None,
        console=False,
        icon=str(icon) if icon.exists() else None,
    )
else:
    exe = EXE(
        pyz, a.scripts, [],
        exclude_binaries=True,
        name="GestureIdentity",
        debug=False,
        bootloader_ignore_signals=False,
        strip=False,
        upx=False,
        console=False,
        icon=str(icon) if icon.exists() else None,
    )
    coll = COLLECT(
        exe, a.binaries, a.datas,
        strip=False,
        upx=False,
        name="GestureIdentity",
    )
