"""A new install on a phone, for both phones: what Kodi's log and the screen say about the first start, red or green by itself. Times are told, never judged: an emulator is no phone.

    python3 scripts/first_start_look.py log <kodi.log> ...                          judges logs that were kept
    python3 scripts/first_start_look.py android <abi> <assets> <libkodi.so>         on the emulator android_rig.py uses, with its folder (ANDROID_RIG_HOME)
    python3 scripts/first_start_look.py iphone|ipad <the .ipa> <folder>             on a Mac, in Apple's simulator (ios_simulator.py)

Each installs the app new, three times at most, and goes the same way (`course`). The app's own files stay as they are; beside them lies a made-up add-on whose Play needs 7 s and then
shows a message: that is the slow card. No film's page is opened, so no site is asked. No account, no key. It ends with 1 when something is red."""
import contextlib
import json
from datetime import datetime
from pathlib import Path
import re
import shutil
import statistics
import sys
import time

STARTS = 3
LOADS = 3                   # the app's own skin, the phone's copy of it, and once more with the menus and pages in it
CHECKLIST = 'Kodi iOS startup: first-run checklist page'
LOADED = 'load skin from: '
BUILT = 'script.skinvariables - update_xml:'
ROWS = 'Kodi iOS startup: Home rows ready after'
SHIPPED = re.compile(r'\b(\d+) rows and heroes filled from the lists shipped in the app')
CLOSED = re.compile(r'Kodi iOS busy: closed busydialog\w* after (\d+) s')
STAMP = re.compile(r'^(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d\.\d{3}) ', re.M)

SLOW = 'plugin.video.kodi.look.slow'
LATE, SEEN_LATE = 7, 5      # seconds its Play needs; at least so many must have been seen, or the test has shown nothing
SLOW_FILES = {'addon.xml': """<addon id="%s" name="Look: a slow Play" version="1.0.0" provider-name="test"><requires><import addon="xbmc.python" version="3.0.1"/></requires>
<extension point="xbmc.python.pluginsource" library="default.py"><provides>video</provides></extension>
<extension point="xbmc.addon.metadata"><summary lang="en_GB">Test only. Never shipped.</summary><platform>all</platform></extension></addon>
""" % SLOW, 'default.py': """import sys
import xbmc
import xbmcgui
import xbmcplugin
if not xbmc.Monitor().waitForAbort(%d):
    xbmcgui.Window(10000).setProperty('Look.Card', '1')
    xbmcgui.Dialog().ok('Look', 'The late card')
xbmcplugin.setResolvedUrl(int(sys.argv[1]), False, xbmcgui.ListItem(offscreen=True))
""" % LATE}
PLAY = 'PlayMedia(plugin://%s/)' % SLOW
CIRCLE = 'Window.IsActive(busydialog) | Window.IsActive(busydialognocancel)'
CARD = 'Window.IsActive(okdialog) + !String.IsEmpty(Window(Home).Property(Look.Card))'
BOX = 'Window.IsActive(yesnodialog) | Window.IsActive(textviewer) | Window.IsActive(okdialog) + String.IsEmpty(Window(Home).Property(Look.Card))'
HAND_OVER = 1.0             # seconds with neither: the circle goes, the card comes. The old fault was 4 s and more
AFTER_HOME = 30             # seconds on Home: the old second build took up to 10 s, then the skin was loaded
BUILDING = 'KodiIOS.Activating'      # startup.LOCK: while it is set, Home asks for nothing


def listed(manifest):
    """Kodi's own list of add-ons with the slow Play in it, so that it is trusted without a question."""
    if manifest.count(b'</addons>') != 1:
        raise ValueError("Kodi's list of add-ons has a new form")
    return manifest.replace(b'</addons>', b'<addon>%s</addon></addons>' % SLOW.encode())


