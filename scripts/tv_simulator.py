"""A look at the Apple TV file on Apple's own simulator. Runs on a Mac with an Apple chip, never on a PC.

    python3 scripts/tv_simulator.py <the unsigned Apple TV .ipa> <folder for the pictures>

The same trick as for the iPhone (ios_simulator.py): a simulator on such a Mac runs the box's own code and only refuses files that are labelled for a real device, so every program file of this copy
gets the simulator's label. The keys are the Mac's arrows, Return and Esc, which Apple's simulator hands to the app as its remote. Should they not arrive, Kodi's own remote channel presses them,
and result.json says so; Apple's own keyboard takes nothing from that channel, so Search stays without letters then. A small add-on for Kodi's own commands goes into this copy only.

No sign-in, no link; no film, game or anime site: those searches are stand-ins (ios_simulator.no_sites, SPORTS). The film is our test film from a made-up server on this Mac. Titles and posters come
from TMDb. A look is not a test: it ends with 0 and says in result.json what happened."""
import hashlib
import http.server
import json
from pathlib import Path
import plistlib
import re
import shutil
import sys
import threading
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ios_simulator as phone
import shared_files

NAME = 'org.xbmc.kodi-tvos'
SKIN = 'skin.arctic.fuse.3'
ROW = 'Netflix Originals'
MIN_TVOS, TV_SIMULATOR = 0x2f, 8      # LC_VERSION_MIN_TVOS, PLATFORM_TVOSSIMULATOR
BOXES = ('Apple TV 4K (3rd generation)', 'Apple TV 4K', 'Apple TV')
TOP = ('Dialog.Close(all,true)', 'ClearProperty(Portrait.Tab,home)', 'ActivateWindow(home)')
HELPER = 'plugin://plugin.video.themoviedb.helper'
PAGES = (      # name, what to run, seconds to fill, the keys; each key gives one more picture and says where the remote is then. The last is Back.
    ('home', TOP, 25, ('Down', 'Down', 'Right', 'Back', 'Back')),      # Back asks whether to quit, and closes that again
    ('film', TOP + ('SetFocus(4001)',), 5, ('Select', 'Down', 'Back')),      # the big picture's Play: a film has no page of its own, a click asks how to get it
    ('show', TOP + ('ActivateWindow(videos,%s?info=seasons&tmdb_type=tv&tmdb_id=1396,return)' % HELPER,), 40, ('Down', 'Down', 'Down', 'Back')),
    ('library', TOP + ('ReplaceWindow(1103)',), 15, ('Down', 'Down', 'Back')),
    ('settings', TOP + ('ActivateWindow(settings)',), 15, ('Down', 'Down', 'Right', 'Back')),
    ('exit', TOP + ('SetFocus(9209)',), 5, ('Select', 'Down', 'Back')),
)
WELCOME, CHECKLIST, COVER, MAIN = 'IOSWelcome.xml', 'IOSOnboarding.xml', 'IOSGettingReady.xml', '9200'      # the first run's pages; their white button
SEARCH_BOX, RESULTS = 5101, (5200, 5202, 5201)
CODES = {'Left': 123, 'Right': 124, 'Down': 125, 'Up': 126, 'Select': 36, 'Back': 53}      # the Mac's own numbers; Esc is the remote's Back
FRONT = "Application('System Events').processes.byName('Simulator').frontmost = true; delay(.3);"
FILE = 'Window.Property(xmlfile)'
WHERE = ('System.CurrentWindow', FILE, 'System.CurrentControlID', 'System.CurrentControl')
# One free film is found, on this Mac itself: so Play, its cards and Continue Watching go the app's own way. The same stand-in as the iPhone's (ios_play_look.py on ios/look-r48).
BUNNY = {'tmdb_id': '10378', 'title': 'Big Buck Bunny', 'year': '2008'}
FOUND = """

_nothing = _scan


def _scan(request, *rest, **more):      # the look's stand-in: this one film is found, on the Mac itself
    if str(request.get('tmdb') or '') != %r:
        return _nothing(request, *rest, **more)
    import own_pipeline
    own_pipeline.line(None, 'look: the stand-in has this film')
    return {'url': %r, 'headers': {}, 'size': 1 << 30, 'type': 'video/mp4', 'quality': '1080p', 'name': 'Big.Buck.Bunny.2008.1080p.WEB-DL.mp4', 'site': 'look'}
"""
CARDS = {'IOSWatchGet.xml': ('9821',), 'IOSStreamQuality.xml': ('9802', '9801'), 'IOSChoiceSheet.xml': ('9811',)}      # Stream; 1080p; go on where it stopped
CONTINUE = 5001      # Home's row
# The scores are no film site, but nobody needs them in a look either.
SPORTS = {'sports_espn.py': """

def fetch_json(url, timeout=0):      # the look's stand-in
    raise OSError('a look asks for no games')
""", 'sports_logos.py': """

def download(url, timeout=8):      # the look's stand-in
    raise OSError('a look asks for no games')
"""}


