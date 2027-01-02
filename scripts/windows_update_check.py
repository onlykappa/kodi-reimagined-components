"""The finished Setup on a clean Windows, in the private builds repo: the update over the public 1.4 the way the app does it, the uninstall, and one zip for the HOME PC's tests.

    python -B scripts/windows_update_check.py update      1.4 installed and started, marks put in, this version's Setup over it, started twice, uninstalled
    python -B scripts/windows_update_check.py update-closed     the same, but Kodi has long been closed when Setup starts
    python -B scripts/windows_update_check.py update-old        only as far as Setup, with the public 1.4 itself laid over 1.4: was it always so?
    python -B scripts/windows_update_check.py race-0 (1, 2 ..)  only as far as Setup and unwatched, as in the red run: Kodi is told to close 0 (0.5, 1 ..) s after Setup began
    python -B scripts/windows_update_check.py held              the same as update, and another program holds a file of 1.4 for the first 12 s
    python -B scripts/windows_update_check.py held-for-ever     another program never lets go of it: 1.4 has to be whole, open again and with every mark
    python -B scripts/windows_update_check.py portable    a fresh install of this version, packed and laid beside the Setup in the same private release

Never on a PC somebody uses: Setup has one fixed app id, so it would take over the entry, the icons and the uninstaller of the installed app. It refuses to run outside GitHub's machines.
Started by .github/workflows/windows-update-check.yml. Nothing here goes to the public repo: the file has Google's values in it."""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
import sys
import threading
import time
import urllib.request
import xml.etree.ElementTree as ET
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import windows_package as pack                  # noqa: E402
import windows_private_release as release       # noqa: E402
from windows_initialize import ID               # noqa: E402
from windows_runtime_probe import rpc           # noqa: E402

OLD = {'build': 239, 'sha256': 'd132b777179d2739a4d88e0a911fbb7cd529991d010f378db3f47ea3c9a1530d',      # the public 1.4, as GitHub records it
       'url': 'https://github.com/onlykappa/Kodi-Reimagined/releases/download/windows-239/' + release.ASSET}
ZIP = 'Kodi-Reimagined-portable-for-testing.zip'
SHARED = 'service.kodi.ios.bootstrap'
UNINSTALL = r'Software\Microsoft\Windows\CurrentVersion\Uninstall\{8F3C2D5A-6B1E-4F7A-9C40-2E5B7A1D9C63}_is1'
RUN_ONCE = r'Software\Microsoft\Windows\CurrentVersion\RunOnce'
QUICK = 60                       # seconds a second start may take on GitHub's machine, which has no graphics card (the HOME PC: 10)
MARK = 'Check mark film'
LINK = 'c0ffee' * 4              # as link_history keeps a link: a digest, never the link
SIGN_IN = {'access': 'made-up-for-the-update-check', 'method': 'apikey', 'account': 'made-up'}
SILENT = ('/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART')


def sha256(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b''):
            digest.update(chunk)
    return digest.hexdigest()


def need(good, text):
    if not good:
        raise RuntimeError(text)


