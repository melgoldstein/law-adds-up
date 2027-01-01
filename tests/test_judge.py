"""The judge, the tags and the script without AI: every status, and no accusation without numbers from the page."""
import re

import pytest

from adds_up import judge, pattern, tagger

TEXT = ('In 2017, A has a gain of $4,238 ($88,896 − $84,758). The tax is 35% of $4,238, or $1,483.30. B holds 12 of 48 shares, or 25 percent. '
        'On March 3, 2016 B pays $1,483.30 under § 1.162-31(d), see Example 3 and paragraph (b)(2) of this section.')


@pytest.mark.parametrize('line,status', [
    ('n1 -> $4,138 | n1 = n2 - n3', 'contradiction'),
    ('n2 -> $88,996 | n1 = n2 - n3', 'contradiction'),
    ('{n1} → $4,138 | n2 − n3 = {n1}', 'contradiction'),
    ('n6 -> $1,483 | n6 = n4 * n5', 'harmless'),
    ('n9 -> 26 percent | n9 = n7 / n8', 'harmless'),
    ('n1 -> $5,138 | n1 = n2 - n3', 'no repair'),
    ('n1 -> $4,138 | n1 = n2 / (n7 - n7)', 'no repair'),
    ('n1 -> $4,138 | n1 = n2 - n77', 'not in the text'),
    ('n77 -> $4,138 | n1 = n2 - n3', 'not in the text'),
    ('n1 -> $4,138 | n1 = n2 - 84758.5', 'not in the text'),
    ('n1 -> $4,138 | n1 = n2 - 84,758', 'unreadable'),
    ('n1 -> $4,138 | n1 = n1', 'unreadable'),
    ('n1 -> $4,138 | n1 = n2 = n3', 'unreadable'),
    ('n1 -> $4,138', 'unreadable'),
    ('n1 -> less | n1 = n2 - n3', 'unreadable'),
    ('n5 -> $4,138 | n1 = n2 - n3', 'unreadable'),
    ('n4 -> 36% | n6 = n5 + n4', 'unreadable'),
    ('n1 -> $4,138 | n1 = n2 * (1 + n7) ^ (n8 * n8)', 'not computed'),
    ('n1 -> $4,138 | n1 = (n3 - n2) ^ 2', 'not computed')])
def test_status(line, status):
    assert judge.judge(TEXT, line).status == status


@pytest.mark.parametrize('text,line,status', [
    # a constant must be printed, or be one of 1, 2, 12, 100, 365 ...
    ('The rent is $500 ($100 a month).', 'n1 -> $700 | n1 = n2 * 7', 'not in the text'),
    ('Over a 24-month term the rent of $100 gives $2,500.', 'n2 -> $2,400 | n2 = n1 * 24', 'contradiction'),
    ('The price is $5,000 ($3 for each, 25 percent).', 'n1 -> $7,500 | n1 = n2 * 2500', 'contradiction'),
    # units
    ('The price is $300 ($100 and $2).', 'n1 -> $200 | n1 = n2 * n3', 'unreadable'),
    ('The rest is $9 ($100 and $50).', 'n1 -> $2 | n1 = n2 / n3', 'unreadable'),
    # the reader's own right number is judged as exactly as he wrote it
    ('The share is 30 percent ($50,000/$120,000).', 'n1 -> 41.9 percent | n1 = n2 / n3', 'no repair'),
    ('The share is 40 percent ($50,000/$200,000).', 'n1 -> 25 | n1 = n2 / n3', 'contradiction'),
    ('The rate falls from 60 percent by 42 percent to 36 percent.', 'n2 -> 24 | n3 = n1 - n2', 'contradiction'),
    ('Income of $30, that is $100 and $40.', 'n3 -> $70 | n1 = n2 + n3', 'contradiction'),
    ('A has a gain of $4,238 ($88,896 − $84,758).', 'n1 -> {n1} should be $4,138 | n1 = n2 − n3', 'contradiction'),
    ('A has a gain of $4,238 ($88,896 − $84,758).', 'n1 -> 5 | n1 = 2 + 3', 'unreadable'),
    # the calculation can be impossible with these numbers
    ('The ratio is 7 ($5,000, $300, $300).', 'n1 -> 8 | n1 = n2 / (n3 - n4)', 'no repair'),
    ('The value is $7 ($5,000 and 900.5).', 'n1 -> $8 | n1 = n2 ^ n3', 'not computed')])
def test_more_status(text, line, status):
    assert judge.judge(text, line).status == status


