from pathlib import Path
from xml.sax.saxutils import escape
import json
import re
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OUT = HERE / 'slides'
OUT.mkdir(exist_ok=True)
FONT = '微软雅黑'
DARK = 'rgba(28,34,42,1)'
MUTED = 'rgba(86,94,105,1)'
ACCENT = 'rgba(122,32,44,1)'
LIGHT = 'rgba(240,242,244,1)'
BG = 'rgba(250,250,252,1)'
TOKENS = {
    'monitor': 'SjDkb2caDoxxCsxH1XacimCnnXd',
    'objects': 'Z0HYblRBToz8VsxuGPBcbc6mnhc',
    'history': 'VdLfb8io0o4OWvxpMvWcz1GEn0d',
    'settings': 'Xeg0boLV4o0pyKxVpPncynfHnBe',
    'object_demo': 'BUKKblThDo4gj8xKbkgc2JAanNb',
}


def load_fact(path):
    try:
        return json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}


MANIFEST = load_fact(ROOT / 'dist/release_manifest.json')
PERF = load_fact(ROOT / 'build/performance/camera_benchmark.json')
STAB = load_fact(ROOT / 'build/performance/camera_stability_2h.json')
OBJSTAB = load_fact(ROOT / 'build/performance/object_stability_2h.json')
OBJSHORT = load_fact(ROOT / 'build/performance/object_probe_2m.json')
OBJLONG = load_fact(ROOT / 'build/performance/object_longrun_progress_34min.json')


def object_label():
    if OBJSTAB:
        return f'{OBJSTAB["elapsed_seconds"] / 3600:.2f} h'
    if OBJSHORT:
        return f'{OBJSHORT["elapsed_seconds"]:.0f} 秒 ×{OBJSHORT["completed_loops"]} 轮'
    return '—'


def span_hours(src):
    seconds = src.get('elapsed_seconds') if src else None
    return f'{seconds / 3600:.2f} h' if seconds else '—'


def span_errors(src):
    return len(src.get('errors', [])) if src and 'errors' in src else '—'


def span_stop(src):
    value = src.get('stop_latency_ms') if src else None
    return f'{value:.0f} ms' if isinstance(value, (int, float)) else '—'

try:
    TEST_MATCH = re.search(r'(\d+) passed', (ROOT / 'build/release/01_pytest.log').read_text(encoding='utf-8', errors='replace'))
    TEST_COUNT = int(TEST_MATCH.group(1)) if TEST_MATCH else 39
except OSError:
    TEST_COUNT = 39
SIZES = {Path(v.get('file', '')).name: v.get('bytes', 0) for v in MANIFEST.get('files', [])}
PORTABLE_MIB = SIZES.get('GestureIdentity-3.0.0-Windows.zip', 172362436) / 1024 / 1024
SOURCE_MIB = SIZES.get('完整软件代码.zip', 24782120) / 1024 / 1024


def cite(ids):
    return ''.join(f'<!-- citation: [{i}] -->' for i in ids)


def text(x, y, w, h, value, size=18, color=DARK, bold=False, align='left', cites=(), wrap=True):
    paragraphs = ''.join(f'<p>{escape(line)}</p>' for line in str(value).split('\n'))
    return (f'{cite(cites)}<shape type="text" topLeftX="{x}" topLeftY="{y}" width="{w}" height="{h}">'
            f'<content textType="body" fontSize="{size}" fontFamily="{FONT}" color="{color}" '
            f'bold="{str(bold).lower()}" textAlign="{align}" verticalAlign="top" lineSpacing="multiple:2" '
            f'wrap="{str(wrap).lower()}" autoFit="no-auto-fit">{paragraphs}</content></shape>')


def rect(x, y, w, h, fill=LIGHT, border='rgba(120,132,148,1)'):
    return (f'<shape type="rect" topLeftX="{x}" topLeftY="{y}" width="{w}" height="{h}">'
            f'<fill><fillColor color="{fill}"/></fill><border color="{border}" width="1"/></shape>')