def read_json(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


# --- the two Setups -------------------------------------------------------------------------------------------------------------------------------------------

def old_setup(folder):
    target = Path(folder) / 'old' / release.ASSET
    target.parent.mkdir(parents=True)
    with urllib.request.urlopen(OLD['url'], timeout=120) as response, open(target, 'wb') as out:
        shutil.copyfileobj(response, out, 1 << 20)
    need(sha256(target) == OLD['sha256'], 'the public 1.4 is not the file it was')
    return target


def new_setup(folder, number, github=release.gh):
    """(Setup, the commit it was built from), out of the private release; checked against GitHub's own record and the result of the build."""
    release.private_only(release.REPOSITORY, github)
    tag = 'windows-%d' % number
    held = json.loads(github(['release', 'view', tag, '--repo', release.REPOSITORY, '--json', 'assets,isDraft,targetCommitish']))
    need(held.get('isDraft') is False, 'the release %s is still a draft' % tag)
    folder = Path(folder) / 'new'
    github(['release', 'download', tag, '--repo', release.REPOSITORY, '--dir', str(folder), '--pattern', release.ASSET, '--pattern', 'windows-package-result.json'])
    setup, result = folder / release.ASSET, read_json(folder / 'windows-package-result.json')
    recorded = [item.get('digest') for item in held['assets'] if item['name'] == release.ASSET]
    need(result.get('build') == number and recorded == ['sha256:' + sha256(setup)] == ['sha256:' + str(result.get('setup_sha256'))],
         'the Setup of %s is not the one its build made' % tag)
    return setup, held['targetCommitish']


# --- what a person has ---------------------------------------------------------------------------------------------------------------------------------------

def put_marks(userdata):
    """With Kodi closed: a favourite, a film in the library, a link-history line, a made-up sign-in, and the first-run sheet already seen. The changed setting was made in Kodi itself."""
    userdata = Path(userdata)
    shared = userdata / 'addon_data' / SHARED
    shared.mkdir(parents=True, exist_ok=True)
    path = userdata / 'favourites.xml'
    root = ET.parse(path).getroot() if path.is_file() else ET.Element('favourites')
    ET.SubElement(root, 'favourite', name=MARK).text = 'PlayMedia("C:\\made-up\\check-mark.mp4")'
    ET.ElementTree(root).write(path, encoding='utf-8', xml_declaration=True)

    found = sorted((userdata / 'Database').glob('MyVideos*.db'), key=lambda p: int(re.sub(r'\D', '', p.stem)))
    need(found, 'Kodi made no library')
    base = sqlite3.connect(str(found[-1]))
    with base:
        place = base.execute("INSERT INTO path (strPath) VALUES ('C:\\made-up\\')").lastrowid
        file = base.execute("INSERT INTO files (idPath, strFilename) VALUES (?, 'check-mark.mp4')", (place,)).lastrowid
        film = base.execute("INSERT INTO movie (idFile, c00, premiered) VALUES (?, ?, '2001-01-01')", (file, MARK)).lastrowid
        base.execute("INSERT INTO videoversion (idFile, idMedia, media_type, itemType, idType) VALUES (?, ?, 'movie', 0, 40400)", (file, film))
    base.close()

    path = shared / 'link-history.json'
    held = read_json(path) if path.is_file() else {'links': {}}
    held['links'][LINK] = [time.time(), time.time(), 1, ['check mark']]
    held['total'] = max(int(held.get('total') or 0), len(held['links']))
    path.write_text(json.dumps(held), encoding='utf-8')
    (shared / 'premiumize.token').write_text(json.dumps(SIGN_IN), encoding='utf-8')
    (shared / 'welcome.json').write_text(WELCOME, encoding='utf-8')


WELCOME = json.dumps({'version': 1, 'state': 'complete'})      # onboarding_state.record


def lost_marks(userdata):
    """What is no longer in the personal folder, read from the files."""
    userdata = Path(userdata)
    shared = userdata / 'addon_data' / SHARED

    def favourite():
        return any(one.get('name') == MARK for one in ET.parse(userdata / 'favourites.xml').getroot())

    def film():
        for path in (userdata / 'Database').glob('MyVideos*.db'):
            base = sqlite3.connect(str(path))
            try:
                if base.execute('SELECT count(*) FROM movie WHERE c00 = ?', (MARK,)).fetchone()[0] == 1:
                    return True
            finally:
                base.close()
        return False

    def setting():
        return [one.text for one in ET.parse(userdata / 'guisettings.xml').getroot().iter('setting') if one.get('id') == 'musicplayer.crossfade'] == ['7']
    lost = []
    for name, there in (('the favourite', favourite), ('the film in the library', film), ('the changed setting', setting),
                        ('the link history', lambda: 'check mark' in read_json(shared / 'link-history.json')['links'][LINK][3]),
                        ('the sign-in', lambda: read_json(shared / 'premiumize.token') == SIGN_IN)):
        try:
            if not there():
                lost.append(name)
        except Exception as error:      # noqa: BLE001
            lost.append('%s (%s)' % (name, type(error).__name__))
    return lost


def shown_marks():
    """The same as Kodi itself shows them."""
    films = rpc('VideoLibrary.GetMovies').get('movies') or []
    favourites = rpc('Favourites.GetFavourites').get('favourites') or []
    value = rpc('Settings.GetSettingValue', {'setting': 'musicplayer.crossfade'}).get('value')
    return {'film': any(one.get('label') == MARK for one in films), 'favourite': any(one.get('title') == MARK for one in favourites), 'setting': value == 7}


# --- the app ---------------------------------------------------------------------------------------------------------------------------------------------------

def programs(app):
    """{process id: name} of everything that runs out of the app's folder."""
    text = subprocess.run(['powershell.exe', '-NoProfile', '-Command', 'Get-CimInstance Win32_Process | Where-Object ExecutablePath | ForEach-Object { "$($_.ProcessId)|$($_.ExecutablePath)" }'],
                          capture_output=True, text=True, timeout=60, check=True).stdout
    return ours(text, app)


def ours(text, app):
    top, found = str(app).lower().rstrip('\\') + '\\', {}
    for line in text.splitlines():
        pid, _, path = line.strip().partition('|')
        if pid.isdigit() and path.lower().startswith(top):
            found[int(pid)] = path.rsplit('\\', 1)[-1].lower()
    return found


def until(what, test, seconds):
    end, last = time.monotonic() + seconds, None
    while time.monotonic() < end:
        try:
            value = test()
            if value:
                return value
        except Exception as error:      # noqa: BLE001
            last = type(error).__name__
        time.sleep(1)
    raise RuntimeError('%s: not within %d seconds%s' % (what, seconds, ' (%s)' % last if last else ''))


def log_text(app):
    return (Path(app) / 'portable_data/kodi.log').read_text(encoding='utf-8', errors='replace')


def python_errors(text):
    lines = text.splitlines()
    return [' / '.join(line.strip()[:200] for line in lines[at:at + 6]) for at, line in enumerate(lines) if 'Traceback (most recent call last)' in line or 'Error Type:' in line][:6]


def at_home(app, seconds):
    """Our set-up is through and Kodi's Home is the page on the screen. Returns the seconds it took."""
    began = time.monotonic()
    until('Kodi answers', lambda: rpc('Application.GetProperties', {'properties': ['version']}), seconds)
    until('our set-up', lambda: 'Kodi Windows initialization completed' in log_text(app), seconds)
    until('Home', lambda: rpc('GUI.GetProperties', {'properties': ['currentwindow']})['currentwindow'].get('id') == 10000, seconds)
    return round(time.monotonic() - began, 1)


def start(app):
    return subprocess.Popen([str(Path(app) / 'kodi.exe'), '-p'], cwd=str(app))


def close(app):
    """Kodi ends by itself and takes its helpers along."""
    try:
        rpc('Application.Quit')
    except OSError:
        pass      # it closed before it answered
    try:
        until('closing', lambda: not programs(app), 60)
    except RuntimeError:
        raise RuntimeError('still running a minute after closing: %s' % ', '.join(sorted(programs(app).values()))) from None


def installed(name):
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, UNINSTALL) as key:
        return winreg.QueryValueEx(key, name)[0]


