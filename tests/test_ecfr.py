"""From the official XML to worked examples, and the hiding of known mistakes."""
import random

import pytest

from adds_up import ecfr, sting, tagger

ONE = '<P>Example 1. A pays $1, $2, $3.</P>'
READ = 'Example 1. A pays $1, $2, $3.'


@pytest.mark.parametrize('xml,examples', [
    ('<P>Example 1. $100<SU>3</SU> $5 $6</P>', ['Example 1. $100[note 3] $5 $6']),  # a footnote is no digit
    ('<P>Example 1. 10<FR>1/2</FR> percent $5 $6 $7</P>', ['Example 1. 10 1/2 percent $5 $6 $7']),
    ('<P>Example 1. A<E T="52">1</E> $1 $2 $3</P>', ['Example 1. A_(1) $1 $2 $3']),
    (f'<EXTRACT>{ONE}{ONE}</EXTRACT>', [READ, READ]),
    (ONE + '<TABLE><TR><TD>1</TD><TD>$5</TD></TR></TABLE>', [READ + '\n1 | $5']),
    (ONE + '<TABLE><TR><TD>Example 2.</TD><TD>$5 $6 $7</TD></TR></TABLE>', [READ + '\nExample 2. | $5 $6 $7']),  # a row of a table
    (ONE + '<P>(i) Facts of the case. B pays $9.</P>', [READ + '\n(i) Facts of the case. B pays $9.']),
    (ONE + '<CITA>[65 FR 1.1]</CITA>', [READ]),
    ('<P>Example 1. A pays $1 and $2.</P>', [])])  # fewer than three amounts
def test_examples(xml, examples):
    assert [u['text'] for u in ecfr.examples(f'<DIV8 N="§ 1.1-1">{xml}</DIV8>')] == examples


def test_long_examples_are_cut():
    u, = ecfr.examples('<DIV8 N="1"><P>Example 1. $1 $2 $3 ' + 'word ' * 8000 + '</P></DIV8>')
    assert len(u['text']) == 30_000 and u['cut']


def test_a_slip_never_hides_the_number_itself():
    """2500 must not become 1950, which looks like a year and gets no tag."""
    for seed in range(20):
        s = sting.slip('A pays 2500 to B for 3400 units.', random.Random(seed))
        assert not s or len(tagger.find(s[0])) == 2
    assert sting.put_back('In 1997 A pays $5.', '1997', '1998') is None
