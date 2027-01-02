"""Runs test files with a TMP of their own and names what they leave in it. Exit 1 when one leaves anything.

    python -B scripts/temp_leftovers.py test_link_history test_checks ...      (no name: the test files changed since --since)
    python -B scripts/temp_leftovers.py --since feature/one-base-1.6

A test that is red is named, but that alone is no fault here: this looks at the folders only. Its own folder is removed at the end."""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

import temp_room

ROOT = Path(__file__).resolve().parent.parent


def left_by(command, limit=300, kill_after=None, patience=10, family=False):
    """(what stays in a fresh TMP after this command, its exit code). `kill_after`: seconds until it is killed without a word; None as the code when it was stopped.
    `family`: everything it started is killed with it, as a time limit in Git Bash or taskkill /T does."""
    with tempfile.TemporaryDirectory(prefix='left-') as own:
        env = {k: v for k, v in os.environ.items() if k != temp_room.MARK}
        env.update(TMP=own, TEMP=own, TMPDIR=own, PYTHONDONTWRITEBYTECODE='1')
        process = subprocess.Popen(command, cwd=str(ROOT), env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            code = process.wait(kill_after or limit)
        except subprocess.TimeoutExpired:
            if family and os.name == 'nt':
                subprocess.run(['taskkill', '/T', '/F', '/PID', str(process.pid)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            process.kill()
            process.wait()
            code = None
        end = time.monotonic() + patience      # the keeper removes what was still open
        while os.listdir(own) and time.monotonic() < end:
            time.sleep(.1)
        left = sorted(os.listdir(own))
        for name in left:
            temp_room.remove(os.path.join(own, name), 2)
        return left, code


def changed(since):
    names = subprocess.run(['git', 'diff', '--name-only', since, '--', 'scripts/test_*.py'], cwd=str(ROOT), capture_output=True, text=True, check=True).stdout.split()
    return [Path(name).stem for name in names if (ROOT / name).is_file()]


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('tests', nargs='*')
    parser.add_argument('--since', default='feature/one-base-1.6')
    args = parser.parse_args()
    bad = 0
    for name in args.tests or changed(args.since):
        left, code = left_by([sys.executable, '-B', str(ROOT / 'scripts' / (Path(name).stem + '.py'))])
        bad += bool(left)
        print('%-45s %s%s' % (Path(name).stem, 'leaves %d: %s' % (len(left), ', '.join(left[:5])) if left else 'leaves nothing',
                              '' if code == 0 else ' (stopped)' if code is None else ' (the test itself is red)'), flush=True)
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
