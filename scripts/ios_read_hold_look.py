"""Kodi's own player rests while a film goes to a TV (Kodi r47, migration/ios-portrait/read_hold.py), in Apple's simulator. Runs on a Mac with an Apple chip, never on a PC.

    python3 scripts/ios_read_hold_look.py <the .ipa> <iphone|ipad> <folder for the pictures> [today]

A film that is made here while it is asked for (moving grey bars, no sound, 663 kB a second, 6 minutes) comes from a server here that gives LINK bytes a second to all its readers together. It
counts what Kodi takes. A second reader beside Kodi stands for the TV: what it gets is what Sir is after.

First the film with the hold never set: paused, Kodi must go on reading, as it does today; Play goes on, a jump lands, Stop is quick. With `today` (a package with an older Kodi) that is all.
Then the same film from another address with the hold: paused, Kodi must take nothing, the second reader gets the whole link, and the same things work; it ends by itself, and a film that is closed
under it closes at once. The two lines in Kodi's log are counted.

In the middle of the hold the app closes the connection its own paused player keeps open (tv/quiet_link.py, 1410), as it does before a film's place is asked for the TV: the server must see it gone,
nothing may come back by itself, and Play must go on. The app's own file does it, in the app; only here Kodi and that file are one program, as on a phone.

A send to a real TV is not in here: no simulator has one. Like ios_simulator.py it always ends with 0; what happened stands in result.json under `hold`."""
import http.server
import json
from pathlib import Path
import re
import struct
import sys
import threading
import time
import urllib.request

import ios_simulator as look

MB = 1024 * 1024
LINK = 3 * MB
WIDE, HIGH, A_SECOND, SECONDS = 256, 144, 12, 360
HOLD, AGAIN = 20, 5                              # airplay.py: HOLD_FOR, HOLD_AGAIN
NONE = MB                                        # what may still come while Kodi rests: the piece it was in
ROOM = 25                                        # MB; a full one holds 35 (run 53206889184)
BEGINS = re.compile(r'Kodi iOS read hold: reading ahead rests, (\d+) MB')
ENDS = re.compile(r'Kodi iOS read hold: over after (\d+) s, (.+)')
CLOSED = re.compile(r'look: connections closed: (\w+)')
CLOSE = 'special://xbmc/addons/%s/close_link.py' % look.COMMANDS
CLOSE_TEXT = """import sys
import xbmc, xbmcvfs
sys.path[:0] = [xbmcvfs.translatePath('special://xbmc/addons/%s/' + part) for part in ('', 'resources/lib/')]
try:
    import quiet_link
    done = quiet_link.cut({('127.0.0.1', int(sys.argv[1]))})
except Exception as error:
    done = type(error).__name__
xbmc.log('look: connections closed: %%s' %% done, xbmc.LOGINFO)
""" % look.BOOT


def add_closer(app):
    """The few lines that ask the app's own file, beside the look's other helper."""
    next(app.rglob('addons/%s/default.py' % look.COMMANDS)).with_name('close_link.py').write_text(CLOSE_TEXT, encoding='utf-8')


