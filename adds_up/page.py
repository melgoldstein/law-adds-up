"""The page: life lines of the contradictions, the law text with the wrong number lit, a wall of all examples, and what the readers missed."""
import html
import json
import re
from pathlib import Path

from . import tagger
from .facts import NOW, OLDEST

RED, INK, SOFT, GRID, BLUE, GREY = '#c4262e', '#1f1c18', '#6d675f', '#e2dccf', '#257de0', '#8a8378'


def esc(s):
    return html.escape(str(s), quote=True)


def signs(calculation):
    calculation = re.sub(r'(?<=/ )(\d+/\d+)', r'(\1)', calculation)  # a printed fraction as divisor
    return calculation.replace(' * ', ' × ').replace(' - ', ' − ')


def text(x, y, size, words, colour=INK, more=''):
    return f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{colour}" {more}>{esc(words)}</text>'


def line(x1, y1, x2, y2, colour=GRID, more=''):
    return f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{colour}" {more}/>'


def lifelines(found, width=820, row=None):
    """One line per contradiction: from the first yearly edition that prints it until today. The oldest stand at the top."""
    rows = sorted(found, key=lambda f: (f['since'], f['example']))
    row = row or max(4, min(12, 560 / max(1, len(rows))))
    left, top = 14, 52
    w = width - left - 16
    height = top + row * len(rows) + 30
    old = sum(f['or_earlier'] for f in rows)

    def x(year):
        return left + w * (year - OLDEST) / (NOW - OLDEST)

    out = [f'<svg class="life" viewBox="0 0 {width} {height:.0f}" role="img" '
           'aria-label="One line for each contradiction, from the first edition that prints it until today">',
           f'<path d="M{left} 9l9 -4.5v9z" fill="{RED}"/>',
           text(left + 15, 14, 14, f'already there in the oldest edition that is online ({old})'),
           f'<circle cx="{left + 400}" cy="9" r="4" fill="{RED}"/>',
           text(left + 410, 14, 14, f'first edition that prints it ({len(rows) - old})')]
    for year in (1997, 2000, 2005, 2010, 2015, 2020, 2026):
        anchor = 'start' if year == OLDEST else 'end' if year == NOW else 'middle'
        out += [line(x(year), top - 6, x(year), height - 22)]
        out += [text(x(year), y, 13, year, SOFT, f'text-anchor="{anchor}"') for y in (top - 11, height - 6)]
    for k, f in enumerate(rows):
        y, a, r = top + row * k + row / 2, x(f['since']), min(3.4, row / 2)
        start = f'<path d="M{a - 8:.1f} {y:.1f}l8 -{r:.1f}v{2 * r:.1f}z" fill="{RED}"/>'
        if not f['or_earlier']:
            start = f'<circle cx="{a:.1f}" cy="{y:.1f}" r="{r:.1f}" fill="{RED}"/>'
        out.append(f'<g class="hit" data-k="{f["k"]}">'
                   f'<rect x="{left - 8}" y="{y - row / 2:.1f}" width="{w + 16}" height="{row:.2f}" fill="transparent"/>'
                   + line(a, y, x(NOW), y, RED, f'stroke-width="{min(2.4, row * .55):.2f}" stroke-linecap="round"') + start + '</g>')
    return '\n'.join(out) + '</svg>'


def bars(rows, width=820):
    """Shares with their 95 percent interval: [(name, {found, of, low, high}, colour)]."""
    left, w, step = 290, width - 290 - 110, 34
    bottom = step * len(rows)
    out = [f'<svg viewBox="0 0 {width} {bottom + 30}" role="img" aria-label="Share of hidden mistakes found">']
    for p in (0, 25, 50, 75, 100):
        x = left + w * p / 100
        out += [line(x, 0, x, bottom), text(x, bottom + 18, 12, f'{p}%', SOFT, 'text-anchor="middle"')]
    for k, (name, s, colour) in enumerate(rows):
        y, x = k * step + 8, max(0, w * s['found'] / s['of'] - 4)
        low, high = left + w * s['low'], left + w * s['high']
        out += [f'<g><title>{esc(name)}: {s["found"]} of {s["of"]}, 95% interval {s["low"]:.0%} to {s["high"]:.0%}</title>',
                text(left - 12, y + 14, 14, name, INK, 'text-anchor="end"'),
                f'<path d="M{left} {y}h{x:.1f}q4 0 4 4v10q0 4 -4 4h-{x:.1f}z" fill="{colour}"/>',
                line(low, y + 9, high, y + 9, INK, 'stroke-width="1.5"'),
                text(high + 10, y + 14, 14, f'{s["found"]} of {s["of"]}') + '</g>']
    return '\n'.join(out) + '</svg>'


def since(f):
    return f'{f["since"]} or earlier' if f['or_earlier'] else str(f['since'])


def add_notes(found, notes):
    """An AI that read all findings again noted where another number of the calculation is probably the misprint."""
    told = {(n['example'], n['tag']): n['instead'] for n in notes}
    return [{**f, 'instead': told.get((f['example'], f['tag']), '')} for f in found]


