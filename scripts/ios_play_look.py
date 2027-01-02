"""Does a finger on Play bring a window of ours? (the Advisor, 2027-01-01), in Apple's simulator, with a package that is already built.

    python3 scripts/ios_play_look.py <the .ipa> <iphone|ipad> <folder for the pictures>

On Android a tap on Play on a film's page started nothing ("no window opened, Back ended the script"): the page had been opened through TMDb Helper's own page, which sends a Back when it closes.
Here the page is opened from its poster, as a person does (ios_simulator.by_poster). Then the Mac's mouse presses Play on the simulator's window, which the device gets as a touch: once on the film's
page, once on an episode's picture. Nobody is signed in, so the first window is the app's own card, and the search behind it is ios_simulator.no_sites: no site is asked.

Then a film from Favourites. That page is a box on top of everything, and on the PC a film started from it played behind it, heard and not seen (086b26eb repairs it: the page closes as the film starts
and comes back after Stop). So this film must really play: for this one title the stand-in finds the look's own test film, which this script gives out on the Mac.
Before it a finger stays on that film: one menu, and one Cancel leads to Favourites again (a phone sends two actions for one long press, and the second opened another menu under the first).
Then held once more: View Details, a finger on Play, Stop, and Favourites again, the way the second menu was found on Android.
After it the same with a film Kodi itself has as a favourite, added by hand: that one closed Favourites before it started, and Stop led to the page below (both repaired by feb35386).
On a phone Favourites may come back while the screen is still sideways, where Kodi does not find it (trial 53160500688). So in this copy of the app it tries at once in that moment, and each film
tells whether the moment came. Every step starts from Home: Favourites left open from the step before was the page that Back led to in that trial.

Like ios_simulator.py, whose start and end it uses, it always ends with 0. What happened stands in result.json under `taps`."""
import http.server
import json
from pathlib import Path
import re
import struct
import sys
import threading
import time

import ios_keyboard_look as keyboard
import ios_simulator as look

# From the pictures of 1401 (run 53134618547), as parts of the screen: Play on a film's page, a place on the same button beside its word, which is white, and the first episode's picture on a season's page.
# The sideways ones are from 1400 (run 53131910657); a picture of a turned iPad is still an upright one, its top is the left side of what is seen.
SPOTS = {'iphone': {'film': ((.27, .519), (.12, .519)), 'episode': ((.235, .704), None)},
         'ipad': {'film': ((.193, .325), (.06, .325)), 'episode': ((.116, .459), None)},
         'ipad sideways': {'film': ((.5305, .1), (.5305, .06)), 'episode': ((.345, .16), None)}}
# The first poster of Favourites, by the page's own measures (settings_page.favourites_page), not from a picture yet; it is a fifth of the screen high. Sideways Kodi's own "select" is used instead.
for device in ('iphone', 'ipad'):
    SPOTS[device]['favourite'] = ((.193, .43), None)
