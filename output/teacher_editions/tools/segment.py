#!/usr/bin/env python3
"""Segment reading questions (18-45) of a Korean CSAT English exam PDF.
Outputs <out>/NN/segments.json, crop PNGs, and questions.txt (per-question text)."""
import sys, os, re, json, subprocess, glob
from html import unescape

UP = '/tmp/claude-0/s/960280650974/scratchpad/clean'
OUT = '/tmp/claude-0/s/960280650974/scratchpad/exams'
DPI = 200

def find_pdf(n):
    for f in glob.glob(UP + '/*.pdf'):
        m = re.match(r'^[0-9a-f]+-(\d+)_', os.path.basename(f))
        if m and int(m.group(1)) == n:
            return f

def lines_from_pdftotext(pdf):
    html = subprocess.run(['pdftotext', '-bbox-layout', pdf, '-'], capture_output=True, text=True).stdout
    pages = []
    for pm in re.finditer(r'<page width="([\d.]+)" height="([\d.]+)">(.*?)</page>', html, re.S):
        W, H = float(pm.group(1)), float(pm.group(2))
        lines = []
        for m in re.finditer(r'<line xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">(.*?)</line>', pm.group(3), re.S):
            words = [unescape(w) for w in re.findall(r'>([^<]*)</word>', m.group(5))]
            lines.append(dict(x0=float(m.group(1)), y0=float(m.group(2)), x1=float(m.group(3)), y1=float(m.group(4)), t=' '.join(words)))
        pages.append(dict(W=W, H=H, lines=lines))
    return pages

def lines_from_ocr(pdf, n):
    """OCR each page with tesseract (hOCR) and return lines in PDF points."""
    tmp = f'{OUT}/{n:02d}/ocr'
    os.makedirs(tmp, exist_ok=True)
    info = subprocess.run(['pdfinfo', pdf], capture_output=True, text=True).stdout
    npages = int(re.search(r'Pages:\s+(\d+)', info).group(1))
    W, H = [float(v) for v in re.search(r'Page size:\s+([\d.]+) x ([\d.]+)', info).groups()]
    pages = []
    for p in range(1, npages + 1):
        png = f'{tmp}/p{p}.png'
        if not os.path.exists(png):
            subprocess.run(['pdftoppm', '-r', '300', '-f', str(p), '-l', str(p), '-png', '-singlefile', pdf, png[:-4]], check=True)
        hocr = f'{tmp}/p{p}'
        if not os.path.exists(hocr + '.hocr'):
            subprocess.run(['tesseract', png, hocr, '-l', 'eng+kor', '--psm', '3', 'hocr'], capture_output=True)
        s = open(hocr + '.hocr').read()
        sc = W / (300 / 72 * W) * 1.0  # pixel -> point = 72/300
        sc = 72 / 300
        lines = []
        for m in re.finditer(r"class='ocr_(?:line|caption|textfloat|header)'[^>]*title=\"bbox (\d+) (\d+) (\d+) (\d+)[^\"]*\">(.*?)</span>\s*(?=<span class='ocr_(?:line|caption|textfloat|header)'|</p>)", s, re.S):
            words = [unescape(re.sub('<[^>]+>', '', w)) for w in re.findall(r"class='ocrx_word'[^>]*>(.*?)</span>", m.group(5), re.S)]
            t = ' '.join(w for w in words if w.strip())
            if not t:
                continue
            x0, y0, x1, y1 = [int(v) * sc for v in m.groups()[:4]]
            lines.append(dict(x0=x0, y0=y0, x1=x1, y1=y1, t=t))
        # split OCR lines that merged two column headers like "37. 39."
        fixed = []
        for l in lines:
            m = re.match(r'^(\d{2}\.)\s+(\d{2}\.)$', l['t'])
            if m and l['x1'] > W / 2 and l['x0'] < W / 2:
                fixed.append(dict(l, x1=W / 2 - 20, t=m.group(1)))
                fixed.append(dict(l, x0=W / 2 + 12, t=m.group(2)))
            else:
                fixed.append(l)
        pages.append(dict(W=W, H=H, lines=fixed))
    return pages

START = re.compile(r'^(\d{2})\s*[.,](\s|$)')
SET = re.compile(r'^\[\s*(41|43)\s*[～~∼\-–]\s*(42|45)\s*\]')
GRP = re.compile(r'^\[\s*(\d{2})\s*[～~∼\-–]\s*(\d{2})\s*\]')
HDR = re.compile(r'(문제지|^고\s*3$|교시|홀수형|짝수형|영어\s*영역|^\d{1,2}$|^[A-Z]$|^\d+\s*\d+$|저작권|한국교육과정평가원|이 문제지에|확인 사항|답안지)')

