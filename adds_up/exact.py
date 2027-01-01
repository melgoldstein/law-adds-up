"""The hard part: when do printed numbers really contradict each other?

A worked example says  n9 = (n4 + n5) * n7.  Computing that is easy. The question is what a difference means.
A printed number is not one exact value: $1,234 may stand for anything that rounds to it. People also round on
the way, leave out brackets, and call a loss of $40 simply "$40". So `harmless` tries these readings in turn:

    true                       the printed result is the computed one, rounded or cut in its last place
    rounded result             $9,900 for $9,863: rounded to its last digit that is not 0, at most 0.5% away
    sign, percent sign         "a loss of $40" for -40; 25 for .25 (never when only amounts of money are compared)
    another reading of an input    33 percent for one third, ($40) for -40, 25 cents for 25, "about $4,100"
    parts of a sum rounded     33 + 33 + 33 = 100
    rounded on the way         900/1,100 is written down as .82 and used like that
    every step rounded         120/365 as .33 and 80/365 as .22 in the same calculation
    other brackets             "$100 less $30 plus $10" is $60 for some people and $80 for others

Only a calculation that is false under all of them is called a contradiction. Too strict, and honest rounding is
accused. Too kind, and real errors are excused. So every reading has its own test, and two more tests hold the
balance: thousands of honest roundings may never be accused, and nearly every wrong digit must be seen.

Values are intervals (low, high) of exact fractions. Only large or broken exponents are computed with floats.
"""
import re
from fractions import Fraction as F
from itertools import combinations
from math import floor

# ------------------------------------------------------------------ formulas:  n9 = (n4 + n5) * n7
# A formula is a tree of tuples: ('n', 'n4'), ('c', 12), ('+', a, b), ('neg', a), ('min', a, b, ...).
TOKEN = re.compile(r'\s*(?:(n\d+)|(\d+(?:\.\d+)?|\.\d+)|(min|max)\b|([-+*/^(),]))')
LEAF = ('n', 'c')


def parse(formula):
    """Read a formula with + - * / ^ ( ) min max, tags and plain constants. Anything else is a ValueError."""
    formula = formula.strip()
    tokens, at = [], 0
    while at < len(formula):
        m = TOKEN.match(formula, at)
        if not m:
            raise ValueError('strange sign in: ' + formula)
        tokens.append(m[1] or m[2] or m[3] or m[4])
        at = m.end()
    tokens.append(None)
    pos = 0

    def take(want=None):
        nonlocal pos
        token = tokens[pos]
        if token is None or want and token != want:
            raise ValueError('cannot read: ' + formula)
        pos += 1
        return token

    def atom():
        token = take()
        if token == '(':
            inside = chain('+-')
            take(')')
            return inside
        if token == '-':
            return 'neg', atom()
        if token in ('min', 'max'):
            take('(')
            parts = [chain('+-')]
            while tokens[pos] == ',':
                take()
                parts.append(chain('+-'))
            take(')')
            return token, *parts
        if token[0] == 'n':
            return 'n', token
        if token[0] in '.0123456789':
            return 'c', F(token)
        raise ValueError('cannot read: ' + formula)

    def power():
        base = atom()
        if tokens[pos] != '^':
            return base
        take()
        return '^', base, power()

    def chain(signs):
        part = power if signs == '*/' else lambda: chain('*/')
        left = part()
        while tokens[pos] and tokens[pos] in signs:
            left = take(), left, part()
        return left

    tree = chain('+-')
    if tokens[pos] is not None:
        raise ValueError('cannot read: ' + formula)
    return tree


def leaves(e):
    """All numbers of a formula in reading order: ('n', tag) or ('c', constant)."""
    return [e] if e[0] in LEAF else [leaf for part in e[1:] for leaf in leaves(part)]


def tags(e):
    return [value for kind, value in leaves(e) if kind == 'n']


