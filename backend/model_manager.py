"""生产模型统一校验、显式下载与原子更新；正常运行不隐式联网。"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import time
import urllib.request
from dataclasses import dataclass
from pathlib import Path

import config


@dataclass(frozen=True)
class ModelSpec:
    key: str
    filename: str
    url: str
    sha256: str


MODEL_SPECS = {
    "pose": ModelSpec("pose", "pose_landmarker_full.task", config.POSE_MODEL_URL,
                      "4eaa5eb7a98365221087693fcc286334cf0858e2eb6e15b506aa4a7ecdcec4ad"),
    "face": ModelSpec("face", "face_landmarker.task", config.FACE_MODEL_URL,
                      "64184e229b263107bc2b804c6625db1341ff2bb731874b0bcc2fe6544e0bc9ff"),
    "object": ModelSpec("object", "efficientdet_lite0.tflite", config.OBJECT_MODEL_URL,
                        "40338edf5ec70d43e318b0a716a84d4564cd1802759a7a07170c7e43796dbf58"),
}


def sha256_file(path: str | Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def model_path(key: str) -> Path:
    return config.MODELS_DIR / MODEL_SPECS[key].filename


def verify_model(key: str, path: str | Path | None = None) -> bool:
    target = Path(path) if path is not None else model_path(key)
    try:
        return target.is_file() and target.stat().st_size > 0 and sha256_file(target) == MODEL_SPECS[key].sha256
    except OSError:
        return False


def ensure_model(key: str, allow_download: bool = False) -> Path:
    """返回通过哈希校验的模型；未显式允许下载时绝不访问网络。"""
    target = model_path(key)
    if verify_model(key, target):
        return target
    if not allow_download:
        raise RuntimeError(
            f"模型缺失或校验失败：{target.name}。请在有网络时运行 "
            "python backend/model_manager.py --download，或使用随包完整模型。")
    return download_model(key)


def download_model(key: str, retries: int = 3) -> Path:
    spec = MODEL_SPECS[key]
    target = model_path(key)
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_name(f".{target.name}.{os.getpid()}.download")
    last_error = None
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(spec.url, timeout=45) as response:
                data = response.read()
            digest = hashlib.sha256(data).hexdigest()
            if digest != spec.sha256:
                raise ValueError(f"SHA256 不匹配，期望 {spec.sha256}，实际 {digest}")
            with open(tmp, "wb") as handle:
                handle.write(data)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(tmp, target)
            return target
        except Exception as exc:
            last_error = exc
            tmp.unlink(missing_ok=True)
            if attempt + 1 < retries:
                time.sleep(attempt + 1)
    raise RuntimeError(f"模型下载失败：{spec.filename}：{last_error}")


def install_packaged_models(source_dir: str | Path, destination_dir: str | Path) -> list[str]:
    """冻结版模型更新：先验证随包文件，再原子替换用户目录中的旧版本。"""
    source = Path(source_dir)
    destination = Path(destination_dir)
    destination.mkdir(parents=True, exist_ok=True)
    installed = []
    for key, spec in MODEL_SPECS.items():
        src = source / spec.filename
        if not verify_model(key, src):
            raise RuntimeError(f"随包模型缺失或 SHA256 校验失败：{spec.filename}")
        dst = destination / spec.filename
        if not verify_model(key, dst):
            tmp = destination / f".{spec.filename}.{os.getpid()}.copy"
            try:
                with open(src, "rb") as reader, open(tmp, "wb") as writer:
                    for chunk in iter(lambda: reader.read(1024 * 1024), b""):
                        writer.write(chunk)
                    writer.flush()
                    os.fsync(writer.fileno())
                if not verify_model(key, tmp):
                    raise RuntimeError(f"模型复制后校验失败：{spec.filename}")
                os.replace(tmp, dst)
            finally:
                tmp.unlink(missing_ok=True)
        installed.append(spec.filename)
    return installed


def model_report() -> dict:
    return {
        key: {"file": spec.filename, "sha256": spec.sha256,
              "ready": verify_model(key), "bytes": model_path(key).stat().st_size if model_path(key).exists() else 0}
        for key, spec in MODEL_SPECS.items()
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="GestureIdentity 模型校验与显式下载")
    parser.add_argument("--download", action="store_true", help="联网下载并原子替换全部生产模型")
    args = parser.parse_args()
    try:
        for key in MODEL_SPECS:
            ensure_model(key, allow_download=args.download)
        print(json.dumps(model_report(), ensure_ascii=False, indent=2))
        return 0
    except Exception as exc:
        print(f"[ERROR] {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