def box():
    """ios_simulator's own steps, told that this is a TV."""
    phone.NAME, phone.OLD_LABEL, phone.SIMULATOR = NAME, MIN_TVOS, TV_SIMULATOR
    return phone


def unpack(ipa, folder):
    app, programs = phone.unpack(ipa, folder)
    path = app / 'Info.plist'
    info = plistlib.loads(path.read_bytes())
    info.update(CFBundleSupportedPlatforms=['AppleTVSimulator'], DTPlatformName='appletvsimulator')
    path.write_bytes(plistlib.dumps(info, fmt=plistlib.FMT_BINARY))
    return app, programs, info['CFBundleIdentifier']


def choose(listed):
    systems = [s for s in listed['runtimes'] if s.get('isAvailable') and s['identifier'].split('.')[-1].startswith('tvOS-')]
    for system in sorted(systems, key=lambda s: [int(p) for p in s['version'].split('.')], reverse=True):
        knows = {d['identifier'] for d in system.get('supportedDeviceTypes', listed['devicetypes'])}
        for name in BOXES:
            for device in listed['devicetypes']:
                if device['identifier'] in knows and device['name'].startswith(name):
                    return device, system
    raise RuntimeError('this Mac has no Apple TV simulator')


def relist(app):
    """The app compares its files with its own list when it starts, and stops its set-up at a wrong one (the phones have no such list): what this look changed is put right in it."""
    path = next(app.rglob('windows-manifest.json'))
    listed, changed = json.loads(path.read_text(encoding='utf-8')), []
    for name, known in list(listed['files'].items()):
        if not (path.parent / name).is_file():      # a ready-made form that the stand-ins took away
            del listed['files'][name]
            continue
        now = hashlib.sha256((path.parent / name).read_bytes()).hexdigest()
        if now != known:
            listed['files'][name] = now
            changed.append(name)
    path.write_text(json.dumps(listed), encoding='utf-8')
    return changed


def prepare(app, address):
    """This copy of the app, for the look: no site is asked, Kodi's commands can be given, one film is at `address`. -> what was put right in the app's list."""
    phone.add_helper(app)
    phone.write_more(app, 'hosted_sources.py', FOUND % (BUNNY['tmdb_id'], address))
    for name, text in SPORTS.items():
        phone.write_more(app, name, text)
    return relist(app)


class Film(http.server.BaseHTTPRequestHandler):
    """A made-up server with one film, in pieces as a hosted file comes."""
    asked = []

    def log_message(self, *_):
        pass

    def do_HEAD(self):
        self.send(False)

    def do_GET(self):
        self.send(True)

    def send(self, body):
        data = phone.FILM.read_bytes()
        found = re.fullmatch(r'bytes=(\d+)-(\d*)', self.headers.get('Range', ''))
        first, last = (int(found[1]), int(found[2] or len(data) - 1)) if found else (0, len(data) - 1)
        last = min(last, len(data) - 1)
        self.asked.append(self.headers.get('Range', ''))
        self.send_response(206 if found else 200)
        self.send_header('Content-Type', 'video/mp4')
        self.send_header('Accept-Ranges', 'bytes')
        self.send_header('Content-Length', str(last - first + 1))
        if found:
            self.send_header('Content-Range', 'bytes %d-%d/%d' % (first, last, len(data)))
        self.end_headers()
        if body:
            try:
                self.wfile.write(data[first:last + 1])
            except OSError:
                pass      # Kodi has enough


def serve():
    server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Film)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, 'http://127.0.0.1:%d/made-up-film.mp4' % server.server_address[1]


def labels(*names):
    return phone.rpc('XBMC.GetInfoLabels', {'labels': list(names)})