def test_the_verdict_shows_the_calculation():
    v = judge.judge(TEXT, 'n1 -> $4,138 | n1 = n2 - n3')
    assert (v.printed, v.right, v.calculation, v.gives) == ('$4,238', '$4,138', '$4,238 = $88,896 - $84,758', '$4,138')
    assert v.written_out and not judge.judge('A has $10. B has $20. Together they have $40.', 'n3 -> $30 | n3 = n1 + n2').written_out
    assert not judge.judge(TEXT + ' Twice that is $8,276.', 'n1 -> $4,138 | n11 = 2 * n1').written_out  # another calculation
    assert judge.judge('Income of $30 ($100 less $140).', 'n1 -> -$40 | n1 = n2 - n3').right == '-$40'


@pytest.mark.parametrize('text,line,right,gives', [
    ('A owns 40 percent and B owns 64 percent.', 'n2 -> 60 percent | n2 = 100 - n1', '60 percent', '60 percent'),
    ('The interest is £41.80 (153/184 × £50).', 'n1 -> £41.58 | n1 = n2 * n3', '£41.58', '£41.5761'),
    ('The share is .90446, not half (80,446/100,000).', 'n1 -> .80446 | n1 = n3 / n4', '.80446', '0.8045'),
    ('It pays 5 percent of $13,000 for 183/365 of a year, $325.87.', 'n4 -> $325.89 | n4 = n1 * n2 / 100 * n3', '$325.89', '$325.8904')])
def test_right_numbers_are_shown_as_the_reader_wrote_them(text, line, right, gives):
    v = judge.judge(text, line)
    assert (v.status, v.right, v.gives) == ('contradiction', right, gives)


def test_a_repair_needs_fewer_excuses():
    """$100 - ($30 + $10) may excuse a printed $60, but it does not make $60 the right number of a reader."""
    assert judge.judge('A gain of $75 ($100 less $30 plus $10).', 'n1 -> $80 | n1 = n2 - n3 + n4').status == 'contradiction'
    assert judge.judge('A gain of $75 ($100 less $30 plus $10).', 'n1 -> $60 | n1 = n2 - n3 + n4').status == 'no repair'


def test_answer_of_a_batch():
    out = judge.judge_answer({'1': TEXT, '2': TEXT, '3': TEXT}, '#A1 none\n#A2\nn1 -> $4,138 | n1 = n2 - n3\nn6 -> $1 | n6 = n4 * n5\n')
    assert out['1'] == [] and [v.status for v in out['2']] == ['contradiction', 'harmless'] and '3' not in out
    assert list(judge.judge_answer({'1': TEXT}, '#A1 none\n#A7\nn1 -> $4,138 | n1 = n2 - n3')) == ['1']  # an example that was not on the page


def test_dates_names_and_references_get_no_tag():
    assert [n.text for n in tagger.find(TEXT)] == ['$4,238', '$88,896', '$84,758', '35%', '$4,238', '$1,483.30', '12', '48', '25 percent', '$1,483.30']


@pytest.mark.parametrize('text,tags', [
    ('A owns 2000 shares and gets 1950 percent.', ['2000', '1950 percent']),
    ('The value is 1.05^(2) of $100.', ['1.05', '2', '$100']),
    ('A gets 1/0 of $5.', ['1/0', '$5']),
    ('A pays €50.', ['€50'])])
def test_what_gets_a_tag(text, tags):
    assert [n.text for n in tagger.find(text)] == tags


def test_tags_do_not_change_the_text():
    assert re.sub(r'\{n\d+\}', '', tagger.tagged(TEXT)) == TEXT


def test_script_without_ai():
    assert pattern.lines(TEXT)[0] == 'n1 = n2 - n3' and [r for r, _, _ in pattern.accuse(TEXT)] == ['n1']
    assert pattern.accuse(TEXT.replace('$4,238 (', '$4,138 (')) == []


@pytest.mark.parametrize('text,lines', [
    ('It is $90 (the sum of $40 and $50).', ['n1 = n2 + n3']),
    ('$100 × 12 = $1,200', ['n3 = n1 * n2']),
    ('A has $30 ($100 less ($60 plus $10)).', ['n1 = n2 - (n3 + n4)']),
    ('see 29 CFR 2590.702-1 or 45 CFR 146.121', []),
    ('This relates to debt two ($200 × $100/$250).', []),
    ('the annuity commencing at age 65 [0.3 × $20,000 × 15/25]', []),
    ('[8] × [10] = $41,727', []),
    ('This is the lesser of $5,000 × 3 or $6,000.', []),
    ('The tax is 5 × $20 ($50 − $20).', []),
    ('The tax is $30 ($10 + $5) × 2.', []),
    ('The sum is basis + $10 + $5 = $115.', []),
    ('Then $5 + $10 = $3 × 5.', []),
    ('It is 1.05 ^(6 / 12 = 1.02)', []),
    ('A owns $30 + $20, or $60.', ['n3 = n1 + n2']),
    ('Of the 100 shares A sold 50 of $20, or $1,000', [])])