def run_once():
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_ONCE) as key:
            return [winreg.EnumValue(key, n)[0] for n in range(winreg.QueryInfoKey(key)[1])]
    except OSError:
        return []


def app_command(app, setup):
    """The very line the installed app starts Setup with, from its own updater."""
    code = 'import json, sys; sys.path.insert(0, sys.argv[1]); import updater; print(json.dumps(updater.command(sys.argv[2])))'
    done = subprocess.run([sys.executable, '-B', '-c', code, str(Path(app) / 'addons' / ID), str(setup)], capture_output=True, text=True, timeout=60)
    need(done.returncode == 0, "the installed app's updater cannot be read: " + done.stderr.strip()[-300:])
    return json.loads(done.stdout.splitlines()[-1])


def after_an_ordinary_update(app):
    """1.4 cannot ask for the update that goes back, so nothing of it may lie here: no half-done folder, no copy of the setup, no word of a return, no start entry."""
    app = Path(app)
    return [name for name in ('.update', 'portable_data/setup-copies', 'portable_data/safe-update.result', 'portable_data/safe-update.log') if (app / name).exists()] + \
        ['start entry: ' + name for name in run_once() if 'kodi' in name.lower() or 'update' in name.lower()]


def no_answer_from(host):
    """The made-up sign-in is sent to nobody: on this machine the service's name leads nowhere."""
    with open(Path(os.environ['SystemRoot']) / 'System32/drivers/etc/hosts', 'a', encoding='ascii') as handle:
        handle.write('\n127.0.0.1 %s www.%s\n' % (host, host))


