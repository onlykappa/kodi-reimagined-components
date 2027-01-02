"""The letters' height (kodi-21.3-letters-for-r46.patch) and the look at it (ios_letters_look.py), with a stand-in for the Mac and for Kodi."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import contextlib, io, re, struct, tempfile, types, unittest
from pathlib import Path
from unittest import mock

import ios_letters_look as letters
look = letters.look
IOS = Path(__file__).resolve().parents[1] / 'migration/ios-portrait'
PATCH, PORTRAIT = ((IOS / name).read_text(encoding='utf-8') for name in ('kodi-21.3-letters-for-r46.patch', 'kodi-21.3-portrait.patch'))


def page(high, wide=100, tall=1000, deep=4):
    """A dark page with a clock and a white title of so many lines."""
    line = lambda white: (b'\xff' * deep * 30).rjust(wide * deep - 50 * deep, b'\x10').ljust(wide * deep, b'\x10') if white else b'\x10' * wide * deep
    lines = [line(20 < y < 40 or 100 <= y < 100 + high) for y in range(tall)]
    return struct.pack('<2sIHHI', b'BM', 0, 0, 0, 54) + struct.pack('<IiiHHIIiiII', 40, wide, tall, 1, deep * 8, 0, 0, 0, 0, 0, 0) + b''.join(reversed(lines))


class Mac:
    """plain, again: the titles' height in the two cases."""
    def __init__(self, temp, plain=76, again=76, hangs=0, loads=1, late=False, blank=False):
        self.temp, self.plain, self.again, self.hangs, self.loads, self.late, self.blank = Path(temp), plain, again, hangs, loads, late, blank
        self.data, self.clock, self.starts, self.high = self.temp / 'data', 0.0, 0, plain

    def log(self, text):
        self.data.mkdir(exist_ok=True)
        with open(self.data / 'kodi.log', 'a', encoding='utf-8') as handle:
            handle.write(text)

    def launch(self, made, out, helper, step):
        self.starts += 1
        self.high = self.plain
        if self.hangs != 2:
            self.log((letters.LOADED + 'x\n') * self.loads + letters.READY + '9 s\n' + ('warning: %s before\n' % letters.LATE if self.late else ''))

    def builtins(self, *commands):
        if 'ReloadSkin()' in commands:
            self.high = self.again
            self.log(letters.LOADED + 'x\n')

    def say(self, *command, **_):
        if command[0] == 'sips':
            Path(command[-1]).write_bytes(Path(command[-3]).read_bytes())
        return ''

    def page(self, name, commands, seconds, row, picture, prefix=''):
        picture(prefix + name)
        return {'page': prefix + name}

    def main(self, package, device, out, pages):
        out.mkdir(parents=True, exist_ok=True)
        (out.parent / ('work-' + device)).mkdir()      # as the real one: it must not be there
        result = {'made': 'made', 'steps': [], 'pages': [], 'wrong': []}
        self.log(letters.LOADED + 'x\n3 copies made or refreshed\n')
        if self.hangs != 1:
            (self.data / look.BOOT).mkdir(exist_ok=True)
            (self.data / look.BOOT / 'startup-ready.json').write_text('{}')
        if package == 'old.ipa':
            self.plain = 85
        picture = lambda name: (out / ('%s-%s.png' % (device, name))).write_bytes(page(0 if self.blank else self.high))
        try:
            look.tour(self.data, picture, result['steps'].append, result, None)
        except Exception as error:
            result['stopped'] = str(error)
        self.plain = 76 if package == 'old.ipa' else self.plain
        return result

    def go(self, *before):
        time = types.SimpleNamespace(monotonic=lambda: self.clock, sleep=lambda seconds: setattr(self, 'clock', self.clock + seconds))
        with mock.patch.multiple(look, rpc=lambda *a: {}, builtins=self.builtins, time=time, main=self.main, start=self.launch, open_page=self.page, tour=None, LOOKS=look.LOOKS, say=self.say, on_home=lambda: True), \
             mock.patch.object(letters, 'time', time), contextlib.redirect_stdout(io.StringIO()):
            return letters.main('new.ipa', 'iphone', self.temp / 'run/look', *before)