# ------------------------------------------------------------------ computing with intervals
def combine(sign, a, b):
    if sign == '+':
        return a[0] + b[0], a[1] + b[1]
    if sign == '-':
        return a[0] - b[1], a[1] - b[0]
    if sign == '/' and b[0] <= 0 <= b[1]:
        raise ZeroDivisionError
    if sign in '*/':
        ends = [x * y if sign == '*' else x / y for x in a for y in b]
        return min(ends), max(ends)
    if a[0] <= 0:
        raise OverflowError('a power of zero or less')  # does not occur in the law, so the judge does not judge it
    if all(y.denominator == 1 and abs(y) <= 100 for y in b):
        ends = [x ** int(y) for x in a for y in b]
        return min(ends), max(ends)
    ends = [F(float(x) ** float(y)) for x in a for y in b]
    slack = F(1, 10**9) * max(ends)  # floats are good to about 16 digits, and an exponent of 1,825 costs some of them
    return min(ends) - slack, max(ends) + slack


def run(e, values):
    """The interval of a formula. `values` = {tag: (low, high)}."""
    kind = e[0]
    if kind == 'n':
        return values[e[1]]
    if kind == 'c':
        return e[1], e[1]
    a = [run(part, values) for part in e[1:]]
    if kind == 'neg':
        return -a[0][1], -a[0][0]
    if kind in ('min', 'max'):
        pick = min if kind == 'min' else max
        return pick(x[0] for x in a), pick(x[1] for x in a)
    return combine(kind, *a)


# ------------------------------------------------------------------ rounding on the way
def steps(e, put=lambda x: x):
    """Every product, quotient and power inside a formula, without the last step: people round there.
    Each comes with a function that puts a changed step back into the whole formula."""
    for i, part in enumerate(e[1:], 1) if e[0] not in LEAF else ():
        def back(x, i=i):
            return put(e[:i] + (x,) + e[i + 1:])
        if part[0] in '*/^':
            yield part, back
        yield from steps(part, back)


def factors(e):
    """a * b / c  ->  [(a, 1), (b, 1), (c, -1)]"""
    if e[0] == '*':
        return factors(e[1]) + factors(e[2])
    if e[0] == '/':
        return factors(e[1]) + [(x, -power) for x, power in factors(e[2])]
    return [(e, 1)]


def product(parts):
    above = [x for x, power in parts if power > 0] or [('c', F(1))]
    e = above[0]
    for x in above[1:]:
        e = '*', e, x
    for x, power in parts:
        if power < 0:
            e = '/', e, x
    return e


def orders(e, put=lambda x: x):
    """$850,000 * 900 / 1,100 is often computed as $850,000 * .82: a group of neighbours with a divisor may come first.
    Yields each group, and a function that puts the changed group back into the whole formula."""
    if e[0] in LEAF:
        return
    if e[0] not in '*/':
        for i, part in enumerate(e[1:], 1):
            yield from orders(part, lambda x, i=i: put(e[:i] + (x,) + e[i + 1:]))
        return
    f = factors(e)
    for i, j in combinations(range(len(f) + 1), 2):
        group = f[i:j]
        if i and group[0][1] > 0 and any(power < 0 for _, power in group):
            yield product(group), lambda x, i=i, j=j: put(product(f[:i] + [(x, 1)] + f[j:]))
    for i, (part, power) in enumerate(f):
        yield from orders(part, lambda x, i=i, power=power: put(product(f[:i] + [(x, power)] + f[i + 1:])))


UNITS = [F(10) ** k for k in range(-6, 7)]
CENT = F(1, 100)


def cut(x, unit):
    return int(x / unit) * unit  # int() goes towards 0


def nearest(x, unit):
    return floor(x / unit + F(1, 2)) * unit


def written_down(low, high):
    """What people write down for a step before they go on: rounded, with two digits or more. Or cut: with three digits
    or more, or to a whole percent, as in 2/3 = .66."""
    size = max(abs(low), abs(high))
    for unit in UNITS:
        if high - low < unit <= size / 10:
            yield from {nearest(low, unit), nearest(high, unit)}
            if unit <= size / 100 or unit == CENT:
                yield from {cut(low, unit), cut(high, unit)}


def worked_out(e, nums):
    """A printed fraction is a step of its own: with 120/365 or one-third people go on as .33."""
    if e[0] == 'n' and nums[e[1]].place == 0 and nums[e[1]].value.denominator > 1:
        v = nums[e[1]].value
        return '/', ('c', F(v.numerator)), ('c', F(v.denominator))
    return e if e[0] in LEAF else (e[0], *(worked_out(part, nums) for part in e[1:]))


def rounded(e, values, where):
    """All formulas in which one step was rounded on the way."""
    for step, put in where(e):
        try:
            interval = run(step, values)
        except (ZeroDivisionError, OverflowError):
            continue
        for x in written_down(*interval):
            yield put(('c', x))