WATCH = """$ErrorActionPreference = 'SilentlyContinue'
while ($true) { $now = (Get-Date).ToUniversalTime().ToString('HH:mm:ss.f'); Get-CimInstance Win32_Process | Where-Object ExecutablePath | ForEach-Object { "$now|$($_.ProcessId)|$($_.ExecutablePath)" }; Start-Sleep -Milliseconds 200 }"""


def seen_running(text, app):
    """What ran out of the app's folder while Setup worked, and Setup itself: name, process, first and last seen."""
    found = {}
    for line in text.splitlines():
        now, _, rest = line.strip().partition('|')
        pid, _, path = rest.partition('|')
        if ours(rest, app) or 'kodi-reimagined-setup' in path.lower():
            found.setdefault((pid, path.rsplit('\\', 1)[-1]), [now, now])[1] = now
    return ['%s (%s) %s to %s' % (name, pid, *times) for (pid, name), times in found.items()]


def closing_words(app):
    """When the Kodi that Setup found open said that it stops, and its last line."""
    logs = [path for path in (app / 'portable_data/kodi.old.log', app / 'portable_data/kodi.log') if path.is_file()]
    texts = [path.read_text(encoding='utf-8', errors='replace').splitlines() for path in logs]
    return '; '.join(line[11:140] for lines in texts for line in lines if 'Stopping the application' in line or 'Kodi Windows quit' in line) or 'no word of closing'


TROUBLE = re.compile(r'fail|error|in use|abort|code \d|read-only|exception|retry|rolling back|RestartManager|shut(ting)? down|not enough', re.I)


def setup_words(text):
    """Of Setup's own log: the lines that speak of trouble, and the last sixty."""
    lines = [line.rstrip()[:260] for line in text.splitlines()]
    return ['-- lines about trouble'] + [line for line in lines if TROUBLE.search(line)][-40:] + ['-- the last lines'] + lines[-60:]


def program_files(app):
    """{file: SHA-256} of the installed version, without the person's folder and what Python writes beside its files."""
    app = Path(app)
    return {path.relative_to(app).as_posix(): sha256(path) for path in app.rglob('*')
            if path.is_file() and path.relative_to(app).parts[0] != 'portable_data' and '__pycache__' not in path.parts and path.suffix != '.pyc'}


def changed(before, after):
    return sorted(name for name in set(before) | set(after) if before.get(name) != after.get(name))


