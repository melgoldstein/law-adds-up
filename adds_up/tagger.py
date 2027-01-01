"""Find every number in a text, give it a tag such as {n7}, and keep its exact value and its last printed place.

The AI readers saw pages with these tags. So `first_look`, which decides which number gets which tag, is frozen: a test
builds every page again and compares its SHA-256. Everything learned later stands in `second_look`: it corrects values
("five percent" is .05, not 5) and marks numbers that are names, but it never moves a tag."""
import re
from dataclasses import dataclass, replace
from fractions import Fraction as F
from functools import lru_cache

WORDS = {'zero': F(0), 'two': F(2), 'three': F(3), 'four': F(4), 'five': F(5), 'six': F(6), 'seven': F(7), 'eight': F(8),
         'nine': F(9), 'ten': F(10), 'eleven': F(11), 'twelve': F(12), 'twice': F(2), 'half': F(1, 2)}
for a, x in (('one', 1), ('two', 2), ('three', 3), ('four', 4), ('five', 5)):
    for b, y in (('half', 2), ('halves', 2), ('third', 3), ('thirds', 3), ('fourth', 4), ('fourths', 4), ('quarter', 4), ('quarters', 4),
                 ('fifth', 5), ('fifths', 5), ('sixth', 6), ('sixths', 6), ('seventh', 7), ('eighth', 8), ('eighths', 8), ('ninth', 9),
                 ('tenth', 10), ('tenths', 10)):
        for s in '- ':
            WORDS[a + s + b] = F(x, y)

PLAIN = r'(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?|\.\d+'
NUMBER = re.compile(rf'''
    (?=[\s\d.$£€¥−–-])                                  # only for speed: a number starts like this
    (?P<neg>(?<![\w)\]}}%])\s?[-−–])? (?P<cur>[$£€¥]\s?)?
    (?: (?P<mixed>\d{{1,3}}\s\d{{1,2}}/\d{{1,3}})(?![\d,/]) | (?P<frac>\d{{1,4}}/\d{{1,4}})(?![\d,/]) | (?P<plain>{PLAIN}) )
    (?P<mul>\s?(?:million|billion|thousand)\b)? (?P<pc>\s?(?:%|percent\b|per\scent\b)|-\s?percent\b)?
    | (?=[efhnostwzEFHNOSTWZ]) \b(?P<word>(?i:{'|'.join(sorted(WORDS, key=len, reverse=True))}))\b''', re.X)

# Numbers that are names, dates or references. They never take part in a calculation, so they get no tag.
MONTH = r'(?:January|February|March|April|May|June|July|August|September|October|November|December|Jan\.|Feb\.|Mar\.|Apr\.|Aug\.|Sept\.|Oct\.|Nov\.|Dec\.)'
NAMES = ('Amounts? Assets? Blocks? Bonds? Buildings? Bull\\. C\\.B\\. CFR Cases? Class Classes Columns? Components? Contracts? Corporation Country Cum\\. DE '
         'Days? Examples? Exhibit FC FP FR FS Forms? Group Items? Leases? Level Lines? Loans? Lots? Machines? Method Months? No\\. Notes? Option '
         'Paragraphs? Partners? Partnership Parts? Payments? Periods? Phases? Plans? Policy Proc\\. Product Projects? Properties Property Pub\\.\\sL\\. Quarters? '
         'Region Rev\\. Rul\\. Schedules? Sections? Shareholders? Situations? Stat\\. State Steps? Store Sub T\\.D\\. Tables? Taxpayer Tier Tracts? Trusts? '
         'U\\.S\\.C\\. USR Unit Weeks? Years? Appendix').split()
REFERENCE = r'(?:§§?|[Ss]ections?|[Pp]aragraphs?|[Pp]arts?|[Ss]ubparagraphs?|[Ss]ubparts?|[Cc]hapters?|[Ss]ubchapters?)'
SKIP = [re.compile(p) for p in (
    rf'{MONTH}\s\d{{1,2}}(?:,\s?\d{{4}})?', r'(?<![\d/$])\d{1,2}/\d{1,2}/\d{2,4}(?![\d/])',
    rf'{REFERENCE}\s\(?\d[\w.()\-–]*(?:(?:,|\sand|\sor|\sthrough|\sto)\s\(?\d[\w.()\-–]*)*',
    rf'(?<![\w$])(?:{"|".join(NAMES)})\s\(?\d+[A-Za-z]?(?:(?:,|\sand|\sor|\sthrough|–|-|−)\s?\d+[A-Za-z]?(?![\d,.%$]))*(?![\d,]|\.\d|\s?%|\spercent)',
    r'(?<!\^)\(\d{1,2}\)', r'(?<![\d$.,])(?:18|19|20)\d\d(?:[-–−/](?:19|20)?\d\d)?(?![\d%]|,\d|\.\d|\s?percent|\sshares|\su\b)',
    r'\d+[A-Za-z]{2,}\d*', r'\b[A-Za-z]+\d+\b', r'\d+(?:st|nd|rd|th)\b', r'\d+-(?!\s?percent)[A-Za-z]+', r'\[note [^\]]*\]')]


@dataclass(frozen=True)
class Num:
    tag: str
    start: int                      # place of the digits in the text; the tag stands behind `end`
    end: int
    text: str                       # as printed, with its unit
    value: F
    place: F                        # value of one unit in the last printed place; 0 for words and fractions
    kind: str                       # money, percent, plain, word, or name (not an amount)
    may_be_negative: bool = False   # printed in brackets or with a minus
    about: bool = False             # "about $4,100": the last place that is not zero counts
    also: F = None                  # 25 cents are $.25, but may be used as 25


