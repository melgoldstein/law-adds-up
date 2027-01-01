"""The exact checker: honest rounding is never accused, real contradictions are."""
import random
from fractions import Fraction as F

import pytest

from adds_up import exact, judge, tagger


def nums(text):
    return {n.tag: n for n in tagger.find(text)}


@pytest.mark.parametrize('formula', ['n1 +', '(n1', 'n1 n2', 'x + n1', '', 'n1 ** n2', 'min(n1', '3 $ 4'])
def test_bad_formulas_are_refused(formula):
    with pytest.raises(ValueError):
        exact.parse(formula)


@pytest.mark.parametrize('formula,want', [
    ('n1 + n2 * n3', 14), ('(n1 + n2) * n3', 20), ('n3 - n2 - n1', -1), ('n3 / n1 / n1', 1), ('n1 ^ n2', 8), ('-n1 + n3', 2),
    ('max(n1, n2, n3) - min(n1, n2)', 2), ('n1 * 12 + .5', F(49, 2))])
def test_order_of_operations(formula, want):
    values = {'n1': (F(2), F(2)), 'n2': (F(3), F(3)), 'n3': (F(4), F(4))}
    assert exact.run(exact.parse(formula), values) == (want, want)


HARMLESS = [
    # the printed result is the computed one, rounded or cut
    ('The tax is 7.65% of $1,234, or $94.40.', 'n3 = n1 * n2'),
    ('The tax is 7.65% of $1,234, or $94.', 'n3 = n1 * n2'),
    ('The share is 41 percent ($50,000/$120,000).', 'n1 = n2 / n3'),
    ('Each gets $33,300 (one-third of $100,000).', 'n1 = n2 * n3'),
    ('Net sales were $412 million in Europe and $309 million in Asia, together $722 million.', 'n3 = n1 + n2'),
    ('The costs of $4,931 and $4,932 are together $9,900.', 'n3 = n1 + n2'),
    # sign and percent sign
    ('A loss of $40 ($60 minus $100).', 'n1 = n2 - n3'),
    ('The rate is 0.25% ($25,000/$100,000).', 'n1 = n2 / n3'),
    ('Rate | 35\nIncome | $100,000\nTax | $35,000', 'n3 = n1 * n2'),
    # another reading of an input
    ('A pays 33 percent of $300,000, which is $100,000.', 'n3 = n1 * n2'),
    ('33 percent of $300,000 and 67 percent of $600,000 are $500,000.', 'n5 = n1 * n2 + n3 * n4'),
    ('Income | $900,000\nCost | ($400,000)\nNet | $500,000', 'n3 = n1 + n2'),
    ('Income of $60 ($100 plus -$40).', 'n1 = n2 + n3'),
    ('Income | $900,000\nCost | ($400,000)\nDepreciation | ($150,000)\nNet | $350,000', 'n4 = n1 + n2 + n3'),
    ('A owns 40 percent and B owns 60 percent.', 'n2 = 100 - n1'),
    ('33 percent of $300,000 and 42 percent of $100,000 are $142,000.', 'n5 = n1 * n2 + n3 * n4'),  # 1/3, but not 5/12
    ('The fee rises from 25 cents to 35, an increase of 10.', 'n3 = n2 - n1'),
    ('The tax is about $4,100 (35% of $11,800).', 'n1 = n2 * n3'),
    ('The tax is estimated at $4,100 (35% of $11,800).', 'n1 = n2 * n3'),
    ('Of about $12,000 the tax is 35%, or $4,130.', 'n3 = n1 * n2'),
    ('The ratio is approximately one-third ($35,000/$100,000).', 'n1 = n2 / n3'),
    ('Approximately one-half of the 1,000 employees, or 480, are covered.', 'n3 = n1 * n2'),
    # parts of a sum rounded
    ('A reports $33, B $33 and C $33, in total $100.', 'n4 = n1 + n2 + n3'),
    ('Europe has 41 percent, Asia 33 percent and America 27 percent, in total 100 percent.', 'n4 = n1 + n2 + n3'),
    ('Cost of goods | 1,412\nSelling expenses | 2,309\nTotal | 3,722', 'n3 = n1 + n2'),
    ('The tax on wages is $12,350 and the tax on interest is $3,310, a total tax of $15,661.', 'n3 = n1 + n2'),
    # rounded on the way: 153/184 = .83, 5/12 = .42, 2/3 = .66, 900/1,100 = .82, 50/73 = .68
    ('X accrues £41.50 of interest (153/184 × £50).', 'n1 = n2 * n3'),
    ('The deduction is $4,200 (5/12 × $10,000).', 'n1 = n2 * n3'),
    ('A gets $66,000 (2/3 × $100,000).', 'n1 = n2 * n3'),
    ('A takes a basis of $697,000 ($850,000 × 900,000/1,100,000).', 'n1 = n2 * n3 / n4'),
    ('A takes $697,007 ($850,000 × 900,000/1,100,000 + $7).', 'n1 = n2 * n3 / n4 + n5'),
    ('D pays $8,227 ($50,000/$73,000 × $1,007 × 12 + $7).', 'n1 = n2 / n3 * n4 * n5 + n6'),
    ('The tax is $4,111 (35% of $11,800, plus $11, but the first part in whole hundreds).', 'n1 = n2 * n3 + n4'),
    ('The value is $11,000 ($10,000 at 1.07 for 2 years, in whole thousands).', 'n1 = n2 * n3 ^ n4'),
    # every step rounded: 120/365 = .33 and 80/365 = .22, or cut: .32 and .21
    ('The sum is $17,050 (120 and 80 days of 365 days, $31,000).', 'n1 = n2 / n4 * n5 + n3 / n4 * n5'),
    ('The sum is $16,430 (120 and 80 days of 365 days, $31,000).', 'n1 = n2 / n4 * n5 + n3 / n4 * n5'),
    # brackets that the text left out: $100 - ($30 + $10)
    ('A gain of $60 ($100 less $30 plus $10).', 'n1 = n2 - n3 + n4'),
    ('A gain of $30 ($100 less $30 plus $10 plus $30).', 'n1 = n2 - n3 + n4 + n5'),
    # words and units
    ('B owes five percent of $40,000 and a fee of $100, or $2,100.', 'n4 = n1 * n2 + n3'),
    ('Thirty-five percent of $1,000 is $350.', 'n3 = n1 * n2'),
    ('At 25 cents per mile for 1,000 miles and tolls of $15 the total is $265.', 'n4 = n1 * n2 + n3'),
    ('The rate of 20 percent rises by 50 basis points to 20.5 percent.', 'n3 = n1 + n2'),
    ('$1.5 Million and $300,000 make $1.8 Million.', 'n3 = n1 + n2'),
    ('$1.5 billion and $300 million make $1.8 billion.', 'n3 = n1 + n2'),
    ('Seven-eighths of $800 is $700.', 'n3 = n1 * n2'),
    ('He owns 66 2/3 percent of $300, or $200.', 'n3 = n1 * n2'),
    ('Twenty-five thousand dollars and $5,000 are $30,000.', 'n3 = n1 + n2'),
    ('$20 thousand and $5,000 are $25,000.', 'n3 = n1 + n2'),
    # large and broken exponents
    ('$10,000 for 1,825 days at 0.02 percent per day grow to $14,404.', 'n4 = n1 * (1 + n3) ^ n2'),
    ('$1,000 for .5 years at 21 percent grow to $1,100.', 'n4 = n1 * (1 + n3) ^ n2'),
]
CONTRADICTIONS = [
    ('The tax is 7.65% of $1,234, or $97.40.', 'n3 = n1 * n2'),
    ('The share is 40 percent ($50,000/$120,000).', 'n1 = n2 / n3'),
    ('Each gets $35,000 (one-third of $100,000).', 'n1 = n2 * n3'),
    ('Net sales were $412 million in Europe and $309 million in Asia, together $725 million.', 'n3 = n1 + n2'),
    ('A pays 34 percent of $300,000, which is $100,000.', 'n3 = n1 * n2'),
    ('The tax is $4,100 (35% of $11,800).', 'n1 = n2 * n3'),
    ('The ratio is one-third ($35,000/$100,000).', 'n1 = n2 / n3'),
    ('A owns 40 percent and B owns 64 percent.', 'n2 = 100 - n1'),
    # two zeros too few or too many are a mistake if only money is compared
    ('The tax is $350 (35 percent of $100,000).', 'n1 = n2 * n3'),
    ('The tax is $500 (5 percent of $100).', 'n1 = n2 * n3'),
    ('The basis is $500. Later the text says that the basis is $50,000.', 'n2 = n1'),
    # small numbers and round parts are taken at their word
    ('Of 124 shares A owns 120.', 'n2 = n1'),
    ('1,234 shares at $100 cost $123,410.', 'n3 = n1 * n2'),
    ('A has $60 and B has $41, in total $100.', 'n3 = n1 + n2'),
    ('A has $17 and B has $20, in total $38.', 'n3 = n1 + n2'),
    ('The amount is $201 ($300 less $150 plus $50).', 'n1 = n2 - n3 + n4'),
    ('A has $60, B has $30 and C has $11, in total $100.', 'n4 = n1 + n2 + n3'),
    ('The tax on wages is $12,350 and the tax on interest is $3,310, a total tax of $15,662.', 'n3 = n1 + n2'),
    ('The rate is 0.6 percent. On $250,000 that is $1,575.', 'n3 = n1 * n2'),
    # no way of rounding leads there
    ('X accrues £41.80 of interest (153/184 × £50).', 'n1 = n2 * n3'),
    ('The amount is $9,835.89 (120/365 × $30,000).', 'n1 = n2 * n3'),
    ('A takes a basis of $687,000 ($850,000 × 900,000/1,100,000).', 'n1 = n2 * n3 / n4'),
    ('B owes $300,000 (550,000/1,000,000 × $600,000).', 'n1 = n2 / n3 * n4'),
    ('The deduction is $4,000 (5/12 × $10,000).', 'n1 = n2 * n3'),  # nobody goes on with one digit, .4
    ('D pays $8,245 ($50,000/$73,000 × $1,007 × 12 + $7).', 'n1 = n2 / n3 * n4 * n5 + n6'),
    ('The gain is $7,500 ((£10,000 × $1.45) − (£10,000 × $1.30)).', 'n1 = n2 * n3 - n4 * n5'),
    ('The credit is $55,000 ($199,000 × 60 percent × 50 percent).', 'n1 = n2 * n3 * n4'),
    ('The share is $184 ($1,080/$1,200 × ($1,200 − $1,000)).', 'n1 = n2 / n3 * (n4 - n5)'),
    # nobody puts brackets like that
    ('A gain of $50 ($100 less $30 plus $10).', 'n1 = n2 - n3 + n4'),
    ('Taxable income is $90,000 ($100,000 − $30,000 − $20,000).', 'n1 = n2 - n3 - n4'),
    ('The unit price is $4,000 ($8,000/4 units/2 years).', 'n1 = n2 / n3 / n4'),
    # nearly right is not right
    ('The rest is $95 ($100 less $4).', 'n1 = n2 - n3'),
    ('The rest is $40,000 ($100,000 less $96,000).', 'n1 = n2 - n3'),
    ('The rest is $33,330 ($100,000 less $66,662).', 'n1 = n2 - n3'),
    ('The price is $150,001 (3 lots of $50,000).', 'n1 = n2 * n3'),
    ('The price is $184 (10 shares at $18).', 'n1 = n2 * n3'),
    ('The share is 40.0 percent ($40,200 of $100,000).', 'n1 = n2 / n3'),
    ('The tax is about $4,100 ($5,000 less $820).', 'n1 = n2 - n3'),
    ('The tax is $13,000 (10% of the sum of $80,000 and $54,000).', 'n1 = n2 * (n3 + n4)'),
    ('The sum is $17,980 (120 and 80 days of 365 days, $31,000).', 'n1 = n2 / n4 * n5 + n3 / n4 * n5'),
    # a minus between two numbers belongs to neither of them
    ('The gain is $173,654 ($88,896 -$84,758).', 'n1 = n2 - n3'),
    ('The result is $5 ($8,000/($1,234 − $1,234)).', 'n1 = n2 / (n3 - n4)'),
    ('$10,000 for 1,825 days at 0.02 percent per day grow to $14,904.', 'n4 = n1 * (1 + n3) ^ n2'),
]


