"""Are the letters as tall after a plain start as after the skin was loaded again? (the Advisor, 2027-01-01, for 1.6). Runs on a Mac with an Apple chip, never on a PC.

    python3 scripts/ios_letters_look.py <the .ipa> <iphone|ipad> <folder for the pictures> [<the .ipa before the repair>]

Kodi gives the letters their size while it loads the skin. Up to r45 it did not know the free strips at the screen's top and foot then, and all letters were 12 % too tall until the next load
(iPhone, run 53188213409: "Home" 85 points instead of 76). kodi-21.3-letters-for-r46.patch asks for the strips before that.

The first start sets the app up. The second one is a plain start, in which the skin is loaded once: Home and Settings are pictured. Then the skin is loaded again and both are pictured once more.
The titles must have the same height both times. On an iPad the fault is 4 % and its titles are small, so it is one line of the picture, which is also the edge of a letter: there only
Kodi's own word below counts.

Wrong is also: a start that hangs (the new call waits for iOS's main thread, so this is the danger of the repair), Kodi's own word that the strips came too late, a title that cannot be measured.

With the package from before the repair the same is done with it first, only to have its pictures: pair-home.png and pair-settings.png show both plain starts side by side, before on the left.
Like ios_simulator.py it always ends with 0. What happened stands in result.json under `letters`."""
import json
from pathlib import Path
import shutil
import struct
import sys
import time

import ios_simulator as look

LATE = 'Letters: the free strips were not known'      # kodi-21.3-letters-for-r46.patch
LOADED, READY = 'load skin from: ', 'startup timeline: '
NAMES = ('home', 'settings')
PAGES = tuple(one for one in look.PAGES if one[0] in NAMES)
HANGS = 240                                     # seconds; a plain start takes about 10 in the simulator
WHITE, MANY = 225, 12
SAME = .02                                      # of the height; the fault is .12


def rows(bmp):
    """(width, height, the lines of a BMP from the top, bytes for each point)."""
    start, = struct.unpack_from('<I', bmp, 10)
    width, height = struct.unpack_from('<ii', bmp, 18)
    deep = struct.unpack_from('<H', bmp, 28)[0] // 8
    long = (width * deep + 3) // 4 * 4
    lines = [bmp[start + y * long:start + y * long + width * deep] for y in range(abs(height))]
    return width, abs(height), lines[::-1] if height > 0 else lines, deep


def title(bmp):
    """How many lines the page's white title is high: the first white writing at the left, below the clock. None when there is none."""
    width, height, lines, deep = rows(bmp)
    begun = None
    for y in range(int(height * .057), int(height * .3)):
        line = lines[y]
        white = sum(min(line[x * deep:x * deep + 3]) > WHITE for x in range(int(width * .04), int(width * .5)))
        if white > MANY:
            begun = y if begun is None else begun
        elif begun is not None:
            if y - begun > height * .008:
                return y - begun
            begun = None
    return None


def beside(left, right):
    """Two pictures in one BMP, a light line between them."""
    (wide, high, one, deep), (wide_2, high_2, other, deep_2) = rows(left), rows(right)
    high, gap = min(high, high_2), 12
    plain = lambda line, many: line if many == 3 else b''.join(line[x:x + 3] for x in range(0, len(line), many))
    lines = [plain(one[y], deep) + b'\xd0' * (3 * gap) + plain(other[y], deep_2) for y in range(high)]
    fill = b'\0' * (-len(lines[0]) % 4)
    body = b''.join(line + fill for line in reversed(lines))
    return struct.pack('<2sIHHI', b'BM', 54 + len(body), 0, 0, 54) + struct.pack('<IiiHHIIiiII', 40, wide + gap + wide_2, high, 1, 24, 0, len(body), 2835, 2835, 0, 0) + body


def bmp(png, work, points=None):
    made = Path(work) / 'letters.bmp'
    look.say('sips', '-s', 'format', 'bmp', *(['-Z', str(points)] if points else []), png, '--out', made)
    return made.read_bytes()