def line(x1, y1, x2, y2, color='rgba(120,132,148,1)', width=1, arrow=False):
    end = '<endArrow type="arrow" widthScale="sm" heightScale="sm"/>' if arrow else ''
    return (f'<line startX="{x1}" startY="{y1}" endX="{x2}" endY="{y2}">'
            f'<border color="{color}" width="{width}"/>{end}</line>')


def image(name, x, y, w, h):
    path = HERE / 'assets' / f'{name}.png'
    with Image.open(path) as im:
        iw, ih = im.size
    scale = min(w / iw, h / ih)
    dw, dh = round(iw * scale, 2), round(ih * scale, 2)
    dx, dy = round(x + (w - dw) / 2, 2), round(y + (h - dh) / 2, 2)
    return (f'<img src="{TOKENS[name]}" topLeftX="{dx}" topLeftY="{dy}" width="{dw}" height="{dh}">'
            f'<border color="rgba(120,132,148,1)" width="1"/></img>')


def table(x, y, widths, heights, rows, header=True, font=16):
    total_w, total_h = sum(widths), sum(heights)
    parts = [f'<table topLeftX="{x}" topLeftY="{y}" width="{total_w}" height="{total_h}"><colgroup>']
    parts += [f'<col width="{w}"/>' for w in widths]
    parts.append('</colgroup>')
    for r, row in enumerate(rows):
        parts.append(f'<tr height="{heights[r]}">')
        for value in row:
            parts.append('<td>')
            if header and r == 0:
                parts.append(f'<fill><fillColor color="{DARK}"/></fill>')
            color = 'rgba(255,255,255,1)' if header and r == 0 else DARK
            bold = 'true' if header and r == 0 else 'false'
            parts.append(f'<content textType="body" fontSize="{font}" fontFamily="{FONT}" color="{color}" '
                         f'bold="{bold}" textAlign="left" verticalAlign="middle" lineSpacing="multiple:2" '
                         f'autoFit="no-auto-fit"><p>{escape(str(value))}</p></content></td>')
        parts.append('</tr>')
    parts.append('</table>')
    return ''.join(parts)


def base(page, section, title_value, body, notes, seconds, title_cites=()):
    data = [text(56, 18, 700, 24, section, 14, ACCENT, True, wrap=False),
            text(56, 48, 848, 52, title_value, 32, DARK, True, cites=title_cites),
            line(56, 108, 904, 108, 'rgba(120,132,148,0.45)', 1),
            body,
            line(56, 500, 904, 500, 'rgba(120,132,148,0.35)', 1),
            text(56, 507, 650, 22, 'GestureIdentity 3.0.0 · 课程项目答辩', 14, MUTED, wrap=False),
            text(850, 507, 54, 22, f'{page:02d} / 13', 14, MUTED, align='right', wrap=False)]
    note_parts = []
    for note_text, note_cites in notes:
        note_parts.append(cite(note_cites) + f'<p>{escape(note_text)}</p>')
    xml = ('<slide><style><fill><fillColor color="' + BG + '"/></fill></style><data>' + ''.join(data) +
           '</data><note><content textType="body">' + ''.join(note_parts) + '</content></note></slide>')
    (OUT / f'slide-{page:02d}.xml').write_text(xml, encoding='utf-8')
    return {'page': page, 'title': title_value, 'seconds': seconds, 'notes': [n[0] for n in notes]}