@pytest.mark.parametrize('text,calculation,harmless', [(*x, True) for x in HARMLESS] + [(*x, False) for x in CONTRADICTIONS])
def test_readings(text, calculation, harmless):
    result, expr = judge.split_equation(calculation)
    assert bool(exact.harmless(result, expr, nums(text))) == harmless, tagger.tagged(text)


def money(x, cents):
    return f'${x:,.2f}' if cents else f'${x:,.0f}'


def test_honest_rounding_is_never_accused():
    """5,000 true statements: computed exactly, then written down as people do. Not one may be called a contradiction."""
    rnd = random.Random(1)
    for _ in range(5000):
        a, b, c = (rnd.randint(1000, 999_999) for _ in range(3))
        rate, month, cents = F(rnd.randint(11, 989), 1000), rnd.randint(1, 11), rnd.random() < .5
        share = F(f'{a / (a + b):.{rnd.randint(1, 4)}e}')  # rounded on the way, 2 to 5 digits stay
        percent = f'{float(rate) * 100:.1f}%'
        text, calculation, true = rnd.choice([
            (f'{money(a, 0)} {money(b, 0)}', 'n1 + n2', F(a + b)),
            (f'{percent} {money(a, 0)}', 'n1 * n2', rate * a),
            (f'{month}/12 {money(a, 0)}', 'n1 * n2', F(month, 12) * a),
            (f'{money(a, 0)} {money(a + b, 0)} {money(c, 0)}', 'n1 / n2 * n3', share * c),
            (f'{money(a, 0)} {percent} {money(b, 0)}', 'n1 - n2 * n3', a - rate * b),
            (f'{money(a, 0)} {money(b, 0)} {money(c, 0)}', 'n1 - n2 - n3', F(a - b - c))])
        how = rnd.choice((round, int))  # rounded or cut
        shown = F(how(true * 100), 100) if cents else F(how(true))
        k = calculation.count('n') + 1
        text += f' {"-" if shown < 0 else ""}{money(abs(float(shown)), cents)}'
        by = nums(text)
        assert len(by) == k, text
        assert exact.harmless(f'n{k}', exact.parse(calculation), by), (text, calculation)


