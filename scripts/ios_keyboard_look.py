"""Does Apple's keyboard close by its own blue "done" key? A short look on the simulated iPad (the Advisor, 2027-01-01), with a package that is already built.

    python3 scripts/ios_keyboard_look.py <the .ipa> <folder for the pictures>

In the look at 1400 the word came into the field through Kodi's remote control, and then Input.SendText with `done` never answered. Kodi's source (21, IOSKeyboardView.setKeyboardText:closeKeyboard:)
closes the keyboard from the thread of the remote control, which Apple allows on the main thread only; the blue key goes another way, on the main thread. So here the word comes in
without `done`, and the blue key is pressed with the Mac's mouse on the simulator's window, which the iPad gets as a touch:

1. upright, a keyboard of Kodi itself (Skin.SetString);  2. sideways, the Search page with its results, one opened, and back;  3. upright again, the old way with `done`, last because it may hang.

Like ios_simulator.py, whose start and end it uses, it always ends with 0. What happened stands in result.json."""
import json
from pathlib import Path
import re
import statistics
import struct
import sys
import time

import ios_simulator as look

KEPT = 'KodiLookWord'
FEW = .002          # of the picture: the blue key of an open keyboard is .0116 of it sideways and about half of that upright; all other blue on the Search page .0001
FRONT = "Application('System Events').processes.byName('Simulator').frontmost = true; delay(1);"
MOUSE = """ObjC.import('CoreGraphics');
function run(a) { %s
  var p = $.CGPointMake(parseFloat(a[0]), parseFloat(a[1]));
  [[5, .2], [1, .12], [2, .2]].forEach(function (one) {      // moved, left down, left up
    $.CGEventPost(0, $.CGEventCreateMouseEvent($(), one[0], p, 0)); delay(one[1]);
  });
}""" % FRONT
CLICK = "function run(a) { %s Application('System Events').click({at: [Math.round(a[0]), Math.round(a[1])]}); }" % FRONT      # the same with Apple's own words, should the first not be let through
RETURN = "function run() { %s Application('System Events').keyCode(36); }" % FRONT
# The iPad's screen inside the simulator's window: the part that calls itself iOSContentGroup; without one the window itself.
SCREEN = """function run() {
  var w = Application('System Events').processes.byName('Simulator').windows[0];
  var box = function (e) { var p = e.position(), s = e.size(); return [p[0], p[1], s[0], s[1]]; };
  var found = null;
  var walk = function (e, deep) {
    if (found || deep > 4) return;
    try { if (e.subrole() === 'iOSContentGroup') { found = box(e); return; } } catch (no) {}
    try { e.uiElements().forEach(function (one) { walk(one, deep + 1); }); } catch (no) {}
  };
  walk(w, 0);
  return JSON.stringify({screen: found, window: box(w)});
}"""