def judge_log(log):
    """(red, told) from Kodi's log of one first start, from its first line to the end of `course`."""
    red, told = [], {}
    lines = log.splitlines()
    at = lambda words: next((number for number, line in enumerate(lines) if words in line), None)
    when = lambda number: datetime.strptime(STAMP.match(lines[number])[1], '%Y-%m-%d %H:%M:%S.%f')
    first = next((number for number, line in enumerate(lines) if STAMP.match(line)), None)
    checklist = at(CHECKLIST)
    if first is None or checklist is None:
        return ['the test: the first start did not reach the checklist page'], told
    for name, number in (('seconds from opening to Home with its rows', at(ROWS)), ('seconds from opening to the checklist', checklist)):
        if number is not None:
            told[name] = round((when(number) - when(first)).total_seconds(), 1)
    told['the skin was loaded'] = loads = sum(LOADED in line for line in lines)
    told['loaded after the checklist'] = sum(LOADED in line for line in lines[checklist:])
    if loads != LOADS:
        red.append('the skin was loaded %d times, not %d' % (loads, LOADS))
    builds = [number for number, line in enumerate(lines) if BUILT in line]
    told['the rows were built'] = len(builds)
    late = [number for number in builds if number > checklist]
    if late:
        red.append("Home's rows were built again after the checklist, %d times" % len(late))
    if len(builds) == len(late):
        red.append("the test: the set-up's own build is not in the log")      # another name for it in a later version would make the line above green for ever
    filled = [int(one) for one in SHIPPED.findall('\n'.join(lines[:checklist]))]
    told['rows and heroes from the lists in the app'] = sum(filled)
    if not sum(filled):
        red.append('no row was filled from the lists shipped in the app before the checklist')
    return red, told


def judge_circle(looks):
    """(red, told) from [(seconds since Play, circle, card, box), ...]: once it is there, the circle stays until the card."""
    told = {}
    began = next((at for at, circle, _, _ in looks if circle), None)
    card = next((at for at, _, card, _ in looks if card), None)
    box = next((at for at, _, _, box in looks if box), None)
    if began is None:
        return ['the test: no circle came after Play'], told
    told['the circle came after'] = round(began, 1)
    if box is not None and (card is None or box < card):
        return ['a message came instead of the card, %.1f s after Play' % box], told
    gone = next((at for at, circle, there, _ in looks if at > began and not circle and not there and (card is None or at < card)), None)
    if card is None:
        return ['the card did not come' + (', and the circle went %.1f s after Play' % gone if gone is not None else '')], told
    told['the card came after'] = round(card, 1)
    if card - began < SEEN_LATE:
        return ['the test: the card was not late (%.1f s)' % (card - began)], told
    if gone is not None and card - gone > HAND_OVER:
        return ['the circle went %.1f s before the card' % (card - gone)], told
    return [], told


def slow_play(true, run, picture, wait=time.sleep, clock=time.monotonic):
    """Play, and what is on the screen five times a second until the card or a message is there."""
    run(PLAY)
    began, looks = clock(), []
    while clock() - began < 60:
        try:
            looks.append((clock() - began, true(CIRCLE), true(CARD), true(BOX)))
        except (OSError, RuntimeError):
            pass
        if looks and (looks[-1][2] or looks[-1][3]):
            break
        if len(looks) == 15:
            picture('circle')
        wait(.2)
    wait(2)
    picture('card')
    return looks