def value(m):
    """Exact value, last place and kind of one match of NUMBER."""
    if m['word']:
        return WORDS[m['word'].lower()], F(0), 'word'
    scale = {'million': 10**6, 'billion': 10**9, 'thousand': 1000}.get((m['mul'] or '').strip(), 1) * (F(1, 100) if m['pc'] else F(1))
    kind = 'money' if m['cur'] else 'percent' if m['pc'] else 'plain'
    whole, fraction = m['mixed'].split() if m['mixed'] else ('0', m['frac'])
    if fraction:
        a, b = map(int, fraction.split('/'))
        return (int(whole) + (F(a, b) if b else F(0))) * scale, F(0), kind
    digits = m['plain'].replace(',', '')
    decimals = len(digits.partition('.')[2])
    return F(digits) * scale, F(1, 10**decimals) * scale, kind


def first_look(text):
    """Which numbers get a tag, in reading order. Frozen."""
    skip = [s.span() for p in SKIP for s in p.finditer(text)]
    out = []
    for m in NUMBER.finditer(text):
        a, b = m.span()
        if m['neg']:
            a = m.end('neg')  # the sign is remembered, but the tag belongs to the digits
        if any(x < b and a < y for x, y in skip):
            continue
        if a > 1 and text[a - 1] == '.' and text[a].isdigit() and text[a - 2].isdigit():
            continue
        v, place, kind = value(m)
        bracket = text[a - 1:a] == '(' and text[b:b + 1] == ')' and text[a - 2:a - 1] != '^' and '/' not in m[0]
        out.append(Num(f'n{len(out) + 1}', a, b, text[a:b], v, place, kind, bool(m['neg']) or bracket))
    return out


UNIT = re.compile(r'''(?P<percent>[\s-]?(?:percent(?:age)?(?:\spoints?)?|per\scent)\b) | (?P<basis>\sbasis\spoints?\b) | (?P<cents>\s?cents?\b(?!\sper\sdollar))
                      | (?P<parts>-(?:thir|four|fif|six|seven|eigh|nin|ten|eleven|twelf)th?s\b) | (?P<size>\s(?:hundred|thousand|million|billion|trillion)\b)
                      | (?P<short>(?-i:[KkMmB]|\s?(?:bn|mn))\b)''', re.X | re.I)
PARTS = {'-thirds': 3, '-fourths': 4, '-fifths': 5, '-sixths': 6, '-sevenths': 7, '-eighths': 8, '-ninths': 9, '-tenths': 10, '-elevenths': 11, '-twelfths': 12}
SHORT = {'K': 10**3, 'k': 10**3, 'M': 10**6, 'm': 10**6, 'mn': 10**6, 'B': 10**9, 'bn': 10**9}  # $1.2M, €3 bn
SIZES = {'hundred': 100, 'thousand': 10**3, 'million': 10**6, 'billion': 10**9, 'trillion': 10**12}
TENS = {'twenty': 20, 'thirty': 30, 'forty': 40, 'fifty': 50, 'sixty': 60, 'seventy': 70, 'eighty': 80, 'ninety': 90}
TEN_BEFORE = re.compile(rf'\b({"|".join(TENS)})[\s-]$', re.I)
ABOUT = re.compile(r'\b(?:about|around|approximately|roughly|nearly|almost|approx\.|estimated\s(?:at|to\sbe)|an\sestimated)\s$', re.I)
CITATION = re.compile(r'\b\d+\sCFR\s(?:[Pp]arts?\s)?\d[\d.\-–]*(?:(?:,|\sand|\sor|\sthrough|\sto)+\s\d[\d.\-–]*)*')


def second_look(text, n, citations):
    """Correct the value of one number by the words around it."""
    before = text[max(0, n.start - 24):n.start]
    changes = {'about': bool(ABOUT.search(before)),
               'may_be_negative': n.may_be_negative and not re.search(r'(?:\d\w?|percent|[)\]}%])\s?[-−–]$', before)}  # "$9 -$4" is a difference
    if any(a < n.end and n.start < b for a, b in citations):
        return replace(n, kind='name')
    if n.kind == 'word' and (ten := TEN_BEFORE.search(before)):
        n = replace(n, value=n.value + TENS[ten[1].lower()])
    unit = UNIT.match(text, n.end) if n.kind in ('word', 'plain') or n.kind == 'money' else None
    if unit:
        what, word = unit.lastgroup, unit[0].strip().lower()
        if what == 'parts' and n.kind == 'word' and word in PARTS:
            changes |= {'value': n.value / PARTS[word]}
        elif what == 'size' or what == 'short' and n.kind == 'money':
            scale = SIZES[word] if what == 'size' else SHORT[unit[0].strip()]
            changes |= {'value': n.value * scale, 'place': n.place * scale}
        elif what in ('percent', 'basis', 'cents') and n.kind != 'money':
            scale = F(1, 10_000) if what == 'basis' else F(1, 100)
            changes |= {'value': n.value * scale, 'place': n.place * scale, 'kind': 'money' if what == 'cents' else 'percent', 'also': n.value}
        else:
            return replace(n, **changes)
        changes['text'] = n.text + unit[0]
    return replace(n, **changes)


@lru_cache(maxsize=20_000)
def find(text):
    """All numbers of a text that can take part in a calculation, in reading order."""
    citations = [m.span() for m in CITATION.finditer(text)]
    return tuple(second_look(text, n, citations) for n in first_look(text))


def tagged(text):
    """The text with {n1}, {n2}, ... behind its numbers: this is what the AI reads."""
    out, at = [], 0
    for n in find(text):
        out += [text[at:n.end], '{', n.tag, '}']
        at = n.end
    return ''.join(out) + text[at:]
