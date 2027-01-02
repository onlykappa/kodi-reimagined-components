"""One answer for every "is this Windows?" in the source, for the TV version (migration/tv/questions.json).

The shared and the wide files ask that for two different things: "is this the wide page?" (on a TV: yes) and "is this the Windows system?" (on a TV: no). Peer-to-peer is always no.
questions.json holds, per file, one letter for each question in the order of the file:

    P  the page, or how the wide version works: yes
    S  the system (a Windows call, a file lock, a clipboard, a program): no
    N  peer-to-peer: no

and a mark of the lines themselves. A question that is new, gone or changed stops the TV build and is named, so somebody decides it; it is never guessed.

    tv_questions.py            what is not decided
    tv_questions.py --accept   after the letters were written by hand: writes the marks anew. A file whose number of letters is wrong is refused.

Files below p2p/ that are not listed are N throughout."""
import hashlib
import json
from pathlib import Path
import re
import sys

import shared_files

ROOT = Path(__file__).resolve().parents[1]
TABLE = ROOT / 'migration/tv/questions.json'
NAME = r"(?:\b(?:os|_os_name|_os)|__import__\('os'\))\.name"
QUESTION = re.compile(NAME + r"\s*(?P<sign>==|!=)\s*'nt'|\b(?:_?xbmc)\.getCondVisibility\('System\.Platform\.Windows'\)|(?:\bp2p_switch|__import__\('p2p_switch'\))\.windows\(\)")
FOLDERS = ('migration/bundled-bootstrap', 'migration/import-overlays', 'migration/windows', 'migration/deck-picker')
PEERS = 'migration/bundled-bootstrap/p2p/'
SAYS = {'P': True, 'S': False, 'N': False}


class Undecided(ValueError):
    """A question nobody has answered for the TV."""


def asked(root=ROOT):
    """{file: [(line number, line)]} for every question, a line once for each question in it."""
    found = {}
    for folder in FOLDERS:
        for path in sorted((Path(root) / folder).rglob('*.py')):
            if '__pycache__' in path.parts or any(part.startswith(shared_files.FLAT) for part in path.parts):
                continue
            rows = [(number, line.strip()) for number, line in enumerate(path.read_text(encoding='utf-8').splitlines(), 1) for _ in QUESTION.finditer(line)]
            if rows:
                found[path.relative_to(root).as_posix()] = rows
    return found


def mark(rows):
    """Stands for the lines themselves, without where they are: code above may move them."""
    return hashlib.sha256('\n'.join(re.sub(r'\s+', ' ', line.split('#')[0]).strip() for _, line in rows).encode('utf-8')).hexdigest()[:10]


def load():
    return json.loads(TABLE.read_text(encoding='utf-8'))


def letters(name, rows, table):
    if name in table:
        return table[name][0]
    return 'N' * len(rows) if name.startswith(PEERS) else ''


def undecided(root=ROOT, table=None, marks=True):
    """['file:line: why'] for what the table does not answer."""
    table, found, out = load() if table is None else table, asked(root), []
    for name, rows in found.items():
        says = letters(name, rows, table)
        if len(says) != len(rows) or set(says) - set(SAYS):
            out.append('%s: %d questions, %d answers (lines %s)' % (name, len(rows), len(says), ', '.join(str(n) for n, _ in rows[:12])))
        elif marks and name in table and table[name][1:] != [mark(rows)]:
            out.append('%s: a question changed (lines %s)' % (name, ', '.join(str(n) for n, _ in rows[:12])))
    return out + ['%s: asks nothing any more' % name for name in sorted(set(table) - set(found))]


def answer(text, says):
    """The text with its questions answered, in order."""
    left = list(says)

    def one(match):
        if not left:
            raise Undecided('more questions than answers')
        yes = SAYS[left.pop(0)]
        return str(yes if match.group('sign') != '!=' else not yes)
    text = QUESTION.sub(one, text)
    if left:
        raise Undecided('more answers than questions')
    return text


def run(root):
    """Answers every question in the copy `root`. -> {letter: how many}. Undecided when the table does not fit."""
    table = load()
    wrong = undecided(root, table)
    if wrong:
        raise Undecided('"Is this Windows?" is not answered for the TV (how to: migration/tv/QUESTIONS.md): ' + '; '.join(wrong[:8]))
    count = dict.fromkeys(SAYS, 0)
    for name, rows in asked(root).items():
        path, says = Path(root) / name, letters(name, rows, table)
        path.write_text(answer(path.read_text(encoding='utf-8'), says), encoding='utf-8', newline='')
        for letter in says:
            count[letter] += 1
    return count


def write(table):
    TABLE.write_text('{\n' + ',\n'.join('  %s: %s' % (json.dumps(name), json.dumps(table[name])) for name in sorted(table)) + '\n}\n', encoding='utf-8', newline='\n')


if __name__ == '__main__':
    accept = '--accept' in sys.argv
    left = undecided(marks=not accept)
    if accept and not left:
        known, rows = load(), asked()
        write({name: [known[name][0], mark(rows[name])] for name in known})
    print('\n'.join(left) or 'Every question is answered.')
    sys.exit(bool(left))