def course(rpc, run, log, picture, wait=time.sleep, clock=time.monotonic):
    """The way through one first start, from the running app on -> (red, told). rpc: Kodi's remote control; run: its built-in commands, none of them waited for; log: the whole log as text."""
    red, told = [], {}
    true = lambda condition: rpc('XBMC.GetInfoBooleans', {'booleans': [condition]})[condition]
    label = lambda name: rpc('XBMC.GetInfoLabels', {'labels': [name]})[name]
    window = lambda: rpc('GUI.GetProperties', {'properties': ['currentwindow']})['currentwindow']['id']

    def until(seconds, look, step=1.0):
        end = clock() + seconds
        while True:
            try:
                if look():
                    return True
            except (OSError, RuntimeError):      # Kodi starts, or ends a script, and answers nobody
                pass
            if clock() > end:
                return False
            wait(step)

    if not until(900, lambda: CHECKLIST in log(), 3):
        picture('no-checklist')
        return ['the first start did not reach the checklist page in 15 minutes'], told
    wait(12)
    picture('checklist')
    for _ in range(4):
        if until(3, lambda: window() == 10000):
            break
        rpc('Input.Back')
        wait(4)
    if not until(60, lambda: window() == 10000 and not label('Window(Home).Property(%s)' % BUILDING)):
        picture('not-home')
        return ['the test: Home is not free after the checklist'], told
    run('ActivateWindow(settings)')
    away = until(20, lambda: window() == 10004)
    wait(3)
    run('ActivateWindow(home)')
    if not away or not until(20, lambda: window() == 10000):
        return ['the test: Settings and back did not work'], told
    wait(AFTER_HOME)        # this is when Home built its rows a second time
    picture('home')
    if not until(5, lambda: window() == 10000):
        return ['something opened over Home by itself, see the picture'], told
    found, more = judge_circle(slow_play(true, run, picture, wait, clock))
    red += found
    told.update(more)
    text = log()
    if re.search(r'own: find site=(?!fixture\b)\S+|hosted: rows |Sports own: search: ', text):
        red.append('the test: a real site was asked')
    found, more = judge_log(text)
    red += found
    told.update(more)
    closed = CLOSED.findall(text)
    if closed:
        told['our guard closed a circle after'] = [int(one) for one in closed]
    return red, told


def together(runs):
    """The lines for a person, out of [(red, told), ...]: first what is wrong, then the middle of the times."""
    lines = ['start %d: RED, %s' % (number, text) for number, (red, _) in enumerate(runs, 1) for text in red] or ['all %d first starts are right' % len(runs)]
    for name in ('seconds from opening to Home with its rows', 'seconds from opening to the checklist', 'the card came after'):
        times = [told[name] for _, told in runs if name in told]
        if times:
            lines.append('%s: %s, the middle %.1f (told, not judged)' % (name, ', '.join('%.1f' % one for one in times), statistics.median(times)))
    return lines


def three(one, out):
    """One first start after the other -> the exit code. one(number): (red, told); what stops it is red too."""
    runs = []
    for number in range(1, STARTS + 1):
        try:
            runs.append(one(number))
        except Exception as error:      # noqa: BLE001 - the other starts still say something
            runs.append((['the test stopped: %s: %s' % (type(error).__name__, error)], {}))
        print('start %d: %s' % (number, json.dumps(runs[-1])), flush=True)
    lines = together(runs)
    (out / 'result.json').write_text(json.dumps({'passed': not any(red for red, _ in runs), 'lines': lines, 'starts': [{'red': red, 'told': told} for red, told in runs]}, indent=1), encoding='utf-8')
    print('\n'.join(lines))
    return int(any(red for red, _ in runs))


def android(abi, assets, library):
    import android_rig as rig
    out = rig.HOME / 'evidence'
    out.mkdir(parents=True, exist_ok=True)

    def files(files, _):      # in place of rig.quiet: that changes the app's code, and then the phone draws every ready-made picture itself
        new = {'assets/addons/%s/%s' % (SLOW, name): text.encode() for name, text in SLOW_FILES.items()}
        return {**files, **new, rig.MANIFEST: listed(files[rig.MANIFEST].read_bytes())}
    given, rig.quiet = rig.quiet, files
    try:
        apk = rig.portrait(abi, Path(assets), library)
    finally:
        rig.quiet = given
    result = {}
    rig.as_root()
    rig.adb('shell', 'settings', 'put', 'global', 'hide_error_dialogs', '1', check=False)
    rig.adb('shell', 'settings', 'put', 'secure', 'immersive_mode_confirmations', 'confirmed', check=False)
    if rig.PACKAGE in rig.adb('shell', 'pm', 'list', 'packages', rig.PACKAGE).decode():
        raise SystemExit('Kodi is already installed: use a clean emulator')
    rig.calm(result)

    def one(number):
        log = lambda: rig.adb('shell', 'cat', rig.LOWER + '/temp/kodi.log', check=False).decode('utf-8', 'replace')
        rig.adb('install', '--no-incremental', '-g', apk, timeout=600)
        rig.adb('shell', 'appops', 'set', rig.PACKAGE, 'MANAGE_EXTERNAL_STORAGE', 'allow', check=False)
        try:
            rig.no_boxes(result)
            rig.start(result, 'look %d' % number, 420)
            return course(rig.rpc, rig.builtins, log, lambda name: rig.shot(out, 'start-%d-%s.png' % (number, name)))
        finally:
            (out / ('kodi-%d.log' % number)).write_text(log(), encoding='utf-8')
            rig.adb('uninstall', rig.PACKAGE, timeout=300)
    try:
        return three(one, out)
    finally:
        (out / 'logcat.txt').write_bytes(rig.adb('logcat', '-b', 'all', '-d', check=False))