def where():
    """[window, its file, the control's number, its words]. Kodi answers in its own order, and gives our own pages' file with the whole path."""
    found = labels(*WHERE)
    return [found[name].replace('\\', '/').rsplit('/', 1)[-1] if name == FILE else found[name] for name in WHERE]


def page_file():
    return where()[1]


class Remote:
    """The Mac's keys first: Apple hands them to the app as its remote, so Kodi's table for it (tv_keys.siri) is looked at too."""
    def __init__(self):
        self.apple = True

    def __call__(self, key):
        if self.apple:
            phone.say('osascript', '-l', 'JavaScript', '-e', "function run() { %s Application('System Events').keyCode(%d); }" % (FRONT, CODES[key]), limit=30)
        else:
            phone.rpc('Input.' + key)

    def write(self, text):
        phone.say('osascript', '-l', 'JavaScript', '-e', "function run(a) { %s Application('System Events').keystroke(a[0]); }" % FRONT, text, limit=30)

    def check(self, made, step):
        """On the welcome page, where Down goes from the white button to the language: does the remote move?"""
        try:
            phone.say('open', '-a', Path(phone.say('xcode-select', '-p')) / 'Applications/Simulator.app', '--args', '-CurrentDeviceUDID', made)
            time.sleep(15)
            reason = 'nothing moved'
            if self.moves():
                step("the remote: the Mac's keys, through Apple's simulator")
                return
        except Exception as error:
            reason = '%s: %s' % (type(error).__name__, str(error)[-300:])
        self.apple = False
        step("the remote: Kodi's own channel, for the Mac's keys did not arrive (%s); by that channel %s" % (reason, 'it moves' if self.moves() else 'nothing moves either'))

    def moves(self):
        for key in ('Down', 'Up', 'Down', 'Up'):
            before = where()
            self(key)
            if phone.within(5, lambda: where() != before):
                return True
        return False


def first_run(picture, remote, result, made, step):
    """A person's first minutes: Get started, a look down the list of sign-ins, Skip, Home. Nobody signs in."""
    found = result['first run'] = {'right': [], 'wrong': []}

    def must(what, seconds, true):
        ok = phone.within(seconds, true)
        found['right' if ok else 'wrong'].append(what)
        return ok

    def white():
        """To the white button, and OK. On the list it stands left of every row."""
        for key in ('Up', 'Up') if page_file() == WELCOME else ('Left', 'Left'):
            if where()[2] != MAIN:
                remote(key)
                time.sleep(2)
        remote('Select')
    must('the welcome page comes', 240, lambda: page_file() == WELCOME)
    picture('welcome')
    remote.check(made, step)
    result['remote'] = "Apple's" if remote.apple else "Kodi's channel"
    picture('welcome-moved')
    white()
    if must('Get started opens the list', 45, lambda: page_file() == CHECKLIST):
        time.sleep(3)
        picture('list')
        for _ in range(2):
            remote('Down')
            time.sleep(1.5)
        picture('list-down')
        found['on the list'] = where()
        white()
    if must('Skip leads to Home', 90, lambda: phone.on_home() and page_file() not in (WELCOME, CHECKLIST, COVER)):
        time.sleep(25)      # the rows; and the cover that came back in run 53261207072 came within a second
        must('Home stays free', 2, lambda: phone.on_home() and page_file() != COVER)
    picture('first-home')


def first_run_again(made):
    """The next start is a first one again."""
    data = Path(phone.say('xcrun', 'simctl', 'get_app_container', made, phone.NAME, 'data'))
    phone.builtins('Skin.SetBool(Portrait.FirstCover)')
    time.sleep(8)      # Kodi writes the skin's settings a moment later
    note = next(data.rglob('service.kodi.ios.bootstrap/welcome.json'))
    note.write_text(json.dumps({'version': 1, 'state': 'pending'}) + '\n')


