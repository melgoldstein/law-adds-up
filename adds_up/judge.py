"""The judge: an accusation of the AI counts only if a program finds the contradiction in the printed numbers.

One accusation is one line, for example:   n9 -> $4,138 | n9 = n3 - n4
It says: the number {n9} is wrong, it should be $4,138, and the calculation shows it. The judge knows nothing about
the meaning of the text. Whether the text really makes this calculation is a question for the defenders (findings.py)."""
import html
import re
from dataclasses import asdict, dataclass, replace
from fractions import Fraction as F

from . import exact, pattern, tagger

LINE = re.compile(r'\W*(n\d+)\W*\s*(?:->|→)\s*(.*?)\s*\|\s*(.+?)\s*$')
CONSTANTS = {F(x) for x in (1, 2, 3, 4, 12, 52, 100, 360, 365, 366)}
CENTS = re.compile(r'\bcents?$')
CONTRADICTION, HARMLESS, NO_REPAIR = 'contradiction', 'harmless', 'no repair'
NOT_PRINTED, UNREADABLE, NOT_COMPUTED = 'not in the text', 'unreadable', 'not computed'


@dataclass
class Verdict:
    line: str
    status: str
    why: str = ''
    tag: str = ''  # the accused number
    printed: str = ''
    right: str = ''  # the right number, as the reader wrote it
    calculation: str = ''  # with the printed numbers put in
    gives: str = ''  # what this calculation really gives
    written_out: bool = False  # the example itself prints this calculation as a formula


def read_number(s):
    """'about $4,138' -> (text, value, place, kind)"""
    s = re.sub(r'\{?\bn\d+\}?', '', s)
    m = tagger.NUMBER.search(s)
    if not m:
        raise ValueError('no right number')
    value, place, kind = tagger.value(m)
    size = tagger.UNIT.match(s, m.end())
    if kind == 'money' and size and size['short']:  # $1.5M
        scale = tagger.SHORT[size['short'].strip()]
        return m[0].strip() + size['short'], value * scale * (-1 if m['neg'] else 1), place * scale, kind
    return m[0].strip(), -value if m['neg'] else value, place, kind


def split_equation(s):
    """'n9 = n3 - n4' or 'n3 - n4 = n9' -> ('n9', tree)"""
    s = re.sub(r'[{}$]', '', s)
    for sign, plain in ('×*', '÷/', '−-', '–-'):
        s = s.replace(sign, plain)
    if s.count('=') != 1:
        raise ValueError('not one equation')
    a, b = map(exact.parse, s.split('='))
    if a[0] != 'n' and b[0] == 'n':
        a, b = b, a
    if a[0] != 'n':
        raise ValueError('no single number on one side')
    if a[1] in exact.tags(b) or not exact.tags(b):
        raise ValueError('the equation says nothing')
    return a[1], b


def show(value, like):
    """A value written like another number of the text."""
    cents = CENTS.search(like.text)
    value *= 100 if like.kind == 'percent' or cents else 1
    decimals = max(4, len(like.text.partition('.')[2])) if abs(value) < F(1, 100) else 4
    s = f'{float(value):,.{decimals}f}'.rstrip('0').rstrip('.')
    if cents:
        return s + ' cents'
    if like.kind == 'percent':
        return s + ' percent'
    if like.kind != 'money':
        return s
    currency = like.text[0] if like.text[0] in '$£€¥' else '$'
    return ('-' if s[0] == '-' else '') + currency + s.lstrip('-') + ('0' if re.search(r'\.\d$', s) else '')


def gives(result, expr, nums, near=None):
    """What the right side really is, computed with the printed numbers. In 100 - n2 a percent counts as 40, not as .40,
    and ($300) may be a loss: of these readings the one counts that comes nearest to `near`, or else to the printed result."""
    n, found = nums[result], []
    losses = [t for t in dict.fromkeys(exact.tags(expr)) if nums[t].may_be_negative]
    for scale in (1, 100) if ('c', F(100)) in exact.leaves(expr) else (1,):
        values = {t: nums[t].value * (scale if nums[t].kind == 'percent' else 1) for t in exact.tags(expr)}
        for minus in [()] + [(t,) for t in losses] + [losses]:
            try:
                low, high = exact.run(expr, {t: (-x, -x) if t in minus else (x, x) for t, x in values.items()})
            except ArithmeticError:
                return ''
            found.append((low + high) / 2 / (scale if n.kind == 'percent' or CENTS.search(n.text) else 1))
    near = abs(n.value if near is None or CENTS.search(n.text) else near)
    return show(min(found, key=lambda x: abs(abs(x) - near)), n)