def picture(found, out, cards=5):
    """The picture of the README: life lines on the left, on the right the shortest calculations that the law itself prints."""
    found = [{**f, 'k': k} for k, f in enumerate(found)]
    clear = [f for f in found if f['written_out'] and not f.get('instead') and f['votes'][0] == 3 and '$' in f['printed'] and f['calculation'].startswith(f['printed'])]
    shortest = {}
    for f in sorted(clear, key=lambda f: (len(f['calculation']), f['example'])):
        shortest.setdefault(f['sec'], f)
    life = re.sub(r'<svg[^>]*>|</svg>', '', lifelines(found, width=640, row=max(2.2, min(12, 500 / len(found)))))
    title = 'font-weight="700" font-family="Georgia,serif"'
    s = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 660" font-family="Segoe UI,system-ui,Helvetica,Arial,sans-serif">',
         '<rect width="1200" height="660" fill="#fffdf8"/>',
         text(30, 42, 23, 'Each red line is one contradiction in the law', INK, title), f'<g transform="translate(16 58)">{life}</g>',
         text(700, 42, 17, 'What the US tax regulations print today', INK, title)]
    for k, f in enumerate(list(shortest.values())[:cards]):
        y, rest = 58 + 118 * k, signs(f['calculation'][len(f['printed']):])
        s += [f'<rect x="700" y="{y}" width="470" height="106" rx="5" fill="#f8f3e6" stroke="{GRID}"/>',
              text(716, y + 24, 13, f'26 CFR § {f["sec"]} · wrong since {since(f)}', SOFT),
              f'<text x="716" y="{y + 58}" font-size="21" font-family="Consolas,Menlo,monospace" fill="{INK}" xml:space="preserve">'
              f'<tspan fill="{RED}" font-weight="700" text-decoration="line-through">{esc(f["printed"])}</tspan>{esc(rest)}</text>',
              text(716, y + 91, 19, f['right'], RED, 'font-style="italic" font-weight="700" font-family="Segoe Print,Bradley Hand,Comic Sans MS,cursive"')]
    Path(out).write_text('\n'.join(s) + '</svg>\n', encoding='utf8', newline='\n')


def other(f):
    return f'<div class="soft">or rather: {esc(f["instead"])}</div>' if f.get('instead') else ''


def excerpt(f, law_text):
    """The paragraphs of the example that hold the numbers of the calculation, with their places."""
    nums = {n.tag: n for n in tagger.find(law_text)}
    used = [nums[t] for t in dict.fromkeys(re.findall(r'n\d+', f['line'])) if t in nums]
    out, at, gap = [], 0, False
    for paragraph in law_text.split('\n'):
        inside = sorted((n for n in used if at <= n.start < at + len(paragraph)), key=lambda n: n.start)
        if inside or at == 0:
            s, i = '', 0
            for n in inside:
                a, b = n.start - at, n.end - at
                shown = esc(paragraph[a:b])
                s += esc(paragraph[i:a]) + (f'<del>{shown}</del> <ins>{esc(f["right"])}</ins>' if n.tag == f['tag'] else f'<mark>{shown}</mark>')
                i = b
            out.append(('<p class="row">' if ' | ' in paragraph else '<p>') + s + esc(paragraph[i:]) + '</p>')
            gap = False
        elif not gap:
            out.append('<p class="gap">[…]</p>')
            gap = True
        at += len(paragraph) + 1
    return ''.join(out)


def build(found, law, facts, names, out, first='1.861-10#1'):
    """Write the page: `found` are the findings, `facts` the numbers of data/facts.json, `names` the names of the readers."""
    found = [{**f, 'k': k} for k, f in enumerate(f for f in found if f['confirmed'])]
    where = {}
    for f in found:
        where.setdefault(f['example'], f['k'])
    cards = [{'sec': f['sec'], 'head': f['head'], 'html': excerpt(f, law.text[f['example']]), 'calc': signs(f['calculation']), 'gives': f['gives'], 'printed': f['printed'],
              'right': f['right'], 'since': since(f), 'who': ', '.join(names[r] for r in f['readers']), 'said': f['said'],
              'instead': f.get('instead', '')} for f in found]
    read = law.read()
    rows = []
    for r in law.runs:
        s = facts['readers'][r]
        rows += [(names[r], s['slips_that_can_be_shown'], BLUE), ('script without AI, same slips', s['script_on_slips_that_can_be_shown'], GREY)]
    table = ''.join(f'<tr data-k="{f["k"]}"><td>§ {esc(f["sec"])}</td><td><del>{esc(f["printed"])}</del></td><td>{esc(f["right"])}{other(f)}</td>'
                    f'<td>{esc(signs(f["calculation"]))}</td><td>{since(f)}</td></tr>' for f in sorted(found, key=lambda f: f['since']))
    data = {'cards': cards, 'wall': ''.join('#' if i in where else '.' if i in read else ' ' for i in law.text), 'at': [where[i] for i in law.text if i in where]}
    fill = {'EXAMPLES': len(where), 'MISTAKES': len(found), 'MEDIAN': facts['age']['median'], 'READ': f'{len(read):,}', 'DATE': '23 December 2026', 'START': where.get(first, 0),
            'LIFE': lifelines(found), 'BARS': bars(rows), 'TABLE': table, 'DATA': json.dumps(data, ensure_ascii=False).replace('</', '<\\/')}
    page = (Path(__file__).parent / 'page.html').read_text(encoding='utf8')
    page = re.sub(r'\{\{(\w+)\}\}', lambda m: str(fill[m[1]]), page)
    Path(out).write_text(page, encoding='utf8', newline='\n')