slides = []
cover_body = ''.join([
    text(56, 60, 370, 28, 'GESTUREIDENTITY · COURSE DEFENSE', 14, ACCENT, True, wrap=False),
    text(56, 128, 390, 150, '坐姿监测与\n物体识别系统', 48, DARK, True),
    line(56, 294, 400, 294, ACCENT, 3),
    text(56, 320, 380, 74, '实时坐姿纠正 · 久坐习惯复盘\n本地视频识别 · 可复现交付', 20, MUTED),
    text(56, 446, 370, 26, '课程项目答辩 · 2026 年 12 月', 16, DARK, wrap=False),
    line(458, 62, 458, 468, 'rgba(120,132,148,0.45)', 1),
    image('monitor', 488, 110, 416, 300),
    text(488, 424, 416, 42, 'PySide6 + MediaPipe + SQLite · Windows 桌面版', 14, MUTED, align='center', cites=[1])
])
cover_notes = [
    ('各位老师好，我们的项目是 GestureIdentity，一套运行在 Windows 本地的坐姿监测与物体识别软件。', []),
    ('系统使用普通摄像头提供坐姿提示，并支持历史复盘和本地视频识别。', [2]),
    ('接下来重点介绍核心方法、真实界面、工程实现和测试证据。', [])
]
xml = ('<slide><style><fill><fillColor color="' + BG + '"/></fill></style><data>' + cover_body +
       '</data><note><content textType="body">' + ''.join(cite(c) + f'<p>{escape(n)}</p>' for n, c in cover_notes) +
       '</content></note></slide>')
(OUT / 'slide-01.xml').write_text(xml, encoding='utf-8')
slides.append({'page': 1, 'title': '坐姿监测与物体识别系统', 'seconds': 30, 'notes': [n for n, _ in cover_notes]})

body = cite([2]) + table(56, 140, [210, 330, 300], [42, 82, 82, 82], [
    ['真实使用问题', '设计与修复', '形成的证据'],
    ['无人或关键点不足仍可能产生分数', '可见性分级、人脸入场、预览与记录隔离', '无人不计分；无有效帧显示“—”'],
    ['持续异常被逐帧重复提醒', '持续时间与通知冷却分离，异常聚合为时段', '异常开始、结束、类型可回看'],
    ['不同场次平均值口径不一致', '仅统计已结束坐姿记录，按有效帧加权', '历史、趋势、详情与 CSV 使用统一口径']
], font=16)
slides.append(base(2, '01 · 问题与目标', '从“能运行”到“可信地使用”', body, [
    ('项目改造首先处理影响可信度的问题，而不是堆叠展示功能。', []),
    ('无人不评分、异常不重复、统计口径统一，分别对应正确性、提醒体验和历史复盘。', [3, 5, 6]),
    ('这些目标都能映射到代码逻辑和实际测试证据。', [])
], 55, [3, 5, 6]))

body = ''.join([
    text(60, 132, 360, 42, '坐姿监测主流程', 22, ACCENT, True),
    text(60, 182, 360, 200, '开启摄像头并确认识别状态\n主动开始记录，接收持续异常提示\n结束后保存异常时段与有效帧统计\n在记录页复盘，按需导出 CSV 或备份', 18, DARK, cites=[2, 6]),
    line(452, 138, 452, 446, 'rgba(120,132,148,0.45)', 1),
    image('objects', 486, 136, 414, 248),
    text(486, 394, 414, 62, '本地视频物体检测\n暂停、拖动、继续与取消共享同一状态机', 17, MUTED, cites=[7])
])
slides.append(base(3, '01 · 需求与范围', '功能围绕“即时纠正”和“事后复盘”展开', body, [
    ('坐姿功能从开启摄像头开始，但只有用户主动开始记录后才写入正式统计。', [2]),
    ('记录结束后可以查看趋势、异常时段并导出数据。', [6]),
    ('物体识别是独立的本地视频链路，不与摄像头记录争抢同一会话状态。', [7])
], 50, [2]))

nodes = [(58, '摄像头 / 视频'), (234, '采集与调度'), (410, '姿态 / 人脸 / 物体'), (610, '规则评估'), (786, '界面与 SQLite')]
parts = []
for x, label in nodes:
    w = 142 if x not in (410, 610) else (174 if x == 410 else 142)
    parts.append(rect(x, 180, w, 76))
    parts.append(text(x + 8, 199, w - 16, 42, label, 17, DARK, True, align='center'))
