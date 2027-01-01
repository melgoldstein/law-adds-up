"""The rules that turn accusations into findings, on a small made-up law with known votes."""
import zipfile

import pytest

from adds_up import facts, findings, history, page, score, sting, tagger
from adds_up.__main__ import main

LAW = {'A': 'A has $30 ($10 plus $25). B has $30.',  # n1 = n2 + n3
       'B': 'The gain is $50 ($90 less $50). The tax is $10.',
       'C': 'The sum of $7 and $8 is $16. C pays $16.',
       'D': 'The total is $900 ($400 plus $300 plus $100).',
       'E': 'The total is $700 ($400 plus $300). D pays $500.'}


class Small(score.Law):
    """Two readers. Haiku saw C with a hidden slip, Sonnet saw D with one."""

    def __init__(self, answers):
        self.examples = [{'id': i, 'sec': '1.' + i, 'head': i, 'text': t} for i, t in LAW.items()]
        self.text = dict(LAW)
        self.order = [list(LAW)]
        slip = lambda text, tag, was, now: {'kind': 'slip', 'tag': tag, 'was': was, 'now': now, 'text': text}
        self.hidden = {'haiku': {'C': slip('The sum of $7 and $8 is $16. C pays $26.', 'n4', '$16', '$26')},
                       'sonnet': {'D': slip('The total is $800 ($400 plus $300 plus $700).', 'n4', '$100', '$700')}}
        self.runs = {r: [{'run': r + '-0', 'batch': 0, 'answer': a}] for r, a in answers.items()}


HAIKU = '''#A1
n1 -> $35 | n1 = n2 + n3
#A2
n1 -> $44 | n1 = n2 - n3
#A3
n4 -> $16 | n4 = n3
n3 -> $15 | n3 = n1 + n2
#A5
n1 -> $800 | n1 = n2 + n3'''
SONNET = '''#A1
n3 -> $20 | n1 = n2 + n3
#A2
n1 -> $40 | n1 = n2 - n3
#A3
n3 -> $15 | n3 = n1 + n2
#A4
n4 -> $100 | n1 = n2 + n3 + n4
#A5
n1 -> $500 | n1 = n4'''


@pytest.fixture
def law():
    return Small({'haiku': HAIKU, 'sonnet': SONNET})


def ask(law, answers, names=None):
    """Three defenders read all accusations; `answers` = {example: '110'} says who gives up."""
    names = names or [findings.name(a) for a in law.accusations]
    word = lambda c, d: 'wrong' if answers.get(c.split('|')[1], '000')[d] == '1' else 'fine'
    return [{'run': f'd{d}', 'claims': names, 'answer': '\n'.join(f'C{k} {word(c, d)} | because {d}' for k, c in enumerate(names, 1))} for d in range(3)]


def confirmed(law, answers):
    return {f['example']: f for f in findings.findings(law, findings.votes(ask(law, answers))) if f['confirmed']}


def test_two_of_three_defenders_must_give_up(law):
    assert set(confirmed(law, {'A': '111', 'B': '110', 'C': '100'})) == {'A', 'B'}
    assert confirmed(law, {'A': '111'})['A']['votes'] == [3, 3]


def test_only_a_contradiction_can_be_confirmed(law):
    """In B Haiku's own right number does not fit, in E its calculation is true. All defenders give up, but that is not enough."""
    assert [a['status'] for a in law.accusations if a['example'] == 'B'] == ['contradiction', 'no repair']
    assert [a['status'] for a in law.accusations if a['example'] == 'E'] == ['harmless', 'contradiction']
    ok = confirmed(Small({'haiku': HAIKU}), {'A': '111', 'B': '111', 'E': '111'})
    assert set(ok) == {'A', 'B'} and ok['B']['readers'] == ['script']


def test_only_readers_with_a_good_accusation_are_named(law):
    ok = confirmed(law, {'A': '111', 'B': '111', 'C': '111'})
    assert ok['A']['readers'] == ['haiku', 'script', 'sonnet'] and ok['B']['readers'] == ['script', 'sonnet'] and ok['C']['readers'] == ['sonnet']


def test_a_missing_or_double_vote_confirms_nothing():
    vote = findings.votes([{'claims': ['a', 'b'], 'answer': 'C1 wrong | 9 - 6 is 3\n**C2** fine | other\nC1 wrong | final'}, {'claims': ['b', 'a'], 'answer': 'C2 wrong | x\nC7 wrong | y'}])
    assert vote == {'a': [(True, 'final'), (True, 'x')], 'b': [(False, 'other')]}
    assert not findings.upheld(vote, 'a')
    assert findings.upheld(findings.votes([{'claims': ['a'], 'answer': f'C1 {w}'} for w in ('wrong', 'fine', 'wrong')]), 'a')


