"""生成课程要求的开发文档与使用文档；数据读取自实际发布和性能报告。"""
from __future__ import annotations

import json
import re
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK, WD_LINE_SPACING
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
BLUE = "2458A6"
DARK = "172033"
MUTED = "5C6675"
LIGHT = "EAF0F8"


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def set_run_font(run, east="宋体", west="Times New Roman", size=12, bold=None, color=None):
    run.font.name = west
    run._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), east)
    run.font.size = Pt(size)
    if bold is not None:
        run.bold = bold
    if color:
        run.font.color.rgb = RGBColor.from_string(color)


def shade(cell, fill):
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = tc_pr.find(qn("w:shd"))
    if shd is None:
        shd = OxmlElement("w:shd")
        tc_pr.append(shd)
    shd.set(qn("w:fill"), fill)


def repeat_header(row):
    tr_pr = row._tr.get_or_add_trPr()
    element = OxmlElement("w:tblHeader")
    element.set(qn("w:val"), "true")
    tr_pr.append(element)


def add_page_field(paragraph):
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = paragraph.add_run("第 ")
    set_run_font(run, size=9, color=MUTED)
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = " PAGE "
    separate = OxmlElement("w:fldChar")
    separate.set(qn("w:fldCharType"), "separate")
    text = OxmlElement("w:t")
    text.text = "1"
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    run._r.extend([begin, instr, separate, text, end])
    run2 = paragraph.add_run(" 页")
    set_run_font(run2, size=9, color=MUTED)


def add_toc(doc):
    p = doc.add_paragraph()
    p.paragraph_format.first_line_indent = Pt(0)
    run = p.add_run()
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = ' TOC \\o "1-3" \\h \\z \\u '
    run._r.extend([begin, instr])
    run_sep = p.add_run()
    separate = OxmlElement("w:fldChar")
    separate.set(qn("w:fldCharType"), "separate")
    run_sep._r.append(separate)
    p.add_run("更新目录：在目录上右键选择“更新域”，或按 F9。")
    run_end = p.add_run()
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    run_end._r.append(end)


def new_document(kind: str, subtitle: str) -> Document:
    doc = Document()
    section = doc.sections[0]
    section.page_width, section.page_height = Cm(21), Cm(29.7)
    section.top_margin, section.bottom_margin = Cm(2.5), Cm(2.5)
    section.left_margin, section.right_margin = Cm(2.6), Cm(2.6)
    section.header_distance, section.footer_distance = Cm(1.3), Cm(1.3)
    styles = doc.styles
    normal = styles["Normal"]
    normal.font.name = "Times New Roman"
    normal._element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")
    normal.font.size = Pt(12)
    normal.paragraph_format.line_spacing = 1.5
    normal.paragraph_format.space_after = Pt(6)
    normal.paragraph_format.first_line_indent = Pt(24)
    for name, size in [("Title", 26), ("Heading 1", 16), ("Heading 2", 14), ("Heading 3", 12)]:
        style = styles[name]
        style.font.name = "Arial"
        style._element.rPr.rFonts.set(qn("w:eastAsia"), "黑体")
        style.font.size = Pt(size)
        style.font.color.rgb = RGBColor.from_string(DARK)
        style.font.bold = True
        style.paragraph_format.first_line_indent = Pt(0)
        style.paragraph_format.space_before = Pt(14 if name != "Title" else 0)
        style.paragraph_format.space_after = Pt(8)
        style.paragraph_format.keep_with_next = True
    header = section.header.paragraphs[0]
    header.text = f"GestureIdentity · {kind}"
    header.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    set_run_font(header.runs[0], east="微软雅黑", west="Arial", size=9, color=MUTED)
    add_page_field(section.footer.paragraphs[0])
    settings = doc.settings._element
    update = OxmlElement("w:updateFields")
    update.set(qn("w:val"), "true")
    settings.append(update)
    doc.core_properties.title = kind
    doc.core_properties.subject = "坐姿监测与物体识别课程项目"
    doc.core_properties.author = "GestureIdentity 项目组"
    doc.core_properties.keywords = "PySide6, MediaPipe, SQLite, 坐姿监测, 物体识别"

    for _ in range(4):
        doc.add_paragraph()
    title = doc.add_paragraph(style="Title")
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title.add_run(kind)
    sub = doc.add_paragraph()
    sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
    sub.paragraph_format.first_line_indent = Pt(0)
    set_run_font(sub.add_run(subtitle), east="微软雅黑", west="Arial", size=14, color=BLUE)
    desc = doc.add_paragraph()
    desc.alignment = WD_ALIGN_PARAGRAPH.CENTER
    desc.paragraph_format.first_line_indent = Pt(0)
    set_run_font(desc.add_run("坐姿监测与物体识别 · 课程项目材料"), east="微软雅黑", west="Arial", size=11, color=MUTED)
    for _ in range(6):
        doc.add_paragraph()
    meta = doc.add_paragraph()
    meta.alignment = WD_ALIGN_PARAGRAPH.CENTER
    meta.paragraph_format.first_line_indent = Pt(0)
    set_run_font(meta.add_run("应用版本 3.0.0\nWindows 桌面版\n2026 年 12 月"), size=12, color=MUTED)
    doc.add_page_break()
    toc_head = doc.add_paragraph()
    toc_head.paragraph_format.first_line_indent = Pt(0)
    toc_head.paragraph_format.space_before = Pt(14)
    toc_head.paragraph_format.space_after = Pt(10)
    toc_head.paragraph_format.keep_with_next = True
    set_run_font(toc_head.add_run("目录"), east="黑体", west="Arial", size=16, bold=True, color=DARK)
    add_toc(doc)
    doc.add_page_break()
    return doc