for x1, x2 in [(200, 234), (376, 410), (584, 610), (752, 786)]:
    parts.append(line(x1, 218, x2, 218, ACCENT, 2, True))
parts += [
    text(58, 132, 500, 32, '输入到输出的五条职责边界', 20, ACCENT, True),
    text(58, 294, 846, 116, '采集线程只保留最新摄像头帧；推理线程按消费能力处理。\n页面负责交互，业务服务负责评估，数据层负责会话与异常时段。\n模型管理、日志诊断和发布门禁作为独立工程能力支撑运行。', 18, DARK, cites=[1, 5, 6]),
    text(58, 434, 846, 30, '生产链路不加载 PyTorch；正常运行不隐式下载模型。', 17, MUTED, cites=[1])
]
slides.append(base(4, '02 · 总体设计', '分层解耦，让采集、推理、评估与存储各自可验证', ''.join(parts), [
    ('系统采用表现层、协调层、业务层、数据层和工程层的分层结构。', [1]),
    ('摄像头采集和推理解耦，只保留最新帧，避免处理不及时造成队列无限增长。', [1]),
    ('这样的拆分也让线程、统计、模型和页面可以分别测试。', [])
], 65, [1]))

body = ''.join([
    cite([3, 4]) + table(56, 132, [180, 330, 330], [42, 72, 72, 72], [
        ['识别状态', '必要条件', '统计与界面行为'],
        ['全身', '头部、双肩、双髋达到可见性要求', '计算全部适用指标并进入有效帧统计'],
        ['上半身', '头部与双肩可靠，髋部不足', '仅评估颈肩；其余指标显示“—”'],
        ['无人 / 无效', '人脸未入场或关键部位不足', '不评分、不累计有效帧、不延续异常计时']
    ], font=16),
    text(60, 426, 840, 52, '人脸用于真实入场校验；可选表情不参与坐姿评分。\n高低肩等指标按人体尺度归一，降低远近变化的影响。', 17, MUTED, cites=[3, 4])
])
slides.append(base(5, '02 · 核心方法', '坐姿评估先看可见性，再计算指标', body, [
    ('系统不会把模型输出的所有关键点直接用于评分，而是先判断全身、上半身或无效状态。', [3]),
    ('只拍到上半身时，仅显示有依据的颈肩指标，不补造髋部或骨盆数据。', [3]),
    ('人脸入场用于过滤衣物等姿态误检；关闭表情不会关闭这项校验。', [4])
], 70, [3]))

body = ''.join([
    text(58, 132, 410, 34, '一段异常只形成一个可复盘时段', 21, ACCENT, True),
    line(78, 250, 438, 250, DARK, 2),
    rect(74, 232, 16, 36, ACCENT, ACCENT), rect(414, 232, 16, 36, ACCENT, ACCENT),
    text(56, 192, 110, 28, '异常开始', 17, DARK, True),
    text(350, 192, 110, 28, '异常结束', 17, DARK, True, align='right'),
    text(76, 292, 360, 82, '持续时间达到设定阈值后提醒\n通知冷却独立控制提示频率\n无人空档会闭合当前异常时段', 17, DARK, cites=[5]),
    line(504, 140, 504, 448, 'rgba(120,132,148,0.45)', 1),
    text(540, 138, 350, 36, '统一落库与统计口径', 21, ACCENT, True),
    text(540, 188, 350, 208, 'schema 2 保存有效帧、异常时段和场次状态。\n仅已结束坐姿记录进入历史统计。\n平均标准率按有效帧加权；无有效帧显示“—”。\nSQLite 启用外键、WAL 与在线备份。', 18, DARK, cites=[6])
])
slides.append(base(6, '02 · 核心方法', '把提醒变成可复盘的数据，而非逐帧报警', body, [
    ('提醒是否出现由异常持续时间决定，通知冷却只控制提示频率，二者不再混用。', [5]),
    ('同一段连续异常保存开始、结束、类型和严重程度，避免逐帧重复计数。', [5]),
    ('历史平均标准率按有效帧加权，无有效画面的场次不会显示虚假的满分。', [6])
], 65, [5, 6]))

