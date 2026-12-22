"""在同一会话启动 Qt 窗口录制器；仅用于构建课程演示素材。"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

if getattr(sys, "frozen", False):
    ROOT = Path(sys.executable).resolve().parents[2]
else:
    ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    python = ROOT / ".venv" / "Scripts" / "GestureDemoPython.exe"
    script = ROOT / "tests" / "demo_window_recorder.py"
    output = ROOT / "docs" / "video" / "raw" / "object_demo.mp4"
    output.parent.mkdir(parents=True, exist_ok=True)
    command = [str(python), str(script), "--seconds", "70", "--scenario", "object", "--output", str(output)]
    return subprocess.call(command, cwd=str(ROOT))


if __name__ == "__main__":
    raise SystemExit(main())
