"""1.6 on the iPhone and the iPad, in Apple's simulator: the steps of "Phones 1.6, what to look at" that are the iPhone's (the Mobile lead's list, 2027-01-01). A Mac with an Apple chip, never a PC.

    python3 scripts/ios_look_phones16.py play <the .ipa> <folder>                      an iPhone: the pages, a show with very many episodes, Play, the card closed, Play again, Stop, Continue, Play on TV opened
    python3 scripts/ios_look_phones16.py turn <the .ipa> <folder>                      an iPad turned while Favourites, a settings section, Sports and How it works are open, while a page closes, while a film plays, and after a row of Home was switched off and on
    python3 scripts/ios_look_phones16.py update <the .ipa> <folder> <the .ipa of 1.5>  an iPhone: 1.5 with a setting, a favourite and a place in a film, then 1.6 over it
    python3 scripts/ios_look_phones16.py judge <folder of folders>                     red when one of them says `wrong`

The first start of a new install, and the circle that stays until the card, are first_start_look.py's.

No site is asked for a film and nobody is signed in (ios_simulator.no_sites). The one film that is found lies on this Mac, and its server counts the questions. Play on a film's page is pressed with the
Mac's mouse, which the device gets as a touch (ios_play_look.py); the cards are answered with Kodi's own "select". It ends with 0; what happened stands in result.json."""
import json
from pathlib import Path
import re
import struct
import sys
import threading
import time

import ios_play_look as play
import ios_simulator as look

LONG = Path(__file__).resolve().parent / 'simulator/long-film.mp4'      # 200 seconds: a place in a film counts from a minute on (own_pipeline.resume_offset)
MATRIX = {'kind': 'movie', 'tmdb': look.FILM_ID, 'title': 'The Matrix', 'year': '1999', 'rank': 1, 'added': 1, 'list': 'Look'}
LONG_SHOW = ('long-show', look.TOP + ('ActivateWindow(videos,plugin://%s?info=seasons&tmdb_type=tv&tmdb_id=37854,return)' % look.TMDB,), 45, 0)      # more than a thousand episodes
ROW = 5001                          # Continue Watching on Home
PLACE = 100
CONTINUE = 'addon_data/plugin.video.kodi.ios.watch/continue.json'
WAITS, READY = "The skin's reload waits until the phone is upright", 'The screen is upright again: the skin is loaded now'      # Kodi r48 (ipad_turn.py, phone_upright.py)
LOADED, EMPTY = 'load skin from: ', (.42, .115)
LAYOUT = re.compile(r'Click at .* in Home\.xml \((\d+) x (\d+) layout\)')
AWAY = 'a second Play starts nothing'      # ios_watch_dialog.second_play
MISSING = re.compile(r"No module named '[^']+'|cannot import name '[^']+'")
PLAY_BUTTON = 8                     # DialogVideoInfo.xml
CANNOT = "Control %d in window %d has been asked to focus, but it can't" % (PLAY_BUTTON, play.FILM)
DRAG = """ObjC.import('CoreGraphics');
function run(a) { %s
  var x = parseFloat(a[0]), y = parseFloat(a[1]), to = parseFloat(a[3]);
  var send = function (kind, at) { $.CGEventPost(0, $.CGEventCreateMouseEvent($(), kind, $.CGPointMake(x, at), 0)); };
  send(5, y); delay(.2); send(1, y); delay(.05);
  for (var i = 1; i <= 20; i++) { send(6, y + (to - y) * i / 20); delay(.015); }      // moved with the button down: a finger that wipes
  send(2, to); delay(.2);
}""" % play.keyboard.FRONT
TAKEN = 12                          # seconds a card may need until it takes a press; it was 68 in run 53245195528, under the circle of Continue
SETTING = 'musicplayer.crossfadealbumtracks'      # Kodi's own, on by default; nothing of ours touches it
TURNS = (('favourites', 'RunScript(%s,favourites_page)' % look.BOOT, 'IOSFavourites.xml', 8), ('section', 'RunScript(%s,section_page,player)' % look.BOOT, 'IOSSection.xml', 8),
         ('sports', 'RunScript(%s,sports)' % look.BOOT, 'IOSSports.xml', 30), ('how-it-works', 'RunScript(%s,how_it_works_page)' % look.BOOT, 'IOSSection.xml', 8))