def run_setup(app, line, work, say, race=None, gives_up=False):
    """Starts Setup with this line while it is watched. Its own log is the only word added to the line. Not 0: everything it said is printed, and what state it left the app in."""
    log, seen = Path(work) / 'setup.log', Path(work) / 'running.txt'
    seen.write_bytes(b'')
    watcher = None
    if race is None:      # the watching itself makes the machine slower, and the one red run was without it
        with open(seen, 'wb') as out:
            watcher = subprocess.Popen(['powershell.exe', '-NoProfile', '-Command', WATCH], stdout=out)
        time.sleep(3)
    try:
        say('running before Setup: %s' % (', '.join(sorted(programs(app).values())) or 'nothing of the app'))
        say('free on the disk: %.1f GB' % (shutil.disk_usage(app).free / 1e9))
        print('the line: ' + ' '.join(line), flush=True)
        began, clock = time.monotonic(), time.time()
        setup = subprocess.Popen(line + ['/LOG=' + str(log)], close_fds=True, creationflags=0x00000008 | 0x00000200)
        time.sleep(race or 0)
        try:
            rpc('Application.Quit')
        except OSError:
            pass      # closed already, or Setup was quicker
        code = setup.wait(timeout=400)
    finally:
        if watcher:
            watcher.kill()
    say('Setup ran %.1f s and ended with %s' % (time.monotonic() - began, code))
    print('Setup began at %s UTC; Kodi: %s' % (time.strftime('%H:%M:%S', time.gmtime(clock)) + ('%.3f' % (clock % 1))[1:], closing_words(app)), flush=True)
    words = log.read_text(encoding='utf-8-sig', errors='replace') if log.is_file() else ''
    print('\n'.join(one.strip()[:230] for one in words.splitlines() if 'patience:' in one).encode('ascii', 'backslashreplace').decode('ascii'), flush=True)
    if gives_up:
        need(code != 0, 'Setup says it went well although a file was held')
        return
    if code:
        say('running right after it: %s' % (', '.join(sorted(programs(app).values())) or 'nothing of the app'))
        show = ['-- what ran meanwhile (UTC)'] + seen_running(seen.read_text(encoding='utf-8', errors='replace'), app)
        show += setup_words(log.read_text(encoding='utf-8-sig', errors='replace')) if log.is_file() else ['Setup wrote no log']
        print('\n'.join(show).encode('ascii', 'backslashreplace').decode('ascii'), flush=True)
        kept = app / 'addons' / ID / 'build.json'
        say('the app after that: kodi.exe %s, build.json %s' % ('there' if (app / 'kodi.exe').is_file() else 'GONE', read_json(kept)['build'] if kept.is_file() else 'GONE'))
        time.sleep(15)
        log.unlink(missing_ok=True)
        again = subprocess.run([one for one in line if 'relaunch' not in one] + ['/LOG=' + str(log)], timeout=400).returncode
        say('the same Setup once more, 15 s later: ended with %s' % again)
        if again and log.is_file():
            print('\n'.join(setup_words(log.read_text(encoding='utf-8-sig', errors='replace'))).encode('ascii', 'backslashreplace').decode('ascii'), flush=True)
    need(code == 0, 'Setup ended with %s' % code)