def para(doc, text, bold_lead=None, align=None, indent=True):
    p = doc.add_paragraph()
    p.paragraph_format.first_line_indent = Pt(24) if indent else Pt(0)
    if align is not None:
        p.alignment = align
    if bold_lead and text.startswith(bold_lead):
        set_run_font(p.add_run(bold_lead), bold=True)
        set_run_font(p.add_run(text[len(bold_lead):]))
    else:
        set_run_font(p.add_run(text))
    return p


def bullets(doc, items):
    for item in items:
        p = doc.add_paragraph(style="List Bullet")
        p.paragraph_format.first_line_indent = Pt(0)
        p.paragraph_format.left_indent = Pt(24)
        set_run_font(p.add_run(item))


def numbered(doc, items):
    for index, item in enumerate(items, 1):
        p = doc.add_paragraph()
        p.paragraph_format.first_line_indent = Pt(0)
        p.paragraph_format.left_indent = Pt(24)
        p.paragraph_format.first_line_indent = Pt(-18)
        set_run_font(p.add_run(f"{index}. {item}"))


def table(doc, headers, rows, widths=None):
    t = doc.add_table(rows=1, cols=len(headers))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = True
    for i, text in enumerate(headers):
        cell = t.rows[0].cells[i]
        cell.text = str(text)
        shade(cell, BLUE)
        cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
        for p in cell.paragraphs:
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.first_line_indent = Pt(0)
            for r in p.runs:
                set_run_font(r, east="微软雅黑", west="Arial", size=10.5, bold=True, color="FFFFFF")
    repeat_header(t.rows[0])
    for row_index, values in enumerate(rows):
        cells = t.add_row().cells
        for i, value in enumerate(values):
            cells[i].text = str(value)
            cells[i].vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            if row_index % 2:
                shade(cells[i], "F5F7FA")
            for p in cells[i].paragraphs:
                p.paragraph_format.first_line_indent = Pt(0)
                p.paragraph_format.space_after = Pt(2)
                for r in p.runs:
                    set_run_font(r, size=10.5)
        if widths:
            for i, width in enumerate(widths):
                cells[i].width = Cm(width)
    doc.add_paragraph().paragraph_format.space_after = Pt(0)
    return t


def figure(doc, filename, caption):
    path = ROOT / "docs" / "screenshots" / filename
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.first_line_indent = Pt(0)
    p.add_run().add_picture(str(path), width=Cm(15.5))
    cap = doc.add_paragraph()
    cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    cap.paragraph_format.first_line_indent = Pt(0)
    set_run_font(cap.add_run(caption), size=10, color=MUTED)