def test_the_script_reads_only_real_calculations(text, lines):
    assert pattern.lines(text) == lines


def test_an_example_named_twice_keeps_its_accusations():
    answer = '#A1\nn1 -> $4,138 | n1 = n2 - n3\n\n#A1\nn5 -> 36% | n6 = n5 * n4'
    assert [v.tag for v in judge.judge_answer({'1': TEXT}, answer)['1']] == ['n1', 'n5']
    assert judge.judge_answer({'1': TEXT}, answer + '\n#A1\nnone')['1'] == []


@pytest.mark.parametrize('raw', [
    '- n7 -> $5 | n7 = n8 + n9', '1. **N7 => $5 | n7 = n8 + n9**.', '`n7: $5 | n7 = n8 + n9`', '| {n7} → $5 | n7 = n8 + n9 |', 'n7 -&gt; $5 | n7 = n8 + n9'])
def test_lines_of_a_chat_are_read(raw):
    assert judge.tidy(raw.lstrip('| ')).replace('{', '').replace('}', '') == 'n7 -> $5 | n7 = n8 + n9'


@pytest.mark.parametrize('text,value', [
    ('$1.2M', 1_200_000), ('$40K', 40_000), ('€3 bn', 3_000_000_000), ('$5B', 5_000_000_000), ('$7 mn', 7_000_000), ('$7 Maple Street', 7), ('$5 by check', 5)])
def test_short_sizes(text, value):
    assert tagger.find(f'It costs {text} today.')[0].value == value


def test_a_percent_on_top_is_no_accusation_of_the_script():
    assert pattern.accuse('The price is $1,200 + 10% = $1,320.') == []
    assert pattern.accuse('The price is $1,200 + $100 = $1,320.') != []


@pytest.mark.parametrize('text,line,gives', [
    ('Sales $500, costs ($300), profit $250.', 'n3 -> $200 | n3 = n1 + n2', '$200'),
    ('It sells for $99.22, thus 88 cents of the $2 loss less $1.22.', 'n2 -> 78 cents | n2 = (n3 - n4) * 100', '78 cents'),
    ('A share of $3 in 1,000,000 parts is $0.000004 each.', 'n3 -> $0.000003 | n3 = n1 / n2', '$0.000003')])
def test_what_it_really_gives(text, line, gives):
    assert judge.judge(text, line).gives == gives


@pytest.mark.parametrize('right', ['$1.5M', '$1.5 million', '$1,500,000', '$1.5m', '$1,500K'])
def test_the_reader_may_write_short_sizes_too(right):
    v = judge.judge('Sales $1.2M and $300K, in total $1.9M.', f'n3 -> {right} | n3 = n1 + n2')
    assert (v.status, v.right, v.gives) == ('contradiction', right, '$1,500,000')


@pytest.mark.parametrize('text,wrong', [
    ('$1,000 × (1 + 5%) = $1,150', 1), ('$1,000 × (1 + 5%) = $1,050', 0), ('$500 × (100% − 40%) = $200', 1), ('$500 × (100 − 40%) = $300', 0), ('100 + 5% = 105', 0), ('$1,200 + 10% = $1,320', 0),
    ('$1.25M × 3 = $3.95M', 1), ('$1.25M × 3 = $3.75M', 0), ('Total $9,999 = $4,000 + $3,000.', 1), ('$9,999 = 40 × $125', 1), ('$5,000 = 40 × $125', 0),
    ('$340 = $300 + $20 shipping + $20 tax', 0), ('$1,050 = $1,000 + $100 less a discount of $50', 0), ('$500 = $100 × 4 weeks + $100', 0),
    ('$90 = $50 + $20 (food) + $20 (fuel)', 0), ('$60 = $10 + $20 twice', 0), ('$90 = $50 + $20 for food. The tax is $5', 1),
    ('x + $30 = $10 + $5', 0), ('$30 = $10 + $5 + x', 0)])
def test_the_command_check(text, wrong):
    assert len(pattern.accuse(text, more=True)) == wrong


def test_the_measured_script_stays_as_it_was():
    assert pattern.accuse('Total $9,999 = $4,000 + $3,000.') == []