def test_an_example_that_the_answer_skipped_stays_in_the_count():
    law = Small({'haiku': HAIKU.split('#A3')[0], 'sonnet': SONNET})
    assert law.verdicts['haiku']['C'] == [] and law.found('haiku') == [0, 1] and law.found('sonnet') == [1, 1]
    assert law.clean('haiku') == {'A', 'B', 'D', 'E'} and law.clean('sonnet') == {'A', 'B', 'C', 'E'}


def test_found_means_a_contradiction_with_the_changed_number(law):
    assert law.found('haiku') == [1, 1] and law.right_accusations('haiku') == {'contradiction': 1}
    assert Small({'haiku': '#A3\nn3 -> $15 | n3 = n1 + n2', 'sonnet': SONNET}).found('haiku') == [0, 1]  # another mistake of the page
    assert Small({'haiku': '#A3\nn4 -> $27 | n4 = n3', 'sonnet': SONNET}).found('haiku') == [0, 1]  # its own right number does not fit
    assert law.script_found('haiku') == [0, 1] and law.script_found('sonnet') == [1, 1]


def test_slips_that_can_be_shown():
    law = Small({'haiku': '#A1 none', 'sonnet': SONNET})  # Sonnet found its slip, but that does not count here
    helper = {'run': 'h', 'slips': ['haiku|C', 'sonnet|D'], 'answer': 'S1 n4 -> $16 | n4 = n3\nS2 none'}
    assert law.showable([]) == set() and law.showable([helper]) == {('haiku', 'C')}
    assert law.showable([{**helper, 'answer': 'S1 n3 -> $15 | n3 = n1 + n2'}]) == set()  # does not use the changed number
    assert sting.wrong_told_pages(law.hidden, [{**helper, 'page_sha256': ''}]) == ['h']


def test_intervals_and_the_estimate():
    assert score.interval(0, 0) == (0, 1) and score.interval(0, 15)[0] == 0 and score.interval(19, 19)[1] == 1
    assert score.estimate_of_all(10, 8, 4) == pytest.approx(18.8)


def test_a_defender_with_another_page_is_reported(law):
    assert findings.wrong_pages(law, [{'run': 'd1', 'claims': [findings.name(law.accusations[0])], 'page_sha256': '0'}]) == ['d1']


def test_one_mistake_counts_once():
    a = lambda i, line: {'example': i, 'line': line}
    x = [a('A', 'n1 -> $249,600 | n1 = n5'), a('A', 'n3 -> $9,000 | n3 = n5 - n2'), a('A', 'n8 -> $1 | n8 = n9'), a('B', 'n1 -> $2 | n1 = n2')]
    assert [len(g) for g in score.merge(x)] == [2, 1, 1]
    chain = [a('A', 'n1 -> 1 | n1 = n2'), a('A', 'n7 -> 1 | n7 = n8'), a('A', 'n4 -> 1 | n4 = n1 + n7')]
    assert len(score.merge(chain)) == 1


def test_all_numbers_of_the_readme(law):
    names = [findings.name(a) for a in law.accusations] + ['haiku|C|n4 -> $16 | n4 = n3', 'false|E|n1 -> $900 | n1 = n2 + n4']
    opinions = ask(law, {'A': '111', 'B': '111', 'C': '011'}, names)
    found = findings.findings(law, findings.votes(opinions))
    for f, year in zip([f for f in found if f['confirmed']], (1997, 2016, 2020)):
        f |= {'since': year, 'or_earlier': year == 1997, 'years': {'1997': 'right' if year == 2020 else 'no section'}}
    f = facts.facts(law, found, opinions, [])
    assert (f['mistakes'], f['all_three_defenders_gave_up'], f['read']) == (3, 2, 5)
    assert f['age'] == {'median': 10, 'already_there_in_the_oldest_edition_online': 1, 'came_in_later': 2, 'once_printed_right': 1}
    assert f['two_readers'] == {'examples': 3, 'haiku': 1, 'sonnet': 2, 'both': 1, 'one_or_both': 2, 'estimate_of_all': 2}
    s = f['readers']['sonnet']
    assert (s['examples'], s['accusations'], s['called_false_by_the_defenders'], s['of_these_stopped_by_the_judge'], s['false_alarms_per_1000_examples']) == (4, 4, 1, 0, 250.0)
    assert (s['mistakes'], s['mistakes_nobody_else_found'], f['readers']['haiku']['mistakes'], f['readers']['script']['mistakes']) == (3, 1, 1, 2)
    # the defenders call D and both accusations of E false (the judge had excused one of the two), and they accept one of B where the judge says 'no repair'
    assert f['defenders'] == {'runs': 3, 'claims': len(names), 'gave_up_on_hidden_slips': [1, 1], 'gave_up_on_false_claims': [0, 1], 'accusations_of_the_real_law': 8,
                              'called_false': 3, 'of_these_let_pass_by_the_judge': 2, 'upheld_but_thrown_out_by_the_judge': 1}