def taken_away(picture, result, made, out, step):
    """The welcome page is taken away from outside, as Dialog.Close(all) does: Home must come free by itself, and Settings must be able to open the list again."""
    found = result['taken away'] = {'right': [], 'wrong': []}

    def must(what, seconds, true):
        ok = phone.within(seconds, true)
        found['right' if ok else 'wrong'].append(what)
        return ok
    first_run_again(made)
    phone.say('xcrun', 'simctl', 'terminate', made, phone.NAME)
    time.sleep(3)
    phone.start(made, out, None, step)
    if not must('the welcome page comes again', 240, lambda: page_file() == WELCOME):
        picture('away-no-welcome')
        return
    time.sleep(5)
    phone.builtins('Dialog.Close(all,true)')
    time.sleep(25)
    picture('away-home')
    if must('Home comes free by itself', 30, lambda: phone.on_home() and page_file() not in (WELCOME, CHECKLIST, COVER)):
        phone.builtins('RunScript(service.kodi.ios.bootstrap,onboarding)')
        must('the list can be opened again', 45, lambda: page_file() == CHECKLIST)
        picture('away-list')
        phone.rpc('Input.Back')


def shut(made):
    """On a real box nobody can write into the app's own folder; in Apple's simulator everybody can, and two faults stayed hidden behind that. So it is closed here. -> what a try says."""
    home = next(Path(phone.say('xcrun', 'simctl', 'get_app_container', made, phone.NAME, 'app')).rglob('windows-manifest.json')).parent
    phone.say('chmod', '-R', 'a-w', home, limit=300)
    try:
        (home / 'addons' / SKIN / 'trial').write_bytes(b'')
    except OSError:
        return 'closed'
    return 'STILL OPEN'


def own_rows(picture, result, made, out, step):
    """A person switches one of Home's rows off. Page and lists must go together, in the closed app too, and the next start must keep it."""
    found = result['own rows'] = {'right': [], 'wrong': []}

    def must(what, seconds, true):
        ok = phone.within(seconds, true)
        found['right' if ok else 'wrong'].append(what)
        return ok
    data = Path(phone.say('xcrun', 'simctl', 'get_app_container', made, phone.NAME, 'data'))
    profile = next(data.rglob('userdata/addon_data')).parent
    sys.path.insert(0, str(shared_files.LIB))
    import rows_editor
    rows = rows_editor.load(profile, 'homewidgets')
    at = next((n for n, row in enumerate(rows) if row.get('label') == ROW), 0)      # the first ones are not on Home: Continue Watching stands for them, and some need Trakt
    rows_editor.save(profile, 'homewidgets', rows[:at] + [rows_editor.set_on(rows[at], False)] + rows[at + 1:])
    found['switched off'] = rows[at].get('label')
    home = profile.parent / 'addons' / SKIN / '1080i/Home.xml'
    phone.builtins(*TOP)
    time.sleep(5)
    before = time.monotonic()
    phone.builtins('RunScript(service.kodi.windows.bootstrap,home_rows)')
    if not must('Home is drawn again in a folder of its own', 120, home.is_file):
        return
    package = next(Path(phone.say('xcrun', 'simctl', 'get_app_container', made, phone.NAME, 'app')).rglob('windows-manifest.json')).parent / 'addons' / SKIN / '1080i/Home.xml'
    must('the page is another one now', 60, lambda: home.read_bytes() != package.read_bytes())
    found['seconds'] = round(time.monotonic() - before, 1)
    found['the copy, MB'] = round(sum(p.stat().st_size for p in home.parents[1].rglob('*') if p.is_file()) / 1e6, 1)
    time.sleep(20)
    must('Home is there again', 60, phone.on_home)
    picture('own-rows')
    drawn = home.read_bytes()
    phone.say('xcrun', 'simctl', 'terminate', made, phone.NAME)
    time.sleep(3)
    phone.start(made, out, None, step)
    must('Home comes after the next start', 180, lambda: phone.on_home() and page_file() not in (WELCOME, CHECKLIST, COVER))
    time.sleep(25)
    picture('own-rows-next-start')
    found['right' if home.read_bytes() == drawn else 'wrong'].append('the next start keeps them')


def memory(name):
    """Megabytes of the app on this Mac: in memory now, and Apple's own measure with its highest."""
    ids = phone.say('pgrep', '-f', r'Kodi\.app/Kodi', fail=False).split()
    found = {'at': name}
    for number in ids[:1]:
        found['in memory'] = round(int(phone.say('ps', '-o', 'rss=', '-p', number)) / 1024)
        text = phone.say('vmmap', '--summary', number, fail=False, limit=90)
        for key, pattern in (('footprint', r'Physical footprint:\s+([\d.]+[KMG])'), ('highest', r'Physical footprint \(peak\):\s+([\d.]+[KMG])')):
            hit = re.search(pattern, text)
            if hit:
                found[key] = hit[1]
    return found


