"""Pictures of KodiGlassBar in Apple's simulator, without Kodi: the bar's own source, built for the simulator, in a tiny app (host.m). Runs on a Mac with an Apple chip.

    python3 look.py <folder for the pictures>

It also asks the one thing that only Apple's system can answer: does kodi_look_system tell what the iPhone is set to, while the app keeps its own window dark or light?
Ends with 1 when something is wrong; the pictures themselves are for a person to judge."""
import json, plistlib, re, subprocess, sys, tempfile, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / 'build-glassbar.sh'
NAME = 'org.kodi-ios.glassbar.look'
SIX, SEVEN = 'home,movies,sports,tv,library,search', 'home,movies,anime,sports,tv,library,search'
EIGHT = 'home,movies,anime,live,sports,tv,library,search'
COLOUR = {'fill': '8E44E0', 'word': 'FFFFFF'}
# name: (words for the host, the simulated iPhone is set to)
MAIN = [('1-today', {'tabs': SIX}, 'dark'),
        ('2-colour', dict(COLOUR, tabs=SIX, select=1), 'dark'),
        ('3-light', {'tabs': SIX, 'light': 1}, 'light'),
        ('4-seven-anime', {'tabs': SEVEN, 'select': 2}, 'dark'),
        ('5-light-colour', dict(COLOUR, tabs=SEVEN, select=2, light=1), 'light'),
        ('6-light-search', {'tabs': SIX, 'select': 5, 'light': 1, 'search': 1}, 'dark')]
SMALL = [('1-seven', {'tabs': SEVEN, 'select': 2}, 'dark'), ('2-eight', {'tabs': EIGHT, 'select': 2}, 'dark')]
OLDER = [MAIN[0], MAIN[1], MAIN[2]]
# folder: (devices, newest first; the newest or the oldest iOS of this Mac; pictures)
PHONES = {'iphone': (('iPhone 17', 'iPhone 16', 'iPhone'), True, MAIN), 'small-iphone': (('iPhone SE (3rd generation)',), True, SMALL),
          'older-ios': (('iPhone 16', 'iPhone 15', 'iPhone'), False, OLDER)}


def say(*command, limit=180, fail=True):
    done = subprocess.run([str(part) for part in command], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=limit)
    text = done.stdout.decode('utf-8', 'replace').strip()
    if fail and done.returncode:
        raise RuntimeError('%s: %s' % (' '.join(map(str, command[:4])), text[-1500:]))
    return text


def source():
    """The bar's Objective-C, out of its build script: there is one copy of it."""
    text = SOURCE.read_text(encoding='utf-8')
    return text[text.index("<<'OBJC'\n") + len("<<'OBJC'\n"):text.index('\nOBJC\n') + 1]


def build(work):
    app = work / 'Look.app'
    frame = app / 'Frameworks/KodiGlassBar.framework'
    frame.mkdir(parents=True)
    (work / 'KodiGlassBar.m').write_text(source(), encoding='utf-8')
    clang = ['xcrun', '--sdk', 'iphonesimulator', 'clang', '-arch', 'arm64', '-mios-simulator-version-min=14.0', '-fobjc-arc', '-O2', '-Wall', '-framework', 'UIKit',
             '-framework', 'Foundation', '-framework', 'QuartzCore', '-framework', 'CoreGraphics', '-framework', 'UserNotifications']
    print(say(*clang, '-dynamiclib', '-install_name', '@rpath/KodiGlassBar.framework/KodiGlassBar', work / 'KodiGlassBar.m', '-o', frame / 'KodiGlassBar'))
    print(say(*clang, HERE / 'host.m', '-o', app / 'Look'))
    both = {'CFBundleShortVersionString': '1.0', 'CFBundleVersion': '1', 'CFBundleSupportedPlatforms': ['iPhoneSimulator'], 'MinimumOSVersion': '14.0'}
    (frame / 'Info.plist').write_bytes(plistlib.dumps(dict(both, CFBundleExecutable='KodiGlassBar', CFBundleIdentifier=NAME + '.bar', CFBundleName='KodiGlassBar', CFBundlePackageType='FMWK')))
    # No UIUserInterfaceStyle, as in a package with the new bar (ios_portrait.free_the_look).
    (app / 'Info.plist').write_bytes(plistlib.dumps(dict(both, CFBundleExecutable='Look', CFBundleIdentifier=NAME, CFBundleName='Look', CFBundlePackageType='APPL', UILaunchScreen={},
                                                         UIDeviceFamily=[1], UISupportedInterfaceOrientations=['UIInterfaceOrientationPortrait'])))
    for part in (frame, app):
        say('codesign', '--force', '--sign', '-', part)
    return app


