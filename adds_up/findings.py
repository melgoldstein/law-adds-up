"""From accusations to findings: three fresh AI defenders for every accusation, then the age of every confirmed mistake.

The defenders are tested too. Among the real accusations they get, without a hint, hidden slips (they should give up)
and false claims about correct calculations (they should not)."""
import hashlib
import random
import re
from collections import defaultdict

from . import exact, history, judge, pattern, score, tagger
from .judge import CONTRADICTION

SAID = re.compile(r'(?m)^\W*C(\d+)\W+(wrong|fine)\b\W*(.*)$', re.I)
DEFENDERS = 3


def hidden_slips(law):
    """Right accusations of hidden slips."""
    out = []
    for r in law.runs:
        for i, x in law.stings(r, 'slip').items():
            v = next((v for v in law.verdicts[r][i] if v.status == CONTRADICTION and v.tag == x['tag']), None)
            if v:
                out.append(f'{r}|{i}|{v.line}')
    return out


def false_claims(law, rnd, n):
    """A calculation that the law writes out and that is right, but one of its numbers is replaced by the most similar
    other number of the same kind in the example. The judge sees a contradiction, and the result is not far off (at most
    three times as much or as little). But the claim is false: the law does not calculate that."""
    out = []
    accused = {a['example'] for a in law.accusations}
    for i in rnd.sample(sorted(law.read() - accused), len(law.read() - accused)):
        text = law.text[i]
        nums = {x.tag: x for x in tagger.find(text)}
        for result, tree, line in pattern.equations(text):
            tags = exact.tags(tree)
            old = rnd.choice(tags)
            others = [t for t, x in nums.items() if x.kind == nums[old].kind and x.value != nums[old].value and t not in tags + [result]]
            if len(tags) < 2 or not others or exact.harmless(result, tree, nums) != 'true':
                continue
            line = re.sub(rf'\b{old}\b', min(others, key=lambda t: abs(nums[t].value - nums[old].value)), line)
            claimed = judge.gives(*judge.split_equation(line), nums)
            claim = f'{result} -> {claimed} | {line}'
            if claimed and nums[result].value and judge.judge(text, claim).status == CONTRADICTION:
                if 1 / 3 < judge.read_number(claimed)[1] / nums[result].value < 3:
                    out.append(f'false|{i}|{claim}')
                    break
        if len(out) == n:
            break
    return out


def name(accusation):
    return f"law|{accusation['example']}|{accusation['line']}"


def claims(law, controls=40, seed=2026):
    """All accusations of the real law, thrown out by the judge or not, and the two kinds of controls."""
    rnd = random.Random(seed)
    slips = hidden_slips(law)
    return ([name(a) for a in law.accusations]
            + rnd.sample(slips, min(controls, len(slips))) + false_claims(law, rnd, controls))


def look(law, claim):
    """(text that the defender reads, verdict) of a claim 'law|example|line', 'false|example|line' or 'reader|example|line'."""
    source, i, line = claim.split('|', 2)
    text = law.hidden[source][i]['text'] if source in law.hidden else law.text[i]
    return text, judge.judge(text, line)


def rounds(law, names, most=10, size=45_000, seed=2026):
    """All claims three times, each time shuffled and cut into batches in another way, so that no two defenders see the
    same page. No page holds two claims about the same example."""
    out = []
    length = {c: len(look(law, c)[0]) for c in names}
    for r in range(DEFENDERS):
        todo, batches = list(names), []
        random.Random(seed + r).shuffle(todo)
        for c in todo:
            for b in batches[-4:]:
                fits = len(b) < most and sum(length[x] for x in b) + length[c] <= size
                if fits and c.split('|')[1] not in {x.split('|')[1] for x in b}:
                    b.append(c)
                    break
            else:
                batches.append([c])
        out += batches
    return out


def page(law, batch):
    """What a defender reads. The verdict of the judge is not mentioned."""
    out = []
    for k, c in enumerate(batch, 1):
        text, v = look(law, c)
        calculation = re.sub(r'[{}]', '', v.line.split('|', 1)[1]).strip()
        out.append(f'C{k}\n{tagger.tagged(text)}\nCLAIM C{k}: the number {{{v.tag}}}, printed as {v.printed}, is wrong. '
                   f'It should be {v.right}, because {calculation}\n(printed: {v.calculation})')
    return '\n\n==========\n\n'.join(out) + '\n'


def votes(opinions):
    """{claim: [(wrong?, sentence), ...]}: one vote per defender, the last word counts."""
    out = defaultdict(list)
    for o in opinions:
        said = {int(k): (word.lower() == 'wrong', why.strip(' |')) for k, word, why in SAID.findall(o['answer'])}
        for k, claim in enumerate(o['claims'], 1):
            if k in said:
                out[claim].append(said[k])
    return out


def upheld(vote, claim):
    """Did all three defenders answer, and did at least two of them give up?"""
    return len(vote[claim]) == DEFENDERS and sum(wrong for wrong, _ in vote[claim]) >= 2


def control(vote, of):
    """[gave up, asked] for the claims whose source passes `of`: hidden slips should be given up, false claims should not."""
    asked = [c for c in vote if of(c.split('|', 1)[0])]
    return [sum(upheld(vote, c) for c in asked), len(asked)]


def findings(law, vote):
    """One entry per mistake. Accusations about the same mistake are merged; the best supported one speaks for all, and
    only readers whose own accusation is a contradiction and is upheld are named."""
    out = []
    head = {u['id']: u for u in law.examples}

    def support(a):
        return sum(wrong for wrong, _ in vote[name(a)])

    for group in score.merge(law.accusations):
        good = [a for a in group if a['status'] == CONTRADICTION and upheld(vote, name(a))]
        best = max(good or group, key=lambda a: (a['status'] == CONTRADICTION, support(a), len(a['readers'])))
        u = head[best['example']]
        out.append({'written_out': False, 'gives': '', **best, 'sec': u['sec'], 'head': u['head'],
                    'readers': sorted({r for a in good or group for r in a['readers']}),
                    'votes': [support(best), len(vote[name(best)])],
                    'said': next((why for wrong, why in vote[name(best)] if wrong), ''), 'confirmed': bool(good)})
    return out


def wrong_pages(law, opinions):
    """Defenders whose page cannot be built again with the same SHA-256. Must be empty."""
    return [o['run'] for o in opinions if hashlib.sha256(page(law, o['claims']).encode()).hexdigest() != o['page_sha256']]


def add_ages(law, found, folder):
    """Look up every confirmed mistake in the yearly editions of `folder` (missing ones are downloaded)."""
    todo = [f for f in found if f['confirmed']]
    where = [history.places(law.text[f['example']], score.calculation(f['line']), f['tag'], f['right']) for f in todo]
    wanted = {history.number(f['sec']) + t for f in todo for t in ('', 'T')}
    for f in todo:
        f['years'] = {}
    for year in history.YEARS:
        path = folder / f'CFR-{year}-title-26.zip'
        if not path.exists():
            history.download(year, folder)
        edition, complete = history.edition(path, wanted), history.is_complete(path)
        for f, (wrong, right) in zip(todo, where):
            f['years'][str(year)] = history.status(edition, f['sec'], wrong, right, complete)
    for f in todo:
        f['years']['2026'] = 'wrong'
        f['since'], f['or_earlier'] = history.since(f['years'])