def check_update(work, say, way='update'):
    number = pack.BUILD
    old = old_setup(work)
    new, commit = new_setup(work, number)
    say('both Setups have the right SHA-256')
    no_answer_from('premiumize.me')
    subprocess.run([str(old), *SILENT], check=True, timeout=300)
    app = Path(installed('InstallLocation'))
    userdata = app / 'portable_data/userdata'
    need(read_json(app / 'addons' / ID / 'build.json')['build'] == OLD['build'], 'the installed 1.4 is not build 239')
    tree = ET.parse(userdata / 'guisettings.xml')
    for key, value in (('services.webserver', 'true'), ('services.webserverport', '18765'), ('services.webserverauthentication', 'false'), ('videoscreen.screenmode', 'WINDOW')):
        for one in [one for one in tree.getroot() if one.get('id') == key]:
            tree.getroot().remove(one)
        ET.SubElement(tree.getroot(), 'setting', id=key).text = value
    tree.write(userdata / 'guisettings.xml', encoding='utf-8', xml_declaration=True)

    start(app)
    until('the first start of 1.4', lambda: rpc('Application.GetProperties', {'properties': ['version']}) and (userdata / 'addon_data' / ID / 'workers.json').is_file(), 180)
    time.sleep(20)
    need(rpc('Settings.SetSettingValue', {'setting': 'musicplayer.crossfade', 'value': 7}) is True, 'the setting was not taken')
    close(app)
    put_marks(userdata)
    start(app)
    say('1.4 with the marks is at Home after %s s' % at_home(app, 120))
    need(all(shown_marks().values()), 'the marks were not good before the update: %s' % shown_marks())
    time.sleep(15)

    # As the app does it: the file in its own folder, Setup started while Kodi runs, then Kodi closes. Setup opens it again.
    mine = userdata / 'addon_data' / ID / release.ASSET
    shutil.copyfile(old if way == 'update-old' else new, mine)
    if way == 'update-closed':
        close(app)
        time.sleep(20)
    if way in HOLDS:
        before = program_files(app)
        other = open(app / HELD, 'rb')      # no .exe or .dll: Setup would have Windows close the program that holds one, and that is this check
        if HOLDS[way]:
            threading.Timer(HOLDS[way], other.close).start()
    run_setup(app, app_command(app, mine), work, say, RACES.get(way), gives_up=HOLDS.get(way, 1) is None)
    if way == 'held-for-ever':
        until('1.4 opens again by itself', lambda: 'kodi.exe' in programs(app).values(), 30)
        say('1.4 is at Home again %s s after Setup gave up' % at_home(app, 240))
        other.close()
        other_files = changed(before, program_files(app))
        need(not other_files, '1.4 is not whole, %d files: %s' % (len(other_files), ', '.join(other_files[:12])))
        need(read_json(app / 'addons' / ID / 'build.json')['build'] == OLD['build'], 'the app is no longer 1.4')
        need(all(shown_marks().values()) and not lost_marks(userdata), 'lost: %s %s' % (shown_marks(), lost_marks(userdata)))
        close(app)
        return say('all %d program files of 1.4 are as they were, every mark is there' % len(before))
    if way == 'update-old' or way in RACES:
        return
    until('the new version opens by itself', lambda: 'kodi.exe' in programs(app).values(), 30)
    say('%s is at Home %s s after Setup' % (pack.APP_VERSION, at_home(app, 240)))
    until('the note that it has started well', lambda: (userdata / 'addon_data' / ID / 'started-well.txt').read_text(encoding='utf-8').strip() == str(number), 60)
    build = read_json(app / 'addons' / ID / 'build.json')
    need((build['version'], build['build'], build['commit']) == (pack.APP_VERSION, number, commit), 'build.json says %s' % build)
    need(installed('DisplayVersion') == pack.APP_VERSION, "Windows' list of apps says " + installed('DisplayVersion'))
    need((app / 'README.txt').is_file() and not (app / 'README-TEST.txt').exists(), 'the test package\'s readme is still there')
    need(all(shown_marks().values()) and not lost_marks(userdata), 'lost in the update: %s %s' % (shown_marks(), lost_marks(userdata)))
    need(not after_an_ordinary_update(app), 'left by the update: ' + ', '.join(after_an_ordinary_update(app)))
    say('version, number, every mark and the folders are right')
    time.sleep(25)
    need(not python_errors(log_text(app)), 'Python errors: ' + json.dumps(python_errors(log_text(app))))
    close(app)

    start(app)
    seconds = at_home(app, 120)
    say('second start: Home after %s s' % seconds)
    need(seconds <= QUICK, 'the second start took %s s' % seconds)
    time.sleep(25)
    need(not python_errors(log_text(app)), 'Python errors in the second start: ' + json.dumps(python_errors(log_text(app))))
    close(app)
    need(not lost_marks(userdata), 'lost after the second start: ' + ', '.join(lost_marks(userdata)))
    say('nothing of the app runs after closing, no Python error in either start')

    subprocess.run([str(app / 'unins000.exe'), *SILENT], check=True, timeout=300)
    try:
        until('the uninstall', lambda: [one.name for one in app.iterdir()] == ['portable_data'], 120)
    except RuntimeError:
        raise RuntimeError('the uninstall left: ' + ', '.join(sorted(one.name for one in app.iterdir()))) from None
    need(not lost_marks(userdata), 'lost in the uninstall: ' + ', '.join(lost_marks(userdata)))
    try:
        installed('DisplayName')
    except OSError:
        return say('the uninstall took the program and left the personal folder')
    raise RuntimeError("the app is still in Windows' list")


