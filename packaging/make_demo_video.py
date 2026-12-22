"""生成课程演示视频：真实 UI 截图 + 中文讲解字幕 + 阶段标题。
注意：这是"截图合成演示视频"，不是屏幕录制；可在有摄像头时替换为真实录屏。
"""
from pathlib import Path
import math
import subprocess

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
SHOTS = ROOT / "docs" / "screenshots"
OUT = ROOT / "演示视频.mp4"
W, H = 1280, 720
FPS = 24

FONT = "C:/Windows/Fonts/msyh.ttc"
FONT_B = "C:/Windows/Fonts/msyhbd.ttc"
f_title = ImageFont.truetype(FONT_B, 44)
f_head = ImageFont.truetype(FONT_B, 30)
f_body = ImageFont.truetype(FONT, 23)
f_small = ImageFont.truetype(FONT, 17)

BG = (30, 38, 52)
BG2 = (19, 25, 36)
WHITE = (244, 247, 252)
MUTED = (160, 172, 191)
BLUE = (43, 99, 217)

# 每段：(截图, 阶段标题, 讲解字幕, 秒数)
SCENES = [
    (None, "坐姿监测 · 本地运行",
     ["一个摄像头，实时纠正坐姿", "无需穿戴设备，画面不出本机", "课程项目：坐姿监测与物体识别"], 6),
    ("monitor.png", "功能一 · 实时坐姿纠正",
     ["实时监测颈前倾、躯干前倾、高低肩、头前移", "不良姿势持续 10 秒才提醒，避免频繁打扰", "提示给的是动作：把头抬起来一点，让耳朵回到肩膀上方"], 9),
    ("monitor_upper.png", "边界处理 · 上半身也能用",
     ["只拍到上半身时自动切换上半身模式", "只判断颈前倾与高低肩，其余指标不瞎猜", "没有髋部就不算躯干角度，绝不用预测关节糊弄"], 8),
    ("history.png", "功能二 · 久坐习惯复盘",
     ["每次会话记录提醒次数、标准率与时长", "趋势图看出习惯变化，常见问题定位高频错误", "数据保存在本机数据库，随时回看"], 8),
    ("objects.png", "功能三 · 本地视频物体识别",
     ["导入本地视频逐帧检测常见物品", "画面叠加检测框与置信度，支持暂停与拖动进度", "识别在本机完成，视频不上传"], 8),
    ("settings.png", "个性化与隐私",
     ["摄像头、骨架、角度、表情都可按需开关", "一键清空历史，打开数据目录", "侧边栏常驻：本地运行，画面不会离开这台电脑"], 7),
]

def text_center(d, y, text, font, fill):
    box = d.textbbox((0, 0), text, font=font)
    w = box[2] - box[0]
    d.text(((W - w) / 2, y), text, font=font, fill=fill)

def make_frame(scene, t, total, idx):
    shot, head, lines, _ = scene
    img = Image.new("RGB", (W, H), BG2)
    d = ImageDraw.Draw(img)
    # 背景渐变条
    for x in range(W):
        k = x / W
        d.line((x, 0, x, 7), fill=(int(43 + (16 - 43) * k), int(99 + (31 - 99) * k), int(217 + (51 - 217) * k)))
    text_center(d, 28, head, f_head, WHITE)
    d.line((90, 78, W - 90, 78), fill=(70, 82, 102), width=1)

    if shot:
        src = Image.open(SHOTS / shot).convert("RGB")
        # 截图缩到视频区
        maxw, maxh = 1080, 430
        scale = min(maxw / src.width, maxh / src.height)
        src = src.resize((int(src.width * scale), int(src.height * scale)), Image.LANCZOS)
        x = (W - src.width) // 2
        y = 96
        # 阴影
        d.rounded_rectangle((x - 6, y - 6, x + src.width + 6, y + src.height + 6),
                            radius=10, fill=(12, 16, 24))
        img.paste(src, (x, y))
    else:
        # 封面：画一个抽象徽标区
        cx, cy = W // 2, 300
        d.rounded_rectangle((cx - 92, cy - 92, cx + 92, cy + 92), radius=28, fill=(36, 64, 95))
        d.ellipse((cx - 58, cy - 62, cx - 20, cy - 24), fill=WHITE)
        d.line((cx - 30, cy - 16, cx - 18, cy + 34, cx + 40, cy + 34, cx + 40, cy + 78),
               fill=WHITE, width=16, joint="curve")
        d.line((cx - 50, cy + 84, cx + 56, cy + 84), fill=BLUE, width=6)

    # 字幕区
    y0 = 552
    d.rounded_rectangle((80, y0 - 14, W - 80, y0 + 100), radius=14, fill=(24, 31, 43))
    for i, line in enumerate(lines):
        text_center(d, y0 + i * 31 + 2, line, f_body if i == 0 else f_small,
                    WHITE if i == 0 else MUTED)

    # 底部进度
    p = min(1.0, t / max(total, 0.01))
    d.rounded_rectangle((80, H - 32, W - 80, H - 28), radius=2, fill=(60, 70, 86))
    d.rounded_rectangle((80, H - 32, 80 + int((W - 160) * p), H - 28), radius=2, fill=BLUE)
    d.text((80, H - 24), f"{idx + 1} / {len(SCENES)}", font=f_small, fill=MUTED)
    return img

def main():
    frames_dir = ROOT / "build" / "video_frames"
    frames_dir.mkdir(parents=True, exist_ok=True)
    n = 0
    for idx, scene in enumerate(SCENES):
        shot, head, lines, seconds = scene
        total_frames = seconds * FPS
        for k in range(total_frames):
            # 字幕逐条进入
            shown = lines[: min(len(lines), 1 + k // (FPS * 2))]
            make_frame((shot, head, shown, seconds), k / FPS, seconds, idx).save(
                frames_dir / f"{n:05d}.png")
            n += 1
    cmd = ["ffmpeg", "-y", "-framerate", str(FPS), "-i", str(frames_dir / "%05d.png"),
           "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "22",
           "-movflags", "+faststart", str(OUT)]
    subprocess.run(cmd, check=True, capture_output=True)
    print(f"视频已生成: {OUT} ({n} 帧)")

if __name__ == "__main__":
    main()
