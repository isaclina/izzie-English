#!/usr/bin/env python3
"""Render teacher's edition PDF for an exam from segments.json + notes.txt."""
import sys, os, json, re, base64, html, asyncio

BASE = '/tmp/claude-0/s/960280650974/scratchpad/exams'
OUTDIR = '/workspace/izzie-English/output/teacher_editions'

TITLES = {
    1: '2025학년도 대학수학능력시험', 2: '2024학년도 대학수학능력시험', 3: '2023학년도 대학수학능력시험',
    4: '2025학년도 9월 모의평가', 5: '2024학년도 9월 모의평가', 6: '2023학년도 9월 모의평가',
    7: '2025학년도 6월 모의평가', 8: '2024학년도 6월 모의평가', 9: '2023학년도 6월 모의평가',
    10: '2022학년도 대학수학능력시험', 11: '2021학년도 대학수학능력시험', 12: '2020학년도 대학수학능력시험',
    13: '2022학년도 9월 모의평가', 14: '2021학년도 9월 모의평가', 15: '2020학년도 9월 모의평가',
    16: '2022학년도 6월 모의평가', 17: '2021학년도 6월 모의평가', 18: '2020학년도 6월 모의평가',
    19: '2024학년도 3월 고3 전국연합학력평가', 20: '2023학년도 3월 고3 전국연합학력평가',
}
FILES = {
    1: '01_2025_수능', 2: '02_2024_수능', 3: '03_2023_수능', 4: '04_2025_9월모평', 5: '05_2024_9월모평',
    6: '06_2023_9월모평', 7: '07_2025_6월모평', 8: '08_2024_6월모평', 9: '09_2023_6월모평',
    10: '10_2022_수능', 11: '11_2021_수능', 12: '12_2020_수능', 13: '13_2022_9월모평', 14: '14_2021_9월모평',
    15: '15_2020_9월모평', 16: '16_2022_6월모평', 17: '17_2021_6월모평', 18: '18_2020_6월모평',
    19: '19_2024_3월학평', 20: '20_2023_3월학평',
}


def parse_notes(path):
    """Format:
    @18 | 주제
    #해석
    text...
    #단어
    word | meaning
    #구문
    english || explanation
    """
    notes, cur, sec = {}, None, None
    for raw in open(path, encoding='utf-8'):
        line = raw.rstrip('\n')
        if line.startswith('@'):
            k, _, topic = line[1:].partition('|')
            cur = notes.setdefault(k.strip(), {'topic': topic.strip(), 'tr': [], 'voc': [], 'syn': []})
            sec = None
        elif line.startswith('#'):
            sec = {'해석': 'tr', '단어': 'voc', '구문': 'syn'}[line[1:].strip()]
        elif cur is not None and sec and line.strip():
            if sec == 'tr':
                cur['tr'].append(line.strip())
            elif sec == 'voc':
                w, _, m = line.partition('|')
                cur['voc'].append((w.strip(), m.strip()))
            else:
                e, _, x = line.partition('||')
                cur['syn'].append((e.strip(), x.strip()))
    return notes


def esc(s):
    s = html.escape(s)
    # **bold** and __underline__ helpers
    s = re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', s)
    s = re.sub(r'__(.+?)__', r'<u>\1</u>', s)
    return s


def img_tag(path):
    b = base64.b64encode(open(path, 'rb').read()).decode()
    return f'<img src="data:image/png;base64,{b}">'


CSS = """
@import url('https://fonts.googleapis.com/css2?family=Noto+Sans+KR:wght@400;500;700;900&family=Noto+Serif+KR:wght@400;600&display=block');
@page { size: A4; margin: 14mm 13mm 14mm 13mm; }
* { box-sizing: border-box; }
body { font-family: 'Noto Sans KR', sans-serif; font-size: 9.6pt; color: #1d1d1f; line-height: 1.6; margin: 0; }
.cover { height: 250mm; display: flex; flex-direction: column; justify-content: center; align-items: center; text-align: center; page-break-after: always; }
.cover .tag { letter-spacing: .3em; font-size: 11pt; color: #6b5b3e; font-weight: 700; }
.cover h1 { font-size: 26pt; margin: 6mm 0 2mm; font-weight: 900; }
.cover h2 { font-size: 17pt; margin: 0 0 8mm; font-weight: 500; color: #333; }
.cover .rule { width: 60mm; height: 1.2mm; background: #6b5b3e; margin: 4mm auto 8mm; }
.cover .legend { font-size: 10pt; color: #444; line-height: 2; }
.cover .legend span { display: inline-block; padding: 0 3mm; margin: 0 1mm; border-radius: 1mm; color: #fff; font-weight: 700; }
.toc { page-break-after: always; }
.toc h3 { font-size: 13pt; border-bottom: 2px solid #6b5b3e; padding-bottom: 2mm; }
.toc table { width: 100%; border-collapse: collapse; font-size: 9.6pt; }
.toc td { padding: 1.4mm 2mm; border-bottom: 1px solid #e3ddd0; vertical-align: top; }
.toc td.n { width: 18mm; font-weight: 700; color: #6b5b3e; }
.q { page-break-before: always; }
.qhead { display: flex; align-items: stretch; margin-bottom: 3mm; border: 1.5px solid #6b5b3e; border-radius: 1.5mm; overflow: hidden; }
.qhead .num { background: #6b5b3e; color: #fff; font-weight: 900; font-size: 14pt; padding: 1.5mm 4mm; white-space: nowrap; display:flex; align-items:center; }
.qhead .topic { padding: 1.5mm 4mm; font-size: 11.5pt; font-weight: 700; display:flex; align-items:center; }
.qhead .topic small { font-weight: 500; color: #6b5b3e; margin-right: 2.5mm; font-size: 9pt; letter-spacing: .1em; }
.paper { border: 1px solid #cfcfcf; padding: 2mm 3mm; margin-bottom: 4mm; }
.paper img { display: block; width: 118mm; margin: 0 auto; }
.paper .sub { border-top: 1px dashed #bbb; margin-top: 1.5mm; padding-top: 1.5mm; }
.sec { margin: 0 0 3.5mm; break-inside: auto; }
.sec h4 { margin: 0 0 1.5mm; font-size: 10.5pt; display: inline-block; color: #fff; padding: .4mm 3mm; border-radius: 1mm; }
.sec.tr h4 { background: #2f5d8a; } .sec.voc h4 { background: #3d7a4f; } .sec.syn h4 { background: #8a3f2f; }
.sec.tr p { margin: 0 0 1.2mm; font-family: 'Noto Serif KR', serif; font-size: 9.8pt; line-height: 1.75; text-align: justify; }
.voc table { width: 100%; border-collapse: collapse; font-size: 9pt; }
.voc td { padding: .7mm 1.6mm; border-bottom: 1px solid #e6eee8; vertical-align: top; }
.voc td.w { font-weight: 700; color: #234b2f; width: 22%; }
.voc td.m { width: 28%; }
.syn ol { margin: 0; padding-left: 5.5mm; }
.syn li { margin-bottom: 1.8mm; break-inside: avoid; }
.syn .en { font-style: italic; color: #111; }
.syn .ex { display: block; color: #444; padding-left: 1mm; }
.syn .ex::before { content: '▸ '; color: #8a3f2f; }
"""