def test_one_wrong_digit_is_nearly_always_seen():
    """The other side: the harmless readings must not excuse everything. A changed first or second digit is a contradiction."""
    rnd = random.Random(2)
    excused = 0
    for _ in range(2000):
        a, b = rnd.randint(1000, 999_999), rnd.randint(1000, 999_999)
        s, i = list(f'{a + b}'), rnd.randrange(2)
        s[i] = rnd.choice([d for d in '123456789' if d != s[i]])
        excused += bool(exact.harmless('n3', exact.parse('n1 + n2'), nums(f'${a:,} ${b:,} ${int("".join(s)):,}')))
    assert excused <= 2


def test_units():
    fit = lambda text, formula: exact.units_fit('n3', exact.parse(formula), nums(text))
    assert fit('$45 30 percent $13.50', 'n1 * n2') and not fit('$45 30 percent $13.50', 'n1 - n2')  # money minus a percent
    assert not fit('$45 $90 $135', 'n1 / n2') and fit('$45 $90 50 percent', 'n1 / n2')  # money over money is a share
    assert not fit('$45 $90 $4,050', 'n1 * n2') and fit('£45 $2 $90', 'n1 * n2')  # an exchange rate is money times money
    assert fit('$45 30 percent $13.50', 'n1 ^ 1 * n2') and fit('5 $20 $100', 'n1 * n2')  # nobody printed the unit of the 5


def test_too_many_readings_are_no_proof():
    text = ' '.join(f'${k},000' for k in range(11, 29)) + ' $5'
    formula = ' + '.join(f'n{k} * n{k + 1}' for k in range(1, 18, 2))
    with pytest.raises(exact.TooLong):
        exact.harmless('n19', exact.parse(formula), nums(text), most=50)
