# 坐姿监测与物体识别 · GestureIdentity

Windows 原生桌面应用：本地摄像头实时坐姿纠正、久坐记录复盘、本地视频物体识别。采用 **PySide6 + MediaPipe + SQLite**，不需要浏览器或云端服务，默认不保存原始摄像头画面。

![实时监测](docs/screenshots/monitor.png)

## 功能

- **实时坐姿**：颈前倾、躯干前倾、高低肩、头前移、坐姿直线、骨盆偏移；持续异常按设定间隔提醒。
- **可信入场**：正面人脸与姿态关键点共同确认有效人体，过滤椅背衣物等误检；无人时不生成指标或标准率。
- **上半身模式**：只评估可见且可靠的指标，不计算不可见髋腿；多人时保持同一目标，无法确认时暂停评分。
- **持续记录**：开始记录后可切换到其他页面，顶部持续显示状态；异常按开始、恢复和持续时长保存为时段。
- **历史复盘**：按时间筛选趋势、异常分布和场次，标准率按有效帧加权；支持详情、CSV 导出和 SQLite 在线备份。
- **物体识别**：本地 mp4/avi/mov/mkv，显示检测框和置信度，支持播放、暂停、拖动与取消。
- **设置与诊断**：真实摄像头名称、灵敏度、提醒间隔、可选表情、显示开关、数据备份及脱敏诊断包。

## 快速开始（Windows / Python 3.12）

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements-lock.txt
.\start_desktop.bat
```

项目随附三份生产模型，正常运行不会联网。检查模型：

```powershell
python backend\model_manager.py
```

只有明确需要重新下载时才执行：

```powershell
python backend\model_manager.py --download
```

下载有 SHA256 校验、重试和原子替换；缺失或损坏时不会静默使用旧文件。

## 测试与性能复测

```powershell
python -m pip install -r requirements-dev.txt
python -m pytest -q
python desktop\app.py --selftest
```

真实摄像头基线（Windows 11、当前开发机、30 秒、预热 5 秒）：

| 指标 | 实测 |
|---|---:|
| 预览 FPS 中位数 | 31 |
| 推理延迟 P50 / P95 | 31.0 / 46.5 ms |
| CPU 均值 | 97.8%（psutil 进程口径，100% 约一个逻辑核） |
| 内存 RSS 峰值 | 268.3 MiB |
| 错误 | 0 |

复测命令：

```powershell
python tests\performance_probe.py --seconds 30 --output build\performance\camera_benchmark.json
```

长时验收须在无其他高负载任务时串行执行；探针会阻止系统自动休眠，并单独记录停止延迟：

```powershell
python tests\performance_probe.py --seconds 7200 --output build\performance\camera_stability_2h.json
python tests\object_stability_probe.py --seconds 7200 --output build\performance\object_stability_2h.json
```

探针使用隔离数据目录，不写真实历史。原始 JSON 保存在 `build/performance/`，该目录不进入代码包。

## 一键发布

```powershell
.\packaging\build_exe.bat
```

发布脚本按顺序执行并检查退出码：

1. 全部 pytest 与 Qt 场景测试；
2. 三份模型 SHA256 校验；
3. PyInstaller onedir 构建；
4. 无 `.venv`、无 `PYTHONPATH`、隔离用户目录的打包后 selftest；
5. 中文路径与独立用户目录 selftest；
6. 生成便携 ZIP 和 `完整软件代码.zip`；
7. 生成 `release_manifest.json` 和 SHA256。

任何一步失败都停止发布。主要产物：

- `dist/GestureIdentity/GestureIdentity.exe`
- `dist/GestureIdentity-3.0.0-Windows.zip`
- `dist/完整软件代码.zip`
- `dist/release_manifest.json`

也可单独运行打包后自检：

```powershell
dist\GestureIdentity\GestureIdentity.exe --selftest
```

## 课程材料复现

两份 Word 文档由 `docs/build_course_documents.py` 从当前实现、真实截图和性能 JSON 生成；PPT 的页面源文件与逐页讲稿由 `docs/ppt/build_ppt.py` 生成。视频时间轴和素材职责见 `docs/video/分镜与制作记录.md`。

演示视频只重组已录好的素材，不生成或替换任何识别画面：

```powershell
python docs\video\build_demo.py --output build\video_render\演示视频.mp4
```

该版为无真人课程版：监测页用当前界面截图，历史与设置用隔离示例数据（画面内标注），无人场景用规则卡与空房间核验数据，不拍摄真人。渲染脚本会对每帧做尺寸断言，避免非 1080p 素材把原始字节流带偏。

最终课程封装严格检查八项材料、三份实名心得和 500MB 上限：

```powershell
python packaging\course_submission.py --group-name "组长姓名组" `
  --reflection "姓名_专业_学号_个人经历与心得.docx" `
  --reflection "姓名_专业_学号_个人经历与心得.docx" `
  --reflection "姓名_专业_学号_个人经历与心得.docx"
```

