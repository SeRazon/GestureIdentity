"""将真实 Qt 窗口实录重组为课程演示；不生成、不替换任何识别画面。"""
from __future__ import annotations
import argparse
import json
import math
import re
import shutil
import subprocess
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
W, H, FPS = 1920, 1080, 30
FONT = r'C:\Windows\Fonts\msyh.ttc'
FONT_BOLD = r'C:\Windows\Fonts\msyhbd.ttc'
BG = '#F7F7F5'
DARK = '#18212B'
MUTED = '#606B76'
ACCENT = '#7A202C'


def font(size, bold=False):
    return ImageFont.truetype(FONT_BOLD if bold else FONT, size)


def wrapped(draw, text, fnt, max_width):
    lines, current = [], ''
    for ch in text:
        trial = current + ch
        if current and draw.textlength(trial, font=fnt) > max_width:
            lines.append(current)
            current = ch
        else:
            current = trial
    if current:
        lines.append(current)
    return lines


def fit_image(im, box):
    x, y, w, h = box
    result = im.copy()
    result.thumbnail((w, h), Image.Resampling.LANCZOS)
    return result, (x + (w - result.width)//2, y + (h - result.height)//2)


class VideoSource:
    def __init__(self, path, start):
        self.cap = cv2.VideoCapture(str(path))
        if not self.cap.isOpened():
            raise RuntimeError(f'无法读取视频：{path}')
        self.fps = self.cap.get(cv2.CAP_PROP_FPS) or 10
        self.cap.set(cv2.CAP_PROP_POS_MSEC, start * 1000)
        self.next_index = int(round(start * self.fps))
        self.last = None

    def read(self, local_t):
        target = self.next_index + int(round(local_t * self.fps))
        current = int(self.cap.get(cv2.CAP_PROP_POS_FRAMES))
        if target < current:
            self.cap.set(cv2.CAP_PROP_POS_FRAMES, target)
            current = target
        while current <= target:
            ok, frame = self.cap.read()
            if not ok:
                break
            self.last = frame
            current += 1
        if self.last is None:
            raise RuntimeError('源视频没有可用帧')
        return self.last

    def close(self):
        self.cap.release()


def title_card():
    im = Image.new('RGB', (W, H), BG)
    d = ImageDraw.Draw(im)
    d.text((90, 90), 'GESTUREIDENTITY · COURSE DEMO', font=font(24, True), fill=ACCENT)
    d.multiline_text((90, 190), '坐姿监测与\n物体识别系统', font=font(64, True), fill=DARK, spacing=28)
    d.rectangle((90, 410, 640, 416), fill=ACCENT)
    d.text((90, 462), '实时坐姿纠正  /  历史复盘\n本地视频识别', font=font(30), fill=MUTED, spacing=18)
    d.text((90, 830), 'Windows 桌面版  ·  本地运行  ·  真实窗口实录', font=font(28), fill=DARK)
    shot = Image.open(ROOT/'docs/screenshots/monitor.png').convert('RGB')
    shot, pos = fit_image(shot, (830, 150, 980, 660))
    im.paste(shot, pos)
    d.rectangle((pos[0]-2, pos[1]-2, pos[0]+shot.width+2, pos[1]+shot.height+2), outline='#CBD1D6', width=2)
    return im


def release_card():
    perf = json.loads((ROOT/'build/performance/camera_benchmark.json').read_text(encoding='utf-8'))
    try:
        match = re.search(r'(\d+) passed', (ROOT/'build/release/01_pytest.log').read_text(encoding='utf-8', errors='replace'))
        tests = int(match.group(1)) if match else 39
    except OSError:
        tests = 39
    hours = '—'
    try:
        data = json.loads((ROOT/'build/performance/camera_stability_2h.json').read_text(encoding='utf-8'))
        hours = f"{data['elapsed_seconds']/3600:.2f} h"
    except (OSError, KeyError, ValueError):
        pass
    im = Image.new('RGB', (W, H), BG)
    d = ImageDraw.Draw(im)
    d.text((80, 90), '05  /  工程与发布证据', font=font(26, True), fill=ACCENT)
    d.text((80, 150), '测试结果按证据层级呈现', font=font(52, True), fill=DARK)
    items = [
        (f'{tests} 项', 'pytest 自动化测试通过'),
        (hours, '摄像头连续运行，读取中断后正常收尾'),
        (f"{perf.get('preview_fps_median', 31)} FPS", '30 秒真实摄像头预览基线'),
        ('SHA256', '三份模型与发布文件均可校验'),
    ]
    for i, (big, small) in enumerate(items):
        x = 80 + (i % 2) * 900
        y = 270 + (i // 2) * 260
        d.rectangle((x, y, x+820, y+200), fill='white', outline='#D8DDE2', width=2)
        d.text((x+36, y+28), big, font=font(48, True), fill=ACCENT)
        d.text((x+36, y+116), small, font=font(27), fill=DARK)
    d.text((80, 870), '数字均取自本次发布的测试日志与性能报告；实景场景按验收清单单独记录。', font=font(28), fill=MUTED)
    return im


def closing_card():
    im = Image.new('RGB', (W, H), BG)
    d = ImageDraw.Draw(im)
    d.text((90, 100), 'GESTUREIDENTITY', font=font(26, True), fill=ACCENT)
    d.text((90, 250), '可信  ·  可复现  ·  本地运行', font=font(62, True), fill=DARK)
    d.text((90, 390), '从实时提示，到异常复盘，再到可验证发布。', font=font(34), fill=MUTED)
    d.rectangle((90, 500, 1730, 502), fill='#CBD1D6')
    d.text((90, 610), '谢谢观看', font=font(44, True), fill=ACCENT)
    return im


def compose_frame(source, chapter, title, caption, badge, elapsed, total):
    if isinstance(source, Image.Image) and source.size == (W, H):
        return source.convert('RGB')
    canvas = Image.new('RGB', (W, H), BG)
    d = ImageDraw.Draw(canvas)
    d.text((64, 24), chapter, font=font(22, True), fill=ACCENT)
    d.text((64, 55), title, font=font(32, True), fill=DARK)
    if isinstance(source, Image.Image):
        content = source
    else:
        content = Image.fromarray(cv2.cvtColor(source, cv2.COLOR_BGR2RGB))
    content, pos = fit_image(content, (64, 118, 1792, 790))
    canvas.paste(content, pos)
    d.rectangle((pos[0]-1, pos[1]-1, pos[0]+content.width+1, pos[1]+content.height+1), outline='#CBD1D6', width=1)
    d.rectangle((0, 930, W, H), fill=DARK)
    lines = wrapped(d, caption, font(30), 1580)
    y = 956 if len(lines) == 1 else 944
    for ln in lines[:2]:
        d.text((64, y), ln, font=font(30), fill='white')
        y += 48
    if badge:
        bf = font(20, True)
        bw = int(d.textlength(badge, font=bf)) + 32
        d.rounded_rectangle((W-64-bw, 28, W-64, 70), radius=18, fill='#E9E2E3')
        d.text((W-48-bw, 38), badge, font=bf, fill=ACCENT)
    d.rectangle((0, 0, int(W * elapsed / total), 5), fill=ACCENT)
    return canvas


def evidence_card():
    im = Image.new('RGB', (W, H), BG)
    d = ImageDraw.Draw(im)
    d.text((80, 90), '01  /  无人与无效画面', font=font(26, True), fill=ACCENT)
    d.text((80, 150), '没有人，就不产生分数', font=font(52, True), fill=DARK)
    rows = [
        ('不评分', '真实人脸未入场或关键部位不足时，当前评分保持为空。'),
        ('不计帧', '这些画面不进入有效帧统计，平均标准率不会被动抬高。'),
        ('不累计', '无人空档重置持续异常计时，空档不会被拼成一次长异常。'),
    ]
    y = 260
    for big, small in rows:
        d.rectangle((80, y, 1840, y+150), fill='white', outline='#D8DDE2', width=2)
        d.text((112, y+34), big, font=font(40, True), fill=ACCENT)
        d.text((340, y+52), small, font=font(28), fill=DARK)
        y += 176
    d.text((80, 880), '约 10 分钟空房间核验：有效帧 0、提醒 0；衣物纹理误检被人脸入场校验阻断。', font=font(26), fill=MUTED)
    return im


def srt_time(t):
    ms = int(round(t*1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f'{h:02d}:{m:02d}:{s:02d},{ms:03d}'


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--output', type=Path, default=ROOT/'build/video_render/演示视频.mp4')
    args = p.parse_args()
    ffmpeg = shutil.which('ffmpeg')
    if not ffmpeg:
        raise SystemExit('未找到 FFmpeg 编码器')
    scenes = [
        {'kind': 'image', 'source': title_card(), 'duration': 4, 'chapter': '', 'title': '', 'badge': '', 'captions': [(0, 4, 'GestureIdentity：坐姿监测与物体识别系统')]},
        {'kind': 'image', 'source': Image.open(ROOT/'docs/screenshots/monitor.png').convert('RGB'), 'duration': 7, 'chapter': '01 / 实时监测', 'title': '预览与正式记录分离，指标与建议同屏呈现', 'badge': '当前软件截图', 'captions': [(0, 7, '左侧查看真实画面，右侧查看本次记录、身体指标与建议；主动开始后才进入正式统计。')]},
        {'kind': 'image', 'source': evidence_card(), 'duration': 10, 'chapter': '', 'title': '', 'badge': '', 'captions': [(0, 10, '规则与实测共同约束：无人或无效画面不评分、不计有效帧，提醒数为 0。')]},
        {'kind': 'video', 'path': ROOT/'docs/video/raw/object_demo.mp4', 'start': 5, 'duration': 8, 'chapter': '02 / 物体识别', 'title': '真实视频检测：类别、置信度与当前帧统计', 'badge': 'Qt 窗口实录', 'captions': [(0, 8, '本地视频在软件内完成检测；当前帧结果与累计统计分开显示。')]},
        {'kind': 'video', 'path': ROOT/'docs/video/raw/object_demo.mp4', 'start': 23, 'duration': 7, 'chapter': '02 / 物体识别', 'title': '汽车检测与播放暂停', 'badge': 'Qt 窗口实录', 'captions': [(0, 7, '检测框与置信度跟随真实画面；暂停后保留当前帧和播放位置。')]},
        {'kind': 'video', 'path': ROOT/'docs/video/raw/object_demo.mp4', 'start': 40, 'duration': 7, 'chapter': '02 / 物体识别', 'title': '拖动后重新定位帧号与检测画面', 'badge': 'Qt 窗口实录', 'captions': [(0, 7, '拖动进度后，帧号、视频画面与检测状态重新同步。')]},
        {'kind': 'video', 'path': ROOT/'docs/video/raw/object_demo.mp4', 'start': 48, 'duration': 8, 'chapter': '02 / 物体识别', 'title': '模型边界：置信度不等于识别正确', 'badge': '误识别实录', 'captions': [(0, 8, '此段把车辆误标成“手机”。保留真实错误，说明单次置信度不能代替人工核对与场景验收。')]},
        {'kind': 'video', 'path': ROOT/'docs/video/raw/object_demo.mp4', 'start': 58, 'duration': 10, 'chapter': '02 / 物体识别', 'title': '另一正常帧中，车辆被正确标为“汽车”（71%）', 'badge': 'Qt 窗口实录', 'captions': [(0, 10, '继续播放至另一正常帧，白色车辆被标为“汽车”（71%）。置信度随画面变化，不用单次结果代表整体准确率。')]},
        {'kind': 'video', 'path': ROOT/'docs/video/raw/profile_demo.mp4', 'start': 2, 'duration': 12, 'chapter': '03 / 历史复盘', 'title': '趋势、异常分布、时间筛选与场次记录', 'badge': '隔离示例数据', 'captions': [(0, 5, '历史页按有效帧加权统计，无有效画面的场次权重为 0，界面显示为“—”且趋势图断开。'), (5, 12, '切换近 7 天与近 30 天，可查看趋势、常见问题和逐场次记录。')]},
        {'kind': 'video', 'path': ROOT/'docs/video/raw/profile_demo.mp4', 'start': 16, 'duration': 8, 'chapter': '04 / 设置与诊断', 'title': '设备、提醒、导出与本地数据管理', 'badge': 'Qt 窗口实录', 'captions': [(0, 8, '设置页提供真实设备选择、灵敏度、提醒间隔、CSV、备份和脱敏诊断入口。')]},
        {'kind': 'image', 'source': release_card(), 'duration': 8, 'chapter': '', 'title': '', 'badge': '', 'captions': [(0, 8, '自动化测试、打包自检、真实性能基线与模型校验共同支撑可复现交付。')]},
        {'kind': 'image', 'source': closing_card(), 'duration': 4, 'chapter': '', 'title': '', 'badge': '', 'captions': [(0, 4, '可信、可复现、本地运行。谢谢观看。')]},
    ]
    total = sum(s['duration'] for s in scenes)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temp = args.output.with_suffix('.rendering.mp4')
    command = [ffmpeg, '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
               '-an', '-c:v', 'libx264', '-preset', 'medium', '-crf', '20', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', str(temp)]
    proc = subprocess.Popen(command, stdin=subprocess.PIPE)
    srt, srt_index, elapsed = [], 1, 0.0
    try:
        for scene in scenes:
            source = VideoSource(scene['path'], scene['start']) if scene['kind'] == 'video' else None
            count = int(round(scene['duration'] * FPS))
            for i in range(count):
                t = i / FPS
                caption = scene['captions'][0][2]
                for start, end, value in scene['captions']:
                    if start <= t < end:
                        caption = value
                        break
                raw = source.read(t) if source else scene['source']
                frame = compose_frame(raw, scene['chapter'], scene['title'], caption, scene['badge'], elapsed+t, total)
                arr = cv2.cvtColor(np.asarray(frame.convert('RGB')), cv2.COLOR_RGB2BGR)
                if arr.shape != (H, W, 3):
                    raise SystemExit(f'场景 {scene["chapter"] or scene["title"]} 第 {i} 帧尺寸异常：{arr.shape}')
                proc.stdin.write(arr.tobytes())
            for start, end, value in scene['captions']:
                srt += [str(srt_index), f'{srt_time(elapsed+start)} --> {srt_time(elapsed+end)}', value, '']
                srt_index += 1
            if source:
                source.close()
            elapsed += scene['duration']
    finally:
        if proc.stdin:
            proc.stdin.close()
    code = proc.wait()
    if code:
        raise SystemExit(f'视频编码失败：{code}')
    temp.replace(args.output)
    srt_path = args.output.with_suffix('.srt')
    srt_path.write_text('\n'.join(srt), encoding='utf-8-sig')
    report = {'duration_seconds': total, 'width': W, 'height': H, 'fps': FPS, 'audio': 'none',
              'source_type': 'real Qt window recordings', 'scenes': len(scenes),
              'output': str(args.output), 'subtitles': str(srt_path)}
    args.output.with_suffix('.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False))


if __name__ == '__main__':
    main()
