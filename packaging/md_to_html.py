"""把课程文档的 Markdown 内容源转成适合 html-to-doc 的排版 HTML。"""
import html
import re
import sys
from pathlib import Path

CSS = """
body{font-family:'Microsoft YaHei','Segoe UI',sans-serif;font-size:11pt;line-height:1.65;color:#1b2433;margin:0 0 0 0;}
h1{font-size:24pt;font-weight:700;color:#12203a;text-align:center;margin:36pt 0 18pt;}
h2{font-size:16pt;font-weight:700;color:#1d3557;border-bottom:2px solid #2b63d9;padding-bottom:5pt;margin:24pt 0 12pt;}
h3{font-size:13pt;font-weight:700;color:#233b5e;margin:18pt 0 8pt;}
p{margin:7pt 0;text-align:justify;}
ul,ol{margin:6pt 0 10pt 18pt;}
li{margin:3pt 0;}
table{border-collapse:collapse;width:100%;margin:10pt 0;font-size:10pt;}
th{background:#eef3fb;color:#16335c;font-weight:700;border:1px solid #cdd8e8;padding:6pt 8pt;text-align:left;}
td{border:1px solid #dce3ec;padding:6pt 8pt;vertical-align:top;}
strong{color:#12203a;}
code{font-family:Consolas,monospace;background:#f3f5f8;padding:1pt 3pt;border-radius:3px;}
.cover{text-align:center;padding:90pt 0 50pt;}
.cover .title{font-size:30pt;font-weight:700;color:#12203a;letter-spacing:2pt;}
.cover .sub{font-size:15pt;color:#5a6472;margin-top:18pt;}
.cover .meta{font-size:11pt;color:#98a1b0;margin-top:60pt;}
.page-break{page-break-after:always;}
.note{background:#f6f8fc;border-left:3px solid #2b63d9;padding:8pt 12pt;margin:10pt 0;color:#3c4657;}
"""

def inline(s: str) -> str:
    s = html.escape(s, quote=False)
    s = re.sub(r'`([^`]+)`', r'<code>\1</code>', s)
    s = re.sub(r'\*\*([^*]+)\*\*', r'<strong>\1</strong>', s)
    return s

def md_to_html(text: str, title: str, subtitle: str) -> str:
    lines = text.splitlines()
    out = []
    i = 0
    while i < len(lines):
        ln = lines[i].strip()
        if not ln:
            i += 1
            continue
        if ln.startswith('# '):
            i += 1
            continue
        if ln.startswith('## '):
            out.append(f'<h2>{inline(ln[3:])}</h2>')
            i += 1
            continue
        if ln.startswith('### '):
            out.append(f'<h3>{inline(ln[4:])}</h3>')
            i += 1
            continue
        if ln.startswith('|'):
            rows = []
            while i < len(lines) and lines[i].strip().startswith('|'):
                rows.append([c.strip() for c in lines[i].strip().strip('|').split('|')])
                i += 1
            if len(rows) >= 2 and set(rows[1][0].replace(':','')) <= {'-'}:
                header = rows[0]; body = rows[2:]
            else:
                header = rows[0]; body = rows[1:]
            out.append('<table><thead><tr>' + ''.join(f'<th>{inline(c)}</th>' for c in header) + '</tr></thead><tbody>')
            for r in body:
                out.append('<tr>' + ''.join(f'<td>{inline(c)}</td>' for c in r) + '</tr>')
            out.append('</tbody></table>')
            continue
        if ln.startswith('- '):
            items = []
            while i < len(lines) and lines[i].strip().startswith('- '):
                items.append(lines[i].strip()[2:])
                i += 1
            out.append('<ul>' + ''.join(f'<li>{inline(x)}</li>' for x in items) + '</ul>')
            continue
        if re.match(r'^\d+\. ', ln):
            items = []
            while i < len(lines) and re.match(r'^\d+\. ', lines[i].strip()):
                items.append(re.sub(r'^\d+\. ', '', lines[i].strip()))
                i += 1
            out.append('<ol>' + ''.join(f'<li>{inline(x)}</li>' for x in items) + '</ol>')
            continue
        # 段落（合并到空行）
        para = [ln]
        i += 1
        while i < len(lines) and lines[i].strip() and not lines[i].strip().startswith(('#','|','- ')) and not re.match(r'^\d+\. ', lines[i].strip()):
            para.append(lines[i].strip())
            i += 1
        out.append(f'<p>{inline(" ".join(para))}</p>')
    cover = (f'<div class="cover page-break"><div class="title">{html.escape(title)}</div>'
             f'<div class="sub">{html.escape(subtitle)}</div>'
             f'<div class="meta">坐姿监测与物体识别 · 课程项目材料</div></div>')
    return (f'<html><head><meta charset="utf-8"><style>{CSS}</style></head>'
            f'<body>{cover}' + ''.join(out) + '</body></html>')

if __name__ == '__main__':
    src = Path(sys.argv[1])
    dst = Path(sys.argv[2])
    title = sys.argv[3]
    sub = sys.argv[4] if len(sys.argv) > 4 else ''
    dst.write_text(md_to_html(src.read_text(encoding='utf-8'), title, sub), encoding='utf-8')
    print('HTML_OK', dst)