def choose(listed, names, newest):
    """(device, system) from `simctl list -j`."""
    systems = [one for one in listed['runtimes'] if one.get('isAvailable') and one['identifier'].split('.')[-1].startswith('iOS-')]
    for system in sorted(systems, key=lambda one: [int(part) for part in one['version'].split('.')], reverse=newest):
        knows = {one['identifier'] for one in system.get('supportedDeviceTypes', listed['devicetypes'])}
        for name in names:
            for one in listed['devicetypes']:
                if one['identifier'] in knows and (one['name'] == name or name == 'iPhone' and one['name'].startswith(name)):
                    return one, system
    raise RuntimeError('this Mac has no simulator for %s' % names[0])


def told(text):
    """(what the bar said the iPhone is set to, how its window looks): the last line of the host; None before there is one."""
    lines = re.findall(r'^system (\d) window (\d)$', text, re.M)
    return tuple({'0': 'unknown', '1': 'light', '2': 'dark'}[part] for part in lines[-1]) if lines else None


def one(made, out, name, words, phone, wrong):
    """One start, one picture, and the iPhone's setting turned over while the app is open."""
    said = out / (name + '.txt')
    say('xcrun', 'simctl', 'ui', made, 'appearance', phone)
    extra = [part for key, value in words.items() for part in ('-' + key, value)]
    say('xcrun', 'simctl', 'launch', '--terminate-running-process', '--stdout=%s' % said, '--stderr=%s' % (out / (name + '-errors.txt')), made, NAME, *extra)
    time.sleep(6)
    say('xcrun', 'simctl', 'io', made, 'screenshot', out / (name + '.png'))
    window, other = 'light' if words.get('light') else 'dark', 'light' if phone == 'dark' else 'dark'
    for setting in (phone, other):
        if setting == other:
            say('xcrun', 'simctl', 'ui', made, 'appearance', other)
            time.sleep(4)
        text = said.read_text(encoding='utf-8', errors='replace') if said.is_file() else ''
        answer = told(text)
        print('   iPhone set to %s: the bar says %s' % (setting, answer), flush=True)
        if answer != (setting, window):
            wrong.append('%s/%s: iPhone %s and window %s were right, the bar says %s' % (out.name, name, setting, window, answer))
    first = text.splitlines()[0] if text else 'nothing'
    print('   ' + first, flush=True)
    if 'owner 2 anime 1 tabs %d' % len(words['tabs'].split(',')) not in first:
        wrong.append('%s/%s: %s' % (out.name, name, first))
    if NAME not in say('xcrun', 'simctl', 'spawn', made, 'launchctl', 'list', fail=False):
        wrong.append('%s/%s: the app is closed' % (out.name, name))


def main(out):
    out, wrong = Path(out).resolve(), []
    with tempfile.TemporaryDirectory() as work:
        app = build(Path(work))
        listed, seen = json.loads(say('xcrun', 'simctl', 'list', '-j', limit=300)), set()
        for folder, (names, newest, pictures) in PHONES.items():
            made = None
            try:
                device, system = choose(listed, names, newest)
                if not newest and system['identifier'] in seen:
                    print('## %s: this Mac has one iOS only' % folder)
                    continue
                seen.add(system['identifier'])
                print('## %s: %s, %s' % (folder, device['name'], system['name']), flush=True)
                (out / folder).mkdir(parents=True)
                made = say('xcrun', 'simctl', 'create', 'bar-' + folder, device['identifier'], system['identifier'])
                say('xcrun', 'simctl', 'boot', made, limit=300)
                say('xcrun', 'simctl', 'bootstatus', made, '-b', limit=600)
                say('xcrun', 'simctl', 'install', made, app, limit=300)
                for name, words, phone in pictures:
                    print(' - ' + name, flush=True)
                    one(made, out / folder, name, words, phone, wrong)
            except Exception as error:
                wrong.append('%s: %s: %s' % (folder, type(error).__name__, error))
            finally:
                if made:
                    say('xcrun', 'simctl', 'shutdown', made, fail=False)
                    say('xcrun', 'simctl', 'delete', made, fail=False)
    print('\n'.join('WRONG: ' + text for text in wrong) or 'nothing wrong by the numbers; now look at the pictures')
    return 1 if wrong else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1]))