def typing(picture, remote, result):
    """Search as a person does it: the box, a word, a result, and Back."""
    found = result['search'] = {'right': [], 'wrong': []}

    def must(what, seconds, true):
        ok = phone.within(seconds, true)
        found['right' if ok else 'wrong'].append(what)
        return ok
    window = lambda: phone.rpc('GUI.GetProperties', {'properties': ['currentwindow']})['currentwindow']['id']
    word = lambda: labels('Window(Home).Property(Portrait.Search.Query)')['Window(Home).Property(Portrait.Search.Query)'].strip()
    filled = lambda: [int(labels('Container(%d).NumItems' % row)['Container(%d).NumItems' % row] or 0) for row in RESULTS]
    phone.builtins(*TOP, 'ClearProperty(Portrait.Search.Path,home)', 'ClearProperty(Portrait.Search.Query,home)', 'ReplaceWindow(1105)')
    time.sleep(12)
    picture('search')
    if not remote.apple:      # the keyboard would open and never close again
        found['wrong'].append("no letters: Apple's keyboard takes none from Kodi's channel, and the Mac's keys do not arrive")
        return

    phone.builtins('SetFocus(%d)' % SEARCH_BOX)
    time.sleep(2)
    remote('Select')
    if not must("Apple's keyboard opens", 15, lambda: not page_file()):      # then Kodi has no window to name
        return
    time.sleep(2)
    picture('search-keys')
    # Letter by letter cannot be tried here: the Mac's Return stands for the remote's OK, and while Apple's keyboard is open it means "done" (run 53274080991: it closed with no letter in it).
    # So the Mac's keyboard writes the word, as one that is paired with the box.
    found['not tried'] = 'letters with the remote on Apple\'s own keyboard'
    remote.write('The Matrix')
    time.sleep(2)
    for _ in range(4):      # letters, figures, kinds of letters, done
        remote('Down')
        time.sleep(.7)
    picture('search-word')
    remote('Select')
    if not must('done closes the keyboard', 15, page_file):
        raise LookupError("Apple's keyboard stays open")
    if must('there are results', 45, lambda: any(filled())):
        time.sleep(8)
        found['word'], found['results'] = word(), filled()
        picture('search-results')
        phone.builtins('SetFocus(%d)' % next(row for row, many in zip(RESULTS, filled()) if many))
        remote('Select')
        if must('a result opens', 30, lambda: window() not in (11105, 10000)):
            time.sleep(10)
            picture('search-opened')
            remote('Back')
            must('Back leads to the results', 20, lambda: window() == 11105)
            picture('search-back')


def paused():
    return phone.rpc('Player.GetProperties', {'playerid': phone.video(), 'properties': ['speed']})['speed'] == 0


def watching(picture, remote, result, address):
    """The made-up film: the controls with OK, pause and on, ten seconds on and back, and Back out of it. Twice, for the film has 45 seconds."""
    found = result['film'] = {'right': [], 'wrong': []}

    def must(what, seconds, true):
        ok = phone.within(seconds, true)
        found['right' if ok else 'wrong'].append(what)
        return ok

    def start():
        phone.builtins(*TOP, 'PlayMedia(%s)' % address)
        if not must('it starts', 60, lambda: phone.video() is not None and phone.film_at() > 0):
            picture('film-not-started')
            raise LookupError('the film did not start')
    # The controls hide after five seconds and the film has 45; one picture took half a minute (run 53274080991). So the keys come first, and pictures only while the film stands still.
    controls = lambda: page_file() == 'VideoOSD.xml'

    def shown():
        if not controls():
            remote('Select')
        return phone.within(5, controls)
    start()
    time.sleep(2)
    must('OK opens the controls', 1, shown)
    found['after OK'] = where()
    remote('Select')
    if must('OK on Pause pauses', 5, paused):
        picture('film-paused')
        result['memory'].append(memory('the film stands'))
        found.update(phone.rpc('XBMC.GetInfoLabels', {'labels': phone.FILM_FACTS}))
        shown()
        remote('Select')
        must('OK again goes on', 5, lambda: not paused())
    found['at, before Back'] = round(phone.film_at())
    shown()
    found['before Back'] = where()
    remote('Back')
    must('Back closes the controls and the film stays', 4, lambda: phone.video() is not None and page_file() == 'VideoFullScreen.xml')
    found['after Back'] = where()
    if phone.video() is not None:
        remote('Back')
    must('Back leaves the film', 15, lambda: phone.video() is None)
    picture('film-over')
    start()
    time.sleep(3)
    for key, way in (('Right', 1), ('Left', -1)):
        before, since = phone.film_at(), time.monotonic()
        remote(key)
        time.sleep(3)
        moved = phone.film_at() - before - (time.monotonic() - since)
        found[key + ' moved by'] = round(moved, 1)
        found['right' if 6 < moved * way < 14 else 'wrong'].append('%s: ten seconds' % key)
        picture('film-' + key.lower())
        phone.builtins('Dialog.Close(all,true)')
        time.sleep(1)
    while phone.video() is not None:
        remote('Back')
        if phone.within(8, lambda: phone.video() is None) or where()[1] == 'VideoFullScreen.xml':
            break
    must('Back leaves the film again', 15, lambda: phone.video() is None)