def iphone(wanted, ipa, out):
    import ios_simulator as sim
    out = Path(out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    work = out.parent / ('work-look-' + wanted)
    work.mkdir()
    step = lambda text: print(text, flush=True)
    app, programs = sim.unpack(ipa, work)
    sim.add_helper(app)
    folder = next(app.rglob('addons/%s/addon.xml' % sim.BOOT)).parents[1]
    (folder / SLOW).mkdir()
    for name, text in SLOW_FILES.items():
        (folder / SLOW / name).write_text(text, encoding='utf-8')
    manifest = folder.parent / 'system/addon-manifest.xml'
    manifest.write_bytes(listed(manifest.read_bytes()))
    sim.sign(programs, work)
    device, system = sim.choose(json.loads(sim.say('xcrun', 'simctl', 'list', '-j', limit=300)), wanted)
    made = sim.say('xcrun', 'simctl', 'create', 'first-start-' + wanted, device['identifier'], system['identifier'])
    step('%s, %s' % (device['name'], system['name']))

    def one(number):
        def log():
            data = Path(sim.say('xcrun', 'simctl', 'get_app_container', made, sim.NAME, 'data'))
            return next((path.read_text(encoding='utf-8', errors='replace') for path in data.rglob('kodi.log')), '')
        sim.say('xcrun', 'simctl', 'install', made, app, limit=300)
        try:
            sim.start(made, out, None, step)
            return course(sim.rpc, sim.builtins, log, lambda name: sim.say('xcrun', 'simctl', 'io', made, 'screenshot', out / ('start-%d-%s.png' % (number, name))))
        finally:
            with contextlib.suppress(Exception):
                (out / ('kodi-%d.log' % number)).write_text(log(), encoding='utf-8')
            sim.say('xcrun', 'simctl', 'terminate', made, sim.NAME, fail=False)
            sim.say('xcrun', 'simctl', 'uninstall', made, sim.NAME, limit=300)
    try:
        sim.say('xcrun', 'simctl', 'boot', made, limit=300)
        sim.say('xcrun', 'simctl', 'bootstatus', made, '-b', limit=600)
        return three(one, out)
    finally:
        sim.say('xcrun', 'simctl', 'shutdown', made, fail=False)
        sim.say('xcrun', 'simctl', 'delete', made, fail=False)
        shutil.rmtree(work, ignore_errors=True)


def main(what, *more):
    if what == 'android':
        return android(*more)
    if what in ('iphone', 'ipad'):
        return iphone(what, *more)
    if what != 'log' or not more:
        raise SystemExit(__doc__)
    runs = [judge_log(Path(name).read_text(encoding='utf-8', errors='replace')) for name in more]
    for name, (_, told) in zip(more, runs):
        print(name, json.dumps(told))
    print('\n'.join(together(runs)))
    return int(any(red for red, _ in runs))


if __name__ == '__main__':
    sys.exit(main(*(sys.argv[1:] or ['help'])))
