@echo off
rem 一键发布：测试 -> 模型校验 -> 构建 -> 自检 -> 中文路径自检 -> 哈希与代码包
setlocal
cd /d "%~dp0.."
if not exist ".venv\Scripts\python.exe" (
  echo [ERROR] 未找到 .venv，请先按 README 创建虚拟环境并安装 requirements-dev.txt
  exit /b 1
)
.venv\Scripts\python.exe packaging\release.py %*
if errorlevel 1 exit /b 1
exit /b 0
