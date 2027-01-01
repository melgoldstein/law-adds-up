"""The opponent without AI: calculations that the law writes out, found by patterns. Same tags, same exact checker.

It reads  "$4,238 ($88,896 - $84,758)",  "$100 × 12 = $1,200"  and  "$90 (the sum of $40 and $50)"."""
import re

from . import exact, tagger

SIGNS = {'×': '*', 'x': '*', 'X': '*', '*': '*', 'times': '*', 'multiplied by': '*', 'of': '*',
         '÷': '/', '/': '/', 'divided by': '/', '+': '+', 'plus': '+',
         '−': '-', '–': '-', '—': '-', '-': '-', 'minus': '-', 'less': '-', 'reduced by': '-'}
SIGN = '|'.join(sorted(map(re.escape, SIGNS), key=len, reverse=True))
TAG = r'«n\d+»'
ONE = rf'[(\[]*{TAG}[)\]]*'
CHAIN = rf'{ONE}(?:\s?(?:{SIGN})\s?{ONE})+'
RESULT_FIRST = re.compile(rf'(?<![×+−÷*/^-])(?<![×+−÷*/-] )({TAG})\s?[(\[](?:i\.e\., |that is, )?({CHAIN})[)\]](?!\s?[×÷*/+−–—-])')
RESULT_LAST = re.compile(rf'(?<![×+−÷*/»^-])(?<!\^\()(?<![×+−÷*/»^-] )({CHAIN})\s?(?:=|equals|,? or|, which is)\s?({TAG})(?!\s?[×÷*/+−(])')
MORE = rf'(?!\s?[×÷*/+−–=-])(?! (?:«|(?:each|per|an?)\b))(?![^.;=]*?(?:[+−–×÷*/-]|\b(?:less|plus|minus|and)\b)[^.;=«]*{TAG})'  # "+ $20 food + $5" goes on
EQUATION = re.compile(rf'(?<![×+−÷*/^-])(?<![×+−÷*/-] )({TAG})\s?=\s?({CHAIN}){MORE}')  # "$90 = $40 + $50": only for the command `check`
SUM = re.compile(rf'({TAG}) \((?:the )?(?:sum|total) of ((?:{TAG},? (?:and )?)+{TAG})\)')


SHORT_END = re.compile(r'\d\s?(?:[KkMmB]|[bm]n)$')


def is_label(text, n):
    """The name of a rule, or a row number such as [8]."""
    return n.kind == 'name' or text[n.start - 1:n.start] == '[' and text[n.end:n.end + 1] == ']'


def is_amount(n):
    """Not "debt two ($200 ...)" or "age 65 [0.3 × ...]": there the calculation belongs to other words."""
    return n.kind in ('money', 'percent') or n.value >= 100 or n.value.denominator > 1


def translate(chain):
    """'«n1» less («n2» plus «n3»)' -> 'n1 - (n2 + n3)'"""
    def one(m):
        return m[1] or (f' {SIGNS[m[2]]} ' if m[2] else '(' if m[3] else ')' if m[4] else '')

    e = re.sub(rf'({TAG})|({SIGN})|([(\[])|([)\]])|\s', one, chain)
    while e.count('(') > e.count(')') and e[0] == '(':  # "($2 × 100 = $200)": this bracket closes behind the result
        e = e[1:]
    return e


def lines(text, more=False):
    """Written calculations as lines like 'n3 = n1 - n2' (`more`: also "$90 = $40 + $50", which the measured script did not read).
    A line with an open bracket is only a part, `equations` drops it."""
    nums = tagger.find(text)
    parts, at = [], 0
    for n in nums:
        parts += [text[at:n.start], n.text if is_label(text, n) else f'«{n.tag}»']
        at = n.start + len(n.text) if SHORT_END.search(n.text) else n.end  # $1.2M: the letter belongs to the number
    t = re.sub(r'\s+', ' ', ''.join(parts) + text[at:])
    shares = {f'«{n.tag}»' for n in nums if n.kind == 'percent' or not n.place}  # only a share can be "of" something
    amounts = {f'«{n.tag}»' for n in nums if is_amount(n)}
    out = []
    for shape, result, chain in [(RESULT_FIRST, 1, 2), (RESULT_LAST, 2, 1)] + [(EQUATION, 1, 2)] * more:
        for m in shape.finditer(t):
            of_shares = all(x[1] in shares for x in re.finditer(rf'({TAG})[)\]]*\s?of\b', m[chain]))
            choice = re.search(r'\b(?:lesser|greater|smaller|larger|lower|higher) of\b[^.;]*$', t[:m.start()])  # "the lesser of $5 × 3 or $10"
            if of_shares and m[result] in amounts and not choice:
                out.append(f'{m[result]} = {translate(m[chain])}')
    out += [f"{m[1]} = {' + '.join(re.findall(TAG, m[2]))}" for m in SUM.finditer(t)]
    return list(dict.fromkeys(re.sub('[«»]', '', line) for line in out))


def equations(text, more=False):
    """[(result, tree, line)] of the written calculations that the checker can read."""
    out = []
    for line in lines(text, more):
        result, chain = line.split(' = ', 1)
        try:
            tree = exact.parse(chain)
        except ValueError:
            continue
        if result not in exact.tags(tree):
            out.append((result, tree, line))
    return out


def adds_a_percent(e, nums):
    """1,200 + 10% = 1,320: people mean 10% of the 1,200. The script leaves such calculations alone, but not 1 + 10%."""
    if e[0] in exact.LEAF:
        return False
    kinds = {nums[x[1]].kind for x in e[1:] if x[0] == 'n' and not (nums[x[1]].kind == 'plain' and nums[x[1]].value == 1)}
    return e[0] in '+-' and 'percent' in kinds and len(kinds) > 1 or any(adds_a_percent(x, nums) for x in e[1:])


def accuse(text, more=False):
    """Written calculations that stay false under every harmless reading."""
    nums = {n.tag: n for n in tagger.find(text)}
    out = []
    for result, tree, line in equations(text, more):
        try:
            if exact.units_fit(result, tree, nums) and not adds_a_percent(tree, nums) and not exact.harmless(result, tree, nums):
                out.append((result, tree, line))
        except (OverflowError, exact.TooLong):
            continue
    return out