def substitute(s, nums, losses=False):
    """The calculation with the printed numbers. With `losses`, a number in brackets or with a minus sign keeps its brackets."""
    def printed(m):
        n = nums.get(m[1])
        return m[0] if n is None else f'({n.text})' if losses and n.may_be_negative else n.text

    return re.sub(r'\{?(n\d+)\}?', printed, s).strip()


def repaired(n, said, value, place, kind):
    """The accused number with the reader's right value: once as written, and "24" also as 24 percent."""
    for scale in (F(1), F(1, 100), F(100)) if 'percent' in (n.kind, kind) else (F(1),):
        unit = min(n.place, place * scale) if n.place else place * scale
        yield replace(n, value=value * scale, place=unit, text=said, may_be_negative=True, also=None)


def judge(text, line):
    """The verdict on one accusation."""
    nums = {n.tag: n for n in tagger.find(text)}
    v = Verdict(line.strip(), UNREADABLE)

    def verdict(status, why=''):
        v.status, v.why = status, why
        return v

    m = LINE.match(line)
    if not m:
        return v
    v.tag = m[1]
    try:
        right = read_number(m[2])
        result, expr = split_equation(m[3])
    except (ValueError, ZeroDivisionError) as e:
        return verdict(UNREADABLE, str(e))

    used = [result] + exact.tags(expr)
    if any(t not in nums for t in used + [v.tag]):
        return verdict(NOT_PRINTED, 'unknown tag')
    printed = {n.value for n in nums.values()} | {F(x) for x in re.findall(r'(?<![\d.,])\d{1,4}(?![\d,]|\.\d)', text)}
    allowed = CONSTANTS | printed | {x * 100 for x in printed}
    for kind, value in exact.leaves(expr):
        if kind == 'c' and value not in allowed:
            return verdict(NOT_PRINTED, f'the constant {float(value):g} is not printed in the example')
    if v.tag not in used:
        return verdict(UNREADABLE, 'the calculation does not use the accused number')

    n = nums[v.tag]
    v.printed, v.right, v.calculation = n.text, right[0], substitute(m[3], nums)
    if not exact.units_fit(result, expr, nums):
        return verdict(UNREADABLE, 'money and percent are mixed')
    try:
        if why := exact.harmless(result, expr, nums):
            return verdict(HARMLESS, why)
        if not any(exact.harmless(result, expr, {**nums, v.tag: x}, repair=True) for x in repaired(n, *right)):
            return verdict(NO_REPAIR, 'the right number of the reader does not fit its own calculation')
    except (OverflowError, exact.TooLong) as e:
        return verdict(NOT_COMPUTED, 'a number in it gets too large' if isinstance(e, OverflowError) else str(e))
    v.gives = gives(result, expr, nums, right[1] if v.tag == result else None)
    v.written_out = any({r, *exact.tags(e)} == set(used) for r, e, _ in pattern.equations(text))
    return verdict(CONTRADICTION)


def judge_answer(texts, answer):
    """The answer to a whole batch: {'1': [Verdict, ...], ...}. An example that the reader did not mention is missing."""
    parts, out = re.split(r'(?m)^\W*#?A(\d+)\b[:.]?', answer), {}
    for k, body in zip(parts[1::2], parts[2::2]):
        if k in texts:  # an example can be named twice; only a later "none" takes an accusation back
            before = [] if re.match(r'\W*none\b', body, re.I) else out.get(k, [])
            out[k] = before + [judge(texts[k], line) for line in body.splitlines() if '->' in line or '→' in line]
    return out


def tidy(line):
    """One line of an AI chat without decoration: '1. **N7 => $5 | n7 = n8 + n9**.' -> 'n7 -> $5 | n7 = n8 + n9'."""
    line = re.sub(r'^\s*(?:[-•*]\s+|\d+[.)]\s+)', '', html.unescape(line).replace('**', '').replace('`', ''))
    line = re.sub(r'\bN(?=\d)', 'n', line).strip().rstrip('.|').strip()
    return re.sub(r'^(\{?n\d+\}?)\s*(?:->|→|=>|⇒|:)\s*', r'\1 -> ', line)


def as_dict(v):
    return {k: x for k, x in asdict(v).items() if x not in ('', False)}