def all_rounded(e, printed):
    """The formulas in which every step was rounded to the same unit, or cut."""

    def each(e, how, unit, top=True):
        if e[0] in LEAF:
            return e
        e = e[0], *(each(part, how, unit, False) for part in e[1:])
        return e if top or e[0] not in '*/^' else ('c', how(run(e, printed)[0], unit))

    smallest = min((abs(run(step, printed)[0]) for step, _ in steps(e)), default=0)
    for unit in UNITS:
        if unit <= smallest / 10:
            yield each(e, nearest, unit)
        if unit <= smallest / 100 or unit == CENT <= smallest:
            yield each(e, cut, unit)


# ------------------------------------------------------------------ brackets that the text left out
def flat(e):
    """Numbers and signs in reading order, if the formula is a plain chain of + - * / (else None)."""
    if e[0] in LEAF:
        return [e], []
    if e[0] not in '+-*/':
        return None
    a, b = flat(e[1]), flat(e[2])
    return (a[0] + b[0], a[1] + [e[0]] + b[1]) if a and b else None


def bracketings(numbers, signs):
    """All ways to put brackets. But nobody reads $100 - $30 - $20 as $100 - ($30 - $20), and the same goes for / and /."""
    if len(numbers) == 1:
        yield numbers[0]
    for i, sign in enumerate(signs):
        if sign in '-/' and sign in signs[i + 1:]:
            continue
        for a in bracketings(numbers[:i + 1], signs[:i]):
            for b in bracketings(numbers[i + 1:], signs[i + 1:]):
                yield sign, a, b


# ------------------------------------------------------------------ units: money plus a percent is nonsense
class MixedUnits(ValueError):
    pass


def money_power(e, nums):
    """1 for an amount of money, 0 for a percent, None for plain numbers, whose unit nobody printed."""
    kind = e[0]
    if kind == 'c':
        return None
    if kind == 'n':
        return {'money': 1, 'percent': 0}.get(nums[e[1]].kind)
    a = [money_power(part, nums) for part in e[1:]]
    if kind in ('neg', '^'):
        return a[0]
    if kind == '*':
        return None if None in a else a[0] + a[1]
    if kind == '/':
        return None if None in a else a[0] - a[1]
    known = {x for x in a if x is not None}
    if len(known) > 1:
        raise MixedUnits('money and percent are added')
    return known.pop() if known else None


def units_fit(result, expr, nums):
    if len({nums[t].text[0] for t in [result] + tags(expr)} & set('$£€¥')) > 1:
        return True  # exchange rates
    want = {'money': 1, 'percent': 0}.get(nums[result].kind)
    try:
        got = money_power(expr, nums)
    except MixedUnits:
        return False
    return None in (want, got) or want == got


# ------------------------------------------------------------------ what one printed number may stand for
SIMPLE = {F(a, b) for b in range(2, 13) for a in range(1, 2 * b)}  # 1/2, 1/3, 2/3, ... 23/12


def last_digit(v, unit):
    """Place of the last digit that is not zero: 100 for $4,100."""
    k = abs(v / unit) if unit else 0
    while k and k == int(k) and int(k) % 10 == 0:
        k /= 10
        unit *= 10
    return unit


def about(n):
    """How far away the true value may be if the text says "about": half of the last digit that is not zero, or a tenth of a word."""
    return last_digit(n.value, n.place) / 2 if n.place else abs(n.value) / 10


def as_input(n):
    """The interval that a number stands for when it is used in a calculation."""
    v, half = n.value, n.place / 2
    if n.about:
        return v - about(n), v + about(n)
    whole = '.' not in n.text
    exact = whole and (n.kind != 'money' or re.search(r'0\D*$', n.text))  # 35 percent, 100 shares, $50,000
    if exact or n.place > abs(v) / (100 if whole else 10):  # $1,234 or 7.65% may be rounded, $17 or .6 percent not
        return v, v
    return v - half, v + half