ROWS, ROW_BUTTON, SHOW, ROW_NAME, ROW_FILLED = 'IOSRows.xml', 9100, 9601, 'Netflix Originals', 'with_networks=213'      # rows_page.py; its title stands in the page as a word's number, so what fills it is looked for; a name was typed here once: text sent while Apple's keyboard is open stops Kodi (run 53274320723)
RENAME, TYPED = 9602, 'two'
KEYS = "function run(a) { Application('System Events').processes.byName('Simulator').frontmost = true; delay(.5); Application('System Events').%s; }"      # as tv_simulator.py does
KEYBOARD = 'tell application "System Events" to tell process "Simulator" to click menu item "Connect Hardware Keyboard" of menu 1 of menu item "Keyboard" of menu "I/O" of menu bar 1'
DRAWN = 'Kodi tablet rows: sideways Home drawn again'      # tablet_home.py
CLOSING = ((.1, True), (.3, False), (.5, True), (.8, False))      # seconds from the turn to Back, and sideways or not: page_turn.py looks every .2 s and needs two looks
BRIGHT = 150                        # of 255, the middle of a whole picture: our pages are black


class Film(play.Film):
    kept, asked = LONG, []


def label(name):
    return look.rpc('XBMC.GetInfoLabels', {'labels': [name]})[name]


def log_of(data):
    return ''.join(path.read_text(encoding='utf-8', errors='replace') for path in data.rglob('kodi.log'))


def tell(step, name, found):
    step('%s: %s' % (name, json.dumps(found, ensure_ascii=False)))


class Steps:
    """One after the other, each from Home. A step that fails is named, and the next one is still tried."""
    def __init__(self, taps, result, step, wrong):
        self.taps, self.result, self.step, self.wrong = taps, result, step, wrong

    def run(self, name, do):
        found = self.result.setdefault('steps of 1.6', {}).setdefault(name, {})
        try:
            do(found)
        except Exception as error:      # noqa: BLE001 - what was seen until then is kept
            found['failed'] = '%s: %s' % (type(error).__name__, error)
            if 'timed out' in str(error):
                self.stands(name)
            self.wrong.append('%s: %s' % (name, found['failed']))
            try:
                self.taps.picture(name + '-failed')
            except Exception:      # noqa: BLE001
                pass
        try:
            if look.video() is not None:
                look.rpc('Player.Stop', {'playerid': look.video()})
                look.within(15, lambda: look.video() is None)
            if not self.taps.home():
                self.wrong.append(name + ': Back does not lead to Home afterwards')
        except Exception as error:      # noqa: BLE001
            self.wrong.append('%s: Home afterwards: %s' % (name, error))
        tell(self.step, name, found)
        return found

    def stands(self, name):
        """Kodi answers nothing: the Mac writes down what each of its threads is waiting for. In the simulator the app is a program of the Mac's own."""
        try:
            number = look.say('pgrep', '-n', '-f', 'CoreSimulator/.*/Kodi.app/').split()[-1]
            look.say('sample', number, '3', '-mayDie', '-file', self.taps.out / (name + '-stands-still.txt'), limit=90)
        except Exception as error:      # noqa: BLE001 - the step is red already
            self.step('%s: where Kodi stands could not be read: %s' % (name, error))

    def need(self, name, found, what, true):
        found[what] = true
        if not true:
            self.wrong.append('%s: not so: %s' % (name, what))


def play_on(taps, picture):
    """Where Play stands on the film's page, as a part of the picture's height; None when it is not to be seen."""
    (_, near), (side, _) = play.SPOTS[taps.device]['film']
    taps.picture(picture)
    small = taps.work / 'page.bmp'
    look.say('sips', '-s', 'format', 'bmp', '-Z', '590', taps.out / ('%s-%s.png' % (taps.device, picture)), '--out', small)
    return play.play_at(small.read_bytes(), side, near)


