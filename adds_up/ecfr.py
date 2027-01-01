"""Cut the official XML of the Code of Federal Regulations into its worked examples."""
import html
import re
import urllib.request
from xml.etree import ElementTree as ET

BULK = 'https://www.govinfo.gov/bulkdata/ECFR/title-{0}/ECFR-title{0}.xml'
AMOUNT = re.compile(r'\$\s?\d|\d\s?(?:%|percent)|\d{1,3}(?:,\d{3})+|\d\.\d')
HEADING = re.compile(r'(?:\([A-Za-z0-9]{1,5}\)\s?)*(Examples?\b[^a-z]{0,3}\s?(?:\(?[0-9A-Z]{1,3}\)?)?)[\s.:—(-]')
NEXT_RULE = re.compile(r'\(([a-hj-uwyz])\) [A-Z][^.—]{3,90}[.—]')      # "(d) Effective date." ends the examples before it
LONGEST = 30_000


def download(title, path):
    with urllib.request.urlopen(BULK.format(title)) as r, open(path, 'wb') as f:
        while chunk := r.read(1 << 20):
            f.write(chunk)


def flat(e):
    """Text of an element. Powers become ^(x), indices _(x), footnote marks [note x]."""
    out = []

    def walk(x):
        t = x.text or ''
        if x.tag == 'E' and x.get('T') in ('51', '52'):
            out.append(('^(' if x.get('T') == '51' else '_(') + t.strip('() ') + ')')
            t = ''
        elif x.tag in ('SU', 'sup'):
            out.append(f'[note {t.strip()}] ')
            t = ''
        elif x.tag == 'FR' and out and out[-1][-1:].isdigit():
            t = ' ' + t
        if t:
            out.append(t)
        for c in x:
            walk(c)
            if c.tail:
                out.append(c.tail)

    walk(e)
    return re.sub(r'\s+', ' ', html.unescape(''.join(out))).strip()


def blocks(section):
    """Paragraphs and tables of a section in reading order: (tag, text, number of pictures)."""
    for e in section:
        if e.tag in ('HEAD', 'CITA', 'SOURCE', 'AUTH', 'EDNOTE', 'FTNT', 'SECAUTH'):
            continue
        pictures = sum(x.tag == 'img' for x in e.iter())
        if e.tag in ('EXAMPLE', 'EXTRACT', 'DIV', 'NOTE') and len(e):
            yield from blocks(e)
        elif e.tag == 'TABLE' or e.find('.//TR') is not None:
            rows = [' | '.join(flat(c) for c in r if c.tag in ('TD', 'TH')) for r in e.iter('TR')]
            yield 'table', '\n'.join(r for r in rows if r.strip(' |')), pictures
        else:
            yield e.tag, flat(e), pictures


def examples(xml, least=3):
    """Every worked example with at least `least` amounts: a list of {id, sec, head, text, cut, pictures}."""
    out = []
    seen = {}
    for m in re.finditer(r'(?s)<DIV8 N="([^"]*)".*?</DIV8>', xml):
        if 'xample' not in m[0]:
            continue
        section = m[1].replace('§', '').strip()
        current, units, pictures = None, [], []
        for tag, text, seen_here in blocks(ET.fromstring(m[0])):
            if text and (tag == 'HED' or tag != 'table' and HEADING.match(text)):
                current = [text]
                units.append(current)
                pictures.append(0)
            elif text and current is not None:
                if tag != 'table' and NEXT_RULE.match(text):
                    current = None
                else:
                    current.append(text)
            if current is not None:
                pictures[-1] += seen_here  # most formulas are pictures in the official file: nobody can check them here
        for unit, count in zip(units, pictures):
            text = '\n'.join(unit)
            if len(AMOUNT.findall(text)) < least:
                continue
            seen[section] = seen.get(section, 0) + 1
            out.append({'id': f'{section}#{seen[section]}', 'sec': section, 'head': unit[0][:60], 'text': text[:LONGEST],
                        'cut': len(text) > LONGEST, 'pictures': count})
    return out