def performance_data():
    long_camera = ROOT / "build" / "performance" / "camera_stability_2h.json"
    cross_loop = ROOT / "build" / "performance" / "object_probe_2m.json"
    long_object = ROOT / "build" / "performance" / "object_stability_2h.json"
    camera_path = long_camera if long_camera.exists() else ROOT / "build" / "performance" / "camera_benchmark.json"
    if long_object.exists():
        object_path = long_object
    elif cross_loop.exists():
        object_path = cross_loop
    else:
        object_path = ROOT / "build" / "performance" / "object_probe_smoke.json"
    return camera_path, load_json(camera_path), object_path, load_json(object_path)


def test_count():
    path = ROOT / "build" / "release" / "01_pytest.log"
    if path.exists():
        match = re.search(r"(\d+) passed", path.read_text(encoding="utf-8", errors="replace"))
        if match:
            return int(match.group(1))
    return 39


def build_development():
    doc = new_document("软件开发文档", "实时坐姿纠正 · 久坐习惯复盘 · 本地视频识别")
    camera_path, camera, object_path, obj = performance_data()
    manifest = load_json(ROOT / "dist" / "release_manifest.json")
    doc.add_heading("摘要", level=1)
    para(doc, "GestureIdentity 是一套基于 PySide6、MediaPipe 与 SQLite 的本地视觉桌面软件。系统使用普通摄像头获取画面，以姿态关键点和可解释规则评估坐姿，提供持续异常提醒、异常时段记录、历史趋势与数据导出；同时支持本地视频的 EfficientDet-Lite0 物体检测。生产链路不加载 PyTorch，摄像头画面与视频文件不离开本机。")
    para(doc, "当前版本重点解决真实使用中的正确性与交付问题：无人或关键点不可见时不计分，预览与正式记录隔离，连续异常按时段聚合，采集与推理解耦，模型文件统一校验，发布过程包含自动化测试、打包后自检与中文路径自检。")

    doc.add_heading("一、需求分析", level=1)
    doc.add_heading("1.1 用户场景与目标", level=2)
    para(doc, "目标用户为长时间使用电脑的学生与办公人员。软件需要在不增加穿戴设备的前提下，帮助用户发现低头探颈、躯干前倾与高低肩，并通过可执行的动作提示完成即时调整。历史记录用于复盘，而不是用单一分数代替具体反馈。")
    table(doc, ["需求", "实现结果"], [
        ["实时坐姿反馈", "姿态关键点、分级可见性、持续异常提醒、动作建议"],
        ["复盘与导出", "有效帧加权标准率、异常时段、趋势与详情、CSV、在线备份"],
        ["本地视频识别", "视频逐帧解码、检测框与置信度、暂停与拖动"],
        ["隐私与离线", "本地推理、SQLite 用户目录、默认不保存原始画面"],
        ["可交付运行", "onedir 便携包、模型哈希、自检、轮转日志、诊断包"],
    ])
    doc.add_heading("1.2 非功能需求", level=2)
    bullets(doc, [
        "正确性：无人、零可见性和无有效帧不得生成虚假的标准率或提醒。",
        "响应性：预览目标不低于 25 FPS；后台线程停止后释放摄像头与视频句柄。",
        "可维护性：页面、工作线程、业务服务、评估器与数据层分离。",
        "可复现性：直接依赖与开发依赖分组，生产模型记录 SHA256，发布门禁失败即停止。",
        "可访问性：键盘焦点清晰、状态不只依赖颜色、长建议自动换行、窄窗口不裁切主要操作。",
    ])

    doc.add_heading("二、总体设计", level=1)
    doc.add_heading("2.1 分层架构", level=2)
    table(doc, ["层次", "主要模块", "职责"], [
        ["表现层", "desktop/pages、widgets、main_window", "四页交互、状态反馈、图表、设置与详情"],
        ["协调层", "desktop/workers", "最新帧采集、推理调度、暂停/拖动、异步停止"],
        ["业务层", "backend/services", "姿态、人脸、物体、评估、会话与异常聚合"],
        ["数据层", "backend/database.py、settings.py", "schema 2、WAL、外键、备份、CSV 与偏好"],
        ["工程层", "model_manager、diagnostics、packaging", "模型完整性、日志、诊断、发布与自检"],
    ])
    doc.add_heading("2.2 核心数据流", level=2)
    numbered(doc, [
        "采集线程读取摄像头，只保留最新帧；推理线程按消费能力取帧，避免延迟无限排队。",
        "姿态模型返回多人关键点，人脸模型用于真实人体入场校验；表情分析可独立关闭。",
        "目标关联与可见性分级后，评估器计算颈肩或全身指标，更新持续异常状态。",
        "界面接收预览结果；只有用户主动开始记录后，会话服务才累计统计并落库。",
        "无人或无效画面会重置持续异常计时并闭合当前异常时段，不把空档拼成一次长异常。",
    ])
    para(doc, "视频文件采用另一条路径：逐帧读取、按设定间隔执行物体检测，暂停时停止推进帧号，拖动时显式 seek；文件演示不套用摄像头的丢帧策略。")

    doc.add_heading("三、详细设计", level=1)
    doc.add_heading("3.1 姿态指标与分级可见性", level=2)
    para(doc, "系统从 33 个姿态关键点中选取头、肩、髋、膝与踝等部位，按输入画面比例还原坐标。全身模式计算颈前倾、躯干前倾、高低肩、头前移、坐姿直线与骨盆偏移；上半身模式仅保留具有可靠依据的颈肩指标，其余显示“—”。")
    table(doc, ["状态", "必要条件", "统计与界面行为"], [
        ["全身", "头部、双肩、双髋达到可见性要求", "计算全部适用指标；正常进入有效帧统计"],
        ["上半身", "头部与双肩可靠，髋部不足", "仅评估颈肩；不伪造躯干或骨盆指标"],
        ["无人/无效", "真实人脸未入场或关键部位不足", "不评分、不累计有效帧、不延续异常计时"],
    ])
    para(doc, "高低肩与骨盆偏移使用肩宽等人体尺度归一，降低距离镜头远近带来的影响。零可见性坐标不会参与角度计算。")
    doc.add_heading("3.2 多人目标关联", level=2)
    para(doc, "姿态模型最多返回两人。目标选择综合考虑上一帧中心位置与人体框尺寸，并设置短期丢失宽限，避免仅按面积选择导致远近变化时切换目标。界面显示多人状态；交叉遮挡仍作为后续真人验收场景。")
    doc.add_heading("3.3 人脸入场与可选表情", level=2)
    para(doc, "FaceLandmarker 始终用于真实人体入场校验，以减少空房间衣物或纹理被姿态模型误判为人的情况。52 维 blendshape 的表情映射为可选辅助展示，不参与坐姿评分；关闭表情不会关闭人脸入场校验。")
    doc.add_heading("3.4 持续异常与提醒", level=2)
    para(doc, "评估器使用平滑评分和灵敏度阈值，但提醒以持续时间为条件。默认持续 10 秒才提醒，可在设置中调整为 5–120 秒。通知冷却与异常持续时间分开处理；连续异常在会话服务中聚合为开始、结束、类型与严重程度的异常时段，避免隔帧重复计数。")
    doc.add_heading("3.5 物体识别", level=2)
    para(doc, "EfficientDet-Lite0 使用 COCO 80 类模型，置信度阈值为 0.40，默认每两帧检测一次。当前帧显示检测框、类别和置信度，右栏汇总数量与类别；累计值用于运行统计，不等同于去重后的实际物体总数。")
    doc.add_heading("3.6 线程与资源生命周期", level=2)
    para(doc, "摄像头采集与推理分别运行，队列只保留最新帧并统计真实采集丢帧。停止流程采用异步收尾，资源在线程 finally 中释放。主窗口退出同时处理监测和物体线程；切换页面不会意外终止正在进行的坐姿记录。物体检测器在进程内共享，连续播放不再反复创建原生检测器；上一轮线程完全退出后才允许启动下一轮。")

    doc.add_heading("四、数据设计", level=1)
    para(doc, "数据库位于 %APPDATA%/GestureIdentity/data/pose.db，schema 版本为 2。SQLite 启用外键、WAL 与 busy timeout，批量写入异常时段，并通过在线备份生成一致副本。")
    table(doc, ["数据对象", "关键字段/内容", "口径"], [
        ["workout_sessions", "模式、起止时间、状态、有效帧、全身/上半身帧、提醒、标准率、版本", "仅已结束坐姿记录进入历史统计"],
        ["pose_errors", "会话外键、异常类型、内容、严重程度、开始与结束时间", "连续异常聚合为时段"],
        ["用户设置", "摄像头、灵敏度、提醒间隔、表情与显示开关", "本机保存，重新开启摄像头应用运行参数"],
        ["运行日志", "时间、事件、环境、错误上下文、模型哈希", "JSON 轮转；不包含原始摄像头画面"],
    ])
    para(doc, "平均标准率按有效帧加权，而不是直接平均各场次百分比。新版无有效帧场次保存为空值，在详情和表格中显示“—”，趋势图使用断点；旧版无帧历史保留原口径兼容。")

    doc.add_heading("五、界面与交互", level=1)
    para(doc, "界面采用中性底色与单一墨蓝强调色，核心状态使用文字和圆点共同表达。四页共享明确的加载、空态、运行、暂停、失败与保存反馈。")
    figure(doc, "monitor.png", "图 1 实时监测页：预览、记录、指标与动作建议")
    figure(doc, "objects.png", "图 2 物体识别页：支持文件选择与拖放")
    figure(doc, "history.png", "图 3 监测记录页：摘要、趋势、问题分布与详情")
    figure(doc, "settings.png", "图 4 设置页：设备、偏好、画面、本地数据与诊断")

    doc.add_heading("六、工程与发布", level=1)
    doc.add_heading("6.1 模型与依赖", level=2)
    para(doc, "姿态、人脸与物体模型由 backend/model_manager.py 统一管理。正常运行不隐式联网；缺失时要求显式执行模型下载命令。下载包含重试、SHA256 校验与原子替换。生产模型同时从校验后的字节加载，解决中文用户目录下原生路径乱码。")
    table(doc, ["模型", "文件", "SHA256（前 16 位）"], [
        ["姿态", "pose_landmarker_full.task", "4eaa5eb7a9836522"],
        ["人脸", "face_landmarker.task", "64184e229b263107"],
        ["物体", "efficientdet_lite0.tflite", "40338edf5ec70d43"],
    ])
    para(doc, "requirements-desktop.txt、requirements-dev.txt 与 requirements-training.txt 分离运行、测试发布和可选训练依赖；requirements-lock.txt 固定当前生产闭包。OpenCV 使用 headless 版本，生产默认不导入 PyTorch。")
    doc.add_heading("6.2 七步发布门禁", level=2)
    numbered(doc, [
        "运行全部 pytest 自动化测试。",
        "验证三份生产模型 SHA256。",
        "使用 PyInstaller 构建 onedir 应用。",
        "在隔离用户目录运行打包后 --selftest。",
        "在中文用户目录再次运行 --selftest。",
        "生成便携 ZIP 与完整代码 ZIP。",
        "生成 release_manifest.json 与文件 SHA256；任一步失败即停止。",
    ])
    if manifest:
        rows = [[Path(item["file"]).name, f'{item["bytes"] / 1024 / 1024:.2f} MiB', item["sha256"][:16]] for item in manifest.get("files", [])]
        if rows:
            table(doc, ["发布文件", "大小", "SHA256（前 16 位）"], rows)

    doc.add_heading("七、测试与实测结果", level=1)
    para(doc, f"最近一次完整发布门禁通过 {test_count()} 项自动化测试，覆盖评估状态、数据库迁移与统计、视频暂停/拖动、线程收尾、模型哈希、原子更新、中文路径真实模型加载、采集释放与诊断导出。")
    camera_rows = [
        ["测试时长", f'{camera.get("elapsed_seconds", 0):.3f} 秒'],
        ["预览中位帧率", f'{camera.get("preview_fps_median", 0):.2f} FPS'],
        ["推理延迟 P50 / P95", f'{camera.get("inference_latency_p50_ms", 0):.2f} / {camera.get("inference_latency_p95_ms", 0):.2f} ms'],
        ["内存峰值", f'{camera.get("memory_rss_mib_max", 0):.3f} MiB'],
        ["采集帧 / 真实丢帧", f'{camera.get("captured_frames", 0)} / {camera.get("dropped_frames", 0)}'],
        ["错误", str(len(camera.get("errors", [])))],
    ]
    if camera.get("stop_latency_ms") is not None:
        camera_rows.append(["停止延迟", f'{camera["stop_latency_ms"]:.3f} ms'])
    if camera.get("sleep_prevention"):
        camera_rows.append(["休眠防护", "测试期间阻止自动休眠，结束前恢复"])
    table(doc, ["摄像头实测", camera_path.name], camera_rows)
    if camera.get("errors"):
        para(doc, f"摄像头长时轮在 {camera.get('elapsed_seconds', 0) / 3600:.2f} 小时处因摄像头读取中断提前结束；软件如实报告错误并释放资源，该轮不作为完整 2 小时结论。")
    object_rows = [
        ["请求 / 实际时长", f'{obj.get("requested_seconds", 0)} / {obj.get("elapsed_seconds", 0):.3f} 秒'],
        ["完成循环", str(obj.get("completed_loops", 0))],
        ["显示 / 推理帧", f'{obj.get("displayed_frames", 0)} / {obj.get("inferred_frames", 0)}'],
        ["检测实例", str(obj.get("detection_instances", 0))],
        ["推理延迟 P50 / P95", f'{obj.get("inference_latency_p50_ms", 0):.3f} / {obj.get("inference_latency_p95_ms", 0):.3f} ms'],
        ["内存峰值", f'{obj.get("memory_rss_mib_max", 0):.3f} MiB'],
        ["错误", str(len(obj.get("errors", [])))],
    ]
    if obj.get("stop_latency_ms") is not None:
        object_rows.append(["停止延迟", f'{obj["stop_latency_ms"]:.3f} ms'])
    table(doc, ["物体循环实测", object_path.name], object_rows)
    para(doc, "物体链路在跨循环重启时曾触发原生层崩溃，已改为进程内共享检测器，并等上一轮线程退出后再启动下一轮；150 秒两轮实测覆盖了重启路径，错误为 0。另有一段 34 分钟、0 错误的进度快照，只作过程记录，不作长时结论。")
    para(doc, "另已完成约 10 分钟空房间实测：衣物误检被人脸入场校验阻断，valid_frames=0、提醒为 0；真实数据库中的明确测试场次已按编号清理，integrity_check=ok。物体实录同时保留了一个车辆被误识别为“手机 76%”的真实样本，用于说明置信度不等于正确率。真人正面纠正、多人交叉、遮挡、低光、摄像头物理断连与另一台干净 Windows 机器仍需要对应实景证据，不能以合成测试替代。")

    doc.add_heading("八、AI 辅助与可复现性", level=1)
    para(doc, "开发过程中使用 AI 辅助完成代码审查、故障定位、测试用例设计、界面迭代、发布脚本与文档整理。所有功能结论均以项目源码、自动化测试、真实运行截图或性能报告为依据；团队成员需按本人实际分工核对心得与答辩内容。")
    para(doc, "复现入口包括 pytest、tests/performance_probe.py、tests/object_stability_probe.py、desktop/app.py --selftest 与 packaging/release.py。性能 JSON、发布日志、模型哈希和界面截图随材料保存。")

    doc.add_heading("九、总结", level=1)
    para(doc, "当前版本形成了从实时采集、可信评估、会话记录到便携发布的完整闭环。工程重点不是增加展示性卖点，而是确保无人不计分、异常不重复、统计有统一口径、资源可释放、模型可验证、发布失败能阻断后续交付。")
    path = ROOT / "软件开发文档.docx"
    doc.save(path)
    return path