## 数据与日志

源码模式的数据位于 `backend/data/pose.db`；冻结版位于 `%APPDATA%\GestureIdentity\data\pose.db`。冻结版模型从随包文件校验后原子复制到 `%APPDATA%\GestureIdentity\models`。

运行日志、selftest 和启动错误位于 `%APPDATA%\GestureIdentity\logs`。JSON 日志单文件 2 MiB、保留 3 份轮转。设置页可导出诊断 ZIP，其中只含环境、依赖、模型哈希和脱敏日志，不含数据库、视频或原始画面。

## 指标口径

| 指标 | 含义 |
|---|---|
| 即时评分 | 当前有效帧规则评分经 EMA 平滑后的结果 |
| 标准率 | 标准有效帧 / 全部有效帧；历史平均按有效帧加权 |
| 提醒次数 | 持续异常达到设定间隔后的通知次数，不等于异常时段数 |
| 无有效画面 | 新版空场次显示“—”，不参与平均标准率；旧记录保留原兼容口径 |
| 物体累计检测 | 仅在实际执行推理的帧累计检测实例，不复用帧重复计数 |

## 目录

```text
GestureIdentity/
├── desktop/                 # UI、QThread、最新帧采集、诊断与设置
├── backend/
│   ├── model_manager.py     # 模型清单、校验、显式下载、原子更新
│   ├── database.py          # schema 2、迁移、episode、统计与备份
│   ├── services/            # 姿态、人脸、物体、评估与会话
│   ├── ml/                  # 可选训练工具，不进入生产评分链路
│   └── models/              # 三份随包生产模型
├── tests/                   # pytest、Qt 场景与性能探针
├── packaging/               # spec 与一键发布编排
└── docs/                    # 使用/开发文档与最终界面截图
```

生产默认不导入 PyTorch、scikit-learn 或 SciPy。训练工具使用独立依赖：

```powershell
python -m pip install -r requirements-training.txt
python backend\ml\train_model.py
```

## 常见问题

| 现象 | 处理 |
|---|---|
| 摄像头打不开 | 关闭其他占用程序，检查 Windows 相机隐私权限，再到设置页刷新设备 |
| 一直提示未检测到有效人体 | 正对镜头，让面部和双肩清晰入镜；需要躯干评估时再露出髋部 |
| 模型缺失或校验失败 | 使用完整随包模型，或显式运行 `python backend\model_manager.py --download` |
| 视频无法读取 | 换用常见 H.264 MP4；确认文件未损坏且仍有读取权限 |
| 启动或 selftest 失败 | 查看 `%APPDATA%\GestureIdentity\logs`，并导出设置页诊断包 |
| 标准率为“—” | 本次没有有效人体画面，不是 0%，也不会按 100% 参与统计 |

## 许可与第三方素材

本项目代码采用 [MIT License](LICENSE)，可自由使用、修改与分发。

以下随附资源**不受本项目 MIT 许可覆盖**，版权归各自原作者所有，仅用于本地检测验证与功能演示：

- `assets/demo/person-bicycle-car-detection.mp4`：Intel IoT DevKit sample-videos，
  来源见 `assets/demo/来源.txt`，再分发时请保留该文件。
- `backend/models/*.task`、`backend/models/*.tflite`：Google MediaPipe 官方预训练模型，
  按 MediaPipe 相应条款使用；可通过 `python backend\model_manager.py --download` 获取。

本项目不采集、不上传原始摄像头画面；数据库仅保存会话数值与异常时段。
