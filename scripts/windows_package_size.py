"""Prints what a Windows package weighs beside 1.5: MB unpacked and in the zip, and the folders that changed most.

    python -B scripts/windows_package_size.py <package.zip>                         (the table; also on the run's page on GitHub)
    python -B scripts/windows_package_size.py <package.zip> --keep "1.5, 02f14df5"  (makes this package the one to compare with)

The package to compare with is a list of its folders in migration/windows/package-size.json, so its zip is not needed. It only reports: no size stops a build.
One MB is 1,000,000 bytes. A folder is named to three levels, which shows each part of an add-on by itself."""
import argparse
from collections import defaultdict
import json
import os
from pathlib import Path
import sys
import zipfile

KEPT = Path(__file__).resolve().parent.parent / 'migration/windows/package-size.json'
LEVELS, ROWS = 3, 20


def weigh(package):
    """{folder: [bytes unpacked, bytes in the zip, files]}; the one folder around everything has no name."""
    with zipfile.ZipFile(package) as archive:
        files = [entry for entry in archive.infolist() if not entry.is_dir()]
    if not files:
        raise ValueError('The package is empty')
    paths = [entry.filename.split('/') for entry in files]
    around = len({path[0] for path in paths}) == 1 and all(len(path) > 1 for path in paths)
    folders = defaultdict(lambda: [0, 0, 0])
    for entry, path in zip(files, paths):
        row = folders['/'.join(path[around:-1][:LEVELS]) or '(beside the app)']
        row[0] += entry.file_size
        row[1] += entry.compress_size
        row[2] += 1
    return dict(folders)


def total(folders):
    return [sum(row[n] for row in folders.values()) for n in range(3)]


def table(old, new, name):
    mb = lambda size: '%.1f' % (size / 1e6)
    more = lambda size: '%+.1f' % (size / 1e6)
    was, now = total(old), total(new)
    lines = ['| | %s | This package | Difference |' % name, '|---|---:|---:|---:|']
    for n, label in enumerate(('MB unpacked', 'MB in the zip')):
        lines.append('| %s | %s | %s | %s |' % (label, mb(was[n]), mb(now[n]), more(now[n] - was[n])))
    lines += ['| Files | %d | %d | %+d |' % (was[2], now[2], now[2] - was[2]), '', '| Folder | MB unpacked before | now | Difference | Difference in the zip |', '|---|---:|---:|---:|---:|']
    none = [0, 0, 0]
    change = {folder: [new.get(folder, none)[n] - old.get(folder, none)[n] for n in range(3)] for folder in set(old) | set(new)}
    first = sorted((f for f in change if any(change[f][:2])), key=lambda f: (-max(abs(change[f][0]), abs(change[f][1])), f))
    for folder in first[:ROWS]:
        lines.append('| %s | %s | %s | %s | %s |' % (folder, mb(old.get(folder, none)[0]), mb(new.get(folder, none)[0]), more(change[folder][0]), more(change[folder][1])))
    rest = first[ROWS:]
    if rest:
        lines.append('| %d more folders | | | %s | %s |' % (len(rest), more(sum(change[f][0] for f in rest)), more(sum(change[f][1] for f in rest))))
    return '\n'.join(lines)


def report(package):
    """The table for this package, printed, and on the run's page on GitHub."""
    kept = json.loads(KEPT.read_text(encoding='utf-8'))
    text = table(kept['folders'], weigh(package), kept['name'])
    print(text)
    if os.environ.get('GITHUB_STEP_SUMMARY'):
        with open(os.environ['GITHUB_STEP_SUMMARY'], 'a', encoding='utf-8') as page:
            page.write('## Size beside %s\n\n%s\n' % (kept['name'], text))
    return text


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('package', type=Path)
    parser.add_argument('--keep', metavar='NAME')
    args = parser.parse_args()
    if args.keep:
        new = weigh(args.package)
        rows = ',\n'.join('  %s: %s' % (json.dumps(folder), json.dumps(row)) for folder, row in sorted(new.items()))
        KEPT.write_text('{"name": %s, "folders": {\n%s\n}}\n' % (json.dumps(args.keep), rows), encoding='utf-8', newline='\n')
        print('kept: %s, %.1f MB unpacked, %.1f MB in the zip, %d files' % ((args.keep,) + tuple(n / 1e6 for n in total(new)[:2]) + (total(new)[2],)))
        return 0
    report(args.package)
    return 0


if __name__ == '__main__':
    sys.exit(main())