def portable(app, target):
    """One zip of a fresh, never started install. Without the uninstaller: run from a copy it would take away the icons and the entry of the app that is really installed on that PC."""
    app, target = Path(app), Path(target)
    for path in app.glob('unins*'):
        path.unlink()
    need((app / 'kodi.exe').is_file() and (app / 'Start Reimagined.cmd').is_file() and (app / 'portable_data/userdata/guisettings.xml').is_file(), 'the install is not whole')
    need(not (app / 'portable_data/kodi.log').exists(), 'the install was already started')
    need(read_json(app / 'windows-provenance.json').get('google_client_configured') is True, 'the install has no Google Drive sign-in')
    with zipfile.ZipFile(target, 'w', zipfile.ZIP_DEFLATED, compresslevel=3) as archive:
        for path in sorted(app.rglob('*')):
            if path.is_file():
                archive.write(path, 'Kodi-Reimagined/' + path.relative_to(app).as_posix())
            elif not any(path.iterdir()):
                archive.writestr('Kodi-Reimagined/' + path.relative_to(app).as_posix() + '/', '')
    return target


def make_portable(work, say, github=release.gh):
    number = pack.BUILD
    setup, commit = new_setup(work, number)
    app = Path(work) / 'fresh'
    subprocess.run([str(setup), *SILENT, '/DIR=' + str(app)], check=True, timeout=400)
    build = read_json(app / 'addons' / ID / 'build.json')
    need((build['version'], build['build'], build['commit']) == (pack.APP_VERSION, number, commit), 'build.json says %s' % build)
    target = portable(app, Path(work) / ZIP)
    tag, digest = 'windows-%d' % number, sha256(target)
    release.private_only(release.REPOSITORY, github)
    github(['release', 'upload', tag, str(target), '--repo', release.REPOSITORY])      # one that is there already is not replaced: the step is red then
    held = json.loads(github(['release', 'view', tag, '--repo', release.REPOSITORY, '--json', 'assets']))
    need([one.get('digest') for one in held['assets'] if one['name'] == ZIP] == ['sha256:' + digest], 'the uploaded zip is not the one made here')
    say('%s is in the private release %s, %d MB, SHA-256 %s' % (ZIP, tag, target.stat().st_size / 1e6, digest))


RACES = {'race-0': 0, 'race-1': 0, 'race-2': 0, 'race-3': 0.5, 'race-4': 1}      # seconds
HOLDS = {'held': 12, 'held-for-ever': None}      # seconds after Setup began
HELD = 'addons/%s/build.json' % ID
WHATS = ('update', 'update-closed', 'update-old', 'portable') + tuple(RACES) + tuple(HOLDS)


def main(what):
    if os.environ.get('GITHUB_ACTIONS') != 'true' or os.environ.get('GITHUB_REPOSITORY') != release.REPOSITORY or os.environ.get('RUNNER_ENVIRONMENT') != 'github-hosted':
        raise SystemExit("Only on GitHub's own machines, in the private builds repo: on a PC it would take over the installed app")
    need(type(pack.BUILD) is int, 'this commit has no release number (BUILD in windows_package.py)')
    work = Path(os.environ['RUNNER_TEMP']) / ('windows-update-check-' + what)
    work.mkdir()
    need(what in WHATS, 'no such check')
    began, lines = time.monotonic(), []

    def say(text):
        lines.append('- %s (at %d s)' % (text, time.monotonic() - began))
        print(lines[-1], flush=True)
    try:
        make_portable(work, say) if what == 'portable' else check_update(work, say, what)
        lines.append('\n**PASS**')
    except Exception as error:      # noqa: BLE001
        lines.append('\n**RED**: %s: %s' % (type(error).__name__, error))
        try:
            app = Path(installed('InstallLocation'))
            keep = ('Kodi Windows', 'Traceback', 'Error Type:', 'Error Contents:', 'topping')
            print('\n'.join(line[:220] for line in log_text(app).splitlines() if any(word in line for word in keep))[-6000:].encode('ascii', 'backslashreplace').decode('ascii'))
        except Exception:      # noqa: BLE001
            print('no log of Kodi to show')
    print(lines[-1], flush=True)
    if os.environ.get('GITHUB_STEP_SUMMARY'):
        with open(os.environ['GITHUB_STEP_SUMMARY'], 'a', encoding='utf-8') as handle:
            handle.write('\n'.join(['## Windows %s, build %s: %s' % (pack.APP_VERSION, pack.BUILD, what)] + lines) + '\n')
    return 0 if 'PASS' in lines[-1] else 1


if __name__ == '__main__':
    raise SystemExit(main(sys.argv[1]))