FAVOURITE = {'kind': 'movie', 'tmdb': '10378', 'title': 'Big Buck Bunny', 'year': '2008', 'rank': 1, 'added': 1, 'list': 'Look'}      # a free, open film
FAVOURITES, POSTER = 'IOSFavourites.xml', 9701
MENU, CANCEL, SECOND = 'IOSChoiceSheet.xml', 9840, 9812      # choice_sheet.py; its second row is View Details for a held film, and Start Over for one that was stopped
HELD = 1.4      # seconds the finger stays (Kodi takes half a second for a long press)
HOLD = keyboard.MOUSE.replace('[1, .12]', '[1, %s]' % HELD)
assert HOLD != keyboard.MOUSE
BY_HAND = {'title': 'Look: our own film', 'type': 'media'}
GIVEN = {}      # the address of the test film on this Mac (main)
CARDS = (('IOSWatchGet.xml', 9821), ('IOSStreamQuality.xml', 9802))      # Stream or Download: Stream; the quality: 1080p (as in Android's look)
FOUND = """

_nothing = _scan


def _scan(request, *rest, **more):      # the look's stand-in: this one film is found, on the Mac itself
    if str(request.get('tmdb') or '') != %r:
        return _nothing(request, *rest, **more)
    import own_pipeline
    own_pipeline.line(None, 'look: the stand-in has this film')
    return {'url': %r, 'headers': {}, 'size': 1 << 30, 'type': 'video/mp4', 'quality': '1080p', 'name': 'Big.Buck.Bunny.2008.1080p.WEB-DL.mp4', 'site': 'look'}
"""
FILM, VIDEOS = look.FILM_PAGE, 10025
CIRCLES = (10138, 10160)      # Kodi's busy circle, and the one Back does not cancel
OURS = range(13000, 13100)     # where Kodi puts the windows of scripts
ENDED = 'no window opened, '       # back_shield.over
TELLING = re.compile(r'own_play|Kodi iOS (?:own|watch|held|open)|Loading skin file|Playback|Play ')
SECONDS = 30      # the iPad in run 53218905196 drew nothing for 13 s, and the card came after 14.5


def colour(bmp, x, y):
    """(red, green, blue) at that part of the picture, in either form sips writes."""
    start, = struct.unpack_from('<I', bmp, 10)
    width, height = struct.unpack_from('<ii', bmp, 18)
    deep = struct.unpack_from('<H', bmp, 28)[0] // 8
    line, tall = (width * deep + 3) // 4 * 4, abs(height)
    order = (2, 1, 0)
    if struct.unpack_from('<I', bmp, 30)[0] == 3:
        order = [(mask.bit_length() - 1) // 8 for mask in struct.unpack_from('<III', bmp, 54)]
    across, down = int(width * x), int(tall * y)
    at = start + (down if height < 0 else tall - 1 - down) * line + across * deep
    return tuple(bmp[at + n] for n in order)


def play_at(bmp, x, near):
    """How far down the white button with Play is, looked for along that line around its known place: a film with a longer title, or one that was played, has it lower.
    Only there: a cloud in the picture above it is white too, and was pressed in trial 53160500688."""
    best = run = 0
    middle = None
    for part in range(round(1000 * near) - 50, round(1000 * near) + 200):
        run = run + 1 if min(colour(bmp, x, part / 1000)) >= 200 else 0
        if run > best:
            best, middle = run, (part - run / 2) / 1000
    return middle if best >= 20 else None


SIDEWAYS = 'XML File for Window is missing'      # what Kodi says to a page that only the upright screen has
WAITS = 'quiet = 0.0 if busy else quiet + .15'
AT_ONCE = "quiet = 0.0 if busy else 1.0 if __import__('xbmcgui').getScreenWidth() > __import__('xbmcgui').getScreenHeight() and here() else quiet + .15      # the look: at once while the screen is sideways"


def at_once(app):
    """In this copy of the app Favourites does not wait for quiet after a film while the screen is still sideways, so that it meets that moment as on a slow phone. What Kodi then says is its own."""
    page = next(app.rglob('addons/%s/addon.xml' % look.BOOT)).parent / 'favourites_page.py'
    text = page.read_text(encoding='utf-8')
    if text.count(WAITS) != 1:
        raise ValueError('Favourites waits for the end of a film in another way now')
    page.write_text(text.replace(WAITS, AT_ONCE), encoding='utf-8')
    for made in page.parent.glob('__pycache__/favourites_page.*.pyc'):
        made.unlink()


class Film(http.server.BaseHTTPRequestHandler):
    """The look's test film, with the byte ranges a player asks for."""
    protocol_version = 'HTTP/1.1'
    kept, asked = None, []      # another film than the short one; what was asked for, each time

    def do_GET(self):
        data = (self.kept or look.FILM).read_bytes()
        self.asked.append((self.command, self.headers.get('Range', '')))
        wanted = re.fullmatch(r'bytes=(\d+)-(\d*)', self.headers.get('Range', ''))
        first, last = (int(wanted[1]), min(int(wanted[2] or len(data) - 1), len(data) - 1)) if wanted else (0, len(data) - 1)
        good = first <= last
        self.send_response((206 if wanted else 200) if good else 416)
        part = data[first:last + 1] if good else b''
        for name, value in (('Content-Type', 'video/mp4'), ('Content-Length', len(part)), ('Accept-Ranges', 'bytes')) + ((('Content-Range', 'bytes %d-%d/%d' % (first, last, len(data))),) if wanted and good else ()):
            self.send_header(name, str(value))
        self.end_headers()
        if self.command == 'GET':
            try:
                self.wfile.write(part)
            except OSError:      # the player went elsewhere in the film
                self.close_connection = True

    do_HEAD = do_GET

    def log_message(self, *_):
        pass


def give_film(handler=Film):
    """The address of the test film on this Mac. The simulator has the Mac's own network, so it is there for the app too."""
    server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), handler)
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return 'http://127.0.0.1:%d/film.mp4' % server.server_address[1]