def going_back(picture, remote, result):
    """Back on Home's pages: from Movies and TV to the Home tab, and there the exit card. Before tv_back_patch.py Apple took this press and the app was gone."""
    found = result['back'] = {'right': [], 'wrong': []}
    tab = lambda: labels('Window(Home).Property(Portrait.Tab)')['Window(Home).Property(Portrait.Tab)']

    def must(what, seconds, true):
        ok = phone.within(seconds, true)
        found['right' if ok else 'wrong'].append(what)
        return ok
    for name, number in (('movies', 102), ('tv', 104)):
        for down in (False, True):      # from the menu, and from inside the page
            phone.builtins(*TOP, 'SetProperty(Portrait.Seen.%s,1,home)' % name, 'SetProperty(Portrait.Tab,%s,home)' % name, 'SetFocus(%d)' % number)
            time.sleep(8)
            if down:
                remote('Down')
                time.sleep(2)
                picture('back-' + name)
            found['%s, %s' % (name, 'inside' if down else 'menu')] = where()
            remote('Back')
            must('Back on %s (%s) goes to the Home tab' % (name, 'inside' if down else 'menu'), 8, lambda: phone.on_home() and not tab() and where()[2] == '101')
    phone.builtins(*TOP, 'SetFocus(101)')
    time.sleep(3)
    remote('Down')
    if not must('the first Down on Home reaches Play', 5, lambda: where()[2] == '4001'):
        found['the first Down'] = where()
    remote('Back')
    must('Back on the Home tab asks whether to quit', 10, lambda: page_file() == 'IOSExit.xml')
    picture('back-exit')
    remote('Back')
    must('Back again closes the question', 8, lambda: page_file() == 'Home.xml')
    found['then the remote is on'] = where()


def through_the_cards(picture, remote, found, name):
    """OK on each card of ours until the film runs; the remote walks to the row it needs. -> whether it runs."""
    found['cards'], end = [], time.monotonic() + 120
    while time.monotonic() < end:
        if phone.video() is not None and phone.film_at() > 0:
            return True
        page = where()
        wanted = CARDS.get(page[1])
        if wanted:
            time.sleep(1.5)      # the card's own selection comes a moment after it
            page = where()
            found['cards'].append(page)
            picture('%s-card-%d' % (name, len(found['cards'])))
            for _ in range(4):
                if where()[2] in wanted:
                    break
                remote('Down')
                time.sleep(1)
            remote('Select')
            time.sleep(4)
        time.sleep(1)
    return False


def leave(remote):
    for _ in range(4):
        remote('Back')
        if phone.within(6, lambda: phone.video() is None):
            return True
    return False


def playing(picture, remote, result):
    """Play on a film's page with the remote, our cards, the film from the made-up server, and Back after 20 seconds of it."""
    found = result['play'] = {'right': [], 'wrong': []}
    phone.builtins(*TOP, 'ActivateWindow(videos,%s?info=details&tmdb_type=movie&tmdb_id=%s,return)' % (HELPER, BUNNY['tmdb_id']))
    time.sleep(25)
    picture('play-page')
    found['the remote is on'] = where()
    remote('Select')
    runs = through_the_cards(picture, remote, found, 'play')
    found['right' if runs else 'wrong'].append('Play on the page plays the film')
    if not runs:
        picture('play-nothing')
        return
    phone.within(40, lambda: phone.film_at() >= 20)
    picture('play-film')
    found['stopped at'] = round(phone.film_at())
    found['right' if leave(remote) else 'wrong'].append('Back leaves the film')
    time.sleep(3)
    picture('play-after')