OLD = ('for 1990 the debt is $249,000. From this debt the owner may take off $240,000, so $9,600 remains. '
       'The rate is 12% of $20 million, or $2,400,000 a year.')


def test_an_old_edition_is_wrong_only_if_the_whole_mistake_stands_there():
    wrong, right = history.places(OLD, {'n1', 'n2', 'n3'}, 'n3', '$9,000')
    old = lambda text: {'1.2-1T': history.plain(text)}
    assert history.status(old(OLD), '1.2-1', wrong, right) == 'wrong'
    assert history.status(old(OLD.replace('$249,000. From', '$249,000.&#8211;<PRTPAGE P="3"/>\nFrom')), '1.2-1', wrong, right) == 'wrong'
    assert history.status(old(OLD.replace('9,600', '9,000')), '1.2-1', wrong, right) == 'right'
    assert history.status(old(OLD.replace('249,000', '249,600')), '1.2-1', wrong, right) == 'other words'  # then $9,600 was right
    assert history.status(old(OLD), '9.9-9', wrong, right) == 'no section'
    assert history.status(old(OLD), '9.9-9', wrong, right, complete=False) == 'not online'


@pytest.mark.parametrize('tag,said,printed', [
    ('n4', '.11', '11%'), ('n4', '11', '11 percent'), ('n5', '$22,000,000', '$22 million'), ('n6', '$2,640,000.00', '$2,640,000'), ('n3', '9000', '$9,000')])
def test_the_right_number_is_found_in_other_spellings(tag, said, printed):
    n = next(n for n in tagger.find(OLD) if n.tag == tag)
    old = {'1.2-1': history.plain(OLD[:n.start] + printed + OLD[n.end:])}
    assert history.status(old, '1.2-1', *history.places(OLD, {tag}, tag, said)) == 'right'


def test_plain_text_of_an_old_edition():
    assert history.plain('gives<SU>3</SU> $1.50 [note 4] to 0.75, or 5% of $1,000') == 'gives1.50to.75or5percentof1000'


def test_since():
    assert history.since({2026: 'wrong', 2025: 'wrong', 2024: 'right', 2023: 'wrong'}) == (2025, False)
    assert history.since({2026: 'wrong', 2025: 'no section', 2024: 'other words', 2023: 'wrong', 2022: 'right', 2021: 'wrong'}) == (2023, False)


def test_a_missing_volume_is_no_proof_that_a_mistake_is_new():
    """1997 has no volume 3 online, so a mistake that stands there in 1998 can be older. A section that did not exist yet is new."""
    assert history.since({'1999': 'wrong', '1998': 'wrong', '1997': 'not online'}) == (1998, True)
    assert history.since({'1999': 'wrong', '1998': 'wrong', '1997': 'no section'}) == (1998, False)
    assert history.since({'1998': 'wrong', '1997': 'wrong'}) == (1997, True)
    assert history.since({'2003': 'wrong', '2002': 'not online', '2001': 'other words'}) == (2003, False)


def test_an_old_edition_in_a_zip_file(tmp_path):
    """A page break before the section number, a page break inside the text and a second volume must not hide a section."""
    with zipfile.ZipFile(tmp_path / 'e.zip', 'w') as z:
        z.writestr('title-26-vol1.xml', '<SECTION>\n<PRTPAGE P="200"/>\n<SECTNO>§\u20091.861-9T</SECTNO><P>gives $1,<PRTPAGE P="201"/>000 to X</P></SECTION>')
        z.writestr('title-26-vol3.xml', '<SECTION><SECTNO>§ 1.2–3</SECTNO><P>A.</P></SECTION><SECTION><SECTNO>§ 1.4-5</SECTNO><P>B</P></SECTION>')
    e = history.edition(tmp_path / 'e.zip')
    assert set(e) == {'1.861-9T', '1.2-3', '1.4-5'} and e['1.861-9T'].startswith('gives1')
    assert set(history.edition(tmp_path / 'e.zip', {'1.4-5'})) == {'1.4-5'}
    assert not history.is_complete(tmp_path / 'e.zip')