def film_again(steps, found):
    """The film's page moved down, closed and opened again: what has the focus then, and is Play to be seen? It has to be (the Mobile lead's repair, 2027-01-01)."""
    taps = steps.taps

    def finger():
        for _ in range(2):
            play.keyboard.script(DRAG, *taps.spot(.5, .8), *taps.spot(.5, .3))
            time.sleep(3)
    for way, move in (('a finger', finger), ('SetFocus', lambda: look.builtins('SetFocus(%d)' % look.COLLECTION))):
        name = 'film-' + way.split()[-1].lower()
        taps.open('film')
        told = found[way] = {'Play is seen at first': play_on(taps, name + '-1') is not None}
        move()
        time.sleep(3)
        told['and after the move'] = play_on(taps, name + '-2-moved') is not None
        taps.home()
        before = len(taps.words())
        look.by_poster(*next(page[1] for page in look.PAGES if page[0] == 'film'))
        told['opened again'] = look.within(60, lambda: play.window() == play.FILM)
        time.sleep(2)
        told['Play has the focus'] = play.true('Control.HasFocus(%d)' % PLAY_BUTTON)
        told['the focus is on'] = label('System.CurrentControlID')
        time.sleep(5)
        told['Kodi could not focus Play'] = CANNOT in taps.words()[before:]
        told['Play is seen now'] = play_on(taps, name + '-3-again') is not None
        taps.home()
        steps.need('page', told, 'it opens at its top again', told['Play is seen now'])


def press_play(taps, name):
    """The film's page opened from its poster, and a finger on its Play, wherever that stands."""
    taps.open('film')
    (x, _), _ = play.SPOTS[taps.device]['film']

    y = play_on(taps, name + '-page')
    top = y is not None
    if not top:      # the tour of the pages went down to the collection by Kodi's own command, and the page opened there again (run 53245195528): told, not judged
        look.builtins('SetFocus(%d)' % PLAY_BUTTON)
        time.sleep(3)
        y = play_on(taps, name + '-page-top')
    if y is None:
        raise RuntimeError('no Play on the film\'s page')
    return dict(taps.tap(name, 'film', (x, y)), **{'the page opened at its top': top})


def card_after(found):
    """Seconds from the finger to the first window of ours."""
    return next((at for at, window in found['windows'] if window in play.OURS), None)


def until_it_plays(taps, name, found, wrong, seconds=120):
    """Answers the cards until the film runs -> the cards that came. How long each needed to take the press is told, and red when a person would think it is dead."""
    came, end, pressed = [], time.monotonic() + seconds, {}
    waits = found['a card took the press after'] = {}
    cards = play.CARDS + ((play.MENU, 9811),)      # stopped part-way: Continue Watching, its first row
    while time.monotonic() < end:
        for card in [one for one in pressed if one not in waits and not play.showing(one)]:
            waits[card] = round(time.monotonic() - pressed[card])
            if waits[card] > TAKEN:
                wrong.append('%s: the card %s took the press only after %d s' % (name, card, waits[card]))
        if look.video() is not None and look.film_at() > 0:
            return came
        if play.true('Window.IsActive(contextmenu)'):      # Kodi's own question: Resume from ..., its first row
            came.append('contextmenu')
            look.rpc('Input.Select')
            time.sleep(4)
        for card, button in cards:
            if play.showing(card):
                if card not in came:
                    came.append(card)
                    time.sleep(2)      # the service looks twice a second. The window in front counts: a circle under the card is not seen and takes no press (run 53259067689)
                    if play.window() in play.CIRCLES:
                        found.setdefault('the circle lay over', []).append(card)
                        wrong.append('%s: the circle lies over the card %s' % (name, card))
                    taps.picture('%s-card-%d' % (name, len(came)))
                pressed.setdefault(card, time.monotonic())
                look.builtins('SetFocus(%d)' % button, 'Action(Select)')
                look.within(5, lambda: not play.showing(card))
                break
        time.sleep(1)
    raise RuntimeError('no film plays; the cards that came: %s' % came)


def continued(steps, name, found, place):
    """The first film of Continue Watching on Home: it opens once, at its place, and its server is not asked again and again."""
    taps = steps.taps
    steps.need(name, found, 'the film is in Continue Watching', look.within(90, lambda: int(label('Container(%d).NumItems' % ROW) or 0) > 0))
    look.builtins('SetFocus(%d)' % ROW)
    time.sleep(3)
    taps.picture(name + '-row')
    before = len(taps.words())
    del Film.asked[:]
    look.builtins('SetFocus(%d)' % ROW, 'Action(Select)')
    found['cards'] = until_it_plays(taps, name, found, steps.wrong)
    time.sleep(6)
    found['it began at'] = round(look.film_at() - 6)
    found['questions to the server'] = len(Film.asked)
    found['which ones'] = Film.asked[:12]
    found['opened'] = taps.words()[before:].count('VideoPlayer::OpenFile')
    found['the circle said'] = [line[11:160] for line in taps.words()[before:].splitlines() if 'continue circle' in line][:6]
    taps.picture(name + '-film')
    steps.need(name, found, 'it goes on at its place', look.film_at() >= place - 12)
    steps.need(name, found, 'the film is opened once', found['opened'] == 1)
    steps.need(name, found, 'the server got fewer than 7 questions', found['questions to the server'] < 7)


