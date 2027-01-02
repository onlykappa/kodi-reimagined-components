"""The 1.6 look of the iPhone and iPad (ios_look_phones16.py): what can be tried without a Mac. No Kodi, no network."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json, struct, sys, tempfile, types, unittest, urllib.request, zipfile
from pathlib import Path
from unittest import mock
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import ios_look_phones16 as look16
import ios_play_look as play
import ios_simulator as sim

ROOT = Path(__file__).resolve().parents[1]


def bmp(wide, high, value):
    line = (wide * 3 + 3) // 4 * 4
    return struct.pack('<2sIHHI', b'BM', 54 + line * high, 0, 0, 54) + struct.pack('<IiiHHIIiiII', 40, wide, high, 1, 24, 0, line * high, 0, 0, 0, 0) + bytes([value]) * (line * high)


class Names(unittest.TestCase):
    def test_what_it_looks_for_is_in_the_app(self):
        every = {path.name: path.read_text(encoding='utf-8') for path in (ROOT / 'migration').rglob('*.py') if '__pycache__' not in path.parts}
        text = '\n'.join(every.values())
        for words in (look16.AWAY, 'IOSFavourites.xml', 'IOSSection.xml', 'IOSSports.xml', 'IOSWatchGet.xml', 'left_out.txt', play.WELCOME, sim.TURNED):
            self.assertIn(words, text)
        self.assertIn('continue.json', every['ios_continue.py'])
        self.assertIn("'%d'" % look16.ROW if "'%d'" % look16.ROW in every['portrait.py'] else str(look16.ROW), every['portrait.py'])
        for name, command, window, _ in look16.TURNS:
            self.assertIn("'%s'" % command.split(',')[1].rstrip(')'), every['default.py'] + text, name)

    def test_the_film_is_long_enough_for_a_place(self):
        data = look16.LONG.read_bytes(); at = data.index(b'mvhd')
        scale, length = struct.unpack_from('>II', data, at + 16)
        self.assertGreater(length / scale * .95, look16.PLACE + 30)      # a place near the end counts as finished


class Copy(unittest.TestCase):
    def app(self, folder, packed):
        lib = Path(folder) / 'Kodi.app/AppHome/addons' / sim.BOOT / 'resources/lib'; lib.mkdir(parents=True)
        for name in sim.SEARCHES:
            if packed:
                with zipfile.ZipFile(lib.with_name('lib.zip'), 'a') as z: z.writestr(name, 'A = 1\n'); z.writestr(name + 'c', b'made'); z.writestr('other_%s' % name, 'B = 2\n')
            else:
                (lib / name).write_text('A = 1\n'); (lib / '__pycache__').mkdir(exist_ok=True); (lib / '__pycache__' / (name[:-3] + '.cpython-311.pyc')).write_bytes(b'made')
        return Path(folder), lib

    def test_no_site_is_asked_also_when_our_code_is_one_zip(self):
        for packed in (True, False):
            with self.subTest(packed=packed), tempfile.TemporaryDirectory() as folder:
                app, lib = self.app(folder, packed); sim.no_sites(app)
                for name, text in sim.SEARCHES.items():
                    if packed:
                        with zipfile.ZipFile(lib.with_name('lib.zip')) as z:
                            self.assertEqual(z.read(name).decode(), 'A = 1\n' + text); self.assertNotIn(name + 'c', z.namelist()); self.assertEqual(z.read('other_' + name), b'B = 2\n')
                    else:
                        self.assertTrue((lib / name).read_text().endswith(text)); self.assertEqual(list((lib / '__pycache__').iterdir()), [])

    def test_a_module_that_is_gone_or_there_twice_stops_the_look(self):
        with tempfile.TemporaryDirectory() as folder:
            app, lib = self.app(folder, True)
            with self.assertRaisesRegex(ValueError, '0 files'): sim.write_more(app, 'gone.py', '')
            (lib / 'hosted_sources.py').write_text('')
            with self.assertRaisesRegex(ValueError, '2 files'): sim.no_sites(app)

    def test_the_film_that_is_found_is_the_one_on_the_page(self):
        text = play.FOUND.replace('Big.Buck.Bunny.2008', 'The.Matrix.1999') % (sim.FILM_ID, 'http://127.0.0.1:1/film.mp4')
        line = []
        space = {'_scan': lambda request: None}
        with mock.patch.dict(sys.modules, own_pipeline=types.SimpleNamespace(line=lambda *a: line.append(a[1]))):
            exec(text, space); found = space['_scan']({'tmdb': sim.FILM_ID}); self.assertIsNone(space['_scan']({'tmdb': '1'}))
        self.assertIn('The.Matrix.1999', found['name']); self.assertEqual(len(line), 1)


class Server(unittest.TestCase):
    def test_it_gives_the_long_film_and_counts(self):
        del look16.Film.asked[:]; before = len(play.Film.asked)
        url = play.give_film(look16.Film)
        with urllib.request.urlopen(urllib.request.Request(url, headers={'Range': 'bytes=10-19'})) as answer:
            self.assertEqual((answer.status, answer.read()), (206, look16.LONG.read_bytes()[10:20]))
        self.assertEqual(look16.Film.asked, [('GET', 'bytes=10-19')]); self.assertEqual(len(play.Film.asked), before)


class Judging(unittest.TestCase):
    def test_a_flash_is_bright_and_a_page_is_not(self):
        self.assertLess(look16.brightness(bmp(40, 80, 30)), look16.BRIGHT); self.assertGreater(look16.brightness(bmp(40, 80, 250)), look16.BRIGHT)

    def test_the_card_is_the_first_window_of_ours(self):
        self.assertEqual(look16.card_after({'windows': [[0, 12003], [.4, 10138], [2.1, 13001], [9, 13002]]}), 2.1); self.assertIsNone(look16.card_after({'windows': [[0, 12003]]}))

    def test_missing_modules_are_red(self):
        result = {'wrong': []}; look16.no_missing("x\nModuleNotFoundError: No module named 'weather'\n", result); self.assertEqual(len(result['wrong']), 1)
        result = {'wrong': []}; look16.no_missing('all is well', result); self.assertEqual(result['wrong'], [])

    def test_one_red_look_or_one_without_a_result_is_red(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch('builtins.print'):
            for name, wrong in (('play', []), ('turn', ['a'])): (Path(folder) / name).mkdir(); (Path(folder) / name / 'result.json').write_text(json.dumps({'wrong': wrong}))
            self.assertEqual(look16.judge(folder), 1); (Path(folder) / 'update').mkdir(); self.assertEqual(look16.judge(folder), 2)


class Going(unittest.TestCase):
    def taps(self): return types.SimpleNamespace(picture=lambda name: self.pictures.append(name) or 99, home=lambda: True, words=lambda: self.log, favourites=lambda: None)

    def setUp(self):
        self.pictures, self.log, self.now = [], '', [0.0]
        clock = types.SimpleNamespace(monotonic=lambda: self.now[0], sleep=lambda s: self.now.__setitem__(0, self.now[0] + s), time=lambda: 1.0)
        for module in (look16, sim, play):
            one = mock.patch.object(module, 'time', clock); one.start(); self.addCleanup(one.stop)

    def test_a_step_that_fails_is_said_and_the_next_one_runs(self):
        result = {'wrong': []}; steps = look16.Steps(self.taps(), result, lambda text: None, result['wrong'])
        def bad(found): raise RuntimeError('no card')
        with mock.patch.object(sim, 'video', lambda: None):
            steps.run('one', bad); steps.run('two', lambda found: steps.need('two', found, 'it goes', True))
        self.assertEqual(result['wrong'], ['one: RuntimeError: no card']); self.assertEqual(result['steps of 1.6']['two'], {'it goes': True})

    def go_on(self, at, asked, opened):
        """Continue: the card Continue Watching comes, then the film."""
        state = {'plays': False, 'card': True}
        def builtins(*commands):
            if commands[0] == 'SetFocus(9811)': state.update(plays=True, card=False); self.log += 'VideoPlayer::OpenFile\n' * opened; look16.Film.asked.extend([('GET', '')] * asked)
        result = {'wrong': []}; steps = look16.Steps(self.taps(), result, lambda text: None, result['wrong']); found = {}
        with mock.patch.multiple(sim, builtins=builtins, video=lambda: 1 if state['plays'] else None, film_at=lambda: at + 6, rpc=lambda *a: {next(iter(a[1]['labels'])): '1'}), \
                mock.patch.multiple(play, true=lambda *a: False, showing=lambda card: state['card'] and card == play.MENU):
            look16.continued(steps, 'continue', found, 100)
        return result['wrong'], found

    def test_continue_goes_on_at_its_place_once_and_with_few_questions(self):
        wrong, found = self.go_on(100, 3, 1); self.assertEqual(wrong, []); self.assertEqual((found['it began at'], found['cards'], found['questions to the server']), (100, [play.MENU], 3))

    def test_from_the_start_or_opened_twice_or_many_questions_is_red(self):
        self.assertEqual([len(self.go_on(*one)[0]) for one in ((0, 3, 1), (100, 3, 2), (100, 7, 1))], [1, 1, 1])

    def test_a_card_that_takes_no_press_for_a_minute_is_red(self):
        for dead, red in ((3, 0), (60, 1)):
            with self.subTest(dead=dead):
                began, wrong, found = self.now[0], [], {}
                with mock.patch.multiple(sim, video=lambda: 1 if self.now[0] - began > dead else None, film_at=lambda: 9, builtins=lambda *a: None), \
                        mock.patch.multiple(play, true=lambda *a: False, showing=lambda card: card == 'IOSWatchGet.xml' and self.now[0] - began < dead):
                    self.assertEqual(look16.until_it_plays(self.taps(), 'x', found, wrong), ['IOSWatchGet.xml'])
                self.assertEqual(len(wrong), red, (found, wrong))

    def test_no_film_says_which_cards_came(self):
        with mock.patch.object(sim, 'video', lambda: None), mock.patch.multiple(play, true=lambda *a: False, showing=lambda card: False):
            with self.assertRaisesRegex(RuntimeError, 'no film plays'): look16.until_it_plays(self.taps(), 'x', {}, [])

    def test_the_older_one_gets_its_profile_before_it_is_closed(self):
        ran = []
        def main(ipa, device, out, pages, older): ran.append((device, older)); sim.close('made', Path('before-kodi.log')); sim.close('made', Path('again-1-kodi.log'))
        with mock.patch.multiple(sim, main=main, close=lambda made, kept: ran.append(kept.name), say=lambda *a, **k: 'data', tour=sim.tour, SEARCHES=sim.SEARCHES, LOOKS=sim.LOOKS, PAGES=sim.PAGES, RIGHT=sim.RIGHT), \
                mock.patch.object(look16, 'profile', lambda data: ran.append('profile')):
            look16.main('update', 'new.ipa', 'out', 'old.ipa')
        self.assertEqual(ran, [('iphone', 'old.ipa'), 'profile', 'before-kodi.log', 'again-1-kodi.log'])

    def test_the_long_show_is_among_the_pages(self):
        seen = []
        with mock.patch.multiple(sim, main=lambda *a: seen.append(([one[0] for one in sim.PAGES], sim.RIGHT['long-show'])), tour=sim.tour, close=sim.close, SEARCHES=sim.SEARCHES, LOOKS=sim.LOOKS, PAGES=sim.PAGES, RIGHT=sim.RIGHT):
            look16.main('play', 'new.ipa', 'out')
        self.assertIn('long-show', seen[0][0]); self.assertNotIn('long-show', [one[0] for one in sim.PAGES])


if __name__ == '__main__':
    unittest.main()