def true(*conditions):
    """Whether all of them are true in Kodi."""
    said = look.rpc('XBMC.GetInfoBooleans', {'booleans': list(conditions)})
    return all(said[one] for one in conditions)


def showing(page):
    return true('Window.IsActive(%s)' % page)


def window():
    return look.rpc('GUI.GetProperties', {'properties': ['currentwindow']})['currentwindow']['id']


class Taps:
    wide = False

    def __init__(self, device, words, picture, out, work, step):
        self.device, self.words, self.picture, self.out, self.work, self.step = device, words, picture, Path(out), Path(work), step

    def open(self, kind):
        name = {'film': 'film', 'episode': 'season-2'}[kind]
        (look.by_poster if kind == 'film' else look.builtins)(*next(page[1] for page in look.PAGES if page[0] == name))
        if not look.within(60, lambda: window() == (FILM if kind == 'film' else VIDEOS)):
            raise RuntimeError('the page did not open')
        time.sleep(25)

    def back(self, kind):
        """To the page again, as a person would: Back until nothing lies over it."""
        for _ in range(5):
            if window() == (FILM if kind == 'film' else VIDEOS):
                return True
            look.rpc('Input.Back')
            time.sleep(3)
        return False

    def home(self):
        """Back until Home is there and stays: a page that waited under another one comes up a moment later."""
        for _ in range(8):
            if look.on_home():
                time.sleep(4)
                if look.on_home():
                    return True
            else:
                look.rpc('Input.Back')
                time.sleep(2)
        return False

    def spot(self, x, y):
        """That part of the picture on the Mac's own screen."""
        place = json.loads(keyboard.script(keyboard.SCREEN))
        if not place['screen']:
            raise RuntimeError("the iOS screen was not found in the simulator's window: %s" % place)
        return keyboard.places((0, x, y), self.wide, place['screen'], place['window'])[0]

    def tap(self, name, kind, at=None):
        found = {'tap': name}
        by_keys = kind == 'favourite' and self.wide
        (x, y), white = (None, None), None
        if not by_keys:
            (x, y), white = (at, None) if at else SPOTS[self.device + (' sideways' if self.wide else '')][kind]
        self.picture(name + '-before')
        if white:
            small = self.work / 'page.bmp'
            look.say('sips', '-s', 'format', 'bmp', '-Z', '590', self.out / ('%s-%s-before.png' % (self.device, name)), '--out', small)
            seen = colour(small.read_bytes(), *white)
            if min(seen) < 200:
                raise RuntimeError('Play is not where it was in 1401\'s pictures: the colour there is %s' % (seen,))
        if not by_keys:
            spot = self.spot(x, y)
        page = window()
        before, began, shown = len(self.words()), time.monotonic(), []
        if by_keys:
            found['pressed by'] = "Kodi's own select"
            look.builtins('SetFocus(%d)' % POSTER, 'Action(Select)')
        else:
            keyboard.script(keyboard.MOUSE, *spot)
        pictured = False
        while time.monotonic() - began < SECONDS:
            try:
                now = window()
            except (OSError, RuntimeError) as error:
                now = type(error).__name__
            if not shown or shown[-1][1] != now:
                shown.append([round(time.monotonic() - began, 1), now])
            if now in OURS and now != page and not pictured:      # Favourites is a window of ours too
                pictured = True
                self.picture(name + '-window')
            time.sleep(.2)
        if not pictured:
            self.picture(name + '-no-window')
        said = [line[11:23] + ' ' + line.split('>: ', 1)[-1][:200] for line in self.words()[before:].splitlines() if TELLING.search(line)]
        found.update({'windows': shown, 'a window of ours': any(one in OURS and one != page for _, one in shown), 'ended by the shield': [line for line in said if ENDED in line],
                      'the tap started something': bool(said) or any(one != page for _, one in shown), 'log': said[:40]})
        return found

    def keep(self, data):
        """The film as an imported favourite, as the app itself keeps one."""
        ours = next(data.rglob('%s/startup-ready.json' % look.BOOT)).parent
        (ours / 'imported-favourites.json').write_text(json.dumps({'items': [FAVOURITE], 'sort': 'list'}), encoding='utf-8')

    def favourite(self, data, wrong):
        """A film from an imported list, by our card."""
        self.keep(data)
        self.favourites()
        return self.plays('favourite', wrong)

    def favourites(self):
        look.builtins(*look.TOP, 'RunScript(%s,favourites_page)' % look.BOOT)
        if not look.within(40, lambda: showing(FAVOURITES) and true('Control.IsVisible(%d)' % POSTER)):
            raise RuntimeError('Favourites did not open with the film on it')
        time.sleep(5)

    def held(self, wrong):
        """A finger stays on the film in Favourites: one menu, and one Cancel closes it."""
        found, before = {'tap': 'favourite-held'}, len(self.words())
        found['a menu opens'] = self.hold()
        time.sleep(3)
        found['colours of the menu'] = self.picture('favourite-held')
        found['menus opened'] = sum('Loading skin file' in line and MENU in line for line in self.words()[before:].splitlines())
        found['one menu, not two'] = found['menus opened'] == 1
        if found['a menu opens']:      # without one this would press the film
            look.builtins('SetFocus(%d)' % CANCEL, 'Action(Select)')
        time.sleep(3)
        found['one Cancel leads to Favourites'] = true('!Window.IsActive(%s)' % MENU) and showing(FAVOURITES)
        self.picture('favourite-held-after-cancel')
        wrong += ['favourite-held: not so: ' + what for what in ('a menu opens', 'one menu, not two', 'one Cancel leads to Favourites') if not found[what]]
        for _ in range(3):      # the film after this starts from a clean page
            if showing(MENU):
                look.rpc('Input.Back')
                time.sleep(2)
        return found

    def hold(self):
        keyboard.script(HOLD, *self.spot(*SPOTS[self.device]['favourite'][0]))
        return look.within(10, lambda: showing(MENU))

    def details(self, wrong):
        """Held, View Details, a finger on Play there. The film's page closes as the film starts, so Stop leads to Favourites."""
        name = 'favourite-view-details'
        if not self.hold():
            raise RuntimeError('no menu')
        time.sleep(2)
        look.builtins('SetFocus(%d)' % SECOND, 'Action(Select)')
        if not look.within(90, lambda: window() == FILM):
            raise RuntimeError("the film's page did not open")
        time.sleep(25)
        self.picture(name + '-page')
        small = self.work / 'page.bmp'
        look.say('sips', '-s', 'format', 'bmp', '-Z', '590', self.out / ('%s-%s-page.png' % (self.device, name)), '--out', small)
        (x, _), (side, _) = SPOTS[self.device]['film']
        y = play_at(small.read_bytes(), side, SPOTS[self.device]['film'][1][1])
        if y is None:
            raise RuntimeError('no Play on the film\'s page')
        return self.plays(name, wrong, 'film', (x, y))

    def by_hand(self, wrong):
        """A film that Kodi itself keeps as a favourite stands before the imported ones."""
        look.rpc('Favourites.AddFavourite', dict(BY_HAND, path=GIVEN['film']))
        self.favourites()
        return self.plays('favourite-by-hand', wrong)

    def plays(self, name, wrong, kind='favourite', at=None):
        """Favourites is open, or a film's page over it: a tap on its first poster or on Play, the film in front, Stop, Favourites again, Back to Home."""
        found = self.tap(name, kind, at)
        found['cards'], end = [], time.monotonic() + 90
        try:
            if not found['the tap started something'] and look.video() is None:
                raise RuntimeError('nothing at all happened, so the tap itself may have missed')
            while look.video() is None and time.monotonic() < end:
                for card, button in CARDS + ((MENU, SECOND),):
                    if showing(card):
                        if card not in found['cards']:
                            found['cards'].append(card)
                            self.picture('%s-card-%d' % (name, len(found['cards'])))
                        look.builtins('SetFocus(%d)' % button, 'Action(Select)')
                        time.sleep(5)
                        break
                time.sleep(1)
            if not look.within(30, lambda: look.video() is not None and look.film_at() > 0):
                self.picture(name + '-no-film')
                raise RuntimeError('no film plays')
            time.sleep(4)
            first = look.film_at()
            time.sleep(3)
            found['the film runs'] = look.film_at() > first
            found['the film is in front'] = true('Window.IsActive(fullscreenvideo)', '!Window.IsActive(%s)' % FAVOURITES)
            found['colours of the film'] = self.picture(name + '-film')
            before = len(self.words())
            look.rpc('Player.Stop', {'playerid': look.video()})
            found['Stop leads to Favourites'] = look.within(25, lambda: look.video() is None and showing(FAVOURITES) and true('Control.IsVisible(%d)' % POSTER))
            time.sleep(3)
            found['the same film is marked'] = true('Control.HasFocus(%d)' % POSTER)      # told, not judged
            self.picture(name + '-after-stop')
            found['the screen was still sideways'] = SIDEWAYS in self.words()[before:]      # told, not judged: it may turn faster than the page comes
            look.rpc('Input.Back')
            found['Back leads to Home'] = look.within(20, look.on_home)
            if found['Back leads to Home']:
                time.sleep(4)
                found['Back leads to Home'] = look.on_home()      # and not to another Favourites a moment later
            wrong += [name + ': not so: ' + what for what in ('the film runs', 'the film is in front', 'Stop leads to Favourites', 'Back leads to Home') if not found[what]]
        except Exception as error:      # what was seen until then is kept
            self.picture(name + '-stopped')
            found['failed'] = '%s: %s' % (type(error).__name__, error)
            wrong.append(name + ': ' + found['failed'])
        try:
            if look.video() is not None:
                look.rpc('Player.Stop', {'playerid': look.video()})
        except Exception as error:
            wrong.append('%s: not stopped: %s' % (name, error))
        return found