def tour(out, work, device, data, picture, step, result, *_):
    made, letters = result['made'], result.setdefault('letters', {})
    words = lambda: ''.join(path.read_text(encoding='utf-8', errors='replace') for path in data.rglob('kodi.log'))

    def home(name):
        if not look.within(60, look.on_home):
            look.rpc('Input.Back')
            if not look.within(20, look.on_home):
                picture(name + '-not-home')
                raise RuntimeError(name + ': not on Home')

    def pages(name):
        letters[name] = {}
        for one in PAGES:
            page = look.open_page(*one, picture, name + '-')
            letters[name][one[0]] = title(bmp(out / ('%s-%s-%s.png' % (device, name, one[0])), work))
            step('%s: %s, title %s lines high' % (name, json.dumps(page, ensure_ascii=False), letters[name][one[0]]))
            result['pages'].append(page)
            if 'failed' in page:
                result['wrong'].append('%s: %s' % (page['page'], page['failed']))

    if not look.within(600, lambda: any(data.rglob('%s/startup-ready.json' % look.BOOT))):
        picture('setup-not-over')
        raise RuntimeError('the first start hangs: its set-up was not over after 10 minutes')
    if look.within(90, lambda: not look.on_home()):
        time.sleep(3)
        look.rpc('Input.Back')
    home('first')
    look.within(300, lambda: 'copies made or refreshed' in words())
    look.say('xcrun', 'simctl', 'terminate', made, look.NAME, fail=False)
    time.sleep(3)
    for path in data.rglob('kodi.log'):
        shutil.move(str(path), str(out / 'kodi-first.log'))

    look.start(made, out, None, step)
    begun = time.monotonic()
    if not look.within(HANGS, lambda: READY in words()):
        picture('plain-hangs')
        raise RuntimeError('the plain start hangs: %s after %d s' % ('the skin was not loaded' if LOADED not in words() else 'the app\'s own start was not over', HANGS))
    letters['the plain start took'] = round(time.monotonic() - begun)
    home('plain')
    look.rpc('Settings.SetSettingValue', {'setting': 'screensaver.mode', 'value': ''})
    pages('plain')
    loads = words().count(LOADED)
    if loads != 1:
        result['wrong'].append('nothing to compare: the plain start loaded the skin %d times' % loads)
    look.builtins(*look.TOP)
    time.sleep(2)
    look.builtins('ReloadSkin()')
    if not look.within(60, lambda: words().count(LOADED) > loads):
        raise RuntimeError('the skin was not loaded again')
    time.sleep(15)
    home('again')
    pages('again')
    for name in NAMES:
        plain, again = letters['plain'][name], letters['again'][name]
        if not plain or not again:
            result['wrong'].append('%s: its title cannot be measured (%s and %s)' % (name, plain, again))
        elif abs(plain - again) > max(1, again * SAME):
            result['wrong'].append('%s: the title is %d lines high after a plain start and %d after the skin was loaded again' % (name, plain, again))
    late = [line[line.index(LATE):] for line in words().splitlines() if LATE in line]
    if late:
        result['wrong'].append('Kodi says so itself: ' + late[0])


def main(ipa, device, out, before=None):
    out = Path(out).resolve()
    look.LOOKS = (30,)
    of_look = out.parent / ('work-' + device)

    def one(package, folder):
        shutil.rmtree(of_look, ignore_errors=True)
        look.tour = lambda *more: tour(folder, of_look, device, *more)
        return look.main(package, device, folder, 'pages')
    first = out.with_name(out.name + '-before')      # beside it: both runs then work in the same folder
    older = one(before, first) if before else None
    result = one(ipa, out)
    if older is not None:
        result['before the repair'] = {'letters': older.get('letters'), 'wrong': older['wrong'], 'stopped': older.get('stopped')}
        for name in NAMES:
            file = '%s-plain-%s.png' % (device, name)
            try:
                made = of_look / 'pair.bmp'
                made.write_bytes(beside(bmp(first / file, of_look, 1400), bmp(out / file, of_look, 1400)))
                look.say('sips', '-s', 'format', 'png', made, '--out', out / ('pair-%s.png' % name))
            except Exception as error:      # the pair is for the eye; what is right or wrong is known already
                result['steps'].append('no pair of %s: %s' % (name, error))
        first.rename(out / 'before')
        (out / 'result.json').write_text(json.dumps(result, indent=1), encoding='utf-8')
    return result


if __name__ == '__main__':
    main(*sys.argv[1:5])