def going_on(picture, remote, result, made):
    """The same film from Home's Continue Watching, at its place."""
    found = result['continue'] = {'right': [], 'wrong': []}
    place = result.get('play', {}).get('stopped at')
    rows = lambda: int(labels('Container(%d).NumItems' % CONTINUE)['Container(%d).NumItems' % CONTINUE] or 0)
    phone.builtins(*TOP)
    if not phone.within(60, lambda: rows() > 0):      # the app did not write it: the look does, to see the row and what it opens
        found['wrong'].append('the app puts the film into Continue Watching')
        place = 20
        folder = next(Path(phone.say('xcrun', 'simctl', 'get_app_container', made, phone.NAME, 'data')).rglob('addon_data')) / 'plugin.video.kodi.ios.watch'
        folder.mkdir(exist_ok=True)
        (folder / 'continue.json').write_text(json.dumps({'items': {'movie:%s::' % BUNNY['tmdb_id']: dict(BUNNY, kind='movie', played=time.time(), art={}, position=place, total=45)}}), encoding='utf-8')
        phone.builtins('SetProperty(KodiIOS.ContinueStamp,look%d,home)' % time.monotonic())
        if not phone.within(40, lambda: rows() > 0):
            found['wrong'].append('the row shows a film')
            picture('continue-no-row')
            return
    else:
        found['right'].append('the app puts the film into Continue Watching')
    phone.builtins('SetFocus(%d)' % CONTINUE)
    time.sleep(3)
    picture('continue-row')
    remote('Select')
    runs = through_the_cards(picture, remote, found, 'continue')
    found['right' if runs else 'wrong'].append('Continue plays the film')
    if runs:
        found['it began near'] = round(phone.film_at())
        found['right' if found['it began near'] >= (place or 20) - 8 else 'wrong'].append('it goes on at its place')
        time.sleep(3)
        picture('continue-film')
        found['right' if leave(remote) else 'wrong'].append('Back leaves the film')
        time.sleep(3)
        picture('continue-after')