def reload_waits(steps, name, found):
    """The skin is asked to load again while the film holds the phone sideways: it waits, the film goes on, and after Stop Home stands upright."""
    taps, before = steps.taps, len(steps.taps.words())
    look.builtins('ReloadSkin()')
    steps.need(name, found, 'the reload waits while the film is sideways', look.within(6, lambda: WAITS in taps.words()[before:]))
    at = look.film_at()
    time.sleep(4)
    steps.need(name, found, 'the film goes on', look.video() is not None and look.film_at() > at)
    steps.need(name, found, 'nothing was loaded meanwhile', LOADED not in taps.words()[before:])
    look.rpc('Player.Stop', {'playerid': look.video()})
    steps.need(name, found, 'it is loaded once the phone is upright', look.within(20, lambda: LOADED in taps.words()[before:].partition(READY)[2]))
    found['the rows are back'] = look.within(60, lambda: int(label('Container(%d).NumItems' % ROW) or 0) > 0)
    time.sleep(4)
    found['loaded'] = taps.words()[before:].count(LOADED)
    steps.need(name, found, 'loaded once', found['loaded'] == 1)
    taps.picture(name + '-home-after-reload')
    play.keyboard.script(play.keyboard.MOUSE, *taps.spot(*EMPTY))      # a finger beside the title: Kodi writes the size of the layout this page was loaded with
    time.sleep(6)
    taps.home()      # the picture there opens a card for its film, and Kodi writes its line once that is closed (run 53259067689)
    look.within(10, lambda: LAYOUT.search(taps.words()[before:]))
    size = LAYOUT.search(taps.words()[before:])
    found['the layout of Home'] = size and [int(one) for one in size.groups()]
    steps.need(name, found, 'Home has its upright layout', bool(size) and int(size[1]) < int(size[2]))


