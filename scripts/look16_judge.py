"""The iPhone app with fewer files (1.6, steps 1 and 2) against the one before it, both looked at by ios_simulator.py. Red when the new one is worse.

    python3 scripts/look16_judge.py <folder> <build of 'after'> <build of 1.5>

<folder> holds before/look, after/look and update/look ('after' installed over the data of 1.5)."""
import json
import re
import statistics
import sys
from pathlib import Path

ENTERED, READY = re.compile(r'Kodi iOS startup: bootstrap entered \(imports ([\d.]+)s'), re.compile(r'Kodi iOS startup: complete \+([\d.]+)s')
OURS = re.compile(r'No module named|sitecustomize|zipimport|ZipImportError|bad magic number', re.I)
ENDS = re.compile(r'^\s*([\w.]*(?:Error|Exception|Exit|Interrupt|Timeout|timeout)\b.*)$')
NET = re.compile(r'timed? ?out|URLError|HTTPError|HTTP Error|Connection|RemoteDisconnected|SSL|getaddrinfo|Errno (?:8|49|50|51|54|60|61|65)\b', re.I)
SLOWER = {'imports': .3, 'ready': 1.0}


def plain(text):
    text = re.sub(r'^\S+ \S+ T:\d+\s+', '', text)
    return re.sub(r'[0-9A-Fa-f]{8}-[0-9A-Fa-f-]{27}|0x[0-9a-f]+|\d+', 'N', text).strip()


def faults(text):
    """{fault: the line as it stands}. A Traceback counts as the error it ends with."""
    found, lines = {}, text.splitlines()
    for number, line in enumerate(lines):
        if OURS.search(line):
            found.setdefault(plain(line), line.strip())
        if 'Traceback (most recent call last)' in line:
            last = next((ENDS.match(one)[1] for one in lines[number + 1:number + 80] if ENDS.match(one)), 'a Traceback without an end')
            found.setdefault(plain(last), last)
    return found


def read(folder):
    """-> what a look left: result, the log of the pages, the logs of the later starts."""
    look = Path(folder) / 'look'
    text = lambda path: path.read_text(encoding='utf-8', errors='replace') if path.is_file() else ''
    result = json.loads(text(look / 'result.json') or '{"stopped": "there is no result.json"}')
    return result, text(look / 'kodi.log'), [text(path) for path in sorted(look.glob('again-*-kodi.log'))], text(look / 'before-kodi.log')


def built(log, number):
    return re.search(r'"build": ?"%s"' % number, log) is not None


def times(logs):
    """The middle one of the later starts, or None when fewer than two were measured."""
    found = {'imports': [float(m[1]) for m in map(ENTERED.search, logs) if m], 'ready': [float(m[1]) for m in map(READY.search, logs) if m]}
    return {name: statistics.median(many) if len(many) > 1 else None for name, many in found.items()}


def kind(page):
    """Our own pages get their number from Kodi in the order they are opened (13000 and up): which one is chance (run 53232312899)."""
    number = page.get('window', {}).get('id') or 0
    return 'ours' if 13000 <= number < 13100 else number


def compare(name, new, old):
    """-> (wrong, notes) of one look beside the one before."""
    (result, log, _, _), (was, was_log, _, _) = new, old
    wrong, notes = [], []
    if 'stopped' in result:
        wrong.append('the look stopped: ' + result['stopped'])
    if not result.get('drawn'):
        wrong.append('nothing was drawn')
    first = result.get('pictures', [])
    if len(first) != 3 or not all(one['app runs'] for one in first):
        wrong.append('the app did not run in all three first pictures')
    wrong += [text for text in result.get('wrong', []) if text not in was.get('wrong', [])]
    now = {page['page']: page for page in result.get('pages', [])}
    for page in was.get('pages', []):
        here = now.get(page['page'])
        if 'failed' in page:
            notes.append('%s failed in "before" too' % page['page'])
        elif not here or 'failed' in here:
            wrong.append('%s: %s' % (page['page'], here['failed'] if here else 'not opened'))
        elif kind(here) != kind(page):
            wrong.append('%s: another window is open, %s and not %s' % (page['page'], here.get('window'), page.get('window')))
        elif here['colours'] <= 8 < page['colours']:
            wrong.append('%s: the picture is empty' % page['page'])
        elif here['colours'] * 5 < page['colours']:
            wrong.append('%s: the picture is nearly empty or dark, %d colours and not %d' % (page['page'], here['colours'], page['colours']))
        elif page.get('in the row') and not here.get('in the row'):
            wrong.append('%s: the row is empty' % page['page'])
    if was.get('film', {}).get('plays') and not result.get('film', {}).get('plays'):
        wrong.append('the test film does not play')
    for what, line in ((ENTERED, 'bootstrap entered'), (READY, 'startup: complete')):
        if not what.search(log):
            wrong.append('the log has no line "%s"%s' % (line, ': the start file did not work' if what is ENTERED else ''))
    known = faults(was_log)
    for fault, line in faults(log).items():
        if fault not in known:
            (notes if NET.search(line) and not OURS.search(line) else wrong).append('new in the log: ' + line[:300])
    return ['%s: %s' % (name, text) for text in wrong], ['%s: %s' % (name, text) for text in notes]


def judge(folder, build, older):
    looks = {name: read(Path(folder) / name) for name in ('before', 'after', 'update')}
    before = looks['before']
    wrong, notes = [], []
    if 'stopped' in before[0] or not before[0].get('pages') or not READY.search(before[1]):
        wrong.append('before: it did not run to its end, so nothing can be compared: %s' % before[0].get('stopped', 'no pages or no finished start'))
    for name in ('after', 'update'):
        more = compare(name, looks[name], before)
        wrong += more[0]
        notes += more[1]
        if not built(looks[name][1], build):
            wrong.append('%s: the log is not of build %s' % (name, build))
    if not built(looks['update'][3], older):
        wrong.append('update: 1.5 (build %s) was not started first' % older)
    old, new = times(before[2]), times(looks['after'][2])
    for what, limit in SLOWER.items():
        if old[what] is None or new[what] is None:
            wrong.append('the later starts were not measured: %s' % what)
            continue
        text = '%s: %.2f s before, %.2f s after (middle of the later starts)' % (what, old[what], new[what])
        (wrong if new[what] - old[what] > limit else notes).append(text)
    for number, log in enumerate(looks['after'][2], 1):
        wrong += ['after, start %d: new in the log: %s' % (number, line[:300]) for fault, line in faults(log).items() if OURS.search(line) and fault not in faults(before[1])]
    return wrong, notes


if __name__ == '__main__':
    bad, good = judge(*sys.argv[1:4])
    for one in good:
        print('note: ' + one)
    for one in bad:
        print('::error::' + one)
    print('RED, %d' % len(bad) if bad else 'PASSED: the app with fewer files does what the one before did')
    sys.exit(1 if bad else 0)
