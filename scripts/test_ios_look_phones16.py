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
    def taps(self): return types.SimpleNamespace(out=Path('.'), picture=lambda name: self.pictures.append(name) or 99, home=lambda: True, words=lambda: self.log, favourites=lambda: None)

    def setUp(self):
        self.pictures, self.log, self.now = [], '', [0.0]
        front = mock.patch.object(play, 'window', lambda: 13004); front.start(); self.addCleanup(front.stop)      # a card of ours is in front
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

    def reload(self, waits=True, size='1080 x 2090', again=1):
        state = {'plays': True}
        def builtins(*commands):
            self.assertEqual(commands, ('ReloadSkin()',)); self.log += look16.WAITS if waits else look16.LOADED
        def rpc(what, more):
            if what == 'Player.Stop': state['plays'] = False; self.log += '\n%s, as asked\n' % look16.READY + 'x load skin from: a\n' * again
            return {next(iter(more['labels'])): '1'} if 'labels' in more else None
        self.log = 'load skin from: the start\n'; result = {'wrong': []}; found = {}
        def finger(*spot): self.assertEqual(spot[1:], (1, 2)); self.log += 'Click at 454 x 240 in Home.xml (%s layout): control 9000 (handled)\n' % size
        taps = self.taps(); taps.spot = lambda x, y: (1, 2)
        with mock.patch.object(play.keyboard, 'script', finger), mock.patch.multiple(sim, builtins=builtins, rpc=rpc, video=lambda: 1 if state['plays'] else None, film_at=lambda: self.now[0]):
            look16.reload_waits(look16.Steps(taps, result, lambda text: None, result['wrong']), 'place', found)
        return result['wrong']

    def test_a_reload_during_a_film_waits_and_home_is_upright(self):
        self.assertEqual(self.reload(), [])
        self.assertEqual(len(self.reload(size='1920 x 1080')), 1); self.assertEqual(len(self.reload(again=2)), 1)
        self.assertIn('place: not so: the reload waits while the film is sideways', self.reload(waits=False))
        kodi = ''.join((ROOT / 'migration/ios-portrait' / name).read_text(encoding='utf-8') for name in ('ipad_turn.py', 'phone_upright.py'))
        self.assertIn(look16.WAITS, kodi); self.assertIn(look16.READY, kodi)

    def test_a_circle_over_the_card_is_red(self):
        for front, red in ((10160, 1), (13004, 0)):
            over = bool(red)
            began, wrong, found = self.now[0], [], {}
            with mock.patch.multiple(sim, video=lambda: 1 if self.now[0] - began > 4 else None, film_at=lambda: 9, builtins=lambda *a: None), \
                    mock.patch.multiple(play, true=lambda text: text == 'Window.IsActive(busydialognocancel)', window=lambda: front, showing=lambda card: card == 'IOSStreamQuality.xml' and self.now[0] - began < 4):
                look16.until_it_plays(self.taps(), 'x', found, wrong)
            self.assertEqual(len(wrong), red, wrong); self.assertEqual('the circle lay over' in found, over)

    def test_the_film_s_page_opened_again_must_stand_at_its_top(self):
        done, seen = [], iter([.5, None, None] * 2); found = {}
        taps = self.taps(); taps.spot = lambda x, y: (x, y); taps.open = lambda kind: done.append('open')
        def again(*commands): done.append('again'); self.log += look16.CANNOT
        with mock.patch.object(look16, 'play_on', lambda taps, name: next(seen)), mock.patch.object(play.keyboard, 'script', lambda *a: done.append(a[1:])), \
                mock.patch.multiple(play, window=lambda: play.FILM, true=lambda text: text == 'Control.HasFocus(8)'), \
                mock.patch.multiple(sim, by_poster=again, builtins=lambda *a: done.append(a), rpc=lambda *a: {a[1]['labels'][0]: '5104'}):
            result = {'wrong': []}; look16.film_again(look16.Steps(taps, result, lambda text: None, result['wrong']), found)
        self.assertEqual(result['wrong'], ['page: not so: it opens at its top again'] * 2)
        self.assertEqual(done, ['open', (.5, .8, .5, .3), (.5, .8, .5, .3), 'again', 'open', ('SetFocus(5104)',), 'again'])
        self.assertEqual(found['a finger'], found['SetFocus']); self.assertEqual(found['SetFocus'], {'Play is seen at first': True, 'and after the move': False, 'opened again': True,
                         'Play has the focus': True, 'the focus is on': '5104', 'Kodi could not focus Play': True, 'Play is seen now': False, 'it opens at its top again': False})

    def turning(self, follows=True, stuck=False, during='', dies=False):
        """The two steps of the iPad beside the pages: one closes while the iPad turns, and it turns while a film plays."""
        kodi = {'wide': False, 'page': False, 'film': None, 'pages': False, 'backs': []}
        def loaded():
            if follows and kodi['film'] is None and kodi['pages'] != kodi['wide']: kodi['pages'] = kodi['wide']; self.log += look16.look.TURNED + ('sideways' if kodi['wide'] else 'upright') + '\n'
        def turn(wide): kodi['wide'] = wide; self.log += during if kodi['film'] is not None else ''; kodi.update(film=None if dies else kodi['film']); loaded(); return 'by hand'
        def builtins(*commands):
            if 'PlayMedia' in commands[-1]: kodi['film'] = self.now[0]
            if 'favourites_page' in commands[-1]: kodi['page'] = True
        def rpc(what, more=None):
            if what == 'Input.Back': kodi['page'] = stuck; kodi['backs'].append(kodi['wide'])
            if what == 'Player.Stop': kodi['film'] = None; loaded()
        taps = self.taps(); taps.home = lambda: not kodi['page']
        result = {'wrong': [], 'made': 'x'}
        class Now:
            def __init__(self, target, daemon): self.start = target
            def join(self, seconds): pass
        with mock.patch.object(look16, 'TURNS', look16.TURNS[:1]), mock.patch.object(look16, 'threading', types.SimpleNamespace(Thread=Now)), mock.patch.dict(play.GIVEN, film='http://x/film.mp4'), \
                mock.patch.object(look16.Steps, 'run', lambda steps, name, do, run=look16.Steps.run: run(steps, name, do) if name in ('closing', 'film') else {}), \
                mock.patch.multiple(sim, builtins=builtins, rpc=rpc, is_wide=lambda: kodi['wide'], on_home=lambda: not kodi['page'], video=lambda: None if kodi['film'] is None else 1, film_at=lambda: self.now[0] - kodi['film'] + 1), \
                mock.patch.object(play, 'showing', lambda window: kodi['page']):
            look16.turn_steps(taps, Path('.'), result, lambda text: None, turn)
        return result['wrong'], kodi

    def test_a_page_closed_in_the_turn_and_a_turn_during_a_film(self):
        wrong, kodi = self.turning(); self.assertEqual(wrong, []); self.assertEqual(kodi['backs'], [True, False, True, False]); self.assertFalse(kodi['wide'])
        self.assertIn('closing, 0.1 s: not so: Back leads to Home', self.turning(stuck=True)[0])
        self.assertIn('film: not so: the pages follow after Stop', self.turning(follows=False)[0])
        self.assertEqual(self.turning(during=look16.LOADED)[0], ['film: not so: nothing is loaded during the film'])
        self.assertTrue([text for text in self.turning(dies=True)[0] if text.startswith('film: ')])

    def switching(self, drawn=True):
        """The Rows page, a made-up one: what is switched there goes into the sideways page when it is drawn again."""
        with tempfile.TemporaryDirectory() as folder:
            tablet = Path(folder) / 'addons/skin.arctic.fuse.3/tablet'; tablet.mkdir(parents=True); home = tablet / 'Home.xml'; home.write_text('<label>$LOCALIZE[1]</label>with_networks=213')
            kodi = {'wide': False, 'page': '', 'on': True}
            def turn(wide): kodi['wide'] = wide; self.log += look16.look.TURNED + ('sideways' if wide else 'upright') + '\n'; return 'by hand'
            def builtins(*commands):
                if 'customise_rows' in commands[-1]: kodi['page'] = 'list'
                elif commands[0] == 'SetFocus(9102)': kodi['page'] = 'row'
                elif commands[0] == 'SetFocus(9601)' and kodi['page'] == 'row': kodi['on'] = not kodi['on']
            def rpc(what, more=None):
                if what == 'Input.Back' and kodi['page'] == 'row': kodi['page'] = 'list'
                elif what == 'Input.Back' and kodi['page']:
                    kodi['page'] = ''
                    if drawn: home.write_text('<label>$LOCALIZE[1]</label>with_networks=213' if kodi['on'] else '<label>Popular</label>'); self.log += look16.DRAWN + ', 2 files\n'
            def label(name):
                found = look16.re.fullmatch(r'Window\.Property\(row\.(\d+)\.title\)', name)
                return (['Continue', 'Netflix Originals'] + [''] * 40)[int(found[1]) - 1] if found else 'true' if kodi['on'] else ''
            result = {'wrong': [], 'made': 'x'}
            with mock.patch.object(look16, 'TURNS', ()), mock.patch.object(look16.Steps, 'run', lambda steps, name, do, run=look16.Steps.run: run(steps, name, do) if name == 'rows' else {}), \
                    mock.patch.object(look16, 'label', label), mock.patch.object(look16, 'home_folder', lambda data: data), mock.patch.object(play, 'showing', lambda window: bool(kodi['page'])), \
                    mock.patch.multiple(sim, builtins=builtins, rpc=rpc, is_wide=lambda: kodi['wide'], on_home=lambda: not kodi['page'], video=lambda: None):
                look16.turn_steps(self.taps(), Path(folder), result, lambda text: None, turn)
            return result['wrong'], kodi

    def test_a_row_switched_off_and_on_sideways_too(self):
        wrong, kodi = self.switching(); self.assertEqual(wrong, []); self.assertTrue(kodi['on']); self.assertFalse(kodi['wide'])
        self.assertIn('rows: not so: the sideways page follows: off, upright', self.switching(drawn=False)[0])
        every = ''.join(path.read_text(encoding='utf-8') for path in (ROOT / 'migration').rglob('*.py') if path.name in ('rows_page.py', 'tablet_home.py'))
        for words in (look16.DRAWN, "NAME='IOSRows.xml'", '=9100,', '=9601,9602,'): self.assertIn(words, every)
        held = (ROOT / 'migration/ios/userdata/addon_data/script.skinvariables/nodes/skin.arctic.fuse.3/skinvariables-shortcut-homewidgets.json').read_text(encoding='utf-8')
        self.assertTrue([one for one in __import__('json').loads(held) if one.get('label') == look16.ROW_NAME and look16.ROW_FILLED in one.get('path', '')])

    def typed(self, keys=True, stops=False):
        """A made-up keyboard: the Mac's keys arrive only after its menu was used."""
        kodi, self.said = {'page': '', 'name': 'Netflix Originals', 'field': None, 'keys': False}, []
        def builtins(*commands):
            if 'customise_rows' in commands[-1]: kodi['page'] = 'list'
            elif commands[0] == 'SetFocus(9101)': kodi['page'] = 'row'
            elif commands[0] == 'SetFocus(9602)' and kodi['page'] == 'row': kodi['field'] = kodi['name']
        def say(*words, limit=0):
            self.said.append(words[0])
            if words[0] == 'pgrep': return '12\n34'
            if 'Connect Hardware Keyboard' in words[-1]: kodi['keys'] = keys
            elif 'keystroke' in str(words) and kodi['keys']: kodi['field'] += look16.TYPED
            elif 'keyCode(36)' in words[-1] and kodi['keys']: kodi.update(name=kodi['field'], field=None)
        def rpc(what, more=None):
            if stops: raise TimeoutError('timed out')
            if what == 'Input.Back': kodi['page'] = {'row': 'list'}.get(kodi['page'], '')
        label = lambda name: kodi['name'] if name in ('Window.Property(row.1.title)', 'Window.Property(one.title)') else ''
        result = {'wrong': [], 'made': 'x'}
        with mock.patch.object(look16, 'TURNS', ()), mock.patch.object(look16.Steps, 'run', lambda steps, name, do, run=look16.Steps.run: run(steps, name, do) if name == 'typing' else {}), \
                mock.patch.object(look16, 'label', label), mock.patch.object(play, 'showing', lambda window: bool(kodi['page'])), \
                mock.patch.multiple(sim, builtins=builtins, rpc=rpc, say=say, is_wide=lambda: False, on_home=lambda: not kodi['page'], video=lambda: None):
            look16.turn_steps(self.taps(), Path('.'), result, lambda text: None, lambda wide: 'by hand')
        return ' | '.join(result['wrong'])

    def test_a_person_types_a_name(self):
        self.assertEqual(self.typed(), ''); self.assertNotIn('sample', self.said)
        self.assertIn('the typed name is taken', self.typed(keys=False))
        self.assertIn('timed out', self.typed(stops=True)); self.assertIn('sample', self.said)      # and where it stands is written down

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
