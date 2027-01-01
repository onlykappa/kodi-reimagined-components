"""The update from a public app, on the simulated iPhone or iPad (the Advisor, 2027-01-01): Version 1 as people have it is set up, the newer app goes over it, and the newer one is started TWICE.

    python3 scripts/ios_public_update_look.py <newer .ipa> <iphone|ipad> <folder for the pictures> <public .ipa> [<another public .ipa>]

ios_update_look.py looked once after the update and counted only the app's own word "turned". On an iPad updated from 1401 that word came while Kodi loaded the old skin's folder 1080i: the line for our
folder `tablet` is written into the skin's addon.xml only later in that start (run 53180929380). So here Kodi's own log says which folders it loaded at each turn.

First start: a turn as soon as Home is there, then Home, a film's page and Settings, then a second turn. Second start: the same pages, then the turn, and the pages sideways too.
Every turn to the side must load `tablet` first (Sir, 2027-01-01: 1.5 is repaired). Last, on an iPad, the subtitle menu (ios_subtitle_look.py).
Wrong is also: the welcome page again, something a person would miss (theirs: a setting of Kodi's, one of ours, the file beside our sign-ins, a favourite; the older app is started
once more before the update, and only what it has then can be lost), a file of ours that did not come, a page that does not open, a real site that was asked.

The second public package is taken only when the first cannot be set up here; the folder of the first try then stays beside the other. Like ios_simulator.py it always ends with 0."""
import json
from pathlib import Path
import re
import shutil
import sys
import time
import xml.etree.ElementTree as ET

import ios_simulator as look
import ios_subtitle_look as subtitles
import ios_update_look as update

SKIN = 'skin.arctic.fuse.3'
LIST = 'extras/tablet-files.json'               # skin_extras.py: what the package brings into a skin that is kept
LOADED = 'load skin from: '
FOLDER = re.compile(r'Loading custom window XMLs from skin path (.*)')
NAMES = ('home', 'film', 'settings')
PAGES = tuple(one for one in look.PAGES if one[0] in NAMES)
TABLET = 'tablet'
SAVER = 'screensaver.mode'                      # the setting that is changed before the update: no screen saver
OURS = 'copy_wifi_only'                         # a setting of our own service that is off by itself
BESIDE, MADE_UP = 'look-beside-sign-ins.txt', 'made up'
AGAIN = 'startup: portrait_files +'             # base/start/service.py, prepare_generated()
FAVOURITE = 'Look: a favourite from before'


def folders(text):
    """The skin's folders Kodi took at its last load of the skin, the first one before the others."""
    return [re.split(r'[\\/]', path.strip().rstrip('\\/'))[-1] for path in FOLDER.findall(text.rpartition(LOADED)[2])] if LOADED in text else []


def old_helper(app, add):
    """Version 1 has no hosted_sources.py yet; its torrent search gets the same stand-in. No film is opened in it."""
    every = look.SEARCHES
    look.SEARCHES = {name: text for name, text in every.items() if any(path.parent.name == 'lib' for path in app.rglob(name))}
    try:
        add(app)
    finally:
        look.SEARCHES = every


def no_saver():
    look.rpc('Settings.SetSettingValue', {'setting': SAVER, 'value': ''})


def save():
    """Kodi writes its settings when one of its own settings pages is left with Back (CGUIWindowSettingsCategory::OnBack), not when one is changed from outside (run 53188213409: the app was ended before, and the update got the blame)."""
    for page in ('interfacesettings', 'settings'):
        look.builtins('ActivateWindow(%s)' % page)
        time.sleep(4)
        look.rpc('Input.Back')
        time.sleep(4)
        look.builtins(*look.TOP)


def home(made):
    """The app's folder as it is now: with an app installed over another one the simulator gives it a new one (run 53192073433)."""
    return Path(look.say('xcrun', 'simctl', 'get_app_container', made, look.NAME, 'data'))


def service_folder(data):
    """Where the app keeps its own settings and, in files beside them, its sign-ins."""
    found = next(data.rglob('userdata/guisettings.xml'), None)
    if found is None:
        raise LookupError('no userdata/guisettings.xml below the app\'s folder (%s)' % ('which is there' if data.is_dir() else 'which is gone'))
    return found.parent / 'addon_data' / look.BOOT


def put(data):
    """While the app is not running: a setting of ours and a made-up file beside it. Never a made-up key: the app would send it to a real service."""
    folder = service_folder(data)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / 'settings.xml'
    root = ET.parse(path).getroot() if path.is_file() else ET.Element('settings', {'version': '2'})
    for old in root.findall("setting[@id='%s']" % OURS):
        root.remove(old)
    ET.SubElement(root, 'setting', {'id': OURS}).text = 'true'
    ET.ElementTree(root).write(path, encoding='utf-8')
    (folder / BESIDE).write_text(MADE_UP, encoding='utf-8')