def play_steps(taps, result, step):
    steps = Steps(taps, result, step, result['wrong'])
    timing = {}

    def first(found):
        found.update(press_play(taps, 'play'))
        timing['first'] = card_after(found)
        steps.need('play', found, 'the card comes', found['a window of ours'] and not found['ended by the shield'])
        look.rpc('Input.Back')
        steps.need('play', found, 'Back closes the card', look.within(10, lambda: window_is_free()))

    def again(found):
        before = len(taps.words())
        found.update(press_play(taps, 'again'))
        timing['again'] = card_after(found)
        found['the card came after'] = [timing.get('first'), timing['again']]
        steps.need('again', found, 'the second Play is not turned away', AWAY not in taps.words()[before:])
        steps.need('again', found, 'the card comes again', found['a window of ours'] and not found['ended by the shield'])
        found['cards'] = until_it_plays(taps, 'again', found, steps.wrong)
        time.sleep(4)
        at = look.film_at()
        time.sleep(3)
        steps.need('again', found, 'the film runs', look.film_at() > at)
        steps.need('again', found, 'the film is in front', play.true('Window.IsActive(fullscreenvideo)'))
        taps.picture('again-film')
        look.rpc('Player.Seek', {'playerid': look.video(), 'value': {'time': {'hours': 0, 'minutes': PLACE // 60, 'seconds': PLACE % 60, 'milliseconds': 0}}})
        time.sleep(22)
        found['stopped at'] = timing['place'] = round(look.film_at())
        look.rpc('Player.Stop', {'playerid': look.video()})
        steps.need('again', found, 'Stop ends it', look.within(15, lambda: look.video() is None))
        time.sleep(8)      # the app writes down where the film stood
        taps.picture('again-after-stop')

    def go_on(found):
        continued(steps, 'continue', found, timing.get('place', PLACE))
        time.sleep(20)      # long enough to be a second time in the film
        before = len(taps.words())
        look.builtins('RunScript(%s,cast)' % look.BOOT)      # Play on TV: opened only. No TV is on this Mac's network, and nothing is sent
        time.sleep(12)
        found['Play on TV opens'] = {'window': play.window(), 'the film is still there': look.video() is not None,
                                     'log': [line[11:200] for line in taps.words()[before:].splitlines() if 'Play on TV' in line or 'AirPlay' in line or 'Loading skin file' in line][:12]}
        taps.picture('play-on-tv')
        look.rpc('Input.Back')
        time.sleep(3)
    for name, do in (('play', first), ('again', again), ('continue', go_on)):
        steps.run(name, do)


def window_is_free():
    return play.window() not in play.OURS


def brightness(bmp):
    """The middle of all points of a small picture, 0 to 255."""
    start, = struct.unpack_from('<I', bmp, 10)
    return sum(bmp[start:]) / max(1, len(bmp) - start)


class Watcher:
    """Pictures one after the other while the iPad turns: a bright flash lasts less than a second."""
    def __init__(self, made, folder):
        self.made, self.folder, self.over, self.files = made, Path(folder), threading.Event(), []
        self.thread = threading.Thread(target=self.go, daemon=True)

    def go(self):
        while not self.over.is_set() and len(self.files) < 60:
            file = self.folder / ('turning-%02d.png' % len(self.files))
            if look.say('xcrun', 'simctl', 'io', self.made, 'screenshot', file, fail=False) is None and not file.exists():
                break
            self.files.append(file)

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, *_):
        self.over.set()
        self.thread.join(30)

    def brightest(self, kept):
        """(how bright, how many pictures); the brightest one is kept."""
        seen = []
        for file in self.files:
            if file.exists():
                small = self.folder / 'turning.bmp'
                look.say('sips', '-s', 'format', 'bmp', '-Z', '80', file, '--out', small)
                seen.append((brightness(small.read_bytes()), file))
        if not seen:
            return None, 0
        most = max(seen)
        most[1].replace(kept)
        for _, file in seen:
            file.unlink(missing_ok=True)
        return round(most[0]), len(seen)


def turn_steps(taps, data, result, step, turn):
    steps = Steps(taps, result, step, result['wrong'])
    words = taps.words

    def place():
        number = label('System.CurrentControlID')
        return [number, label('Container(%s).Position' % number)]

    def page(name, command, window, seconds):
        def do(found):
            look.builtins(*look.TOP, command)
            if not look.within(60, lambda: play.showing(window)):
                raise RuntimeError('the page did not open')
            time.sleep(seconds)
            look.builtins('Action(Down)', 'Action(Down)')
            time.sleep(2)
            taps.picture(name + '-1-upright')
            for wide, direction in ((True, 'sideways'), (False, 'upright')):
                at, before = place(), words().count(look.TURNED + direction)
                with Watcher(result['made'], taps.work) as watcher:
                    found['turned %s by' % direction] = turn(wide)
                    follow = look.within(60, lambda: words().count(look.TURNED + direction) > before)
                    there = look.within(30, lambda: play.showing(window))
                    time.sleep(3)
                bright, many = watcher.brightest(taps.out / ('%s-%s-brightest-%s.png' % (taps.device, name, direction)))
                found['%s: place before and after' % direction] = [at, place()]
                found['%s: brightest of the pictures meanwhile' % direction] = [bright, many]
                taps.picture('%s-2-%s' % (name, direction))
                steps.need(name, found, 'the pages follow ' + direction, follow)
                steps.need(name, found, 'the page is back ' + direction, there and play.showing(window))
                steps.need(name, found, 'no bright flash on the way ' + direction, bright is None or bright < BRIGHT)
        return do

    def closing(found):
        """A page that is closed while the iPad turns under it: the app lives, the pages follow, and no page is left that Back does not close."""
        _, command, window, seconds = TURNS[0]
        for after, wide in CLOSING:
            direction, told = 'sideways' if wide else 'upright', found.setdefault('Back %.1f s after the turn' % after, {})
            look.builtins(*look.TOP, command)
            if not look.within(60, lambda: play.showing(window)):
                raise RuntimeError('the page did not open')
            time.sleep(seconds)
            before, said = words().count(look.TURNED + direction), []
            by = threading.Thread(target=lambda: said.append(turn(wide)), daemon=True)
            by.start()
            end = time.monotonic() + 60
            while look.is_wide() != wide and time.monotonic() < end:
                time.sleep(.03)
            time.sleep(after)
            look.rpc('Input.Back')
            by.join(90)
            told['turned'] = bool(said)
            told['the pages follow'] = look.within(60, lambda: words().count(look.TURNED + direction) > before)
            time.sleep(8)
            told['a page is there again'] = play.showing(window)      # both are right: Back came before the page stepped aside, or while it was away
            told['Back leads to Home'] = taps.home()
            taps.picture('closing-%d-%s' % (round(after * 10), direction))
            for what in ('turned', 'the pages follow', 'Back leads to Home'):
                steps.need('closing, %.1f s' % after, told, what, told[what])

    def film(found):
        """Turned and turned back while a film plays, then turned and stopped: nothing is loaded during the film, and the pages follow after Stop."""
        look.builtins(*look.TOP, 'PlayMedia(%s)' % play.GIVEN['film'])
        if not look.within(60, lambda: look.video() is not None and look.film_at() > 0):
            raise RuntimeError('no film plays')
        time.sleep(4)
        before = len(words())
        for number, (wide, direction) in enumerate(((True, 'sideways'), (False, 'upright'), (True, 'sideways'))):
            at = look.film_at()
            turn(wide)
            time.sleep(6)
            steps.need('film', found, 'the film goes on, turn %d, %s' % (number + 1, direction), look.video() is not None and look.film_at() > at)
            taps.picture('film-turned-%d-%s' % (number + 1, direction))
        said = words()[before:]
        steps.need('film', found, 'nothing is loaded during the film', LOADED not in said and look.TURNED not in said)
        before = len(words())
        look.rpc('Player.Stop', {'playerid': look.video()})
        steps.need('film', found, 'the pages follow after Stop', look.within(60, lambda: look.TURNED + 'sideways' in words()[before:]))
        time.sleep(12)
        taps.picture('film-after-stop')
        steps.need('film', found, 'Home is there after Stop', look.on_home())

    def rows(found):
        """A row of Home is switched off held upright and on again held sideways: sideways Home follows (the page of its own, tablet_home.py)."""
        there = lambda: ROW_FILLED in ''.join(file.read_text(encoding='utf-8') for file in (home_folder(data) / 'addons/skin.arctic.fuse.3/tablet').glob('*.xml') if file.name in ('Home.xml', 'Includes_Portrait.xml'))
        if not there():
            raise RuntimeError('sideways Home has no row %s to begin with' % ROW_NAME)
        for wide in (False, True):
            direction = 'on again, sideways' if wide else 'off, upright'
            look.builtins(*look.TOP, 'RunScript(%s,customise_rows,tab=home)' % look.BOOT)
            if not look.within(60, lambda: play.showing(ROWS)):
                raise RuntimeError('the page Rows did not open')
            time.sleep(4)
            slot = next((n for n in range(1, 31) if label('Window.Property(row.%d.title)' % n) == ROW_NAME), None)
            if slot is None:
                raise RuntimeError('no row is called %s' % ROW_NAME)
            before = len(words())
            look.builtins('SetFocus(%d)' % (ROW_BUTTON + slot), 'Action(Select)')
            time.sleep(2)
            look.builtins('SetFocus(%d)' % SHOW, 'Action(Select)')
            steps.need('rows', found, 'the switch moved: ' + direction, look.within(15, lambda: label('Window.Property(one.on)') == ('true' if wide else '')))
            taps.picture('rows-switched-' + ('on' if wide else 'off'))
            look.rpc('Input.Back')
            time.sleep(2)
            look.rpc('Input.Back')
            steps.need('rows', found, 'sideways Home is drawn again: ' + direction, look.within(90, lambda: DRAWN in words()[before:]))
            time.sleep(12)
            if not wide:
                steps.need('rows', found, 'Home is there', look.on_home())
                taps.picture('rows-home-upright')
                count = words().count(look.TURNED + 'sideways')
                turn(True)
                steps.need('rows', found, 'the pages follow', look.within(60, lambda: words().count(look.TURNED + 'sideways') > count))
                time.sleep(12)
            taps.picture('rows-home-sideways-' + ('on' if wide else 'off'))      # a person sees the row there; the file says it here
            steps.need('rows', found, 'the sideways page follows: ' + direction, there() == wide)
    def typing(found):
        """A person types a row's new name on a keyboard, and Kodi goes on. (Input.SendText with `done` closes Apple's keyboard from the wrong thread and Kodi stands still: build 1400, ios_keyboard_look.py, and again run 53274320723. Never use it here.)"""
        look.builtins(*look.TOP, 'RunScript(%s,customise_rows,tab=home)' % look.BOOT)
        if not look.within(60, lambda: play.showing(ROWS)):
            raise RuntimeError('the page Rows did not open')
        time.sleep(4)
        slot = next(n for n in range(1, 31) if label('Window.Property(row.%d.title)' % n) == ROW_NAME)
        look.builtins('SetFocus(%d)' % (ROW_BUTTON + slot), 'Action(Select)')
        time.sleep(2)
        look.builtins('SetFocus(%d)' % RENAME, 'Action(Select)')
        time.sleep(5)
        taps.picture('typing-keyboard')
        for connect in (False, True):      # the Mac's keys reach the simulator only with its "hardware keyboard" on
            if connect:
                look.say('osascript', '-e', KEYBOARD, limit=30)
                time.sleep(3)
            look.say('osascript', '-l', 'JavaScript', '-e', KEYS % 'keystroke(a[0])', TYPED, limit=30)
            time.sleep(4)
            taps.picture('typing-typed-%d' % (2 if connect else 1))
            look.say('osascript', '-l', 'JavaScript', '-e', KEYS % 'keyCode(36)', limit=30)      # Return
            if look.within(10, lambda: label('Window.Property(one.title)').endswith(TYPED)):
                break
        steps.need('typing', found, 'the typed name is taken', label('Window.Property(one.title)').endswith(TYPED))
        time.sleep(20)      # the other time it stood still some seconds after the name was there
        look.rpc('JSONRPC.Ping')
        look.rpc('Input.Back')
        time.sleep(2)
        look.rpc('Input.Back')
        steps.need('typing', found, 'Kodi goes on: Home is there', look.within(60, look.on_home))
    for name, do in [(one[0], page(*one)) for one in TURNS] + [('closing', closing), ('film', film), ('rows', rows), ('typing', typing)]:
        found = steps.run(name, do)
        try:
            if look.is_wide():      # the step stopped half-way
                found['turned back by'] = turn(False)
                time.sleep(15)
        except Exception as error:      # noqa: BLE001
            steps.wrong.append('%s: not turned back: %s' % (name, error))


def home_folder(data):
    """Kodi's own folder in the app's: where userdata lies."""
    return next(data.rglob('%s/startup-ready.json' % look.BOOT)).parents[3]


def profile(data):
    """What a person has after a while with 1.5: a changed setting, a favourite, a place in a film."""
    play.leave_welcome(lambda: log_of(data))
    look.rpc('Settings.SetSettingValue', {'setting': SETTING, 'value': False})
    user = home_folder(data) / 'userdata'
    (user / 'addon_data' / look.BOOT / 'imported-favourites.json').write_text(json.dumps({'items': [MATRIX], 'sort': 'list'}), encoding='utf-8')
    file = user / CONTINUE
    file.parent.mkdir(parents=True, exist_ok=True)
    one = {'kind': 'movie', 'tmdb_id': MATRIX['tmdb'], 'title': MATRIX['title'], 'year': MATRIX['year'], 'played': time.time(), 'art': {}, 'position': PLACE, 'total': 200}
    file.write_text(json.dumps({'items': {'movie:%s::' % MATRIX['tmdb']: one}}), encoding='utf-8')
    time.sleep(3)
    look.rpc('Input.Home')
    time.sleep(3)


def update_steps(taps, data, result, step):
    steps = Steps(taps, result, step, result['wrong'])

    def kept(found):
        found['the setting'] = look.rpc('Settings.GetSettingValue', {'setting': SETTING})['value']
        steps.need('kept', found, 'the changed setting is still changed', found['the setting'] is False)
        steps.need('kept', found, 'the welcome page does not come again', look.on_home() and play.WELCOME not in taps.words())
        app = Path(look.say('xcrun', 'simctl', 'get_app_container', result['made'], look.NAME, 'app'))
        note = next(app.rglob('left_out.txt'), None)
        gone = json.loads(note.read_text(encoding='utf-8'))['gone'] if note else []
        skin = home_folder(data) / 'addons/skin.arctic.fuse.3'
        names = [side for name in gone for side in [name] + (['portrait/' + name[len('1080i/'):]] if name.startswith('1080i/') else [])]
        found['parts that 1.6 leaves out'] = len(gone)
        found['the phone has its own skin'] = skin.is_dir()
        left = [name for name in names if (skin / name).is_file()]
        steps.need('kept', found, 'the old parts are gone', bool(gone) and not left)
        if left:
            found['still there'] = left[:5]
        taps.favourites()
        taps.picture('kept-favourites')
        found['the favourite is there'] = True      # favourites() stops this step when it is not

    def place(found):
        continued(steps, 'place', found, PLACE)
        reload_waits(steps, 'place', found)
    steps.run('kept', kept)
    steps.run('place', place)
    steps.run('page', lambda found: film_again(steps, found))


def begin(taps, data, result, first=True):
    """Until Home is free and the simulator's window is there for the mouse."""
    if not look.within(600, lambda: any(data.rglob('%s/startup-ready.json' % look.BOOT))):
        raise RuntimeError('the first set-up was not over after 10 minutes')
    look.rpc('Settings.SetSettingValue', {'setting': 'screensaver.mode', 'value': ''})
    if first:
        play.leave_welcome(taps.words)
        look.within(300, lambda: 'copies made or refreshed' in taps.words())
    look.say('open', '-a', Path(look.say('xcode-select', '-p')) / 'Applications/Simulator.app', '--args', '-CurrentDeviceUDID', result['made'])
    time.sleep(20)


def no_missing(text, result):
    missing = sorted(set(MISSING.findall(text)))
    result['missing modules'] = missing[:10]
    if missing:
        result['wrong'].append('the log misses a module: ' + missing[0])


def main(what, ipa, out, older=''):
    out = Path(out).resolve()
    device = 'ipad' if what == 'turn' else 'iphone'
    work = out.parent / ('work-' + device)
    play.GIVEN['film'] = play.give_film(Film)
    found = play.FOUND.replace('Big.Buck.Bunny.2008', 'The.Matrix.1999') % (look.FILM_ID, play.GIVEN['film'])
    look.SEARCHES = dict(look.SEARCHES, **{'hosted_sources.py': look.SEARCHES['hosted_sources.py'] + found})
    look.LOOKS = (30,) if what != 'play' else look.LOOKS
    if what == 'play':
        at = [one[0] for one in look.PAGES].index('season-2') + 1
        look.PAGES = look.PAGES[:at] + (LONG_SHOW,) + look.PAGES[at:]
        look.RIGHT = dict(look.RIGHT, **{'long-show': (10025,)})
    pages, close = look.tour, look.close

    def tour(data, picture, step, result, turn=None, *more):
        taps = play.Taps(device, lambda: log_of(data), picture, out, work, step)
        try:
            if what == 'play':
                pages(data, picture, step, result, turn, *more)
                begin(taps, data, result, first=False)
                taps.home()
                play_steps(taps, result, step)
            elif what == 'turn':
                begin(taps, data, result)
                taps.keep(data)
                if not turn:
                    raise RuntimeError('nothing here turns the iPad')
                turn_steps(taps, data, result, step, turn)
            else:
                begin(taps, data, result, first=False)
                time.sleep(20)
                update_steps(taps, data, result, step)
        finally:
            no_missing(log_of(data), result)

    def closing(made, kept):
        if what == 'update' and Path(kept).name == 'before-kodi.log':
            profile(Path(look.say('xcrun', 'simctl', 'get_app_container', made, look.NAME, 'data')))
        return close(made, kept)
    look.tour, look.close = tour, closing
    return look.main(ipa, device, out, 'pages', older)


def judge(folder):
    """-> how many things are wrong in all looks under this folder; a look without a result is wrong too."""
    bad = 0
    for one in sorted(path for path in Path(folder).iterdir() if path.is_dir() and not path.name.startswith('work-')):
        file = one / 'result.json'
        wrong = json.loads(file.read_text(encoding='utf-8'))['wrong'] if file.is_file() else ['no result']
        for text in wrong:
            print('::error::%s: %s' % (one.name, text))
        print('%s: %s' % (one.name, 'RED, %d' % len(wrong) if wrong else 'right'))
        bad += len(wrong)
    return bad


if __name__ == '__main__':
    if sys.argv[1] == 'judge':
        sys.exit(int(bool(judge(sys.argv[2]))))
    main(*sys.argv[1:5])