class Look(unittest.TestCase):
    def go(self, *before, **how):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.mac = Mac(temp.name, **how)
        return self.mac.go(*before)

    def test_the_same_height_is_right(self):
        result = self.go()
        self.assertEqual((result['wrong'], result.get('stopped'), self.mac.starts), ([], None, 1))
        self.assertEqual((result['letters']['plain'], result['letters']['again']), ({'home': 76, 'settings': 76}, {'home': 76, 'settings': 76}))
        self.assertEqual(self.go(plain=77)['wrong'], [])        # one line more is the edge of a letter
        self.assertEqual(self.go(plain=43, again=42)['wrong'], [])      # an iPad's Settings

    def test_taller_letters_are_wrong(self):
        self.assertEqual(self.go(plain=85)['wrong'], ['%s: the title is 85 lines high after a plain start and 76 after the skin was loaded again' % name for name in letters.NAMES])

    def test_a_start_that_hangs_is_told(self):
        self.assertIn('the first start hangs', self.go(hangs=1)['stopped'])
        self.assertIn('the plain start hangs: the skin was not loaded after 240 s', self.go(hangs=2)['stopped'])

    def test_what_cannot_be_judged_is_not_green(self):
        self.assertEqual(self.go(loads=2)['wrong'], ['nothing to compare: the plain start loaded the skin 2 times'])
        self.assertIn('cannot be measured', self.go(blank=True)['wrong'][0])
        self.assertIn('Kodi says so itself: ' + letters.LATE, self.go(late=True)['wrong'][0])

    def test_the_pair_shows_before_on_the_left(self):
        result = self.go('old.ipa')
        self.assertEqual(result['wrong'], [])
        self.assertTrue((self.mac.temp / 'run/look/before/iphone-plain-home.png').is_file())
        self.assertEqual(result['before the repair']['letters']['plain'], {'home': 85, 'settings': 85})
        wide, high, lines, deep = letters.rows((self.mac.temp / 'run/look/pair-home.png').read_bytes())
        self.assertEqual((wide, high, deep), (212, 1000, 3))
        self.assertEqual([lines[180][x * 3] for x in (30, 112 + 30)], [0xff, 0x10])      # line 180: still white with 85 lines, dark with 76

    def test_a_title_is_measured_below_the_clock(self):
        self.assertEqual([letters.title(page(high, deep=deep)) for high, deep in ((76, 4), (85, 3), (0, 4))], [76, 85, None])
        self.assertEqual([one[0] for one in letters.PAGES], list(letters.NAMES))


class Repair(unittest.TestCase):
    def test_the_strips_are_asked_for_after_the_start_picture_and_before_the_skin(self):
        part = PATCH[:PATCH.index('diff --git a/xbmc/platform')]
        self.assertLess(part.index('+    KodiIOSStripsBeforeSkin();'), part.index('     if (!skinHandling->LoadSkin(skinId))'))
        self.assertIn(' CServiceBroker::RegisterTextureCache', part[:part.index('+#if')])        # ShowSplash stands above that line in Kodi
        self.assertEqual(part.count('\n-'), 1)         # '--- a/': nothing of Kodi's is taken away

    def test_a_late_answer_is_one_line_in_the_log(self):
        self.assertEqual(PATCH.count(letters.LATE), 1)
        self.assertLess(PATCH.index('const EdgeInsets early'), PATCH.index('   [self setGUIInsetsFromMainThread:NO];'))
        self.assertLess(PATCH.index('   [self setGUIInsetsFromMainThread:NO];'), PATCH.index('const EdgeInsets now'))

    def test_it_still_fits_the_portrait_patch(self):
        """The text around the change in XBMCController.mm is there word for word once the portrait patch is in. Kodi's own text is checked by `git apply --check` in the build."""
        section = re.search(r'diff --git a/xbmc/platform/darwin/ios/XBMCController.mm .*?(?=\ndiff --git |\Z)', PORTRAIT, re.S)[0]
        after = '\n'.join(line[1:] for line in section.split('\n') if line == '' or line[0] in ' +' and not line.startswith('+++'))
        hunk = PATCH[PATCH.index('+++ b/xbmc/platform'):].split('\n@@')[1].split('\n')[1:]
        old = '\n'.join(line[1:] for line in hunk if not line.startswith('+'))
        self.assertIn(old[old.index('  m_debugLogSharingPresenter'):].rstrip(), after)

    def test_only_the_iphone_s_build_takes_it(self):
        script = (IOS / 'build-kodi-ios.sh').read_text(encoding='utf-8')
        places = [script.index(part) for part in (' apply "$HERE/kodi-21.3-portrait.patch"', ' apply --check "$HERE/kodi-21.3-letters-for-r46.patch"', ' apply "$HERE/kodi-21.3-letters-for-r46.patch"', 'ipad_turn.py" "$SRC"')]
        self.assertEqual(places, sorted(places))
        self.assertNotIn('KodiIOSStripsBeforeSkin', PORTRAIT)
        for path in (IOS.parent / 'android').rglob('*.sh'):
            self.assertNotIn('letters-for-r46', path.read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