def look(ipa, out, work, result):
    begun = time.monotonic()

    def step(text):
        result['steps'].append('%4d s  %s' % (time.monotonic() - begun, text))
        print(result['steps'][-1], flush=True)
    box()
    app, programs, name = unpack(ipa, work)
    phone.NAME = name
    sizes = [p.stat().st_size for p in app.rglob('*') if p.is_file() and not p.is_symlink()]
    result['size'] = {'file, MB': round(Path(ipa).stat().st_size / 1e6), 'on the box, MB': round(sum(sizes) / 1e6), 'files': len(sizes)}
    step('%d program files relabelled; %s' % (len(programs), result['size']))
    server, address = serve()
    step('put right in the app\'s list: %s' % ', '.join(Path(n).name for n in prepare(app, address)))
    phone.sign(programs, work)
    device, system = choose(json.loads(phone.say('xcrun', 'simctl', 'list', '-j', limit=300)))
    made = result['made'] = phone.say('xcrun', 'simctl', 'create', 'look-tv', device['identifier'], system['identifier'])
    result['device'] = '%s, %s' % (device['name'], system['name'])
    phone.say('xcrun', 'simctl', 'boot', made, limit=300)
    phone.say('xcrun', 'simctl', 'bootstatus', made, '-b', limit=900)
    step('started: ' + result['device'])
    phone.say('xcrun', 'simctl', 'install', made, app, limit=600)
    result['app folder'] = shut(made)
    step('installed; the app\'s own folder: ' + result['app folder'])
    started = phone.start(made, out, None, step)
    runs = lambda: name in phone.say('xcrun', 'simctl', 'spawn', made, 'launchctl', 'list', fail=False)

    def picture(label):
        file, small = out / ('%02d-%s.png' % (len(result['pictures']) + 1, label)), Path(work) / 'small.bmp'
        phone.say('xcrun', 'simctl', 'io', made, 'screenshot', file)
        phone.say('sips', '-s', 'format', 'bmp', '-Z', '200', file, '--out', small)
        seen = {'name': label, 'colours': phone.colours(small.read_bytes()), 'app runs': runs()}
        try:
            seen['where'] = where()
        except Exception as error:
            seen['where'] = type(error).__name__
        result['pictures'].append(seen)
        step('%s: %d colours, %s, %s' % (label, seen['colours'], seen['where'], 'the app runs' if seen['app runs'] else 'the app is CLOSED'))
        return seen['app runs']
    for seconds in phone.LOOKS:
        time.sleep(max(0, started + seconds - time.monotonic()))
        if not picture('start-%03d' % seconds):
            raise RuntimeError('the app closed itself at its first start')
    result['memory'] = [memory('first page')]
    remote = Remote()

    def part(what, run):
        """One part that goes wrong does not take the others with it."""
        try:
            run()
        except Exception as error:
            result['wrong'].append('%s: %s %s' % (what, type(error).__name__, str(error)[-300:]))
            step(result['wrong'][-1])
        stuck = runs() and not phone.within(10, page_file)
        if stuck or not runs():
            result['wrong'].append(("the app is behind Apple's Home Screen, or Apple's keyboard is still open, after: " if stuck else 'the app is closed after: ') + what)
            step(result['wrong'][-1] + '; started again')
            phone.say('xcrun', 'simctl', 'terminate', made, name, fail=False)
            time.sleep(3)
            for path in Path(phone.say('xcrun', 'simctl', 'get_app_container', made, name, 'data')).rglob('kodi.log'):      # Kodi keeps the last two only
                shutil.copyfile(path, out / ('kodi-after-%s.log' % what.replace(' ', '-')))
            phone.start(made, out, None, step)
            phone.within(120, phone.on_home)
            time.sleep(20)

    def page(label, commands, seconds, keys):
        phone.builtins(*commands)
        time.sleep(seconds)
        picture(label)
        for number, key in enumerate(keys, 1):
            remote(key)
            time.sleep(2.5)
            picture('%s-%d-%s' % (label, number, key.lower()))
        result['memory'].append(memory(label))
        for more in range(1, 4):      # from inside a page Back may take one step at a time
            if phone.within(4, phone.on_home):
                break
            remote('Back')
            step('%s: Back pressed once more (%d)' % (label, more))
        else:
            result['wrong'].append('%s: Back does not lead to Home' % label)
    part('first run', lambda: first_run(picture, remote, result, made, step))
    result['memory'].append(memory('Home after the first run'))
    for one in PAGES:
        part(one[0], lambda: page(*one))
    part('back', lambda: going_back(picture, remote, result))
    part('search', lambda: typing(picture, remote, result))
    part('film', lambda: watching(picture, remote, result, address))
    part('play', lambda: playing(picture, remote, result))
    part('continue', lambda: going_on(picture, remote, result, made))
    part('own rows', lambda: own_rows(picture, result, made, out, step))
    part('taken away', lambda: taken_away(picture, result, made, out, step))
    result['the made-up server was asked'] = len(Film.asked)
    server.shutdown()
    if result['app folder'] != 'closed':
        result['wrong'].append("the app's own folder could be written to: this look says nothing about a real box there")
    for what in ('first run', 'back', 'search', 'film', 'play', 'continue', 'own rows', 'taken away'):
        result['wrong'] += ['%s: not so: %s' % (what, text) for text in result.get(what, {}).get('wrong', ())]
    result['memory'].append(memory('the end'))


def main(ipa, out):
    out = Path(out).resolve()
    work = out.parent / 'work-tv'
    out.mkdir(parents=True, exist_ok=True)
    work.mkdir()
    result = {'look': 'Apple TV', 'steps': [], 'pictures': [], 'memory': [], 'logs': [], 'wrong': []}
    began = time.time()
    try:
        look(ipa, out, work, result)
    except Exception as error:
        result['wrong'].append('the look stopped: %s: %s' % (type(error).__name__, error))
    try:
        phone.keep(out, result, began)
    except Exception as error:
        result['steps'].append('not tidied: %s' % error)
    result['drawn'] = any(p['colours'] > 8 and p['app runs'] for p in result['pictures'])
    (out / 'result.json').write_text(json.dumps(result, indent=1), encoding='utf-8')
    print('\n'.join(['Apple TV simulator: %s' % ('something is drawn, look at the pictures' if result['drawn'] else 'NOTHING drawn'), 'size: %s' % result.get('size'),
                     'remote: %s' % result.get('remote')] + ['memory: %s' % one for one in result['memory']] + ['WRONG: ' + w for w in result['wrong']]))
    return result


if __name__ == '__main__':
    main(*sys.argv[1:3])
