#!/usr/bin/env python3
"""The very first start of the app, many times, on a simulated iPhone: how often does it close by itself, and what was thrown?

    python3 scripts/ios_first_start.py <.ipa> <calm|busy|new> <folder> [starts] [minutes]

Run 53142450658: 1401 closed itself 3 s into its first start with "Exception caught on main loop. Exiting", and nothing else. Here each start has the phone's data wiped ("new": the app is taken
off and put on again), "busy" keeps every core of the Mac at work beside it. simulator/thrown.mm in the simulator's copy writes each exception where it is thrown. The package is used as it is, only
with the stand-ins for the searches (ios_simulator.add_helper). result.json has the numbers; for each start that closed there is a folder with what the app wrote."""
import json
import os
import re
import shutil
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

import ios_simulator as look

HERE = Path(__file__).resolve().parent / 'simulator'
WATCHED = 30
LOOP_OVER = 'Exception caught on main loop'
HOME = 'Loading skin file: Home.xml'
PLACE = re.compile(r'^\[THROWN\]   app (0x[0-9a-f]+)$', re.M)
BASE = re.compile(r'\| app at (0x[0-9a-f]+)$', re.M)


def build(work):
    """(the helper, the probe)"""
    made = []
    for name, more in (('thrown', ['-dynamiclib']), ('thrown_probe', [])):
        made.append(Path(work) / (name + ('.dylib' if more else '')))
        look.say('xcrun', '--sdk', 'iphonesimulator', 'clang++', '-std=c++17', '-arch', 'arm64', '-mios-simulator-version-min=16.0', '-O1', '-fobjc-arc', '-fobjc-arc-exceptions', *more,
                 '-framework', 'Foundation', HERE / (name + '.mm'), '-o', made[-1])
    return made


def proved(text):
    """Which of the probe's three kinds were seen with words and a stack. The one thrown inside Apple's library may come without its stack."""
    parts = re.findall(r'\[ENDED IT\] (.*?)\[ENDED IT\] over', text, re.S)
    words = ('probe: thrown here', 'stoi', "probe: Apple's kind")
    return [len(parts) > i and parts[i].count(word) >= (1 if i == 2 else 2) and '[THROWN]   ' in parts[i] for i, word in enumerate(words)]


def named(text, program):
    """The same text with the names of the app's own functions."""
    base, places = BASE.search(text), sorted(set(PLACE.findall(text)))
    if not base or not places:
        return text
    names = {}
    for at in range(0, len(places), 200):
        part = places[at:at + 200]
        names.update(zip(part, look.say('xcrun', 'atos', '-o', program, '-arch', 'arm64', '-l', base[1], *part, limit=300).splitlines()))
    return PLACE.sub(lambda one: '[THROWN]   app %s' % names.get(one[1], one[1]), text)


def thrown(text):
    """{kind, words and first place in the app: how often}"""
    found = Counter()
    for head, rest in re.findall(r'^\[THROWN\] T:\d+ (.*?) \| app at 0x[0-9a-f]+\n((?:\[THROWN\]   .*\n)*)', text, re.M):
        places = [line.split('app ', 1)[1] for line in rest.splitlines() if line.startswith('[THROWN]   app ')]
        found[re.sub(r'[0-9a-fA-F-]{20,}|/Users/\S+/', '…', head)[:240] + ' <- ' + ' <- '.join(place.split(' (in ')[0][:120] for place in places[:3])] += 1
    return found


def wipe(data):
    for folder in Path(data).iterdir():
        if folder.is_dir() and not folder.is_symlink():
            shutil.rmtree(folder, ignore_errors=True)
            folder.mkdir(exist_ok=True)
    for name in ('Library/Preferences', 'Library/Caches'):
        (Path(data) / name).mkdir(parents=True, exist_ok=True)


def runs(made):
    return look.NAME in look.say('xcrun', 'simctl', 'spawn', made, 'launchctl', 'list', fail=False)