class Film:
    """An AVI with plain pictures (I420). Every byte of it can be told from its place, so nothing of its 239 MB is kept."""
    def __init__(self, seconds=SECONDS):
        self.frames, self.one = seconds * A_SECOND, WIDE * HIGH * 3 // 2
        self.step = self.one + 8
        piece = lambda name, data: name + struct.pack('<I', len(data)) + data
        kind = lambda name, what, data: name + struct.pack('<I', len(data) + 4) + what + data
        main = struct.pack('<14I', 1000000 // A_SECOND, self.step * A_SECOND, 0, 0x10, self.frames, 0, 1, self.step, WIDE, HIGH, 0, 0, 0, 0)
        stream = b'vidsI420' + struct.pack('<IHHIIIIIIII4H', 0, 0, 0, 0, 1, A_SECOND, 0, self.frames, self.step, 0xffffffff, 0, 0, 0, WIDE, HIGH)
        picture = struct.pack('<IiiHH4sIiiII', 40, WIDE, HIGH, 1, 12, b'I420', self.one, 0, 0, 0, 0)
        header = kind(b'LIST', b'hdrl', piece(b'avih', main) + kind(b'LIST', b'strl', piece(b'strh', stream) + piece(b'strf', picture)))
        self.index = piece(b'idx1', b''.join(struct.pack('<4sIII', b'00dc', 0x10, 4 + n * self.step, self.one) for n in range(self.frames)))
        pictures = self.frames * self.step
        self.head = b'RIFF' + struct.pack('<I', 4 + len(header) + 12 + pictures + len(self.index)) + b'AVI ' + header + b'LIST' + struct.pack('<I', pictures + 4) + b'movi'
        self.body = len(self.head)
        self.size = self.body + pictures + len(self.index)
        rows = lambda n: b''.join(bytes([40 + 170 * ((row // 12 + n) % 6 == 0)]) * WIDE for row in range(HIGH))
        self.looks = [b'00dc' + struct.pack('<I', self.one) + rows(n) + b'\x80' * (self.one - WIDE * HIGH) for n in range(6)]

    def read(self, at, count):
        made, end = [], min(self.size, at + count)
        while at < end:
            if at < self.body:
                part = self.head[at:end]
            elif at < self.body + self.frames * self.step:
                frame, inside = divmod(at - self.body, self.step)
                part = self.looks[frame // 3 % 6][inside:inside + end - at]
            else:
                inside = at - self.body - self.frames * self.step
                part = self.index[inside:inside + end - at]
            made.append(part)
            at += len(part)
        return b''.join(made)


class Server:
    """Gives `rate` bytes a second to everybody together; whoever reads waits for his turn. took(name): the bytes given for that address."""
    def __init__(self, film, rate=LINK):
        self.film, self.rate, self.lock, self.free, self.given, self.asked, self.busy = film, rate, threading.Lock(), 0.0, {}, {}, {}
        here = self

        class Answer(http.server.BaseHTTPRequestHandler):
            protocol_version = 'HTTP/1.1'
            def log_message(self, *_): pass
            def do_HEAD(self): self.answer(False)
            def do_GET(self): self.answer(True)
            def answer(self, body):
                asked = re.fullmatch(r'bytes=(\d+)-(\d*)', self.headers.get('Range') or '')
                first = int(asked[1]) if asked else 0
                last = min(int(asked[2]) if asked and asked[2] else here.film.size - 1, here.film.size - 1)
                if first > last:
                    self.send_error(416)
                    return
                self.send_response(206 if asked else 200)
                for name, value in (('Content-Type', 'video/x-msvideo'), ('Accept-Ranges', 'bytes'), ('Content-Length', last - first + 1)) + (
                        (('Content-Range', 'bytes %d-%d/%d' % (first, last, here.film.size)),) if asked else ()):
                    self.send_header(name, str(value))
                self.end_headers()
                if body:
                    with here.lock:
                        here.asked.setdefault(self.path, []).append(first)
                        here.busy[self.path] = here.busy.get(self.path, 0) + 1
                try:
                    while body and first <= last:
                        part = here.film.read(first, min(32768, last - first + 1))
                        here.turn(len(part))
                        self.wfile.write(part)
                        first += len(part)
                        with here.lock:
                            here.given[self.path] = here.given.get(self.path, 0) + len(part)
                except OSError:
                    self.close_connection = True      # the reader went to another place
                finally:
                    if body:
                        with here.lock:
                            here.busy[self.path] -= 1

        class Many(http.server.ThreadingHTTPServer):
            daemon_threads = True
            def handle_error(self, *_): pass
            def server_bind(self):
                self.socket.setsockopt(http.server.socketserver.socket.SOL_SOCKET, http.server.socketserver.socket.SO_SNDBUF, 65536)      # what Kodi has not taken does not count as given
                super().server_bind()
        self.server = Many(('127.0.0.1', 0), Answer)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def turn(self, size):
        with self.lock:
            self.free = max(self.free, time.monotonic() - .05) + size / self.rate
            wait = self.free - time.monotonic()
        if wait > 0:
            time.sleep(wait)

    def url(self, name):
        return 'http://127.0.0.1:%d/%s.avi' % (self.server.server_address[1], name)

    def took(self, name):
        with self.lock:
            return self.given.get('/%s.avi' % name, 0)

    def open(self, name):
        """How many answers to that address are not at their end: a connection somebody holds."""
        with self.lock:
            return self.busy.get('/%s.avi' % name, 0)

    def port(self):
        return self.server.server_address[1]

    def close(self):
        self.server.shutdown()
        self.server.server_close()


def beside(url, seconds):
    """What a second reader gets in this time: the TV's share, in bytes a second."""
    got, began = 0, time.monotonic()
    with urllib.request.urlopen(urllib.request.Request(url, headers={'Range': 'bytes=1000000-'}), timeout=20) as answer:
        while time.monotonic() - began < seconds:
            got += len(answer.read(65536))
    return got / (time.monotonic() - began)


class Hold:
    def __init__(self, words, picture, server, found, wrong, share=beside):
        self.words, self.picture, self.server, self.found, self.wrong, self.share = words, picture, server, found, wrong, share
        self.stop = None

    def must(self, true, what):
        self.found[what] = bool(true)
        if not true:
            self.wrong.append('not so: ' + what)
        return bool(true)

    def play(self, name):
        look.builtins(*look.TOP, 'PlayMedia(%s)' % self.server.url(name))
        if not self.must(look.within(60, lambda: look.video() is not None and look.film_at() > 0), name + ': the film plays'):
            raise LookupError(name)
        time.sleep(8)      # more than the 8 seconds of film that Kodi keeps anyway are in its memory then

    def still(self, still):
        look.rpc('Player.PlayPause', {'playerid': look.video(), 'play': not still})

    def reads(self, name, seconds):
        before = self.server.took(name)
        time.sleep(seconds)
        return self.server.took(name) - before

    def both(self, name, when, seconds=8):
        """The second reader beside the paused Kodi: what each of them took, and the second one's part of it. A part, not a speed: a busy Mac does not give LINK (run 53206889184: 2.2 of 3 MB/s)."""
        before = self.server.took(name)
        other = self.share(self.server.url('tv'), seconds) * seconds
        kodi = self.server.took(name) - before
        self.found[when + ': a second reader and the paused Kodi take in %d s, MB' % seconds] = [round(other / MB, 1), round(kodi / MB, 1)]
        return other / max(1, other + kodi), kodi

    def runs(self, seconds=6):
        before = look.film_at()
        time.sleep(seconds)
        return look.film_at() - before

    def jump(self, to):
        look.rpc('Player.Seek', {'playerid': look.video(), 'value': {'time': {'hours': 0, 'minutes': to // 60, 'seconds': to % 60, 'milliseconds': 0}}})
        return look.within(15, lambda: abs(look.film_at() - to) < 12)

    def over(self, what):
        began = time.monotonic()
        look.rpc('Player.Stop', {'playerid': look.video()})
        gone = look.within(15, lambda: look.video() is None)
        self.found[what + ', seconds'] = round(time.monotonic() - began, 1)
        self.must(gone and time.monotonic() - began < 6, what)

    def asking(self):
        """What airplay.hold does during a send: again and again."""
        self.stop = threading.Event()
        def again(stop=self.stop):
            while True:
                look.builtins('ReimaginedReadHold(%d)' % HOLD)
                if stop.wait(AGAIN):
                    return
        look.builtins('ReimaginedReadHold(%d)' % HOLD)
        self.ask = threading.Thread(target=again, daemon=True)
        self.ask.start()

    def asked_enough(self):
        if self.stop:
            self.stop.set()
            self.ask.join(10)
            self.stop = None

    def never_set(self):
        name = 'free'
        self.play(name)
        self.still(True)
        part, kodi = self.both(name, 'without the hold')      # at once: Kodi's memory was full some 15 s after the start, and then it rests by itself
        self.must(kodi > 4 * MB and part < .8, 'without the hold: a paused Kodi reads on and takes from the second reader, as today')
        self.still(False)
        self.must(self.runs() > 3, 'without the hold: Play goes on')
        self.must(self.jump(200), 'without the hold: a jump lands')
        self.must(self.runs() > 3, 'without the hold: it plays after the jump')
        self.picture('free')
        self.over('without the hold: Stop is quick')
        self.must(not BEGINS.search(self.words()) and not ENDS.search(self.words()), 'without the hold: no word of it in the log')

    def closed_by_us(self, name):
        self.found['connections the paused Kodi holds'] = self.server.open(name)
        self.must(self.server.open(name) > 0, 'with the hold: the paused Kodi still holds its connection')
        look.builtins('RunScript(%s,%d)' % (CLOSE, self.server.port()))
        look.within(20, lambda: CLOSED.search(self.words()))
        said = (CLOSED.findall(self.words()) or ['nothing'])[-1]
        self.found['connections the app says it closed'] = said
        self.must(said.isdigit() and int(said) > 0, "the app closes its paused player's connection")
        self.must(look.within(10, lambda: self.server.open(name) == 0), 'the server sees that it is gone')
        time.sleep(8)
        self.must(self.server.open(name) == 0, 'it does not come back while Kodi rests')
        self.still(False)
        self.must(look.within(60, lambda: self.server.open(name) > 0), 'Kodi takes a new connection by itself when it needs one')      # first it plays what it has: 25 MB are 40 s
        self.must(self.runs(15) > 11, 'Play goes on after it')
        self.still(True)
        time.sleep(3)

    def set(self):
        name = 'held'
        self.play(name)
        self.still(True)
        self.asking()
        self.must(look.within(10, lambda: BEGINS.search(self.words())), 'with the hold: the log says that it began')
        time.sleep(2)
        self.found['with the hold: paused, Kodi reads in 25 s, MB'] = round(self.reads(name, 25) / MB, 2)      # longer than one hold: the next one takes over
        here = self.found['with the hold: MB in Kodi as it began to rest'] = int((BEGINS.findall(self.words()) or [999])[-1])
        self.must(here < ROOM and self.found['with the hold: paused, Kodi reads in 25 s, MB'] * MB <= NONE, 'with the hold: a paused Kodi takes nothing, and not because it is full')
        self.must(self.both(name, 'with the hold')[0] > .95, 'with the hold: the second reader has the link for itself')
        self.closed_by_us(name)
        self.must(self.jump(200), 'with the hold: a jump lands')
        self.still(False)
        self.must(self.runs(12) > 8, 'with the hold: Play goes on, for longer than Kodi keeps')
        self.picture('held')
        self.still(True)
        self.asked_enough()
        self.must(look.within(HOLD + 10, lambda: any('reads on' in one[1] for one in ENDS.findall(self.words())[-1:])), 'the hold ends by itself when nobody asks any more')
        self.must(self.reads(name, 6) > 2 * MB, 'after it Kodi reads on')
        self.still(False)
        self.must(self.runs() > 3, 'after it the film plays')
        self.still(True)
        look.builtins('ReimaginedReadHold(%d)' % HOLD)
        begun = len(BEGINS.findall(self.words()))
        look.within(5, lambda: len(BEGINS.findall(self.words())) > begun)
        before = len(ENDS.findall(self.words()))
        look.builtins('ReimaginedReadHold(0)')
        self.must(look.within(6, lambda: any('reads on' in one[1] for one in ENDS.findall(self.words())[before:])), 'the hold is over at once when it is given up')
        before = len(ENDS.findall(self.words()))
        look.builtins('ReimaginedReadHold(%d)' % HOLD)
        time.sleep(3)
        self.over('with the hold: Stop is quick')
        self.must(look.within(10, lambda: any('closed' in one[1] for one in ENDS.findall(self.words())[before:])), 'the log says that the film was closed under it')
        self.must(len(BEGINS.findall(self.words())) == len(ENDS.findall(self.words())), 'every beginning in the log has its end')


def tour(words, picture, result, step, today=False, server=None, share=beside):
    found, wrong = result.setdefault('hold', {}), result['wrong']
    server = server or Server(Film())
    hold = Hold(words, picture, server, found, wrong, share)
    try:
        for part in (hold.never_set,) if today else (hold.never_set, hold.set):
            try:
                part()
            except LookupError:
                picture('stopped-' + part.__name__)
            except Exception as error:
                wrong.append('%s: %s: %s' % (part.__name__, type(error).__name__, error))
                picture('stopped-' + part.__name__)
            finally:
                hold.asked_enough()
                if look.video() is not None:
                    look.rpc('Player.Stop', {'playerid': look.video()})
                    look.within(15, lambda: look.video() is None)
            step('%s: %s' % (part.__name__, json.dumps(found, ensure_ascii=False)))
        look.builtins(*look.TOP)
        time.sleep(4)
        picture('home-after')
    except Exception as error:
        wrong.append('the end: %s: %s' % (type(error).__name__, error))
    finally:
        found['what was asked for'] = {name: places[:30] for name, places in getattr(server, 'asked', {}).items()}
        server.close()


def begin(data, picture, step, result, today):
    """Past the first set-up and the welcome page to Home, as ios_subtitle_look.py."""
    words = lambda: ''.join(path.read_text(encoding='utf-8', errors='replace') for path in data.rglob('kodi.log'))
    if not look.within(600, lambda: any(data.rglob('%s/startup-ready.json' % look.BOOT))):
        raise RuntimeError('the first set-up was not over after 10 minutes')
    if look.within(90, lambda: not look.on_home()):
        time.sleep(3)
        look.rpc('Input.Back')
        look.within(20, look.on_home)
    look.within(300, lambda: 'copies made or refreshed' in words())
    look.rpc('Settings.SetSettingValue', {'setting': 'screensaver.mode', 'value': ''})
    tour(words, picture, result, step, today)


def main(ipa, device, out, which=''):
    look.LOOKS = (30,)
    helper = look.add_helper
    look.add_helper = lambda app: (helper(app), add_closer(app))
    look.tour = lambda data, picture, step, result, *_: begin(data, picture, step, result, which == 'today')
    return look.main(ipa, device, out, 'pages')


if __name__ == '__main__':
    main(*sys.argv[1:5])
