"""Commands:
  python -m adds_up                     build the page from the recorded data and open it (a few seconds, no network)
  python -m adds_up score               compute every number of the README again from the recordings (about a minute)
  python -m adds_up check FILE          look for contradictions in your own text without AI
  python -m adds_up ask FILE            print the question with your tagged text: paste it into any AI chat
  python -m adds_up judge FILE ANSWER   let the exact program judge the answer that the AI gave (a text file)
  python -m adds_up ages FOLDER         download the 29 yearly editions (420 MB) and compute the age of every mistake again
  python -m adds_up download TITLE      fetch a title of the federal regulations and count its worked examples"""
import inspect
import json
import re
import sys
import webbrowser
from pathlib import Path

from . import ecfr, facts, findings, judge, page, pattern, score, tagger

HERE = Path(__file__).resolve().parent
NAMES = {**score.READERS, 'script': 'the script without AI'}


def read(path):
    """A text file as people have it: UTF-8, UTF-16 (PowerShell writes it), or an old Windows file."""
    raw = Path(path).read_bytes()
    try:
        text = raw.decode('utf-16' if raw[:2] in (b'\xff\xfe', b'\xfe\xff') else 'utf-8-sig')
    except UnicodeDecodeError:
        text = raw.decode('cp1252', 'replace')
    return text.replace('\r\n', '\n')


def noted():
    return page.add_notes(score.load('findings.json'), score.load('proofread.json'))


def show_page(out='law.html', *options):
    page.build(noted(), score.Law(), score.load('facts.json'), NAMES, out)
    print('written:', out)
    if '--quiet' not in options:
        webbrowser.open(Path(out).resolve().as_uri())


def draw_picture(out):
    page.picture([f for f in noted() if f['confirmed']], out)


def check(path):
    text = read(path)
    nums = {n.tag: n for n in tagger.find(text)}
    bad = pattern.accuse(text, more=True)
    print(f'{len(nums)} numbers, {len(pattern.equations(text, more=True))} written calculations, {len(bad)} contradictions')
    for result, tree, _ in bad:
        print(f'  {nums[result].text} is printed, but its calculation gives {judge.gives(result, tree, nums)}')


def ask(path):
    question = (HERE / 'question.txt').read_text(encoding='utf8').split('Work only in')[0]
    print(question + 'Answer with these lines only, or with "none".\n\n' + tagger.tagged(read(path)))


def judge_file(path, answer):
    text, accused, lost = read(path), 0, []
    nums = {n.tag: n for n in tagger.find(text)}
    for raw in read(answer).splitlines():
        line = judge.tidy(raw)
        if re.match(r'\{?n\d+\}? -> ', line):
            accused += 1
            v = judge.judge(text, line)
            shown = judge.substitute(line.split('|', 1)[1], nums, losses=True) if v.calculation else ''
            why = 'the calculation is right, as far as printed numbers may be rounded' if v.why == 'true' else v.why
            print(f'{v.status:20} {line}\n{"":20} {shown}   {"really " + v.gives if v.gives else why}')
        elif re.search(r'\w', line) and not re.fullmatch(r'(?:#?A\d+\W*)?(?:none)?', line, re.I) and not raw.strip().startswith('```'):
            lost.append(raw.strip())
    print(f'{accused} accusations read, {len(lost)} other lines not read' + ''.join(f'\n  {x[:100]}' for x in lost))


def ages(folder):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    old = score.load('findings.json')
    new = [{k: v for k, v in f.items() if k not in ('years', 'since', 'or_earlier')} for f in old]
    findings.add_ages(score.Law(), new, folder)
    same = json.loads(json.dumps(new)) == old
    print('the same ages as in data/findings.json' if same else 'DIFFERENT ages')
    return not same


def download(title):
    path = Path(f'title-{int(title)}.xml')
    if not path.exists():
        ecfr.download(int(title), path)
    e = ecfr.examples(path.read_text(encoding='utf8'))
    print(len(e), 'worked examples with at least three amounts;', sum(bool(pattern.accuse(u['text'])) for u in e),
          'of them hold a written calculation that the script without AI accuses')


COMMANDS = {'page': show_page, 'picture': draw_picture, 'score': facts.report, 'check': check, 'ask': ask, 'judge': judge_file,
            'ages': ages, 'download': download}


def main(args):
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf8')  # a Windows pipe would stop at the first minus sign
    command, *rest = args or ['page']
    if command not in COMMANDS:
        print(__doc__)
        return command not in ('help', '-h', '--help')
    try:
        inspect.signature(COMMANDS[command]).bind(*rest)
    except TypeError as e:
        print(f'{command}: {e}\n\n{__doc__}', file=sys.stderr)
        return 2
    try:
        return COMMANDS[command](*rest)
    except OSError as e:
        print(f'{command}: {e}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