def one(made, out, helper, program, step):
    """One start, watched for half a minute."""
    wrote = out / 'app-stderr.txt'
    for name in ('app-stderr.txt', 'app-stdout.txt'):
        (out / name).unlink(missing_ok=True)
    began = look.start(made, out, helper, step)
    closed = None
    while closed is None and time.monotonic() < began + WATCHED:
        time.sleep(1)
        if not runs(made):
            time.sleep(1)
            if not runs(made):
                closed = round(time.monotonic() - began, 1)
    text = wrote.read_text(encoding='utf-8', errors='replace') if wrote.is_file() else ''
    return {'closed after': closed, 'by the main loop': LOOP_OVER in text, 'Home loaded': HOME in text, 'watched': '[THROWN] watching, the main loop is known' in text}, text


def unnamed(app, data):
    """What the package's list of skin settings has and the file Kodi wrote at this start has not. None: a package without the list."""
    lists = list(Path(app).rglob('setting_names.json'))
    if not lists:
        return None
    names = json.loads(lists[0].read_text(encoding='utf-8'))
    files = list(Path(data).rglob('addon_data/skin.arctic.fuse.3/settings.xml'))
    if not files:
        return ['no settings file']
    there = {(one.get('type'), (one.get('id') or '').lower()) for one in ET.parse(files[0]).getroot().iter('setting')}
    return [name for kind, key in (('bool', 'bools'), ('string', 'texts')) for name in names[key] if (kind, name.lower()) not in there]


def go(ipa, how, out, work, result, most, minutes):
    begun = time.monotonic()
    def step(text):
        result['steps'].append('%4d s  %s' % (time.monotonic() - begun, text))
        print(result['steps'][-1], flush=True)
    helper, probe = build(work)
    app, programs = look.unpack(ipa, work)
    look.add_helper(app)
    look.sign(programs, work)
    program = app / 'Kodi'
    device, system = look.choose(json.loads(look.say('xcrun', 'simctl', 'list', '-j', limit=300)), 'iphone')
    result['device'] = '%s, %s' % (device['name'], system['name'])
    made = result['made'] = look.say('xcrun', 'simctl', 'create', 'first-' + how, device['identifier'], system['identifier'])
    look.say('xcrun', 'simctl', 'boot', made, limit=300)
    look.say('xcrun', 'simctl', 'bootstatus', made, '-b', limit=600)
    told = look.say('xcrun', 'simctl', 'spawn', made, probe, env={'SIMCTL_CHILD_DYLD_INSERT_LIBRARIES': str(helper)})
    (out / 'probe.txt').write_text(told, encoding='utf-8')
    result['helper sees'] = dict(zip(('thrown in the app', "thrown in Apple's library", "Apple's kind"), proved(told)))
    step('the helper sees: ' + json.dumps(result['helper sees']))
    if not result['helper sees']['thrown in the app']:
        raise RuntimeError('the helper does not see what the probe throws')
    look.say('xcrun', 'simctl', 'install', made, app, limit=600)
    step('installed')
    workers = [subprocess.Popen(['yes'], stdout=subprocess.DEVNULL) for _ in range(os.cpu_count() or 3)] if how == 'busy' else []
    every, failed = Counter(), 0
    try:
        for number in range(1, most + 1):
            if time.monotonic() - begun > minutes * 60:
                step('the time is over')
                break
            try:
                if number > 1 and how == 'new':
                    look.say('xcrun', 'simctl', 'uninstall', made, look.NAME)
                    look.say('xcrun', 'simctl', 'install', made, app, limit=600)
                elif number > 1:
                    wipe(look.say('xcrun', 'simctl', 'get_app_container', made, look.NAME, 'data'))
                found, text = one(made, out, helper, program, step)
            except Exception as error:
                failed += 1
                result['not started'].append('%d: %s: %s' % (number, type(error).__name__, str(error)[-300:]))
                step('start %d did not come about: %s' % (number, result['not started'][-1]))
                look.say('xcrun', 'simctl', 'terminate', made, look.NAME, fail=False)
                if failed == 3:
                    raise RuntimeError('three starts in a row did not come about')
                continue
            failed = 0
            try:
                text = named(text, program)
            except Exception as error:
                step('the names were not found: %s' % str(error)[-200:])
            every.update(thrown(text))
            found['start'] = number
            result['starts'].append(found)
            if found['closed after'] is not None:
                folder = out / ('closed-%02d' % number)
                folder.mkdir()
                (folder / 'app-stderr.txt').write_text(text, encoding='utf-8')
                for path in Path(look.say('xcrun', 'simctl', 'get_app_container', made, look.NAME, 'data')).rglob('kodi.log'):
                    shutil.copyfile(path, folder / path.name)
                end = re.search(r'\[ENDED IT\].*?\[ENDED IT\] over', text, re.S)
                found['ended by'] = end[0] if end else 'not told'
                print(found['ended by'], flush=True)
            else:
                (out / 'last-good-stderr.txt').write_text(text, encoding='utf-8')
                try:
                    found['settings not named'] = unnamed(app, look.say('xcrun', 'simctl', 'get_app_container', made, look.NAME, 'data'))
                except Exception as error:          # Kodi may write the file just then
                    found['settings not read'] = str(error)[-200:]
            look.say('xcrun', 'simctl', 'terminate', made, look.NAME, fail=False)
            time.sleep(1)
            step('start %d: %s, Home %s' % (number, 'CLOSED after %s s' % found['closed after'] if found['closed after'] is not None else 'stays open', 'loaded' if found['Home loaded'] else 'not loaded'))
    finally:
        for worker in workers:
            worker.kill()
        result['thrown in all starts'] = ['%d x %s' % (many, what) for what, many in every.most_common(60)]


