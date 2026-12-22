"""冻结（PyInstaller）运行环境准备：可写目录、模型拷贝、sys.path 注入。

开发环境调用为空操作；打包后：
- 模型从 _MEIPASS/backend/models 复制到 %APPDATA%/GestureIdentity/models（首次运行一次）；
- 数据库落在 %APPDATA%/GestureIdentity/data，避免写入只读的程序目录；
- backend 源码目录加入 sys.path，供 config/services/ml 导入。
"""
import os
import sys
from pathlib import Path

APP_NAME = "GestureIdentity"

def is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))

def resource_dir() -> Path:
    """只读资源根目录（onefile 为 _MEIPASS，onedir 为 exe 所在目录）。"""
    if is_frozen():
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    return Path(__file__).resolve().parents[1]

def app_data_dir() -> Path:
    base = Path(os.environ.get("APPDATA") or Path.home())
    return base / APP_NAME

def prepare() -> dict:
    """返回实际使用的路径；冻结版模型经哈希校验后原子更新。"""
    info = {"frozen": is_frozen()}
    os.environ.setdefault("GESTURE_ENABLE_TORCH", "0")
    if not is_frozen():
        root = Path(__file__).resolve().parents[1]
        backend = root / "backend"
        if str(backend) not in sys.path:
            sys.path.insert(0, str(backend))
        info.update(models=root / "backend" / "models", data=root / "backend" / "data")
        return info

    data_dir = app_data_dir() / "data"
    models_dir = app_data_dir() / "models"
    data_dir.mkdir(parents=True, exist_ok=True)
    models_dir.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault("GESTURE_MODELS_DIR", str(models_dir))
    os.environ.setdefault("GESTURE_DATA_DIR", str(data_dir))

    backend = resource_dir() / "backend"
    if backend.exists() and str(backend) not in sys.path:
        sys.path.insert(0, str(backend))
    from model_manager import install_packaged_models
    installed = install_packaged_models(resource_dir() / "backend" / "models", models_dir)
    info.update(models=models_dir, data=data_dir, installed_models=installed)
    return info
