"""How long has a mistake been law? Look for the same printed words in the official yearly editions since 1997.

An old edition counts as wrong only if ALL numbers of the calculation stand there in the same words. If only one of them
does, the mistake may have come in later, when somebody changed another number."""
import html
import re
import urllib.request
import zipfile

from . import tagger

YEARS = range(1997, 2026)
ZIP = 'https://www.govinfo.gov/bulkdata/CFR/{0}/title-26/CFR-{0}-title-26.zip'
SECTION = re.compile(r'(?s)<SECTION>(?:\s|<PRTPAGE[^>]*>)*<SECTNO>(.*?)</SECTNO>(.*?)</SECTION>')  # a page can end just before the number


def download(year, folder):
    urllib.request.urlretrieve(ZIP.format(year), folder / f'CFR-{year}-title-26.zip')


def plain(s):
    """Only letters, digits and decimal points stay, so that other line breaks, dashes or commas do not matter."""
    s = re.sub(r'(?s)<SU>.*?</SU>|<[GM]ID>.*?</[GM]ID>|\[note [^\]]*\]|<PRTPAGE[^>]*>|<!--.*?-->', ' ', s)
    s = html.unescape(re.sub(r'<[^>]+>', ' ', s)).lower().replace('per cent', 'percent').replace('%', ' percent')
    s = re.sub(r'(?<=\d),\s?(?=\d{3})', '', s)
    s = re.sub(r'(?<![\d.])0+(?=\.\d)', '', s)  # 0.75 = .75
    return re.sub(r'[^a-z0-9.]|\.(?!\d)', '', s)


def number(section):
    return re.sub(r'[^0-9A-Za-z.()\-]', '', re.sub('[–—−]', '-', section))


def is_complete(path):
    """Some old editions are not whole: volumes 3, 6 and 17 of 1997, 7 of 1999, and 10 and 12 of 2002 are not online, and
    the files of volumes 6, 14 and 16 of 1998 hold nothing but the list of form numbers, § 602.101."""
    with zipfile.ZipFile(path) as z:
        volumes = {int(re.search(r'vol(\d+)', name)[1]): z.read(name) for name in z.namelist() if re.search(r'vol\d+', name)}
    for xml in volumes.values():
        if {number(s) for s in re.findall(r'<SECTNO>(.*?)</SECTNO>', xml.decode('utf8', 'replace'))} == {'602.101'}:
            return False
    return set(volumes) == set(range(1, len(volumes) + 1))


def edition(path, wanted=None):
    """{section: plain text} of one yearly edition, for all sections or only for the wanted ones."""
    out = {}
    with zipfile.ZipFile(path) as z:
        for name in z.namelist():
            for section, body in SECTION.findall(z.read(name).decode('utf8', 'replace')):
                section = number(re.sub(r'<[^>]+>', '', section))
                if wanted is None or section in wanted:
                    out[section] = out.get(section, '') + plain(body)
    return out


def words_around(text, num, printed=None, before=28, after=14):
    """The number with a few letters on both sides, as `plain` text. `printed` replaces the number."""
    left = plain(text[max(0, num.start - 4 * before):num.start])
    end = num.start + len(num.text) if text.startswith(num.text, num.start) else num.end  # "88 cents": the tag stands behind 88
    right = plain(text[end:end + 4 * after])
    return left[-before:] + plain(printed or num.text) + right[:after]


def spellings(right, num):
    """Ways to print the right number: as the reader wrote it, rounded, and in the style of the wrong one ($20 million, .537)."""
    value, _, kind = tagger.value(tagger.NUMBER.search(right))
    out = {right}
    if num.kind == 'money':
        out |= {f'${float(value):.0f}', f'${float(value):.2f}'}
    decimals = len(re.sub(r'\D', '', num.text.partition('.')[2]))
    for v in (value, value / 100) if (num.kind, kind) == ('percent', 'plain') else (value,):
        if num.place:
            shown = f'{float(v / num.place) / 10**decimals:.{decimals}f}'
            out.add(re.sub(r'[\d,.]*\d', shown, num.text, count=1))
    return sorted(out)


def places(text, tags, accused, right):
    """What to look for in the old editions: (the words around every number of the calculation, the accused one first,
    and the accused place with every spelling of the right number)."""
    nums = {n.tag: n for n in tagger.find(text)}
    wrong = [words_around(text, nums[t]) for t in [accused] + sorted(set(tags) - {accused})]
    return wrong, [words_around(text, nums[accused], s) for s in spellings(right, nums[accused])]


def status(sections, section, wrong, right, complete=True):
    """What an old edition prints: the whole mistake, the right number, other words, or no such section."""
    t = sections.get(number(section)) or sections.get(number(section) + 'T')  # rules often start as a temporary section "T"
    if t is None:
        return 'no section' if complete else 'not online'
    if all(w in t for w in wrong):
        return 'wrong'
    return 'right' if wrong[0] not in t and any(w in t for w in right) else 'other words'


def since(years):
    """The first edition that prints the mistake, if no edition after it prints the right number. And: can it be older,
    because no earlier edition of this section is online?"""
    first = None
    for y in sorted(years, reverse=True):
        if years[y] == 'right':
            break
        if years[y] == 'wrong':
            first = y
    return int(first), all(s == 'not online' for y, s in years.items() if y < first)