def segment(n):
    pdf = find_pdf(n)
    pages = lines_from_ocr(pdf, n) if n == 11 else lines_from_pdftotext(pdf)
    segs = []
    current = None  # id of question that may continue
    started = False
    for pi, pg in enumerate(pages):
        W, H = pg['W'], pg['H']
        mid = W / 2
        for col in (0, 1):
            cl = [l for l in pg['lines'] if ((l['x0'] + l['x1']) / 2 < mid) == (col == 0)]
            content = [l for l in cl if not (HDR.search(l['t'].strip()) and (l['y0'] < H * 0.14 or l['y0'] > H * 0.88 or len(l['t']) < 30))]
            content = [l for l in content if l['y0'] > H * 0.06 and l['y1'] < H * 0.955 and (l['x1'] - l['x0']) < W * 0.55]
            if not content:
                continue
            colx0 = min(l['x0'] for l in content)
            starts = []
            for l in content:
                t = l['t'].strip()
                m = SET.match(t)
                if m:
                    starts.append((l['y0'], f'{m.group(1)}-{m.group(2)}'))
                    continue
                m = GRP.match(t)
                if m and 18 <= int(m.group(1)) <= 40:
                    starts.append((l['y0'], m.group(1)))
                    continue
                m = START.match(t)
                if m and 18 <= int(m.group(1)) <= 45 and l['x0'] - colx0 < 25:
                    starts.append((l['y0'], m.group(1)))
            starts.sort()
            # drop duplicates
            ys = [s[0] for s in starts]
            bounds = []
            top = min(l['y0'] for l in content)
            if starts and starts[0][0] - top > 20 and started and current:
                bounds.append((current, top, starts[0][0]))
            elif not starts and started and current:
                bounds.append((current, top, max(l['y1'] for l in content) + 4))
            for i, (y, qid) in enumerate(starts):
                started = True
                end = starts[i + 1][0] if i + 1 < len(starts) else max(l['y1'] for l in content if l['y0'] >= y) + 4
                bounds.append((qid, y, end))
                current = qid
            for qid, y0, y1 in bounds:
                inside = [l for l in content if l['y0'] >= y0 - 2 and l['y0'] < y1 - 2]
                if not inside:
                    continue
                x0 = (0 if col == 0 else mid)
                x1 = (mid if col == 0 else W)
                yb = max(l['y1'] for l in inside)
                segs.append(dict(q=qid, page=pi + 1, x0=x0 + 4, x1=x1 - 4, y0=max(y0 - 6, 0), y1=min(yb + 6, H),
                                 text='\n'.join(l['t'] for l in sorted(inside, key=lambda l: (round(l['y0'] / 4), l['x0'])))))
    return pdf, pages, segs

def crop(pdf, n, segs):
    d = f'{OUT}/{n:02d}'
    os.makedirs(d + '/img', exist_ok=True)
    from PIL import Image
    cache = {}
    for i, s in enumerate(segs):
        p = s['page']
        if p not in cache:
            base = f'{d}/img/page{p}'
            if not os.path.exists(base + '.png'):
                subprocess.run(['pdftoppm', '-r', str(DPI), '-f', str(p), '-l', str(p), '-png', '-singlefile', pdf, base], check=True)
            cache[p] = Image.open(base + '.png')
        im = cache[p]
        sc = DPI / 72
        box = tuple(int(v * sc) for v in (s['x0'], s['y0'], s['x1'], s['y1']))
        name = f'img/s{i:02d}_{s["q"]}.png'
        im.crop(box).save(f'{d}/{name}')
        s['img'] = name

if __name__ == '__main__':
    for n in [int(a) for a in sys.argv[1:]]:
        pdf, pages, segs = segment(n)
        crop(pdf, n, segs)
        d = f'{OUT}/{n:02d}'
        json.dump(segs, open(f'{d}/segments.json', 'w'), ensure_ascii=False, indent=1)
        with open(f'{d}/questions.txt', 'w') as f:
            for s in segs:
                f.write(f"\n===== [{s['q']}] p{s['page']}\n{s['text']}\n")
        print(n, ' '.join(s['q'] for s in segs))
