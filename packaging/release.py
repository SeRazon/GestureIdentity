"""Windows 一键发布门禁：任何测试、构建或自检失败都阻断交付。"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PYTHON = ROOT / ".venv" / "Scripts" / "python.exe"
DIST = ROOT / "dist"
BUILD = ROOT / "build" / "release"
APP_DIR = DIST / "GestureIdentity"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def run_step(name: str, command: list[str], log_name: str, env: dict | None = None):
    print(f"\n=== {name} ===", flush=True)
    BUILD.mkdir(parents=True, exist_ok=True)
    log_path = BUILD / log_name
    with open(log_path, "w", encoding="utf-8") as log:
        result = subprocess.run(command, cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT)
    lines = log_path.read_text(encoding="utf-8", errors="replace").splitlines()
    if result.returncode:
        print("\n".join(lines[-50:]))
        raise RuntimeError(f"{name}失败，退出码 {result.returncode}；日志：{log_path}")
    print("\n".join(lines[-8:]))
    print(f"[PASS] {name}", flush=True)


def zip_directory(source: Path, destination: Path):
    with zipfile.ZipFile(destination, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for path in sorted(source.rglob("*")):
            if path.is_file():
                archive.write(path, Path("GestureIdentity") / path.relative_to(source))


def zip_source(destination: Path):
    excluded_dirs = {"__pycache__", ".pytest_cache", "data", "build", "dist", "backups"}
    excluded_names = {"mlp_static.pt", "lstm_stage.pt", "make_demo_video.py"}
    excluded_prefixes = ("docs/video/raw",)
    roots = [ROOT / name for name in ("backend", "desktop", "packaging", "tests", "docs")]
    root_files = [ROOT / name for name in (
        "README.md", "start_desktop.bat", "start_desktop_debug.bat", "requirements-desktop.txt",
        "requirements-dev.txt", "requirements-training.txt", "requirements-lock.txt")]
    with zipfile.ZipFile(destination, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for base in roots:
            if not base.exists():
                continue
            for path in sorted(base.rglob("*")):
                if not path.is_file() or any(part in excluded_dirs for part in path.parts):
                    continue
                if path.name in excluded_names or path.suffix in {".pyc", ".db", ".log", ".zip"}:
                    continue
                if path.relative_to(ROOT).as_posix().startswith(excluded_prefixes):
                    continue
                archive.write(path, Path("GestureIdentity") / path.relative_to(ROOT))
        for path in root_files:
            if path.is_file():
                archive.write(path, Path("GestureIdentity") / path.name)


def main():
    if not PYTHON.exists():
        raise RuntimeError("未找到 .venv，请先安装 requirements-dev.txt")
    DIST.mkdir(exist_ok=True)
    BUILD.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT)
    run_step("1/7 全部自动化测试", [str(PYTHON), "-m", "pytest", "-q"], "01_pytest.log", env)
    run_step("2/7 生产模型哈希校验", [str(PYTHON), str(ROOT / "backend" / "model_manager.py")], "02_models.log", env)
    run_step("3/7 PyInstaller 构建", [str(PYTHON), "-m", "PyInstaller", "packaging/GestureIdentity.spec",
                                      "--noconfirm", "--clean"], "03_build.log", env)
    exe = APP_DIR / "GestureIdentity.exe"
    if not exe.exists():
        raise RuntimeError("构建结束但未找到 GestureIdentity.exe")

    smoke = BUILD / "isolated_smoke"
    if smoke.exists():
        shutil.rmtree(smoke)
    smoke_appdata = smoke / "AppData"
    smoke_appdata.mkdir(parents=True)
    selftest_env = os.environ.copy()
    selftest_env.pop("PYTHONPATH", None)
    selftest_env.pop("PYTHONHOME", None)
    selftest_env["APPDATA"] = str(smoke_appdata)
    selftest_env["PATH"] = r"C:\Windows\System32;C:\Windows"
    run_step("4/7 打包后隔离 selftest", [str(exe), "--selftest"], "04_packaged_selftest.log", selftest_env)

    chinese_dir = smoke / "中文路径"
    chinese_app = chinese_dir / "GestureIdentity"
    chinese_app.parent.mkdir(parents=True)
    shutil.copytree(APP_DIR, chinese_app)
    chinese_env = selftest_env.copy()
    chinese_env["APPDATA"] = str(smoke / "中文用户目录")
    run_step("5/7 中文路径与独立用户目录 selftest", [str(chinese_app / "GestureIdentity.exe"), "--selftest"],
             "05_chinese_path_selftest.log", chinese_env)

    print("\n=== 6/7 整理便携包与完整代码包 ===", flush=True)
    portable = DIST / "GestureIdentity-3.0.0-Windows.zip"
    source = DIST / "完整软件代码.zip"
    zip_directory(APP_DIR, portable)
    zip_source(source)
    print(f"便携包：{portable}")
    print(f"代码包：{source}")

    print("\n=== 7/7 SHA256 与发布清单 ===", flush=True)
    files = [exe, portable, source]
    manifest = {
        "app_version": "3.0.0",
        "tests": "all passed; see build/release/01_pytest.log",
        "packaged_selftest": "passed",
        "chinese_path_selftest": "passed",
        "files": [{"file": str(path.relative_to(DIST)), "bytes": path.stat().st_size,
                   "sha256": sha256_file(path)} for path in files],
    }
    manifest_path = DIST / "release_manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(manifest, ensure_ascii=False, indent=2))
    if source.stat().st_size >= 500 * 1024 * 1024:
        raise RuntimeError("代码包超过课程 500MB 限制")
    print("\n发布门禁全部通过。", flush=True)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"\n[RELEASE FAILED] {exc}", file=sys.stderr)
        raise SystemExit(1)