def test_ages(tmp_path, law):
    found = [{'confirmed': True, 'example': 'B', 'sec': '1.B', 'tag': 'n1', 'line': 'n1 -> $40 | n1 = n2 - n3', 'right': '$40'}]
    for year in history.YEARS:
        text = LAW['B'].replace('is $50', 'is $40') if year < 2003 else LAW['B']
        with zipfile.ZipFile(tmp_path / f'CFR-{year}-title-26.zip', 'w') as z:
            z.writestr('vol1.xml', f'<SECTION><SECTNO>§ 1.B</SECTNO><P>{text}</P></SECTION>')
    findings.add_ages(law, found, tmp_path)
    assert (found[0]['since'], found[0]['or_earlier']) == (2003, False)
    assert found[0]['years']['2002'] == 'right' and found[0]['years']['2026'] == 'wrong'


def test_a_printed_fraction_as_divisor_gets_brackets():
    assert page.signs('$67.835 = $8,140.18 / 1/20') == '$67.835 = $8,140.18 / (1/20)'
    assert page.signs('$5 = $10 * 1/2 - $0') == '$5 = $10 × 1/2 − $0'


def test_a_volume_with_nothing_but_the_form_numbers_is_missing(tmp_path):
    """Volumes 6, 14 and 16 of 1998 are on the server, but hold only § 602.101, twice."""
    form = '<SECTION><SECTNO>§\u2009602.101</SECTNO><P>OMB</P></SECTION>'
    for name, second, whole in (('a', form * 2, False), ('b', form + '<SECTION><SECTNO>§ 1.1</SECTNO><P>A</P></SECTION>', True)):
        with zipfile.ZipFile(tmp_path / name, 'w') as z:
            z.writestr('vol1.xml', '<SECTION><SECTNO>§ 1.2</SECTNO><P>A</P></SECTION>')
            z.writestr('vol2.xml', second)
        assert history.is_complete(tmp_path / name) is whole


def test_old_words_with_cents_and_picture_names():
    text = 'The price is $99.22 thus 88 cents of the $2 loss is allowed.'
    words = history.places(text, ['n1', 'n2', 'n3'], 'n2', '78 cents')[0]
    old = history.plain('The price is $99.22 thus <MATH><MID>EC09OC91.015</MID></MATH> 88 cents of the <GID>ER1.001</GID> $2 loss is allowed.')
    assert all(w in old for w in words)


def test_notes_about_another_number(tmp_path):
    f = {'example': 'A', 'sec': '1.A', 'tag': 'n1', 'line': 'n1 -> $35 | n1 = n2 + n3', 'printed': '$30', 'right': '$35', 'calculation': '$30 = $10 + $25',
         'written_out': True, 'votes': [3, 3], 'since': 2000, 'or_earlier': False, 'readers': ['haiku']}
    noted = page.add_notes([f, {**f, 'tag': 'n2'}], [{'example': 'A', 'tag': 'n1', 'instead': '$25 should be $20'}])
    assert [x['instead'] for x in noted] == ['$25 should be $20', ''] and 'or rather: $25 should be $20' in page.other(noted[0]) and page.other(noted[1]) == ''
    page.picture(noted[:1], tmp_path / 'a.svg')
    page.picture(noted[1:], tmp_path / 'b.svg')
    assert 'line-through' not in (tmp_path / 'a.svg').read_text(encoding='utf8') and 'line-through' in (tmp_path / 'b.svg').read_text(encoding='utf8')


@pytest.mark.parametrize('coding', ['utf-8', 'utf-8-sig', 'utf-16', 'cp1252'])
def test_the_command_reads_files_as_people_have_them(tmp_path, capsys, coding):
    (tmp_path / 'text.txt').write_bytes('Café: “the sum” is £30 (£10 plus £25).\r\n'.encode(coding))
    (tmp_path / 'answer.txt').write_bytes('Here is what I found:\r\n1. **n1 -> £35 | n1 = n2 + n3**\r\n'.encode(coding))
    assert not main(['judge', str(tmp_path / 'text.txt'), str(tmp_path / 'answer.txt')])
    out = capsys.readouterr().out
    assert 'contradiction' in out and 'really £35' in out and '1 accusations read, 1 other lines not read\n  Here is' in out


def test_a_missing_file_is_one_sentence(capsys):
    assert main(['check', 'no-such-file.txt']) == 2
    assert 'no-such-file.txt' in capsys.readouterr().err


def test_every_number_that_was_put_back_counts():
    text, what = sting.put_back('The tax is $15 (60 × .25).', '$15 (60 × .25)', '$45 (60 × .75)')
    assert text == 'The tax is $45 (60 × .75).' and what['tags'] == ['n1', 'n2', 'n3']