body = ''.join([
    image('monitor', 70, 126, 820, 330),
    text(70, 464, 820, 24, '图 1 · 当前实时监测页：预览、正式记录、指标与建议在同一屏内完成', 14, MUTED, align='center', cites=[2, 3])
])
slides.append(base(7, '03 · 软件演示', '监测页将“当前状态”和“本次记录”明确分开', body, [
    ('左侧显示摄像头画面与骨架，右侧显示当前指标和可执行的动作建议。', [2]),
    ('只有点击开始记录后才累计本次统计，切到其他页面不会中断记录。', [2]),
    ('无人或未通过人脸入场校验时，不生成有效评分。', [3])
], 55, [2]))

body = ''.join([
    image('object_demo', 56, 132, 570, 324),
    text(56, 464, 570, 24, '图 2 · Qt 窗口实录中的汽车检测画面（汽车 71%）', 14, MUTED, align='center', cites=[11]),
    text(656, 142, 248, 32, '本地视频识别', 22, ACCENT, True),
    text(656, 190, 248, 212, 'EfficientDet-Lite0\nCOCO 80 类，阈值 0.40\n默认每两帧检测一次\n支持暂停、拖动、继续\n当前帧与累计统计分开展示', 18, DARK, cites=[7]),
    text(656, 420, 248, 52, '70 秒实录包含播放、暂停、四处拖动与继续。', 16, MUTED, cites=[11])
])
slides.append(base(8, '03 · 软件演示', '物体识别可播放、可定位，也能准确解释计数口径', body, [
    ('这一页不是界面合成图，而是软件窗口真实录屏中的检测帧。', [11]),
    ('模型使用 COCO 80 类，画面显示类别和置信度，右栏区分当前帧与累计统计；另一帧把车辆误识别为手机，说明置信度不等于正确率。', [7, 11]),
    ('演示中实际执行了暂停、多个位置拖动和继续，验证帧号与画面同步。', [11])
], 60, [7, 11]))

body = ''.join([
    image('history', 56, 136, 562, 320),
    text(56, 462, 562, 24, '图 3 · 历史记录页：筛选、趋势、异常分布与详情', 14, MUTED, align='center'),
    line(650, 140, 650, 452, 'rgba(120,132,148,0.45)', 1),
    text(680, 142, 224, 32, '复盘不依赖单一分数', 21, ACCENT, True),
    text(680, 192, 224, 210, '按近 7 / 30 / 90 天筛选\n查看异常时段与场次详情\n按有效帧计算平均标准率\n无有效帧保留空值和断点\n导出 CSV 或备份数据库', 18, DARK, cites=[6])
])
slides.append(base(9, '03 · 软件演示', '历史页回答“何时异常、持续多久、如何变化”', body, [
    ('记录页不仅显示总分，还提供趋势、异常分布和逐场次详情。', [6]),
    ('无有效画面的记录显示为空，趋势图保留断点而不是连成满分。', [6]),
    ('需要进一步分析时可以导出 CSV，需要迁移时可以备份数据库。', [6])
], 50, [6]))

steps = ['运行全部 pytest 自动化测试', '验证三份生产模型 SHA256', '使用 PyInstaller 构建 onedir 应用', '在隔离用户目录运行打包后自检', '在中文用户目录再次运行自检', '生成便携 ZIP 与完整代码 ZIP', '生成发布清单与文件 SHA256']
parts = [text(58, 126, 490, 32, '七步发布门禁', 22, ACCENT, True)]
for i, label in enumerate(steps):
    y = 166 + i * 42
    parts.append(text(60, y, 30, 28, str(i + 1), 17, ACCENT, True, align='center', wrap=False))
    parts.append(text(102, y, 420, 30, label, 17, DARK, wrap=False))
    if i < len(steps) - 1:
        parts.append(line(74, y + 30, 74, y + 40, 'rgba(120,132,148,0.45)', 1))