def blue(bmp):
    """(share of the picture, x, y) of Apple's blue, x and y as parts of its width and height; None without an open keyboard."""
    start, = struct.unpack_from('<I', bmp, 10)
    width, height = struct.unpack_from('<ii', bmp, 18)
    deep = struct.unpack_from('<H', bmp, 28)[0] // 8
    line, tall = (width * deep + 3) // 4 * 4, abs(height)
    red, green, violet = 2, 1, 0
    if struct.unpack_from('<I', bmp, 30)[0] == 3:      # the file says itself where each colour lies
        red, green, violet = ((mask.bit_length() - 1) // 8 for mask in struct.unpack_from('<III', bmp, 54))
    found = []
    for y in range(tall):
        row = bmp[start + y * line:start + y * line + width * deep]
        for x in range(width):
            r, g, b = (row[x * deep + n] for n in (red, green, violet))
            if r < 40 and 90 < g < 150 and b > 225:
                found.append((x, y if height < 0 else tall - 1 - y))
    share = len(found) / (width * tall)
    if share < FEW:
        return None
    return share, (statistics.median(x for x, y in found) + .5) / width, (statistics.median(y for x, y in found) + .5) / tall


def places(key, wide, screen, window):
    """Where that key can lie on the Mac's screen, the likeliest first. The picture of a turned iPad is still an upright one: its top is the left side of what is seen."""
    share, x, y = key
    turned = [(y, 1 - x), (1 - y, x)] if wide else [(x, y)]
    spots = []
    if screen:
        left, top, width, height = screen
        spots += [(left + width * a, top + height * b) for a, b in turned]
    left, top, width, height = window
    title = 28
    return spots + [(left + width * a, top + title + (height - title) * b) for a, b in turned]


def script(text, *words):
    return look.say('osascript', '-l', 'JavaScript', '-e', text, *words, limit=60)


class Keys:
    def __init__(self, picture, work, out, step):
        self.picture, self.work, self.out, self.step = picture, Path(work), Path(out), step

    def seen(self, name):
        """The blue key in a picture of the iPad now."""
        self.picture(name)
        small = self.work / 'blue.bmp'
        look.say('sips', '-s', 'format', 'bmp', '-Z', '590', self.out / ('ipad-%s.png' % name), '--out', small)
        return blue(small.read_bytes())

    def wait(self, name, there, seconds=25):
        end = time.monotonic() + seconds
        while True:
            key = self.seen(name)
            if bool(key) == there or time.monotonic() > end:
                return key
            time.sleep(1)

    def press(self, name, wide):
        """Presses the blue key with the mouse until the keyboard is gone. -> what it took; raises when it stays open."""
        key = self.wait(name + '-before-done', True)
        if not key:
            raise RuntimeError("no blue key on the screen: Apple's keyboard did not open")
        place = json.loads(script(SCREEN))
        spots = places(key, wide, place['screen'], place['window'])
        self.step('%s: the key is at %.3f, %.3f of the picture; the window %s, the spots %s' % (name, key[1], key[2], json.dumps(place), [[round(n) for n in spot] for spot in spots]))
        tries = [('touch %d (%s)' % (number, how), (text, *spot)) for number, spot in enumerate(spots, 1) for how, text in (('mouse', MOUSE), ('click', CLICK))]
        for how, what in tries + [("the Mac's Return key, NOT by a touch", (RETURN,))]:
            try:
                script(*what)
            except Exception as error:
                self.step('%s: %s did not go: %s' % (name, how, str(error)[-200:]))
                continue
            if not self.wait(name + '-after-done', False, 6):
                return 'closed by ' + how
        try:
            look.say('screencapture', '-x', self.out / ('mac-%s.png' % name), limit=30)
        except Exception as error:
            self.step('no picture of the Mac: %s' % str(error)[-200:])
        raise RuntimeError("Apple's keyboard is still open after %d touches and Return" % len(tries))


def kodi_word():
    return look.rpc('XBMC.GetInfoLabels', {'labels': ['Skin.String(%s)' % KEPT]})['Skin.String(%s)' % KEPT]


def asks(keys, name):
    """Kodi's own question for a text, upright."""
    look.builtins('Skin.Reset(%s)' % KEPT)
    time.sleep(1)
    look.builtins('Skin.SetString(%s)' % KEPT)
    if not keys.wait(name + '-asked', True):
        raise RuntimeError("Apple's keyboard did not open")


def part(result, name, do, step):
    found = result['keyboard'][name] = {}
    try:
        do(found)
    except Exception as error:
        found['failed'] = '%s: %s' % (type(error).__name__, error)
        result['wrong'].append('%s: %s' % (name, found['failed']))
    step('%s: %s' % (name, json.dumps(found, ensure_ascii=False)))
    return 'failed' not in found


def tour(data, picture, step, result, turn=None, dress=None, wide=True, alike=None, press=None, work=None, out=None):
    words = lambda: ''.join(path.read_text(encoding='utf-8', errors='replace') for path in data.rglob('kodi.log'))
    result['keyboard'] = {}
    if not look.within(600, lambda: any(data.rglob('%s/startup-ready.json' % look.BOOT))):
        raise RuntimeError('the first set-up was not over after 10 minutes')
    if look.within(90, lambda: not look.on_home()):
        time.sleep(3)
        look.rpc('Input.Back')
        look.within(20, look.on_home)
    look.within(300, lambda: 'copies made or refreshed' in words())
    look.rpc('Settings.SetSettingValue', {'setting': 'screensaver.mode', 'value': ''})
    look.builtins(*look.TOP)
    time.sleep(5)
    keys = Keys(picture, work, out, step)
    made = result['made']
    look.say('open', '-a', Path(look.say('xcode-select', '-p')) / 'Applications/Simulator.app', '--args', '-CurrentDeviceUDID', made)      # the mouse needs its window
    time.sleep(20)

    def upright(found):
        asks(keys, 'upright')
        look.rpc('Input.SendText', {'text': look.WORD, 'done': False})
        found['touch'] = keys.press('upright', False)
        found['the word arrived'] = look.within(15, lambda: kodi_word() == look.WORD)
        if not found['the word arrived']:
            raise RuntimeError('the keyboard closed, but Kodi did not get the word')

    def sideways(found):
        before = words().count(look.TURNED + 'sideways')
        found['turned by'] = turn(True)
        if not look.within(60, lambda: words().count(look.TURNED + 'sideways') > before):
            raise RuntimeError('the pages did not follow the turn')
        time.sleep(15)
        found['search'] = look.search_sideways(lambda name: picture('side-' + name), lambda: found.update(touch=keys.press('side', True)))
        if found['search']['wrong']:
            raise RuntimeError('; '.join(found['search']['wrong']))

    def old_way(found):
        """The remote control's `done`, upright: when this hangs too, it was never the sideways page."""
        if look.is_wide():
            turn(False)
            time.sleep(20)
        asks(keys, 'old-way')
        begun = time.monotonic()
        try:
            look.rpc('Input.SendText', {'text': look.WORD, 'done': True})
            found['Input.SendText with done'] = 'answered after %.1f s' % (time.monotonic() - begun)
        except OSError as error:
            found['Input.SendText with done'] = 'no answer in %.0f s (%s)' % (time.monotonic() - begun, type(error).__name__)
        found['the keyboard is still open'] = bool(keys.wait('old-way-after', False, 10))

    part(result, '1 upright, the blue key', upright, step)
    part(result, '2 sideways, the blue key', sideways, step)
    wrong = len(result['wrong'])
    part(result, '3 upright, done by the remote control', old_way, step)
    del result['wrong'][wrong:]      # only for comparison, no fault of the app
    said = re.search(r'startup timeline: (.*)', words())
    result['first start'] = said[1].strip() if said else 'not in the log'


def main(ipa, out):
    out = Path(out).resolve()
    look.LOOKS = (30,)
    look.tour = lambda *a, **k: tour(*a, work=out.parent / 'work-ipad', out=out, **k)
    return look.main(ipa, 'ipad', out, 'pages')


if __name__ == '__main__':
    main(*sys.argv[1:3])