def main(ipa, how, out, most=60, minutes=45):
    if how not in ('calm', 'busy', 'new'):
        raise SystemExit('calm, busy or new')
    out = Path(out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    work = out.parent / ('work-' + how)
    work.mkdir()
    result = {'look': 'first start, ' + how, 'steps': [], 'starts': [], 'not started': [], 'logs': [], 'wrong': []}
    began = time.time()
    try:
        go(ipa, how, out, work, result, int(most), float(minutes))
    except Exception as error:
        result['stopped'] = '%s: %s' % (type(error).__name__, error)
    try:
        look.keep(out, result, began)
    except Exception as error:
        result['steps'].append('not tidied: %s' % error)
    closed = [found for found in result['starts'] if found['closed after'] is not None]
    result['in numbers'] = '%d starts, %d closed by themselves (%d by an exception on the main loop)' % (len(result['starts']), len(closed), sum(found['by the main loop'] for found in closed))
    asked = [found['settings not named'] for found in result['starts'] if found.get('settings not named') is not None]
    missing = sorted({name for names in asked for name in names})
    result['settings'] = '%d of %d starts had every skin setting named' % (sum(not names for names in asked), len(asked))
    if missing:
        result['wrong'].append('skin settings the start page did not name: ' + ', '.join(missing[:20]))
    if closed:
        result['wrong'].append(result['in numbers'])
    if any(not found['watched'] for found in result['starts']):
        result['wrong'].append('the helper was not at work in every start')
    (out / 'result.json').write_text(json.dumps(result, indent=1, ensure_ascii=False), encoding='utf-8')
    lines = ['### First start, %s: %s' % (how, result['in numbers'])] + ['- **WRONG**: ' + text for text in result['wrong']] + (['- stopped: ' + result['stopped']] if 'stopped' in result else [])
    lines += ['```\n%s\n```' % found['ended by'] for found in closed[:3]]
    print('\n'.join(lines))
    if os.environ.get('GITHUB_STEP_SUMMARY'):
        with open(os.environ['GITHUB_STEP_SUMMARY'], 'a', encoding='utf-8') as handle:
            handle.write('\n'.join(lines) + '\n')
    return result


if __name__ == '__main__':
    main(*sys.argv[1:6])