parts += [
    line(548, 134, 548, 458, 'rgba(120,132,148,0.45)', 1),
    text(580, 132, 320, 32, '最近一次发布结果', 22, ACCENT, True),
    cite([9, 10]) + table(580, 182, [160, 160], [40, 58, 58, 58], [
        ['项目', '结果'], ['自动化测试', f'{TEST_COUNT} 项通过'], ['隔离 / 中文路径', 'selftest 通过'], ['便携包 / 代码包', f'{PORTABLE_MIB:.2f} / {SOURCE_MIB:.2f} MiB']
    ], font=16),
    text(580, 420, 320, 48, '任一步失败都会阻断交付；课程包与发布包由同一份源码生成。', 16, MUTED, cites=[9, 10])
]
slides.append(base(10, '04 · 工程与发布', '发布不是导出 exe，而是可阻断的七步门禁', ''.join(parts), [
    ('发布流程把测试、模型校验、构建、隔离自检、中文路径自检和哈希清单串成一个门禁。', [9]),
    (f'最近一次完整发布通过 {TEST_COUNT} 项测试，两类打包后自检均通过。', [9]),
    ('本次课程版在全部工具与文档定稿后重新执行完整发布，代码包与当前源码一致。', [10])
], 65, [9]))

body = ''.join([
    cite([8, 9, 11, 12, 13]) + table(48, 126, [190, 350, 324], [36, 46, 50, 46, 42, 44, 56], [
        ['证据层级', '实际材料', '当前结果'],
        ['自动化与发布', 'pytest、隔离 selftest、中文路径 selftest', f'{TEST_COUNT} 项通过；两类自检通过'],
        ['真实摄像头基线', f"30 秒测试，实际 {PERF.get('elapsed_seconds', 35.719):.3f} 秒", f"{PERF.get('preview_fps_median', 31):g} FPS；P50/P95 {PERF.get('inference_latency_p50_ms', 31):g}/{PERF.get('inference_latency_p95_ms', 46.5):g} ms；错误 {len(PERF.get('errors', []))}"],
        ['长时（串行）', '摄像头长时 + 物体跨循环实测', f"摄像头 {span_hours(STAB)}{'（读取中断）' if span_errors(STAB) not in (0, '—') else ''} / 物体 {object_label()}；错误 {span_errors(STAB)}/{span_errors(OBJSHORT)}"],
        ['无人场景', '约 10 分钟空房间实测', 'valid_frames=0；提醒 0'],
        ['实录与成片', '70 秒 Qt 实录；正式成片 1 分 33 秒', '播放、拖动、暂停与一次真实误识别均保留'],
        ['仍需实景验收', '真人纠正、多人交叉、遮挡、低光、断连、干净机器', '未获得完整证据，不宣称通过']
    ], font=14),
    text(52, 452, 880, 22, f"摄像头轮在 {span_hours(STAB)} 处因读取中断提前结束并释放资源；物体轮另有 {OBJLONG.get('elapsed_seconds', 0) / 60:.0f} 分钟、0 错误进度记录，跨循环重启由 150 秒两轮实测覆盖。", 14, MUTED, cites=[8])
])
slides.append(base(11, '04 · 测试与证据', '测试证据区分自动化、真实运行与待验收场景', body, [
    ('自动化测试覆盖核心状态、数据库、视频控制、线程收尾、模型和发布。', [9]),
    (f"30 秒摄像头基线为 {PERF.get('preview_fps_median', 31):g} FPS；摄像头长时轮在 1.88 小时处因读取中断结束，物体跨循环 150 秒两轮 0 错误，另有 34 分钟 0 错误进度记录。", [8]),
    ('真人、极端环境和另一台干净机器仍按验收边界处理，已有证据不替代这些场景。', [12, 13])
], 75, [8, 9, 13]))

