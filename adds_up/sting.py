"""What does an AI proofreader miss? Hide known mistakes in the text it reads, as airport scanners show pictures of guns.

Two kinds of known mistakes: typing slips made by a fixed random rule, and real mistakes that the government printed once
and corrected later. The reader is told nothing about them. Everything here is frozen: the pages that the readers saw are
built from it, and a test compares their SHA-256."""
import hashlib
import random
import re

from . import tagger

BATCH = 40_000  # characters that one run reads
TOLD = re.compile(r'(?m)^\W*S(\d+)\b\W*(n\d+.*\|.*)$')


def slip(text, rnd):
    """One random number gets one typing slip: a digit changed, or two neighbours swapped. None if nothing can be changed."""
    candidates = [n for n in tagger.first_look(text)
                  if n.kind != 'word' and '/' not in n.text and len(re.sub(r'\D', '', n.text)) >= 2]
    if not candidates:
        return None
    n = rnd.choice(candidates)
    s = list(n.text)
    digits = [i for i, x in enumerate(s) if x.isdigit()]
    swaps = [(a, b) for a, b in zip(digits, digits[1:]) if s[a] != s[b] and not (a == digits[0] and s[b] == '0')]
    if swaps and rnd.random() < .5:
        a, b = rnd.choice(swaps)
        s[a], s[b] = s[b], s[a]
    else:
        i = rnd.choice(digits)
        s[i] = rnd.choice([x for x in '0123456789' if x != s[i] and not (i == digits[0] and x == '0')])
    new = text[:n.start] + ''.join(s) + text[n.end:]
    if [x.tag for x in tagger.first_look(new)] != [x.tag for x in tagger.first_look(text)]:
        return None
    return new, {'tag': n.tag, 'was': n.text, 'now': ''.join(s)}


def put_back(text, was, now, near=''):
    """Put a mistake that the government corrected back into today's text. `near` tells which of several equal numbers it was."""
    at = text.find(near) if near else 0
    i = text.find(was, at)
    if at < 0 or i < 0:
        return None
    new = text[:i] + now + text[i + len(was):]
    tags = [n.tag for n in tagger.first_look(new) if n.start < i + len(now) and i < n.end]
    return (new, {'tag': tags[0], 'tags': tags, 'was': was, 'now': now}) if tags else None  # "$45 (60 × .75)" had two wrong numbers


def hide(examples, seen, corrected, readers=('haiku', 'sonnet'), each=300, seed=2026):
    """{reader: {example: {kind, tag, was, now, text}}}: other examples for every reader, none that was used while building."""
    by = {u['id']: u['text'] for u in examples}
    taken = set(seen) | {g['example'] for g in corrected}
    free = [u['id'] for u in examples if u['id'] not in taken]
    rnd = random.Random(seed)
    rnd.shuffle(free)
    todo = iter(free)
    out = {}
    for reader in readers:
        out[reader] = h = {}
        while len(h) < each:
            i = next(todo)
            s = slip(by[i], rnd)
            if s:
                h[i] = {'kind': 'slip', **s[1], 'text': s[0]}
        for g in corrected:
            text, what = put_back(by[g['example']], g['was'], g['now'], g['near'])
            h[g['example']] = {'kind': 'government', **what, 'text': text}
    return out


def batches(examples, seed=2026):
    """Neighbours stay together, because Example 2 often changes one fact of Example 1. The order of the batches is random,
    so that every beginning of the list is a fair sample of the whole law."""
    out, size = [], 0
    for u in examples:
        if not out or size + len(u['text']) > BATCH:
            out.append([])
            size = 0
        out[-1].append(u['id'])
        size += len(u['text'])
    random.Random(seed).shuffle(out)
    return out


def page(texts):
    """What the reader gets: #A1, #A2, ... with tagged numbers."""
    return '\n\n'.join(f'#A{k}\n{tagger.tagged(t)}' for k, t in enumerate(texts, 1)) + '\n'


def told_page(hidden, slips):
    """What a helper reads who is told the hidden slips: can they be shown at all? `slips` = ['haiku|1.1-1#2', ...]"""
    out = []
    for k, name in enumerate(slips, 1):
        reader, i = name.split('|')
        x = hidden[reader][i]
        out.append(f"S{k}\n{tagger.tagged(x['text'])}\nCHANGED S{k}: the number {{{x['tag']}}}, now printed as {x['now']}, was {x['was']} before.")
    return '\n\n==========\n\n'.join(out) + '\n'


def wrong_told_pages(hidden, helpers):
    return [h['run'] for h in helpers if hashlib.sha256(told_page(hidden, h['slips']).encode()).hexdigest() != h['page_sha256']]