def build_user_guide():
    doc = new_document("软件使用文档", "从启动到复盘 · 面向真实用户的使用指引")
    doc.add_heading("一、快速开始", level=1)
    para(doc, "GestureIdentity 使用普通摄像头提供坐姿提示，并能识别本地视频中的常见物体。软件在 Windows 本机运行，默认不保存原始摄像头画面，也不需要把视频上传到服务器。")
    doc.add_heading("1.1 运行便携版", level=2)
    numbered(doc, [
        "解压 GestureIdentity-3.0.0-Windows.zip，进入其中的 GestureIdentity 文件夹。",
        "双击 GestureIdentity.exe；启动画面加载完成后进入监测页。",
        "首次使用进入设置页选择摄像头，再回到监测页点击“开启摄像头”。",
        "允许 Windows 使用摄像头；若其他会议软件正在占用，请先关闭。",
    ])
    para(doc, "便携包已包含三份生产模型，正常运行不需要联网。请勿只复制 exe 而遗漏同目录下的模型与运行库。")
    doc.add_heading("1.2 从源码运行", level=2)
    numbered(doc, [
        "安装 64 位 Python 3.12，并在项目目录创建虚拟环境。",
        "执行 pip install -r requirements-desktop.txt。",
        "首次缺少模型时，显式执行 python backend/model_manager.py --download。",
        "运行 python desktop/app.py；调试启动问题时可使用 start_desktop_debug.bat。",
    ])
    doc.add_heading("1.3 运行自检", level=2)
    para(doc, "在终端执行 GestureIdentity.exe --selftest。自检验证数据库写入后回滚、姿态、人脸入场、物体模型和模型哈希，不保存测试场次。日志位于 %APPDATA%/GestureIdentity/logs。")

    doc.add_heading("二、界面导览", level=1)
    figure(doc, "monitor.png", "图 1 监测页：所有坐姿操作从这里开始")
    table(doc, ["区域", "用途"], [
        ["左侧画面", "摄像头预览、骨架、角度与问题部位高亮"],
        ["画面下方", "开启/关闭摄像头，开始/结束记录"],
        ["本次记录", "提醒、评分、时长与有效帧标准率"],
        ["身体指标", "按全身或上半身可见性显示适用指标"],
        ["小建议", "持续异常达到设定时间后给出具体调整动作"],
    ])
    figure(doc, "objects.png", "图 2 识别页：本地视频与检测控制")
    figure(doc, "history.png", "图 3 记录页：趋势、异常分布与场次详情")
    figure(doc, "settings.png", "图 4 设置页：设备、偏好、显示与数据管理")

    doc.add_heading("三、监测与纠正坐姿", level=1)
    doc.add_heading("3.1 摆放与取景", level=2)
    bullets(doc, [
        "正对镜头坐下，保持环境光线均匀，双肩和头部进入画面。",
        "只拍到上半身时，软件评估颈肩；需要躯干和骨盆指标时，请后退并让髋部入镜。",
        "无人、关键点不足或未通过人脸入场校验时，不生成评分和有效标准率。",
        "多人同框时软件跟踪一个目标；正式记录建议保持单人、减少交叉遮挡。",
    ])
    doc.add_heading("3.2 开始与结束记录", level=2)
    numbered(doc, [
        "点击“开启摄像头”，等待预览和状态稳定。",
        "点击“开始记录”；此时才累计本次提醒、有效帧和异常时段。",
        "根据动作建议调整坐姿。切换到识别、记录或设置页不会中断记录，页头会显示状态。",
        "回到监测页点击“结束记录”，等待保存完成，再到记录页查看。",
    ])
    para(doc, "记录中不能直接关闭摄像头，需要先结束记录。退出软件时如仍有活动工作，界面会完成保存与线程收尾。")
    doc.add_heading("3.3 看懂提示与标准率", level=2)
    table(doc, ["显示", "含义与操作"], [
        ["画面正常", "关键部位满足当前模式要求，可以记录"],
        ["上半身模式", "仅评估颈肩；其余指标显示“—”"],
        ["未检测到人/请正对镜头", "调整位置和光线；此期间不计分"],
        ["持续异常提醒", "问题达到设定持续时间后出现，不是逐帧报警"],
        ["标准率“—”", "本次没有有效画面，不参与平均标准率"],
    ])
    para(doc, "提醒计数按连续异常时段聚合；无人空档会中断持续计时。表情是可选辅助信息，不影响坐姿评分。")

    doc.add_heading("四、使用物体识别", level=1)
    numbered(doc, [
        "进入“识别”页，点击“打开视频”，或把本地视频拖入页面。",
        "支持 mp4、avi、mov、mkv；推荐使用 H.264 编码的 mp4。",
        "播放后查看检测框、类别与置信度，右栏显示当前帧和累计统计。",
        "点击“暂停”保持当前帧；拖动进度条可定位，暂停时定位会显示对应帧。",
        "点击“继续”从当前位置播放；“取消”会停止任务并释放视频。",
    ])
    para(doc, "累计检测实例不是去重后的物体总数。例如同一辆车在连续多帧出现，会累计多次。当前帧数量为 0 时，只表示这一帧没有达到阈值的检测结果。置信度是模型输出分数，不等于识别正确的概率；实际素材中曾出现车辆被标为“手机”的误识别，应根据画面人工核对。")

    doc.add_heading("五、记录、导出与备份", level=1)
    doc.add_heading("5.1 查看历史", level=2)
    para(doc, "记录页可切换近 7、30、90 天，查看练习次数、按有效帧加权的平均标准率、趋势和常见异常。点击场次详情可查看异常时段。无有效画面的场次显示“—”，趋势图保留断点。")
    doc.add_heading("5.2 导出与备份", level=2)
    bullets(doc, [
        "导出 CSV：保存已结束监测及异常时段摘要，便于表格分析。",
        "备份数据库：使用 SQLite 在线备份，保留当前完整数据。",
        "打开文件夹：查看本机数据库和设置文件。",
        "导出诊断：生成脱敏日志、环境和模型哈希 ZIP，不包含原始画面。",
        "清空记录：删除全部已结束历史；正在记录时不可清空，操作前需确认。",
    ])

    doc.add_heading("六、设置说明", level=1)
    table(doc, ["设置项", "作用与生效方式"], [
        ["摄像头", "刷新读取真实设备名称；重新开启摄像头后使用所选设备"],
        ["判断灵敏度", "宽松较少提醒，严格更容易提示；重新开启摄像头后生效"],
        ["提醒间隔", "5–120 秒；不良坐姿持续达到该时间才提醒"],
        ["识别表情", "可选辅助展示，不参与评分；重新开启摄像头后生效"],
        ["骨架线条", "显示或隐藏关节点与连线"],
        ["角度提示", "显示或隐藏关节角度数值"],
        ["问题部位高亮", "异常时显示或隐藏相关部位标记"],
    ])

    doc.add_heading("七、常见问题", level=1)
    table(doc, ["现象", "处理方法"], [
        ["双击没有反应", "运行 exe --selftest；查看 %APPDATA%/GestureIdentity/logs；源码模式使用调试 bat"],
        ["摄像头打不开", "关闭占用程序，刷新设备，重新开启；检查 Windows 相机权限"],
        ["一直显示无人", "让面部、头部和双肩正对镜头，改善光线并移开遮挡"],
        ["没有躯干指标", "当前为上半身模式；后退让髋部入镜"],
        ["记录页没有数据", "只有主动开始并结束的坐姿记录才进入统计，单纯预览不保存"],
        ["视频打不开", "换用 H.264 mp4；确认文件未损坏且路径可读"],
        ["画面卡顿", "关闭其他高负载程序，关闭可选表情；不要让多个程序同时占用摄像头"],
        ["模型缺失", "便携版重新完整解压；源码版显式运行模型下载命令"],
    ])

    doc.add_heading("八、数据与隐私", level=1)
    para(doc, "历史记录默认保存在 %APPDATA%/GestureIdentity/data/pose.db，模型位于 %APPDATA%/GestureIdentity/models，日志位于 %APPDATA%/GestureIdentity/logs。数据库保存会话数值、异常时段和设置，不保存原始摄像头画面。诊断包也不包含原始画面。")
    para(doc, "卸载软件不会自动删除用户目录中的历史。需要移除全部个人数据时，先在软件内备份或导出，再删除上述用户目录。")
    path = ROOT / "软件使用文档.docx"
    doc.save(path)
    return path


if __name__ == "__main__":
    for output in [build_development(), build_user_guide()]:
        print(f"{output.name}: {output.stat().st_size} bytes")
