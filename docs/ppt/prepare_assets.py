from pathlib import Path
import shutil
import cv2

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent / 'assets'
OUT.mkdir(parents=True, exist_ok=True)
for name in ('monitor', 'objects', 'history', 'settings'):
    shutil.copy2(ROOT / 'docs' / 'screenshots' / f'{name}.png', OUT / f'{name}.png')
cap = cv2.VideoCapture(str(ROOT / 'docs' / 'video' / 'raw' / 'object_demo.mp4'))
cap.set(cv2.CAP_PROP_POS_MSEC, 60000)
ok, frame = cap.read()
cap.release()
if not ok:
    raise RuntimeError('无法提取物体演示帧')
if not cv2.imwrite(str(OUT / 'object_demo.png'), frame):
    raise RuntimeError('物体演示帧保存失败')
print('assets ready')