def theirs(data):
    """What a person would miss, as the running app has it now."""
    beside, label = service_folder(data) / BESIDE, 'Addon.SettingStr(%s,%s)' % (look.BOOT, OURS)
    favourites = look.rpc('Favourites.GetFavourites', {}).get('favourites') or []
    return {"Kodi's own setting": look.rpc('Settings.GetSettingValue', {'setting': SAVER})['value'] == '',
            "our add-on's setting": look.rpc('XBMC.GetInfoLabels', {'labels': [label]})[label] == 'true',
            "the file beside our sign-ins": beside.is_file() and beside.read_text(encoding='utf-8') == MADE_UP,
            'the favourite': any(one.get('title') == FAVOURITE for one in favourites)}


class Update:
    def __init__(self, made, out, work, helper, words, picture, step, result, turn):
        self.had = {}
        self.made, self.out, self.work, self.helper, self.words = made, out, work, helper, words
        self.picture, self.step, self.result, self.wrong, self.turn = picture, step, result, result['wrong'], turn
        self.turns = result.setdefault('turns', {})

    def begin(self, name, seconds):
        look.start(self.made, self.out, self.helper, self.step)
        if not look.within(seconds, lambda: 'startup timeline: ' in self.words()):
            self.picture(name + '-not-ready')
            raise RuntimeError('%s: its start was not over after %d s' % (name, seconds))
        if not look.within(60, look.on_home):
            self.picture(name + '-not-home')
            self.wrong.append('%s: not Home but another page: %s' % (name, look.rpc('GUI.GetProperties', {'properties': ['currentwindow']})['currentwindow']))
            look.rpc('Input.Back')
            if not look.within(20, look.on_home):
                raise RuntimeError(name + ': Back does not lead to Home')
        time.sleep(5)

    def over(self, name):
        """The app ends, its log is put aside, so that the next start has one of its own."""
        look.leave_film()
        look.builtins(*look.TOP)
        time.sleep(3)
        look.say('xcrun', 'simctl', 'launch', self.made, 'com.apple.Preferences', fail=False)      # as a person does: to the background first
        time.sleep(8)
        look.say('xcrun', 'simctl', 'terminate', self.made, look.NAME, fail=False)
        time.sleep(3)
        for path in self.logs():
            shutil.move(str(path), str(self.out / ('kodi-%s.log' % name)))

    def logs(self):
        return list(home(self.made).rglob('kodi.log'))

    def pages(self, prefix, wanted=PAGES):
        for one in wanted:
            page = look.open_page(*one, self.picture, prefix)
            self.result['pages'].append(page)
            self.step(json.dumps(page, ensure_ascii=False))
            if 'failed' in page:
                self.wrong.append('%s: %s' % (page['page'], page['failed']))

    def turned(self, name, wide):
        """Turned, and which folders Kodi loaded for it. Nothing loaded anew is an empty list."""
        found = self.turns[name] = {'folders': []}
        direction = 'sideways' if wide else 'upright'
        try:
            look.leave_film()
            look.builtins(*look.TOP)
            time.sleep(4)
            said, loads = self.words().count(look.TURNED + direction), self.words().count(LOADED)
            found['turned by'] = self.turn(wide)
            found['the app says so'] = look.within(60, lambda: self.words().count(look.TURNED + direction) > said)
            look.within(30, lambda: self.words().count(LOADED) > loads)
            time.sleep(15)
            if self.words().count(LOADED) > loads:
                found['folders'] = folders(self.words())
        except Exception as error:
            found['failed'] = '%s: %s' % (type(error).__name__, error)
        if wide:
            self.picture(name)
        self.step('%s: %s' % (name, json.dumps(found, ensure_ascii=False)))
        return found['folders'][:1] == [TABLET]

    def files(self, packed, own):
        """The package's skin beside the one on the phone. Ours must all be there as they were built; of the rest it is only told."""
        ours = {path.relative_to(packed).as_posix() for path in (packed / TABLET).rglob('*') if path.is_file()}
        if (packed / LIST).is_file():
            ours |= set(json.loads((packed / LIST).read_text(encoding='utf-8')))
        other = update.left(packed, own, {'gone': [], 'changed': {}})[2]
        missing = [name for name in other if name in ours]
        self.result['update'] = {'our files in the package': len(ours), 'missing or other': missing, 'others that are not there': [name for name in other if name not in ours and not (own / name).exists()],
                                 'others that differ': len(other) - len(missing)}
        self.step('the phone\'s own skin: ' + json.dumps(self.result['update'], ensure_ascii=False)[:900])
        self.wrong += ['not there after the update: ' + name for name in missing[:10]]

    def before(self):
        """The older app once more: only what it has after a start of its own can be lost in the update (the Advisor, 2027-01-01)."""
        put(home(self.made))
        self.begin('older-again', 300)
        self.had = self.result['the older app had'] = theirs(home(self.made))
        self.step('the older app, started again, has: ' + json.dumps(self.had))
        self.wrong += ['not judged, the older app itself did not have it after a start: ' + name for name, there in self.had.items() if not there]
        self.over('older-again')

    def kept(self, name):
        now = theirs(home(self.made))
        self.result.setdefault('kept', {})[name] = now
        self.step('%s: kept: %s' % (name, json.dumps(now)))
        self.wrong += ['%s: lost in the update: %s' % (name, one) for one, there in self.had.items() if there and not now[one]]
        no_saver()      # for the pictures

    def sideways(self, name):
        if not self.turned(name, True):
            self.wrong.append('%s: the turn does not load %s: %s' % (name, TABLET, self.turns[name]))

    def first(self):
        self.begin('first', 420)
        again = self.result['the newer app did its whole set-up again'] = AGAIN in self.words()      # then it is upright until all is there, and a right turn proves nothing of the early line
        self.step('the newer app did its whole set-up again: %s' % ('yes' if again else 'no'))
        self.kept('first')
        if self.turn:
            self.sideways('first-sideways-at-once')
            self.turned('first-upright-again', False)
        self.pages('first-')
        if self.turn:
            self.sideways('first-sideways-later')
            self.turned('first-upright-at-the-end', False)

    def second(self):
        self.begin('second', 300)
        self.kept('second')
        self.pages('second-')
        if self.turn:
            self.sideways('second-sideways')
            self.pages('second-side-')
            self.turned('second-upright-again', False)