WELCOME = 'first-run checklist page'      # service.py says it right before the page opens


def leave_welcome(words):
    """Back, once the welcome page is there. Not at the first sight of no Home: that can be the Getting ready screen, and a Back sent then is lost; the page stayed up and the app, which turns only
    after it, rightly stood upright (run 53212817826)."""
    if not look.within(90, lambda: WELCOME in words()):
        raise RuntimeError('no welcome page came')
    time.sleep(3)
    for _ in range(3):
        if look.within(20, lambda: not look.on_home()):
            look.rpc('Input.Back')
        if look.within(20, look.on_home):
            return
    raise RuntimeError('Back did not leave the welcome page')


def tour(device, out, work, data, picture, step, result, turn=None, dress=None, wide=False, *_):
    words = lambda: ''.join(path.read_text(encoding='utf-8', errors='replace') for path in data.rglob('kodi.log'))
    result['taps'] = []
    if not look.within(600, lambda: any(data.rglob('%s/startup-ready.json' % look.BOOT))):
        raise RuntimeError('the first set-up was not over after 10 minutes')
    leave_welcome(words)
    look.within(300, lambda: 'copies made or refreshed' in words())
    look.rpc('Settings.SetSettingValue', {'setting': 'screensaver.mode', 'value': ''})
    look.say('open', '-a', Path(look.say('xcode-select', '-p')) / 'Applications/Simulator.app', '--args', '-CurrentDeviceUDID', result['made'])      # the mouse needs its window
    time.sleep(20)
    taps = Taps(device, words, picture, out, work, step)
    if turn and wide:
        before = words().count(look.TURNED + 'sideways')
        result['turned by'] = turn(True)
        if not look.within(60, lambda: words().count(look.TURNED + 'sideways') > before):
            raise RuntimeError('the pages did not follow the turn')
        time.sleep(15)
        taps.wide = True
        step('held sideways, turned by ' + result['turned by'])
    for name in ('film', 'episode'):
        try:
            taps.open(name)
            found = taps.tap(name, name)
            found['Back leads to the page'] = taps.back(name)
            if not found['the tap started something']:
                result['wrong'].append(name + ': nothing at all happened, so the tap itself may have missed')
            elif found['ended by the shield']:
                result['wrong'].append('%s: %s' % (name, found['ended by the shield'][0]))
            elif not found['a window of ours']:
                result['wrong'].append(name + ': no window of ours in %d s' % SECONDS)
        except Exception as error:
            found = {'tap': name, 'failed': '%s: %s' % (type(error).__name__, error)}
            result['wrong'].append('%s: %s' % (name, found['failed']))
        result['taps'].append(found)
        step(json.dumps(found, ensure_ascii=False))
    def opened(do):
        taps.keep(data)
        taps.favourites()
        return do(result['wrong'])
    looks = [('favourite', lambda: taps.favourite(data, result['wrong'])), ('favourite-by-hand', lambda: taps.by_hand(result['wrong']))]
    if not taps.wide:      # the poster's place is known upright only
        looks[:0] = [('favourite-held', lambda: opened(taps.held)), ('favourite-view-details', lambda: opened(taps.details))]
    for name, do in looks:
        try:
            look.leave_film()
            found = do()
        except Exception as error:
            picture(name + '-failed')
            found = {'tap': name, 'failed': '%s: %s' % (type(error).__name__, error)}
            result['wrong'].append('%s: %s' % (name, found['failed']))
        try:
            if not taps.home():
                result['wrong'].append(name + ': Back does not lead to Home afterwards')
        except Exception as error:
            result['wrong'].append('%s: Home afterwards: %s' % (name, error))
        result['taps'].append(found)
        step(json.dumps(found, ensure_ascii=False))


def main(ipa, device, out):
    out = Path(out).resolve()
    look.LOOKS = (30,)
    GIVEN['film'] = give_film()
    look.SEARCHES = dict(look.SEARCHES, **{'hosted_sources.py': look.SEARCHES['hosted_sources.py'] + FOUND % (FAVOURITE['tmdb'], GIVEN['film'])})
    helper = look.add_helper
    look.add_helper = lambda app: (helper(app), at_once(app))
    look.tour = lambda data, picture, step, result, *more: tour(device, out, out.parent / ('work-' + device), data, picture, step, result, *more)
    return look.main(ipa, device, out, 'pages')


if __name__ == '__main__':
    main(*sys.argv[1:4])
