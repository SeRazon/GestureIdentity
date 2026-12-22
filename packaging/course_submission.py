"""按课程截图要求封装 8 项材料；缺成员心得或超过 500MB 时阻断。"""
from __future__ import annotations
import argparse
import hashlib
import json
import re
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LIMIT = 500 * 1024 * 1024


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(1024*1024), b''):
            h.update(block)
    return h.hexdigest()


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--group-name', required=True, help='例如：张三组；不要添加文件名扩展名')
    p.add_argument('--reflection', action='append', required=True,
                   help='实名心得 DOCX；调用三次，文件名须为 姓名_专业_学号_个人经历与心得.docx')
    args = p.parse_args()
    group = args.group_name.strip()
    if not re.fullmatch(r'[^\\/:*?"<>|]+组', group):
        raise SystemExit('组名格式应为“组长真实姓名组”')
    files = [ROOT/'答辩PPT.pptx', ROOT/'演示视频.mp4', ROOT/'dist/完整软件代码.zip',
             ROOT/'软件开发文档.docx', ROOT/'软件使用文档.docx']
    reflections = [Path(v).resolve() for v in args.reflection]
    if len(reflections) != 3 or len(set(reflections)) != 3:
        raise SystemExit('必须提供三名成员互不相同的实名心得')
    for path in reflections:
        if not re.fullmatch(r'[^_\\/:*?"<>|]+_[^_/:*?"<>|]+_\d+_个人经历与心得\.docx', path.name):
            raise SystemExit(f'心得文件名不符合“姓名_专业_学号_个人经历与心得.docx”：{path.name}')
        if '模板' in path.name:
            raise SystemExit('模板不能作为正式心得提交')
    files += reflections
    for path in files:
        if not path.is_file() or path.stat().st_size == 0:
            raise SystemExit(f'材料缺失或为空：{path}')
    total = sum(path.stat().st_size for path in files)
    if total >= LIMIT:
        raise SystemExit(f'课程材料总大小 {total} 字节，达到或超过 500MB 限制')
    output = ROOT/'dist'/f'{group}_坐姿监测_成绩评定材料.zip'
    temp = output.with_suffix('.packing')
    with zipfile.ZipFile(temp, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for path in files:
            z.write(path, path.name)
    with zipfile.ZipFile(temp) as z:
        if len(z.namelist()) != 8 or z.testzip() is not None:
            raise SystemExit('最终 ZIP 文件数或 CRC 校验失败')
    temp.replace(output)
    report = {'file': output.name, 'bytes': output.stat().st_size, 'under_500mb': True,
              'entries': [{'name': path.name, 'bytes': path.stat().st_size, 'sha256': sha256(path)} for path in files],
              'zip_sha256': sha256(output)}
    (ROOT/'dist/课程材料校验.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