def build_html(n, notes, segs):
    d = f'{BASE}/{n:02d}'
    # group segments by key, keeping order; sub-questions of sets go under set key
    order, groups = [], {}
    for s in segs:
        q = s['q']
        key = q
        if q in ('41', '42'):
            key = '41-42'
        if q in ('43', '44', '45'):
            key = '43-45'
        if key not in groups:
            groups[key] = []
            order.append(key)
        groups[key].append(s)
    parts = []
    title = TITLES[n]
    parts.append(f"""<div class="cover"><div class="tag">TEACHER'S EDITION</div>
<h1>{title}</h1><h2>영어 영역 · 독해 18~45번 교사용 해설지</h2><div class="rule"></div>
<div class="legend">문항 번호 옆 <b>주제(한국어)</b> · 시험지 원문 아래<br>
<span style="background:#2f5d8a">해석</span> → <span style="background:#3d7a4f">단어 뜻</span> → <span style="background:#8a3f2f">구문 연구</span> 순서</div></div>""")
    toc = ''.join(f'<tr><td class="n">{k}번</td><td>{esc(notes.get(k, {}).get("topic", ""))}</td></tr>' for k in order)
    parts.append(f'<div class="toc"><h3>문항별 주제 한눈에 보기</h3><table>{toc}</table></div>')
    for k in order:
        nt = notes.get(k)
        if nt is None:
            raise SystemExit(f'missing notes for {n}:{k}')
        imgs = []
        prev = None
        for s in groups[k]:
            cls = ' class="sub"' if prev is not None and s['q'] != prev and s['q'] in ('41', '42', '43', '44', '45') else ''
            imgs.append(f'<div{cls}>{img_tag(os.path.join(d, s["img"]))}</div>')
            prev = s['q']
        label = k.replace('-', '~')
        tr = ''.join(f'<p>{esc(p)}</p>' for p in nt['tr'])
        rows = []
        v = nt['voc']
        for i in range(0, len(v), 2):
            a = v[i]
            b = v[i + 1] if i + 1 < len(v) else ('', '')
            rows.append(f'<tr><td class="w">{esc(a[0])}</td><td class="m">{esc(a[1])}</td><td class="w">{esc(b[0])}</td><td class="m">{esc(b[1])}</td></tr>')
        syn = ''.join(f'<li><span class="en">{esc(e)}</span><span class="ex">{esc(x)}</span></li>' for e, x in nt['syn'])
        parts.append(f"""<section class="q"><div class="qhead"><div class="num">{label}번</div><div class="topic"><small>주제</small>{esc(nt['topic'])}</div></div>
<div class="paper">{''.join(imgs)}</div>
<div class="sec tr"><h4>① 해석</h4>{tr}</div>
<div class="sec voc"><h4>② 단어 뜻</h4><table>{''.join(rows)}</table></div>
<div class="sec syn"><h4>③ 구문 연구</h4><ol>{syn}</ol></div></section>""")
    return f'<!DOCTYPE html><html lang="ko"><head><meta charset="utf-8"><title>{title} 교사용</title><style>{CSS}</style></head><body>{"".join(parts)}</body></html>'


def to_pdf(html_path, pdf_path):
    import subprocess
    subprocess.run(['node', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'pdf.js'), html_path, pdf_path], check=True)


if __name__ == '__main__':
    os.makedirs(OUTDIR, exist_ok=True)
    for n in [int(a) for a in sys.argv[1:]]:
        d = f'{BASE}/{n:02d}'
        notes = parse_notes(f'{OUTDIR}/notes/{n:02d}.txt')
        segs = json.load(open(f'{d}/segments.json'))
        h = build_html(n, notes, segs)
        hp = f'{d}/teacher.html'
        open(hp, 'w').write(h)
        pdf = f'{OUTDIR}/{FILES[n]}_교사용.pdf'
        to_pdf(hp, pdf)
        print('wrote', pdf)
