"""Every number of the README, computed again from the recordings in data/. No network, no AI."""
import gzip
import hashlib
import json
import math
import re
from collections import Counter, defaultdict
from functools import cached_property
from pathlib import Path

from . import judge, pattern, sting, tagger
from .judge import CONTRADICTION

DATA = Path(__file__).resolve().parent.parent / 'data'
READERS = {'haiku': 'Claude Haiku 5.5', 'sonnet': 'Claude Sonnet 5.6'}
POWER = 'the converter turned a power into a footnote mark, so the readers saw a wrong calculation'
LEFT_OUT = {'1.430(f)-1#6': POWER, '1.430(f)-1#11': POWER, '1.467-2#1': POWER, '25.7520-3#2': POWER,
            '1.263A-9#3': 'the tags gave away the old mistake that was put back here'}


def load(name):
    p = DATA / name
    return json.loads(gzip.decompress(p.read_bytes()) if p.suffix == '.gz' else p.read_bytes())


def interval(k, n, z=1.96):
    """95 percent interval of a share (Wilson)."""
    if not n:
        return 0.0, 1.0
    p = k / n
    middle = (p + z * z / 2 / n) / (1 + z * z / n)
    d = z * math.sqrt(p * (1 - p) / n + z * z / 4 / n / n) / (1 + z * z / n)
    return max(0, middle - d), min(1, middle + d)


def part(k, n):
    low, high = interval(k, n)
    return {'found': k, 'of': n, 'low': round(low, 3), 'high': round(high, 3)}


class Law:
    """The examples, the hidden mistakes, and what every reader answered."""

    def __init__(self):
        self.examples = load('examples.json.gz')
        self.text = {u['id']: u['text'] for u in self.examples}
        self.seen = set(load('seen_while_building.json'))
        self.hidden = sting.hide(self.examples, self.seen, load('government_errors.json'))
        self.order = sting.batches(self.examples)
        self.runs = {r: load(f'readings_{r}.json.gz') for r in READERS if (DATA / f'readings_{r}.json.gz').exists()}

    def read_text(self, reader, i):
        """What this reader saw: today's law, or the text with a hidden mistake."""
        return self.hidden[reader][i]['text'] if i in self.hidden[reader] else self.text[i]

    def pages(self):
        """[(reader, run, examples, texts)] of all finished runs."""
        for r, runs in self.runs.items():
            for run in runs:
                ids = self.order[run['batch']]
                yield r, run, ids, [self.read_text(r, i) for i in ids]

    def wrong_pages(self):
        """Runs whose page cannot be built again with the same SHA-256. Must be empty."""
        return [run['run'] for _, run, _, texts in self.pages()
                if hashlib.sha256(sting.page(texts).encode()).hexdigest() != run['page_sha256']]

    @cached_property
    def verdicts(self):
        """{reader: {example: [Verdict, ...]}}. An example that the answer skipped counts as read, without an accusation."""
        out = {r: {} for r in self.runs}
        for r, run, ids, texts in self.pages():
            got = judge.judge_answer({str(k): t for k, t in enumerate(texts, 1)}, run['answer'])
            out[r] |= {i: got.get(str(k), []) for k, i in enumerate(ids, 1) if i not in LEFT_OUT}
        return out

    def clean(self, reader):
        """Examples that this reader saw as they stand in the law."""
        return {i for run in self.runs[reader] for i in self.order[run['batch']]} - set(self.hidden[reader]) - set(LEFT_OUT)

    def read(self):
        """Examples that at least one reader saw as they stand in the law."""
        return set().union(*map(self.clean, self.runs))

    def stings(self, reader, kind):
        """{example: hidden mistake} on the pages that this reader finished."""
        return {i: x for i, x in self.hidden[reader].items() if x['kind'] == kind and i in self.verdicts[reader]}

    def found(self, reader, kind='slip', among=None):
        """[found, all] hidden mistakes. Found means: a contradiction that uses the changed number."""
        h = {i: x for i, x in self.stings(reader, kind).items() if among is None or i in among}
        return [sum(any(shows(self.verdicts[reader][i], t) for t in x.get('tags', [x['tag']])) for i, x in h.items()), len(h)]

    def script_found(self, reader, kind='slip', among=None):
        """The same hidden mistakes, looked for by the script without AI."""
        h = {i: x for i, x in self.stings(reader, kind).items() if among is None or i in among}
        return [sum(any(x['tag'] in calculation('|' + line) for _, _, line in pattern.accuse(x['text'])) for x in h.values()), len(h)]

    def showable(self, helpers):
        """Not every slip can be found: a changed number that nothing else in the example depends on contradicts nothing.
        {(reader, example)} of the slips for which a helper, an AI that was told which number was changed, brought a
        calculation that the judge accepts. What the readers found does not matter here, or it would flatter them."""
        out = set()
        for h in helpers:
            for k, line in sting.TOLD.findall(h['answer']):
                r, i = h['slips'][int(k) - 1].split('|')
                x = self.hidden[r][i]
                if shows([judge.judge(x['text'], line)], x['tag']):
                    out.add((r, i))
        return out

    def right_accusations(self, reader):
        """Accusations that name a hidden slip and the number that stood there before: what does the judge do with them?"""
        out = Counter()
        for i, x in self.stings(reader, 'slip').items():
            for v in self.verdicts[reader][i]:
                m = judge.LINE.match(v.line)
                if m and m[1] == x['tag'] and digits(m[2]) == digits(x['was']):
                    out[v.status] += 1
                    break
        return dict(sorted(out.items()))

    @cached_property
    def accusations(self):
        """All accusations of the unchanged law, one entry per example, accused number, calculation and verdict. The script accuses too."""
        every = [(r, i, v) for r in self.runs for i in sorted(self.clean(r)) for v in self.verdicts[r][i]]
        for i in sorted(self.read()):
            nums = {n.tag: n for n in tagger.find(self.text[i])}
            for result, tree, line in pattern.accuse(self.text[i]):
                every.append(('script', i, judge.judge(self.text[i], f'{result} -> {judge.gives(result, tree, nums)} | {line}')))
        out = {}
        for r, i, v in every:
            if v.calculation:  # else it is unreadable or uses numbers that are not in the text
                a = out.setdefault((i, v.tag, tuple(sorted(calculation(v.line))), v.status), {'example': i, **judge.as_dict(v), 'readers': []})
                a['readers'] = sorted({*a['readers'], r})
        return [out[k] for k in sorted(out)]