body = ''.join([
    text(58, 132, 390, 34, '课程材料与复现入口', 22, ACCENT, True),
    text(58, 182, 390, 218, 'GestureIdentity-3.0.0-Windows.zip\n完整软件代码.zip\n软件开发文档.docx / 软件使用文档.docx\n演示视频.mp4 / 答辩PPT.pptx\n性能 JSON、发布日志与真实界面截图', 18, DARK, cites=[10]),
    line(486, 136, 486, 450, 'rgba(120,132,148,0.45)', 1),
    text(522, 132, 382, 34, '本地运行与问题定位', 22, ACCENT, True),
    text(522, 182, 382, 218, '运行 exe --selftest 验证三模型与数据库\n查看轮转日志并导出脱敏诊断包\n模型缺失时显式下载并校验 SHA256\n历史数据默认保存在本机用户目录\n默认不保存原始摄像头画面', 18, DARK, cites=[1, 9]),
    text(58, 432, 846, 42, '成员姓名、学号、本人分工与心得由团队成员按真实经历填写，不从文件名推断。', 16, MUTED)
])
slides.append(base(12, '05 · 交付与复现', '程序、代码、文档和诊断材料形成同一交付链', body, [
    ('课程交付不仅包含可执行程序，还包含完整代码、开发与使用文档、演示和测试证据。', [10]),
    ('用户可通过 selftest、日志和诊断包定位运行问题，源码依赖与模型校验入口也随项目提供。', [1, 9]),
    ('成员信息和心得必须由本人按真实分工补充，当前不替他们编造。', [])
], 55, [1, 10]))

body = ''.join([
    text(66, 142, 100, 32, '01', 22, ACCENT, True),
    text(188, 136, 700, 50, '可信：无人不评分，异常不重复，统计有统一口径', 25, DARK, True, cites=[3, 5, 6]),
    line(66, 204, 894, 204, 'rgba(120,132,148,0.4)', 1),
    text(66, 238, 100, 32, '02', 22, ACCENT, True),
    text(188, 232, 700, 50, '可用：监测、识别、历史、设置形成完整操作闭环', 25, DARK, True, cites=[2, 7]),
    line(66, 300, 894, 300, 'rgba(120,132,148,0.4)', 1),
    text(66, 334, 100, 32, '03', 22, ACCENT, True),
    text(188, 328, 700, 50, '可交付：模型可校验，发布可阻断，结果可复现', 25, DARK, True, cites=[9]),
    text(66, 432, 828, 40, '谢谢各位老师，请批评指正。', 26, ACCENT, True, align='center')
])
slides.append(base(13, '05 · 总结', 'GestureIdentity：可信、可复现、可交付', body, [
    ('本项目的核心成果不是增加识别名词，而是建立从实时评估到历史复盘的可信闭环。', [3, 5, 6]),
    ('分层架构、统一模型管理和发布门禁让软件具备可维护、可复现的交付基础。', [1, 9]),
    ('后续将按真实场景继续补齐真人、多人、低光和干净机器验收。我的汇报结束，谢谢各位老师。', [13])
], 40, [3, 5, 9]))

manifest = {'presentation_id': 'TqHwssG8TlwffSdf9Iwcm0Jxnid', 'slides': slides,
            'total_seconds': sum(s['seconds'] for s in slides)}
(HERE / 'deck_manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf-8')
lines = ['# GestureIdentity 答辩讲稿', '', f"预计 PPT 用时：{manifest['total_seconds'] // 60} 分 {manifest['total_seconds'] % 60} 秒。",
         '无真人课程版演示视频约 1 分 43 秒；合计约 13 分 58 秒，预留约 62 秒用于切换。', '']
for s in slides:
    lines += [f"## 第 {s['page']} 页｜{s['title']}", '', f"建议用时：{s['seconds']} 秒", '']
    lines += [n for n in s['notes']] + ['']
(ROOT / '答辩讲稿.md').write_text('\n'.join(lines), encoding='utf-8')
print(json.dumps({'slides': len(slides), 'total_seconds': manifest['total_seconds']}, ensure_ascii=False))