def other_readings(n, hundred):
    """{name: interval} of what else the same print may stand for. `hundred`: the calculation divides by 100 itself."""
    out = {}
    low, high = as_input(n)
    if n.kind == 'percent' and hundred:  # 5 percent as 5
        out['number'] = low * 100, high * 100
    if n.kind == 'percent' and n.place and '.' not in n.text:  # 33 percent = 1/3
        near = [q for q in SIMPLE if 0 < abs(q - n.value) <= n.place / 2]
        if near:
            q = min(near, key=lambda q: abs(q - n.value))
            out['fraction'] = q, q
    if n.may_be_negative:
        out['minus'] = -high, -low
    if n.also is not None:
        out['cents'] = n.also, n.also
    return out


def fits(got, n, percent=True):
    """Is a computed interval the printed result, only rounded? Returns the name of the reading or None."""
    v = n.value
    near = about(n) if n.about else n.place
    for (low, high), why in ((got, 'true'), ((-got[1], -got[0]), 'sign')):
        off = min(abs(low - v), abs(high - v))
        if low <= v <= high or off < near:
            return why
        if n.place and n.kind != 'percent' and off <= min(last_digit(v, n.place) / 2, abs(v) / 200):
            return 'rounded result'
    for scale in (100, F(1, 100)) if percent else ():
        low, high = got[0] * scale, got[1] * scale
        if low <= v <= high or min(abs(low - v), abs(high - v)) < near:
            return 'percent sign'
    return None


def parts_rounded(result, expr, nums):
    """33 + 33 + 33 = 100. In a column of figures each one may be rounded in the last place, so the total may be off by
    half a unit for each. But only if the parts look rounded: none ends with 0 and the total is a round 100 or 1,000, or
    one has three digits that count, as in $12,350 + $3,310 = $15,661. Nobody rounds $300 - $150 + $50 to $201."""
    chain = flat(expr)
    if not chain or not set(chain[1]) <= {'+', '-'} or any(leaf[0] != 'n' for leaf in chain[0]):
        return False
    total, parts = nums[result], [nums[tag] for _, tag in chain[0]]
    unit = total.place
    if not unit or any(n.place != unit for n in parts):
        return False
    if last_digit(total.value, unit) >= 100 * unit:
        loose = len(parts) if all(last_digit(n.value, unit) == unit for n in parts) else 0
    else:
        loose = len(parts) + 1 if any(abs(n.value) >= 100 * last_digit(n.value, unit) for n in parts) else 0
    got = run(expr, {n.tag: (n.value, n.value) for n in parts})[0]
    return abs(abs(got) - abs(total.value)) < loose * unit / 2


# ------------------------------------------------------------------ the verdict
class TooLong(ArithmeticError):
    pass


def harmless(result, expr, nums, repair=False, most=5000):
    """The first harmless reading that makes `result = expr` true, or None if the printed numbers contradict each other.
    `repair`: the reader's own right number must fit with fewer excuses. More than `most` attempts raise TooLong."""
    used = list(dict.fromkeys(tags(expr)))
    base = {t: as_input(nums[t]) for t in used}
    target = nums[result]
    percent = target.kind != 'money' or any(nums[t].kind == 'plain' for t in used)
    attempts = 0

    def true(e, values=base):
        nonlocal attempts
        attempts += 1
        if attempts > most:
            raise TooLong('more than %d harmless readings' % most)
        try:
            return fits(run(e, values), target, percent)
        except ZeroDivisionError:
            return None

    if why := true(expr):
        return why
    others = {t: other_readings(nums[t], ('c', F(100)) in leaves(expr)) for t in used}
    for name in ('fraction', 'minus', 'cents', 'number'):  # one number in another reading, or all of them
        changed = {t: others[t][name] for t in used if name in others[t]}
        for some in [{t: x} for t, x in changed.items()] + [changed]:
            if some and true(expr, {**base, **some}):
                return 'another reading of an input'
    if parts_rounded(result, expr, nums):
        return 'parts of a sum rounded'

    worked = worked_out(expr, nums)
    if any(map(true, rounded(worked, base, steps))) or any(map(true, rounded(worked, base, orders))):
        return 'rounded on the way'
    if repair:
        return None
    printed = {t: (nums[t].value, nums[t].value) for t in used}
    try:
        if any(true(e, printed) for e in all_rounded(worked, printed)):
            return 'every step rounded'
    except (ZeroDivisionError, OverflowError):
        pass
    chain = flat(expr)
    if chain and 3 <= len(chain[0]) <= 8 and any(true(e) for e in bracketings(*chain)):
        return 'other brackets'
    return None
