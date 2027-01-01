"""The recordings, the hidden mistakes, and the rules that keep the measurement honest."""
import re

import pytest

from adds_up import ecfr, findings, score, sting


@pytest.fixture(scope='session')
def law():
    return score.Law()


def test_the_readers_saw_exactly_these_pages(law):
    """The pages are built again from data/ and must have the same SHA-256 as the pages that were read."""
    assert law.runs and law.wrong_pages() == []


def test_hidden_mistakes_are_fair(law):
    a, b = ({i for i, x in law.hidden[r].items() if x['kind'] == 'slip'} for r in ('haiku', 'sonnet'))
    assert len(a) == len(b) == 300 and not a & b and not (a | b) & law.seen
    for r in law.hidden:
        for i, x in law.hidden[r].items():
            assert x['text'] != law.text[i] and x['was'] != x['now']
            assert re.sub(r'\d', '', x['was']) == re.sub(r'\d', '', x['now']) or x['kind'] == 'government'


def test_batches_hold_every_example_once(law):
    ids = [i for b in law.order for i in b]
    assert len(ids) == len(set(ids)) == len(law.examples) and ids != [u['id'] for u in law.examples]


def test_real_law_is_never_mixed_with_hidden_mistakes(law):
    """An accusation in an example with a hidden mistake must not count as a finding about the real law."""
    r = next(iter(law.runs))
    accused = {i for i in law.hidden[r] if law.verdicts[r].get(i)}
    assert accused and not accused & {a['example'] for a in law.accusations if a['readers'] == [r]}


def test_put_back():
    text = 'The deduction is $277. The rest is $14,723 ($15,000 − $277).'
    new, what = sting.put_back(text, '$277', '$278', 'rest')
    assert new.endswith('$278).') and what['tag'] == 'n4'
    assert sting.put_back(text, '$999', '$1') is None


def test_interval():
    low, high = score.interval(8, 10)
    assert 0.44 < low < 0.5 and 0.93 < high < 0.96
    assert score.interval(0, 10)[0] == 0 and score.interval(10, 10)[1] == 1


@pytest.fixture(scope='session')
def names(law):
    return findings.claims(law)


def test_defenders_get_no_hint(law, names):
    """The claims about the law, the hidden slips and the false claims look the same."""
    page = findings.page(law, names[:6] + names[-6:])
    claims = re.findall(r'(?m)^CLAIM C.*\n.*$', page)
    form = r'CLAIM C\d+: the number \{n\d+\}, printed as .+, is wrong\. It should be .+, because n\d+ = .+\n\(printed: .+ = .+\)'
    assert len(claims) == 12 and all(re.fullmatch(form, c) for c in claims), claims


def test_every_claim_gets_three_defenders_on_different_pages(law, names):
    pages = findings.rounds(law, names)
    seen = [c for b in pages for c in b]
    assert all(seen.count(c) == 3 for c in names) and len({frozenset(b) for b in pages if len(b) > 1}) == sum(len(b) > 1 for b in pages)
    for b in pages:
        assert len(b) <= 10 and len({c.split('|')[1] for c in b}) == len(b), 'two claims about one example on a page'


def test_false_claims_are_false(law, names):
    """They take a calculation of the law that is right, and use another number in it."""
    wrong = [c for c in names if c.startswith('false|')]
    assert len(wrong) == 40 and len({c.split('|')[1] for c in wrong}) == 40
    assert not {c.split('|')[1] for c in wrong} & {a['example'] for a in law.accusations}


XML = '''<DIV8 N="§ 1.1-1" TYPE="SECTION"><HEAD>§ 1.1-1 Test.</HEAD><P>(a) Rule with $1, $2 and $3.</P><img src="rule.gif"/>
<P><I>Example 1.</I> A has $100 and $20, together $120.</P><img src="formula.gif"/>
<P>The value is 1.05<E T="51">2</E> of <FR>1/2</FR>.<SU>3</SU></P><P><I>Example 2.</I> Only $5.</P>
<P><I>Example 3.</I> A table:</P><TABLE><TR><TD>Rent</TD><TD>$1,000</TD></TR><TR><TD>Heat</TD><TD>$200</TD></TR><TR><TD>All</TD><TD>$1,200</TD></TR></TABLE>
<P>(b) Other things. $7, $8 and $9.</P></DIV8>'''


def test_cutting_the_law_into_examples():
    e = ecfr.examples(XML)
    assert [u['id'] for u in e] == ['1.1-1#1', '1.1-1#2'] and [u['pictures'] for u in e] == [1, 0]
    assert e[0]['text'].endswith('1.05^(2) of 1/2.[note 3]') and e[1]['text'].endswith('Rent | $1,000\nHeat | $200\nAll | $1,200')
