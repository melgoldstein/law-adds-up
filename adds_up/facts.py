"""All numbers of the README in one dictionary. data/facts.json holds the same, and `python -m adds_up score` compares them."""
import json

from . import findings, score, sting
from .judge import CONTRADICTION
from .score import part

NOW, OLDEST = 2026, 1997


def reader_facts(law, r, ok, vote, pages=None):
    """One reader, or the script: what became of its accusations of the real law (or only of the examples in `pages`)."""
    mine = [a for a in law.accusations if r in a['readers'] and (pages is None or a['example'] in pages)]
    asked = [(a, vote[findings.name(a)], findings.upheld(vote, findings.name(a))) for a in mine]
    false = [a for a, said, upheld in asked if len(said) == findings.DEFENDERS and not upheld]
    kept = [a for a in false if a['status'] == CONTRADICTION]
    examples = len(pages or (law.read() if r == 'script' else law.clean(r)))
    return {'examples': examples, 'accusations': len(mine), 'contradictions': sum(a['status'] == CONTRADICTION for a in mine),
            'called_false_by_the_defenders': len(false), 'of_these_stopped_by_the_judge': len(false) - len(kept),
            'false_alarms_per_1000_examples': round(1000 * len(kept) / examples, 1),
            'mistakes': sum(r in f['readers'] for f in ok), 'mistakes_nobody_else_found': sum(f['readers'] == [r] for f in ok)}


def sting_facts(law, r, showable):
    """What a reader found of the mistakes that were hidden in its pages, and the script on the same pages."""
    own = {i for i in law.stings(r, 'slip') if (r, i) in showable}
    return {'runs': len(law.runs[r]), 'slips': part(*law.found(r)), 'slips_that_can_be_shown': part(*law.found(r, among=own)),
            'script_on_the_same_slips': part(*law.script_found(r)), 'script_on_slips_that_can_be_shown': part(*law.script_found(r, among=own)),
            'old_government_mistakes': law.found(r, 'government'), 'right_accusations_of_slips': law.right_accusations(r),
            'accusations_that_are_unreadable_or_use_numbers_not_in_the_text': sum(not v.calculation for i in law.clean(r) for v in law.verdicts[r][i])}


def defender_facts(law, opinions, vote):
    """What the defenders said, about the claims with a known answer and about the accusations of the real law."""
    heard = [(a, findings.upheld(vote, findings.name(a))) for a in law.accusations if len(vote[findings.name(a)]) == findings.DEFENDERS]
    false = [a for a, upheld in heard if not upheld]
    return {'runs': len(opinions), 'claims': sum(map(bool, vote.values())), 'gave_up_on_hidden_slips': findings.control(vote, lambda s: s in law.runs),
            'gave_up_on_false_claims': findings.control(vote, lambda s: s == 'false'), 'accusations_of_the_real_law': len(heard),
            'called_false': len(false), 'of_these_let_pass_by_the_judge': sum(a['status'] == CONTRADICTION for a in false),
            'upheld_but_thrown_out_by_the_judge': sum(a['status'] != CONTRADICTION for a, upheld in heard if upheld)}


def two_readers(law, ok):
    """Polya's proofreaders on the examples that both read as they stand in the law."""
    a, b = law.runs
    both = law.clean(a) & law.clean(b)
    by_a, by_b = ({k for k, f in enumerate(ok) if f['example'] in both and r in f['readers']} for r in (a, b))
    return {'examples': len(both), a: len(by_a), b: len(by_b), 'both': len(by_a & by_b), 'one_or_both': len(by_a | by_b),
            'estimate_of_all': round(score.estimate_of_all(len(by_a), len(by_b), len(by_a & by_b)))}


def facts(law, found, opinions, helpers):
    ok = [f for f in found if f['confirmed']]
    vote = findings.votes(opinions)
    showable = law.showable(helpers)
    ages = sorted(NOW - f['since'] for f in ok)
    old = sum(f['or_earlier'] for f in ok)
    out = {'examples': len(law.examples), 'examples_with_a_picture_that_nobody_saw': sum(bool(u.get('pictures')) for u in law.examples),
           'left_out': len(score.LEFT_OUT), 'read': len(law.read()),
           'mistakes': len(ok), 'examples_with_a_mistake': len({f['example'] for f in ok}), 'sections_with_a_mistake': len({f['sec'] for f in ok}),
           'all_three_defenders_gave_up': sum(f['votes'][0] == 3 for f in ok), 'calculation_is_printed_in_the_law': sum(f['written_out'] for f in ok),
           'age': {'median': ages[(len(ages) - 1) // 2], 'already_there_in_the_oldest_edition_online': old, 'came_in_later': len(ages) - old,
                   'once_printed_right': sum('right' in f['years'].values() for f in ok)},
           'readers': {r: sting_facts(law, r, showable) | reader_facts(law, r, ok, vote) for r in law.runs} | {'script': reader_facts(law, 'script', ok, vote)},
           'defenders': defender_facts(law, opinions, vote), 'lexifina': score.lexifina(law, ok)}
    for r in law.runs:
        same = reader_facts(law, 'script', ok, vote, law.clean(r))
        out['readers'][r]['script_false_alarms_per_1000_on_the_same_examples'] = same['false_alarms_per_1000_examples']
    if len(law.runs) == 2:
        out['two_readers'] = two_readers(law, ok)
    return json.loads(json.dumps(out))


def report():
    """python -m adds_up score"""
    law, old = score.Law(), score.load('findings.json')
    opinions, helpers = score.load('opinions.json.gz'), score.load('helpers.json.gz')
    now = findings.findings(law, findings.votes(opinions))
    f = facts(law, old, opinions, helpers)
    print(json.dumps(f, indent=1))
    without_ages = [{k: v for k, v in x.items() if k not in ('years', 'since', 'or_earlier')} for x in old]
    checks = {'the pages of the readers have the recorded SHA-256': not law.wrong_pages(),
              'the pages of the defenders have the recorded SHA-256': not findings.wrong_pages(law, opinions),
              'the pages of the helpers have the recorded SHA-256': not sting.wrong_told_pages(law.hidden, helpers),
              'the same findings as in data/findings.json': without_ages == json.loads(json.dumps(now)),
              'the same numbers as in data/facts.json': f == score.load('facts.json')}
    for text, good in checks.items():
        print('yes' if good else 'NO ', text)
    return 0 if all(checks.values()) else 1