def digits(s):
    return re.sub(r'[^\d.]', '', s).rstrip('0').rstrip('.')


def calculation(line):
    """The numbers of a proof: 'n9 -> $4 | n9 = n3 - n4' -> {n3, n4, n9}."""
    return frozenset(re.findall(r'n\d+', line.split('|', 1)[1]))


def shows(verdicts, tag):
    return any(v.status == CONTRADICTION and tag in calculation(v.line) for v in verdicts)


def merge(accusations):
    """Accusations whose calculations share a number count as one mistake: one wrong number can spoil several calculations.
    Two numbers that were swapped can still count twice, if their calculations share nothing."""
    groups = []
    for a in accusations:
        near = [g for g in groups if any(a['example'] == b['example'] and calculation(a['line']) & calculation(b['line']) for b in g)]
        groups = [g for g in groups if g not in near] + [[b for g in near for b in g] + [a]]
    return sorted(groups, key=lambda g: (g[0]['example'], g[0]['line']))


def same_mistake(line, a):
    """Does the accused number of one stand in the calculation of the other?"""
    return line.split()[0] in calculation(a['line']) or a['tag'] in calculation(line)


def lexifina(law, ok):
    """The number faults of the public Lexifina list that lie in our examples and that the judge can show, and who found them alone."""
    book = load('lexifina_26.json')
    listed = [r for r in book['rows'] if r['example'] in law.text and r['example'] not in LEFT_OUT]
    rows = [(r['example'], r['line']) for r in listed if r['line'] and judge.judge(law.text[r['example']], r['line']).status == CONTRADICTION]
    mine = defaultdict(list)
    for a in law.accusations:
        if a['status'] == CONTRADICTION:
            mine[a['example']].append(a)

    def hits(who, among):
        return sum(any(who in a['readers'] and same_mistake(line, a) for a in mine[i]) for i, line in among)

    alone = {}
    for r in law.runs:
        among = [(i, line) for i, line in rows if i in law.clean(r)]
        alone[r] = {'found': hits(r, among), 'script': hits('script', among), 'of': len(among)}
    also = {(r['example'], r['printed']) for r in book['also']}
    known = sum((f['example'], f['printed']) in also or any(i == f['example'] and same_mistake(line, f) for i, line in rows) for f in ok)
    return {'number_faults_in_our_examples': len(listed), 'the_judge_can_show': len(rows),
            'found_alone_by': alone, 'confirmed_and_on_their_list': known, 'confirmed_and_not_on_their_list': len(ok) - known}


def estimate_of_all(a, b, both):
    """Polya's two proofreaders: one finds a mistakes, the other b, `both` are the same ones. Chapman's estimate of all, found or not."""
    return (a + 1) * (b + 1) / (both + 1) - 1
