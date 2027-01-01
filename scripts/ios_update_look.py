"""An update as a person gets it, on the simulated iPhone or iPad (the Advisor, 2027-01-01): the older app is installed and set up, the newer one goes over it, and the same pages are looked at again.

    python3 scripts/ios_update_look.py <older .ipa> <newer .ipa> <iphone|ipad> <folder for the pictures>

1.6 leaves parts out. A new install simply has not got them; a phone with 1.5 keeps its own copy of the skin, and addons/left_out.py clears that once, as the note left_out.txt in the package says. So after
the update the copy on the phone is compared with the note, and at the next start nothing may be cleared again. A package without such a note (1.5) clears nothing. On an iPad a package with pages for
it held sideways has to bring them into that copy too (base/skin_extras.py): every one must be there, and the iPad must turn. Like ios_simulator.py, whose start and end it uses, it always ends with 0. What happened
stands in result.json, and what is wrong under `wrong`."""
import hashlib
import json
from pathlib import Path
import shutil
import sys
import time

import ios_simulator as look

CLEARED = 'left out since this version: '      # left_out.py
PAGES = ('home', 'film', 'letters', 'letters-question', 'settings')


def left(packed, own, note):
    """(files still there that are gone from the package, files still as the older app had them, files of the package's skin that differ on the phone)."""
    sha = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
    sides = lambda name: [name] + (['portrait/' + name[len('1080i/'):]] if name.startswith('1080i/') else [])
    there = [side for name in note['gone'] for side in sides(name) if (own / side).exists()]
    old = [name for name, before in note['changed'].items() if (own / name).is_file() and sha(own / name) == before]
    other = [path.relative_to(packed).as_posix() for path in sorted(packed.rglob('*')) if path.is_file() and not ((own / path.relative_to(packed)).is_file() and sha(own / path.relative_to(packed)) == sha(path))]
    return there, old, other


def tour(newer, out, work, data, picture, step, result, turn=None, *_):
    made = result['made']
    folder = lambda: Path(look.say('xcrun', 'simctl', 'get_app_container', made, look.NAME, 'data'))
    words = lambda: ''.join(path.read_text(encoding='utf-8', errors='replace') for path in folder().rglob('kodi.log'))

    def pages(prefix):
        for one in look.PAGES:
            if one[0] in PAGES:
                result['pages'].append(look.open_page(*one, picture, prefix))
                step(json.dumps(result['pages'][-1], ensure_ascii=False))

    def over(name):
        """The app ends, its log is put aside, so that the next start has one of its own."""
        look.builtins(*look.TOP)
        time.sleep(3)
        look.say('xcrun', 'simctl', 'terminate', made, look.NAME, fail=False)
        time.sleep(3)
        for path in folder().rglob('kodi.log'):
            shutil.move(str(path), str(out / ('kodi-%s.log' % name)))

    def begin(name, seconds):
        look.start(made, out, None, step)
        if not look.within(seconds, lambda: 'startup timeline: ' in words() and look.on_home()):
            picture(name + '-not-ready')
            raise RuntimeError('%s: not on Home with its start over after %d s' % (name, seconds))
        time.sleep(10)

    if not look.within(600, lambda: any(data.rglob('%s/startup-ready.json' % look.BOOT))):
        raise RuntimeError('the older app: the first set-up was not over after 10 minutes')
    if look.within(90, lambda: not look.on_home()):
        time.sleep(3)
        look.rpc('Input.Back')
        look.within(20, look.on_home)
    look.within(300, lambda: 'copies made or refreshed' in words())
    look.rpc('Settings.SetSettingValue', {'setting': 'screensaver.mode', 'value': ''})
    step('the older app is set up')
    pages('older-')
    over('older')

    app, programs = look.unpack(newer, work)
    look.add_helper(app)
    look.sign(programs, work)
    look.say('xcrun', 'simctl', 'install', made, app, limit=300)
    step('the newer app is installed over it')
    begin('newer', 420)
    said = next((line.split(CLEARED)[1].strip() for line in words().splitlines() if CLEARED in line), '')
    step('cleared on the phone: ' + (said or 'NOTHING'))
    boot = next(path for path in app.rglob('addons/%s' % look.BOOT) if path.is_dir())
    listed = boot / 'left_out.txt'
    note = json.loads(listed.read_text(encoding='utf-8')) if listed.is_file() else {'gone': [], 'changed': {}}
    own = next(path for path in folder().rglob('addons/skin.arctic.fuse.3') if path.is_dir())
    there, old, other = left(boot.parent / own.name, own, note)
    result['update'] = {'cleared': said, 'still there': there, 'still the older ones': old, 'differ from the package': other, 'welcome or setting lost': look.rpc('Settings.GetSettingValue', {'setting': 'screensaver.mode'})['value'] != ''}
    step('the phone\'s own skin: ' + json.dumps(dict(result['update'], **{'differ from the package': '%d: %s' % (len(other), ', '.join(other[:12]))}), ensure_ascii=False))
    result['wrong'] += ['the update cleared nothing'] * (listed.is_file() and not said) + ['still there after the update: ' + name for name in there] + ['still the older one after the update: ' + name for name in old]
    result['wrong'] += ['a setting was lost in the update'] * result['update']['welcome or setting lost']
    side = ['tablet/' + path.relative_to(boot.parent / own.name / 'tablet').as_posix() for path in (boot.parent / own.name / 'tablet').rglob('*') if path.is_file()]
    if turn and side:
        missing = [name for name in side if name in other]
        result['update']['sideways pages'] = {'in the package': len(side), 'missing or other on the iPad': missing}
        result['wrong'] += ['not on the iPad after the update: ' + name for name in missing[:10]]
        before = words().count(look.TURNED + 'sideways')
        try:
            turned = turn(True)
            follows = look.within(60, lambda: words().count(look.TURNED + 'sideways') > before)
            time.sleep(15)
            picture('newer-sideways')
            step('sideways after the update: %d pages in the package, %d missing; turned by %s, the pages follow: %s' % (len(side), len(missing), turned, 'yes' if follows else 'NO'))
            result['wrong'] += ['after the update the pages do not follow the turn'] * (not follows)
            turn(False)
            time.sleep(15)
        except Exception as error:
            result['wrong'].append('the updated iPad was not turned: %s' % error)
    pages('newer-')
    over('newer')
    begin('second', 240)
    again = CLEARED in words()
    step('the second start after it clears: ' + ('AGAIN' if again else 'nothing'))
    result['wrong'] += ['the second start cleared again'] * again
    picture('second-home')
    result['wrong'] += ['%s: %s' % (page['page'], page.get('failed') or 'an empty list') for page in result['pages'] if 'failed' in page or page.get('in the row') == [0]]


def main(older, newer, device, out):
    out = Path(out).resolve()
    work = out.parent / 'work-newer'
    look.LOOKS = (30,)
    look.tour = lambda data, picture, step, result, *more: tour(newer, out, work, data, picture, step, result, *more)
    return look.main(older, device, out, 'pages')


if __name__ == '__main__':
    main(*sys.argv[1:5])