def tour(newer, out, work, device, helper, small, data, picture, step, result, turn=None, *_):
    made = result['made']
    words = lambda: ''.join(path.read_text(encoding='utf-8', errors='replace') for path in home(made).rglob('kodi.log'))
    if not look.within(600, lambda: any(data.rglob('%s/startup-ready.json' % look.BOOT))):
        picture('older-not-set-up')
        raise RuntimeError('the public app: the first set-up was not over after 10 minutes')
    if look.within(90, lambda: not look.on_home()):
        time.sleep(3)
        look.rpc('Input.Back')
    if not look.within(30, look.on_home):
        picture('older-not-home')
        raise RuntimeError('the public app: not on Home after its set-up')
    result['the public app ran'] = True
    look.within(180, lambda: 'copies made or refreshed' in words())
    no_saver()
    picture('older-home')
    look.rpc('Favourites.AddFavourite', {'title': FAVOURITE, 'type': 'window', 'window': 'videos', 'windowparameter': 'special://home/'})
    save()
    step('the public app is set up')
    dylib = Path(work).parent / ('work-' + device) / 'turn.dylib'
    one = Update(made, out, work, dylib if dylib.is_file() else None, words, picture, step, result, turn)
    one.over('older')
    one.before()

    app, programs = look.unpack(newer, work)
    helper(app)
    subtitles.english(app)
    look.sign(programs, work)
    look.say('xcrun', 'simctl', 'install', made, app, limit=300)
    step('the newer app is installed over it')
    try:
        one.first()
        own, packed = (next((path for path in folder.rglob('addons/' + SKIN) if path.is_dir()), None) for folder in (home(made), app))
        if not own or not packed:
            raise LookupError('the skin is not there: %s' % ' and '.join(name for name, path in (('on the phone', own), ('in the package', packed)) if not path))
        one.files(packed, own)
    except Exception as error:      # the second start is looked at all the same
        one.wrong.append('the first start: %s: %s' % (type(error).__name__, error))
        step(one.wrong[-1])
    look.within(20, lambda: look.leave_film() is None)
    one.over('first')
    one.second()
    if turn:
        menu = {'wrong': []}
        subtitles.tour(words, picture, small, menu, step)
        result['menu'] = menu.get('menu')
        result['wrong'] += ['the subtitle menu: ' + text for text in menu['wrong']]
    for path in sorted(out.glob('kodi-*.log')):      # ios_simulator.keep reads only the last one
        asked = look.ASKED.search(path.read_text(encoding='utf-8', errors='replace'))
        if asked:
            result['wrong'].append('a real site was asked (%s): %s' % (path.name, asked[0]))


def main(newer, device, out, *public):
    out = Path(out).resolve()
    work, of_look = out.parent / 'work-newer', out.parent / ('work-' + device)
    look.LOOKS = (30,)
    helper = look.add_helper

    def small(name):
        look.say('sips', '-s', 'format', 'bmp', '-Z', '590', out / ('%s-%s.png' % (device, name)), '--out', of_look / 'menu.bmp')
        return (of_look / 'menu.bmp').read_bytes()
    look.add_helper = lambda app: old_helper(app, helper)
    look.tour = lambda data, picture, step, result, *more: tour(newer, out, work, device, helper, small, data, picture, step, result, *more)
    failed = []
    for older in public:
        result = look.main(older, device, out, 'pages')
        result['public app'] = Path(older).name
        result['public apps that could not be set up here'] = list(failed)
        (out / 'result.json').write_text(json.dumps(result, indent=1), encoding='utf-8')
        if result.get('the public app ran') or older == public[-1]:
            return result
        failed.append('%s: %s' % (Path(older).name, result.get('stopped') or result['wrong']))
        print('This public app cannot be set up here, the next one is taken: ' + failed[-1])
        out.rename(out.with_name(out.name + '-' + Path(older).stem))
        for folder in (work, of_look):
            shutil.rmtree(folder, ignore_errors=True)


if __name__ == '__main__':
    main(*sys.argv[1:])
