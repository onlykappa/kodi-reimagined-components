"""The look in Apple's simulator (ios_simulator.py): the label, the choice of a device, the picture's colours, and that it never ends red. Made-up files, no Mac, no network."""
import json, re, socket, struct, sys, tempfile, threading, types, unittest
from pathlib import Path
from unittest import mock
import xml.etree.ElementTree as ET
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent))
import ios_simulator as sim
import shared_files


def program(*commands, room=64, rest=b'CODE' * 8):
    body = b''.join(commands)
    return sim.MAGIC + struct.pack('<7I', 0x100000c, 0, 2, len(commands), len(body), 0, 0) + body + bytes(room) + rest


OTHER = struct.pack('<4I', 0x1b, 16, 1, 2)
NEW = struct.pack('<6I', 0x32, 24, 2, 12 << 16, 18 << 16, 0)
OLD = struct.pack('<4I', 0x25, 16, 11 << 16, 18 << 16)


class Label(unittest.TestCase):
    def commands(self, data):
        count, size = struct.unpack_from('<II', data, 16)
        at, out = 32, []
        for _ in range(count):
            kind, length = struct.unpack_from('<II', data, at)
            out.append(data[at:at + length])
            at += length
        self.assertEqual(at, 32 + size)
        return out

    def test_both_labels_become_the_simulator_s_and_the_code_stays_in_its_place(self):
        for label in (NEW, OLD):
            before = program(OTHER, label, OTHER)
            after = sim.relabel(before)
            self.assertEqual(len(after), len(before))
            self.assertEqual(after[-32:], before[-32:])
            first, mine, last = self.commands(after)
            self.assertEqual((first, last), (OTHER, OTHER))
            self.assertEqual(struct.unpack('<6I', mine), (0x32, 24, 7, 14 << 16, 18 << 16, 0))

    def test_the_store_s_open_lock_goes_and_a_closed_one_stops(self):
        lock = lambda on: struct.pack('<6I', 0x2c, 24, 4096, 4096, on, 0)
        after = sim.relabel(program(lock(0), NEW))
        self.assertEqual(([one[:4] for one in self.commands(after)], len(after)), ([NEW[:4]], len(program(lock(0), NEW))))
        self.assertEqual(after[-96:], program(lock(0), NEW)[-96:])
        with self.assertRaises(ValueError):
            sim.relabel(program(lock(1), NEW))

    def test_what_it_cannot_do_it_says(self):
        self.assertIsNone(sim.relabel(b'text'))
        with self.assertRaises(ValueError):
            sim.relabel(program(OTHER))
        with self.assertRaises(ValueError):
            sim.relabel(program(OLD, room=0))           # the code begins at once


class Look(unittest.TestCase):
    def test_the_newest_ios_and_our_device_or_any_of_its_kind(self):
        kinds = [{'name': 'iPhone SE', 'identifier': 'se'}, {'name': 'iPhone 16 Pro', 'identifier': '16'}, {'name': 'iPad mini', 'identifier': 'mini'}]
        listed = {'devicetypes': kinds, 'runtimes': [
            {'name': 'iOS 17.5', 'version': '17.5', 'isAvailable': True, 'identifier': 'x.iOS-17-5'}, {'name': 'iOS 18.10', 'version': '18.10', 'isAvailable': True, 'identifier': 'x.iOS-18-10'},
            {'name': 'iOS 18.2', 'version': '18.2', 'isAvailable': True, 'identifier': 'x.iOS-18-2'}, {'name': 'iOS 26.0', 'version': '26.0', 'isAvailable': False, 'identifier': 'x.iOS-26-0'},
            {'name': 'tvOS 30', 'version': '30.0', 'isAvailable': True, 'identifier': 'x.tvOS-30-0'}]}
        device, system = sim.choose(listed, 'iphone')
        self.assertEqual((device['identifier'], system['name']), ('16', 'iOS 18.10'))
        self.assertEqual(sim.choose(listed, 'ipad')[0]['identifier'], 'mini')

    def test_an_empty_screen_is_told_from_a_drawn_one(self):
        def bmp(pixels):
            head = bytearray(54)
            struct.pack_into('<I', head, 10, 54)
            struct.pack_into('<ii', head, 18, 4, 4)
            struct.pack_into('<H', head, 28, 24)
            return bytes(head) + b''.join(bytes(pixels(x, y)) for y in range(4) for x in range(4))
        self.assertEqual(sim.colours(bmp(lambda x, y: (0, 0, 0))), 1)
        self.assertEqual(sim.colours(bmp(lambda x, y: (x * 60, y * 60, 0))), 16)

    def test_it_never_ends_with_an_error_and_says_what_is_wrong(self):
        """Whatever breaks, the words are kept and no error leaves the script; the job's last step turns red by 'wrong' (run 53142817165: no picture, and green)."""
        with tempfile.TemporaryDirectory() as folder, mock.patch.dict('os.environ', {'GITHUB_STEP_SUMMARY': str(Path(folder) / 'summary.md')}), mock.patch.object(sim, 'print', create=True):
            result = sim.main(str(Path(folder) / 'not there.ipa'), 'iphone', Path(folder) / 'out')
            self.assertIn('FileNotFoundError', result['stopped'])
            self.assertEqual([text.split(':')[0] for text in json.loads((Path(folder) / 'out/result.json').read_text())['wrong']], ['the look stopped', 'no picture with anything on it'])
            self.assertFalse(json.loads((Path(folder) / 'out/result.json').read_text())['drawn'])
            self.assertIn('NOTHING drawn', (Path(folder) / 'summary.md').read_text())


class Start(unittest.TestCase):
    def go(self, listed='', log=False, late=True):
        clock, steps = [0.0], []
        with tempfile.TemporaryDirectory() as folder:
            if log:
                (Path(folder) / 'kodi.log').write_text('x')
            def say(*command, **more):
                if command[2] == 'launch' and late:
                    clock[0] += 120
                    raise sim.subprocess.TimeoutExpired(command, 120)
                if command[2] == 'spawn' and listed is None:
                    raise sim.subprocess.TimeoutExpired(command, 120)
                return folder if command[2] == 'get_app_container' else listed
            time = types.SimpleNamespace(monotonic=lambda: clock[0], sleep=lambda seconds: clock.__setitem__(0, clock[0] + seconds))
            with mock.patch.object(sim, 'say', say), mock.patch.object(sim, 'time', time):
                return sim.start('made', Path(folder), None, steps.append), steps

    def test_a_late_start_goes_on_when_the_app_or_its_log_is_there(self):
        for more in ({'listed': '12 0 ' + sim.NAME}, {'log': True}, {'log': True, 'listed': None}):
            began, steps = self.go(**more)
            self.assertEqual((began, len(steps)), (0, 1), more)
        self.assertEqual(self.go(late=False), (0, []))

    def test_a_start_without_app_and_log_has_failed(self):
        with self.assertRaises(sim.subprocess.TimeoutExpired):
            self.go()


class Older(unittest.TestCase):
    def go(self, log):
        clock, ran, steps = [0.0], [], []
        with tempfile.TemporaryDirectory() as folder:
            data, out, work = (Path(folder) / n for n in ('data', 'out', 'work'))
            for path in (data, out, work): path.mkdir()
            (data / 'kodi.log').write_text(log)
            def say(*command, **more): ran.append(command[2]); return str(data) if command[2] == 'get_app_container' else ''
            def unpack(ipa, where): (where / 'Payload').mkdir(); ran.append(ipa); return where / 'Payload', []
            time = types.SimpleNamespace(monotonic=lambda: clock[0], sleep=lambda seconds: clock.__setitem__(0, clock[0] + seconds))
            with mock.patch.object(sim, 'say', say), mock.patch.object(sim, 'unpack', unpack), mock.patch.object(sim, 'add_helper', lambda app: None), mock.patch.object(sim, 'time', time):
                sim.older('old.ipa', 'made', out, work, steps.append)
            return [n for n in ran if n != 'get_app_container'], (out / 'before-kodi.log').read_text(), list(work.iterdir())

    def test_the_older_one_runs_first_and_its_data_stays(self):
        log = 'x\n' + sim.SET_UP + ' +3.5s\n'
        self.assertEqual(self.go(log), (['old.ipa', 'install', 'launch', 'terminate'], log, []))      # closed, never uninstalled
        text = Path(sim.__file__).read_text(encoding='utf-8'); look = text[text.index('\ndef look('):]
        self.assertLess(look.index('older(before'), look.index("'install', made, app"))

    def test_later_starts_have_logs_of_their_own_and_the_pages_log_stays(self):
        steps = []
        with tempfile.TemporaryDirectory() as folder:
            data, out = Path(folder) / 'data', Path(folder) / 'out'; data.mkdir(); out.mkdir(); (data / 'kodi.log').write_text('pages')
            count = []
            def start(*a): count.append(1); (data / 'kodi.log').write_text('%s %d' % (sim.SET_UP, len(count)))
            with mock.patch.object(sim, 'say', lambda *command, **more: str(data)), mock.patch.object(sim, 'start', start), mock.patch.object(sim, 'time', types.SimpleNamespace(monotonic=lambda: 0, sleep=lambda s: None)):
                sim.again('made', out, None, steps.append, 2); (data / 'kodi.log').write_text('last'); sim.keep(out, {'made': 'made', 'logs': [], 'steps': []}, float('inf'))
            self.assertEqual({p.name: p.read_text() for p in out.iterdir()}, {'kodi.log': 'pages', 'again-1-kodi.log': sim.SET_UP + ' 1', 'again-2-kodi.log': sim.SET_UP + ' 2'})
        self.assertEqual(len(steps), 2); self.assertNotIn('NOT', ' '.join(steps))

    def test_an_older_one_that_never_gets_ready_is_said(self):
        with self.assertRaisesRegex(RuntimeError, 'did not finish'): self.go('x')

    def test_our_add_on_says_these_words(self):
        service = (shared_files.BOOT / 'service.py').read_text(encoding='utf-8'); self.assertIn("'complete'", service); self.assertIn('Kodi iOS startup: %s', service)


class OneConnection(unittest.TestCase):
    """A real connection on this PC; the other end is a made-up Kodi that counts how often somebody knocks."""
    def setUp(self):
        self.server = socket.create_server(('127.0.0.1', 0))
        self.addCleanup(self.server.close)
        self.came, self.asked = [], []
        threading.Thread(target=self.serve, daemon=True).start()
        self.link = sim.Link()
        self.link.PORT = self.server.getsockname()[1]
        self.addCleanup(self.link.close)

    def serve(self):
        while True:
            try:
                end, _ = self.server.accept()
            except OSError:
                return
            self.came.append(end)
            try:
                while (data := end.recv(65536)):
                    question = json.loads(data)
                    self.asked.append(question['method'])
                    if question['method'] == 'Quit':
                        end.close()
                        break
                    answer = {'id': question['id'], 'result': question['params']} if question['method'] != 'Wrong' else {'id': question['id'], 'error': 'no'}
                    end.sendall(json.dumps({'method': 'GUI.OnScreensaverActivated'}).encode() + json.dumps(answer).encode() + b'{"method": "late"}')
            except OSError:
                pass

    def test_every_question_goes_over_the_same_connection_and_notices_are_off(self):
        for at in range(5):
            self.assertEqual(self.link.ask('Ask', {'at': at}), {'at': at})
        with self.assertRaisesRegex(RuntimeError, 'no'):
            self.link.ask('Wrong')
        self.assertEqual(self.link.ask('Ask'), {})
        self.assertEqual(len(self.came), 1)
        self.assertEqual(self.asked, ['JSONRPC.SetConfiguration'] + ['Ask'] * 5 + ['Wrong', 'Ask'])

    def test_a_kodi_started_anew_gets_a_new_one(self):
        self.link.ask('Ask')
        with self.assertRaisesRegex(RuntimeError, 'closed the connection'):
            self.link.ask('Quit')
        self.assertEqual(self.link.ask('Ask', {'at': 2}), {'at': 2})
        self.came[-1].shutdown(socket.SHUT_RDWR)            # gone between two questions
        self.assertTrue(sim.within(5, lambda: not self.link.alive()))
        self.assertEqual(self.link.ask('Ask', {'at': 3}), {'at': 3})
        self.assertEqual(len(self.came), 3)

    def test_nobody_there_is_said_as_before(self):
        self.server.close()
        self.link.PORT = 9                                   # nothing answers there
        with mock.patch.object(sim.socket, 'create_connection', side_effect=ConnectionRefusedError):
            with self.assertRaises(OSError):
                self.link.ask('Ask')
        self.assertIsNone(self.link.socket)


class Tour(unittest.TestCase):
    """A made-up Kodi: it answers, and its welcome page lies over Home until Back is pressed."""
    def kodi(self, broken=(), clock=None, runs=True, box=True, hears=True, finds=True, field='1', lost='-'):
        """box, hears, finds, field: the Search page held sideways has its box, a typed word arrives, there are results, and upright Apple's field is known again."""
        pages = {tuple(commands): sim.RIGHT[name][0] for name, commands, *_ in sim.PAGES + sim.SIDE_PAGES if not name.startswith('film')}
        pages[sim.TOP + (sim.POSTERS,)] = 10025      # the list of posters
        state = {'home': False, 'ran': [], 'film': None, 'search': None, 'typed': '', 'posters': False, 'page': False, 'at': 10000}      # search: None, 'page' or 'opened'

        def rpc(method, params=None):
            if method == 'Input.Back':
                state.update(home=True, page=False)
                state['search'] = state['search'] and 'page'
            if method == 'Input.SendText' and hears:
                state['typed'] = params['text']
            if method == 'XBMC.GetInfoBooleans':
                return {one: box for one in params['booleans']}
            if method == 'GUI.GetProperties' and state['search']:
                return {'currentwindow': {'id': sim.SEARCH if state['search'] == 'page' else 12003, 'label': ''}}
            if method == 'XBMC.GetInfoLabels' and state['search'] and not finds and params['labels'][0].startswith('Container(520'):
                return dict.fromkeys(params['labels'], '')
            if method == 'XBMC.GetInfoLabels' and 'Search' in params['labels'][0]:
                return {params['labels'][0]: field if 'SearchBar' in params['labels'][0] else state['typed']}
            if method == 'GUI.GetProperties' and state['page']:
                return {'currentwindow': {'id': sim.FILM_PAGE, 'label': ''}}
            if method == 'GUI.GetProperties':
                return {'currentwindow': {'id': state['at'] if state['home'] else 13000, 'label': ''}}
            if method == 'XBMC.GetInfoLabels' and 'UniqueID' in params['labels'][0]:
                return {label: sim.FILM_ID if label == 'Container(53).ListItemAbsolute(2).UniqueID(tmdb)' and state['posters'] else '' for label in params['labels']}
            if method == 'XBMC.GetInfoLabels':
                return {label: str(state.get(label, 4)) for label in params['labels']}
            if method == 'Player.GetActivePlayers':
                return [] if state['film'] is None else [{'playerid': 1, 'type': 'video'}]
            if method == 'Player.GetProperties':
                at = (clock[0] - state['film'] if runs else 0) + .5
                return {'time': {'hours': 0, 'minutes': 0, 'seconds': int(at), 'milliseconds': int(at % 1 * 1000)}}
            if method == 'Player.Stop':
                state['film'] = None
            if method == 'Addons.ExecuteAddon':
                sent = sim.json.loads(sim.base64.urlsafe_b64decode(params['params'][0]))
                if any(word in ' '.join(sent) for word in broken):
                    raise RuntimeError('no')
                state['ran'].append(sent)
                if state['posters'] and sent == ['Action(Info)'] and state['ran'][-2] == ['SetFocus(53,2,absolute)']:
                    state['page'] = True      # a dialog: it stays until Back or Dialog.Close
                elif sim.TOP[0] in sent:
                    state['page'] = False
                if lost not in ' '.join(sent):
                    state['at'] = pages.get(tuple(sent), 10000 if sim.TOP[0] in sent else state['at'])
                if sent[0] == sim.TOP[0]:
                    state['posters'] = sent[-1] == sim.POSTERS
                if sent[-1] == 'ActivateWindow(1105)':
                    state['search'] = 'page'
                elif sent[-1] == 'Action(Select)' and sent[0] == 'SetFocus(5200)':
                    state['search'] = 'opened'
                elif sent[0] == sim.TOP[0]:
                    state['search'] = None
                if sent[-1] == 'PlayMedia(%s)' % sim.FILM_IN_KODI:
                    state['film'] = clock[0]
        return state, rpc

    def go(self, data, turn=None, wide=True, alike=lambda page, now: 0.07, **more):
        pictures, steps, result, clock, dressed = [], [], {'pages': [], 'wrong': []}, [0.0], []
        state, rpc = self.kodi(clock=clock, **more)
        time = types.SimpleNamespace(monotonic=lambda: clock[0], sleep=lambda seconds: clock.__setitem__(0, clock[0] + seconds))
        with mock.patch.object(sim, 'rpc', rpc), mock.patch.object(sim, 'time', time):
            sim.tour(data, lambda name: pictures.append(name) or 99, steps.append, result, turn and (lambda wide: turn(state, data, wide)), dressed.append, wide, alike)
        self.dressed = dressed
        return state, pictures, steps, result, clock[0]

    def folder(self, where):
        kept = where / 'Library/Preferences/Kodi/userdata/addon_data' / sim.BOOT
        kept.mkdir(parents=True)
        (kept / 'startup-ready.json').write_text('{}')
        (where / 'kodi.log').write_text('x error <general>: no file 12345\nx error <general>: no file 99999\nx info <general>: Kodi iOS startup timeline: 117.3 s set-up (first open) | slowest portrait_files 71.3 s\n3 copies made or refreshed, 0 failed\n')

    def test_past_the_welcome_page_to_every_page_and_one_that_fails_stops_nothing(self):
        with tempfile.TemporaryDirectory() as folder:
            self.folder(Path(folder))
            _, pictures, steps, result, took = self.go(Path(folder), broken=('sports',))
        self.assertEqual(self.dressed, ['dark', 'light'] * 2)
        both = [name for name in pictures if name.endswith(('-dark', '-light'))]
        self.assertEqual(both, ['home-dark', 'home-light', 'search-dark', 'search-light'])
        self.assertEqual([name for name in pictures if name not in both], ['welcome', 'welcome-left'] + [page[0] for page in sim.PAGES] + ['film-plays-1', 'film-plays-2', 'film-after-stop', 'film-subtitle', 'film-controls', 'film-menu', 'film-stopped-at-once', 'film-stopped-later', 'film-home-after'])
        self.assertTrue(result['over the film']['over after Stop'])
        self.assertNotIn('failed', result['over the film'])
        self.assertTrue(result['film']['plays'] and result['film']['over after Stop'], result['film'])
        self.assertAlmostEqual(result['film']['speed'], 1, 1)
        self.assertIn('welcome page left with Back: yes', steps)
        self.assertEqual([page['page'] for page in result['pages'] if 'failed' in page], ['sports'])
        self.assertEqual({page['page']: page['in the row'] for page in result['pages'] if 'in the row' in page}, {'film-collection-row': 4, 'letters': [4]})
        self.assertEqual(result['errors in the log'], [('no file N', 2)])
        self.assertEqual(result['first start'], '117.3 s set-up (first open) | slowest portrait_files 71.3 s')
        self.assertLess(took, 600)
        self.assertEqual(result['wrong'], ['sports: RuntimeError: no'])

    def test_the_film_s_page_is_opened_from_its_poster(self):
        with tempfile.TemporaryDirectory() as folder:
            self.folder(Path(folder))
            state, _, _, result, _ = self.go(Path(folder))
        film = next(page for page in result['pages'] if page['page'] == 'film')
        self.assertEqual((film['window']['id'], 'failed' in film), (sim.FILM_PAGE, False))
        self.assertNotIn('call_auto', json.dumps(state['ran']))
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(sim, 'GRIDS', (51,)):
            self.folder(Path(folder))
            result = self.go(Path(folder))[3]
        self.assertIn('poster', next(page for page in result['pages'] if page['page'] == 'film')['failed'])

    def test_a_page_in_another_window_is_wrong(self):
        """Run 53142817165: the film's page stayed over the next ones, and eleven pictures of it passed."""
        self.assertEqual(set(sim.RIGHT), {page[0] for page in sim.PAGES + sim.SIDE_PAGES})
        with tempfile.TemporaryDirectory() as folder:
            self.folder(Path(folder))
            state, _, _, result, _ = self.go(Path(folder), lost='ReplaceWindow(1103)')
        self.assertEqual([text.split(':')[0] for text in result['wrong']], ['library'])
        sent = []
        with mock.patch.object(sim, 'time'), mock.patch.object(sim, 'rpc', lambda method, *a: sent.append(method) or {'currentwindow': {'id': sim.FILM_PAGE, 'label': ''}}):
            self.assertIn('Back does not close', sim.open_page('settings', (), 1, 0, lambda name: 99)['failed'])
        self.assertEqual(sent.count('Input.Back'), 5)

    def test_a_welcome_page_that_stays_on_the_screen_is_wrong(self):
        """iPad, run 53117317606: Kodi was on Home, and 65 s after Back the welcome page was still to be seen. The run was green."""
        with tempfile.TemporaryDirectory() as folder:
            self.folder(Path(folder))
            wrong = self.go(Path(folder), alike=lambda page, now: .58 if page == 'welcome' else 0)[3]['wrong']
        self.assertEqual([text.split(' picture ')[1].split()[0] for text in wrong], ['welcome-left', 'home'])

    def test_an_empty_movies_page_held_sideways_is_wrong(self):
        with tempfile.TemporaryDirectory() as folder:
            self.folder(Path(folder))
            wrong = self.go(Path(folder), turn=lambda state, data, wide: state.update({'Container(%d).NumItems' % row: 0 for row in range(15001, 15013)}) or 'hand')[3]['wrong']
        self.assertEqual(wrong, ['side-movies: the top picture is empty or no row is filled ([4, 0])'])

    def test_a_first_row_with_nothing_to_show_is_not_wrong(self):
        with tempfile.TemporaryDirectory() as folder:
            self.folder(Path(folder))
            wrong = self.go(Path(folder), turn=lambda state, data, wide: state.update({'Container(15001).NumItems': 0, 'Container(25001).NumItems': 0}) or 'hand')[3]['wrong']
        self.assertEqual(wrong, [])

    def test_the_tabs_are_the_app_s(self):
        text = (Path(sim.__file__).resolve().parents[1] / 'migration/windows/ui/home.py').read_text(encoding='utf-8')
        self.assertIn("HEROES = {'home': 4000, 'movies': 14000, 'tv': 24000}", text)
        self.assertIn("ids = [HEROES[key] + 1001 + n for n in range(12)]", text)
        self.assertIn("to_home = lambda tab: [('', ('SetProperty(Portrait.Tab,%s,home)' % tab) if tab else 'ClearProperty(Portrait.Tab,home)'), ('', 'ActivateWindow(Home)')]", text)

    def test_how_much_of_a_page_is_still_there(self):
        def bmp(points):
            return b'BM' + bytes(8) + sim.struct.pack('<I', 54) + bytes(4) + sim.struct.pack('<ii', len(points), 1) + bytes(2) + sim.struct.pack('<H', 32) + bytes(24) + b''.join(bytes(one) + b'\0' for one in points)
        black, white, blue = (0, 0, 0), (255, 255, 255), (200, 40, 40)
        self.assertEqual(sim.still_there(bmp([black, black, white, blue]), bmp([black, white, white, black])), .5)
        self.assertEqual(sim.still_there(bmp([black, black]), bmp([black, black])), 0)
        self.assertEqual(sim.still_there(bmp([white, white]), bmp([white])), 0)
        self.assertEqual(sim.colours(bmp([black, white, white])), 2)

    def test_a_film_that_stands_still_or_never_comes_is_said_and_stopped(self):
        with tempfile.TemporaryDirectory() as folder:
            self.folder(Path(folder))
            still = self.go(Path(folder), runs=False)[3]['film']
            never = self.go(Path(folder), broken=('PlayMedia',))[3]
        self.assertEqual((still['plays'], still['over after Stop']), (False, True))
        self.assertIn('failed', never['film'])
        self.assertTrue(never['errors in the log'])

    def test_an_ipad_goes_on_its_side_and_back(self):
        def turn(state, data, wide):
            state.update({'System.ScreenWidth': 2360 if wide else 1640, 'System.ScreenHeight': 1640 if wide else 2360})
            with open(data / 'kodi.log', 'a') as log:
                log.write(sim.TURNED + ('sideways' if wide else 'upright') + '\n')
            return 'hand'
        with tempfile.TemporaryDirectory() as folder:
            self.folder(Path(folder))
            _, pictures, steps, result, took = self.go(Path(folder), turn=turn)
        side = result['sideways']
        self.assertNotIn('failed', side)
        self.assertTrue(side['the pages follow sideways'] and side['the pages follow upright'] and side['film']['plays'])
        self.assertTrue(all(page['sideways'] for page in side['pages']))
        self.assertIn('side-show', pictures)
        names = [page['page'] for page in side['pages']]
        self.assertEqual(sorted(names), sorted(['side-' + page[0] for page in sim.PAGES if page[0] in sim.SIDE] + ['side-settings-player', 'side-add-ons']))
        self.assertEqual([names[names.index('side-' + tab) - 1] for tab in ('movies', 'tv')], ['side-library', 'side-search'])
        self.assertEqual(result['wrong'], [])
        self.assertEqual(pictures[-1], 'side-back')
        over = result['over the film']
        self.assertEqual((over['turned by'], over['turned']['System.ScreenWidth'], over['turned-back']['System.ScreenWidth']), ('hand', '2360', '1640'))
        self.assertLess(took, 1200)

    def searched(self, **more):
        def turn(state, data, wide):
            state.update({'System.ScreenWidth': 2360 if wide else 1640, 'System.ScreenHeight': 1640 if wide else 2360})
            with open(data / 'kodi.log', 'a') as log:
                log.write(sim.TURNED + ('sideways' if wide else 'upright') + '\n')
            return 'hand'
        with tempfile.TemporaryDirectory() as folder:
            self.folder(Path(folder))
            state, pictures, _, result, _ = self.go(Path(folder), turn=turn, **more)
        self.assertEqual(pictures[-2:], ['side-search-upright', 'side-back'])      # whatever happened, the iPad is turned back
        self.assertTrue(result['sideways']['the pages follow upright'])
        return state, pictures, result

    def test_a_name_is_typed_sideways_and_a_result_opened(self):
        state, pictures, result = self.searched()
        found = result['sideways']['search']
        self.assertEqual((result['wrong'], found['wrong'], state['typed'], found['opened'], found['films and shows after Back']), ([], [], sim.WORD, 12003, [4, 4]))
        self.assertEqual([name for name in pictures if name.startswith('side-search')], ['side-search', 'side-search-box-tapped', 'side-search-results', 'side-search-opened', 'side-search-upright'])
        self.assertIn(['SetFocus(5101)', 'Action(Select)'], state['ran'])

    def test_each_miss_of_the_search_is_named(self):
        for more, said in (({'box': False}, 'not so: the box is there'), ({'hears': False}, 'not so: the typed word is searched'), ({'finds': False}, 'not so: there are results'),
                           ({'field': ''}, "upright the Search page does not know of Apple's field")):
            with self.subTest(said):
                _, pictures, result = self.searched(**more)
                self.assertEqual(result['wrong'], ['side-search: ' + said])
                self.assertEqual('side-search-stopped' in pictures, 'not so' in said)

    def test_the_search_s_numbers_are_the_page_s(self):
        text = (Path(sim.__file__).resolve().parents[1] / 'migration/windows/ui/hubs.py').read_text(encoding='utf-8')
        self.assertIn('SEARCH_BOX, SEARCH_COVER = %d, ' % sim.BOX, text)
        self.assertIn('parents[cover].remove(cover)', Path(sim.__file__).with_name('tablet_pages.py').read_text(encoding='utf-8'))      # the box itself takes the tap
        self.assertIn('MOVIES_ROW, SHOWS_ROW = %d, %d' % sim.RESULTS, text)

    def test_without_sideways_pages_only_the_film_is_turned(self):
        def turn(state, data, wide):
            state.update({'System.ScreenWidth': 2360 if wide else 1640, 'System.ScreenHeight': 1640 if wide else 2360})
            return 'hand'
        with tempfile.TemporaryDirectory() as folder:
            self.folder(Path(folder))
            _, pictures, _, result, _ = self.go(Path(folder), turn=turn, wide=False)
        self.assertNotIn('sideways', result)
        self.assertNotIn('failed', result['over the film'])
        self.assertEqual(pictures[-4:], ['film-stopped-sideways-at-once', 'film-stopped-sideways-later', 'film-held-upright-again', 'film-home-after'])

    def test_an_ipad_that_does_not_turn_is_said(self):
        def turn(state, data, wide):
            raise RuntimeError('nothing turned it')
        with tempfile.TemporaryDirectory() as folder:
            self.folder(Path(folder))
            _, pictures, _, result, _ = self.go(Path(folder), turn=turn)
        self.assertIn('nothing turned it', result['sideways']['failed'])
        self.assertTrue(result['over the film']['failed'] and result['over the film']['over after Stop'])
        self.assertIn('errors in the log', result)
        self.assertEqual(pictures[-1], 'side-stopped')

    def test_the_way_that_worked_is_kept(self):
        """Apple's menu hangs where nobody may click it: then the helper, and for the way back the helper alone."""
        asked, stands = [], [False]
        def say(*command, **more):
            asked.append(command[0])
            if command[0] == 'osascript':
                raise sim.subprocess.TimeoutExpired('osascript', 30)
            if command[0] == 'xcrun':
                stands[0] = command[-1].endswith('sideways')
            return 'x'
        clock = types.SimpleNamespace(monotonic=sim.time.monotonic, sleep=lambda seconds: None)
        with mock.patch.object(sim, 'say', say), mock.patch.object(sim, 'is_wide', lambda: stands[0]), mock.patch.object(sim, 'time', clock):
            turn = sim.turner('made', Path('turn.dylib'))
            self.assertRegex(turn(True), "^the helper .*TimeoutExpired")
            asked.clear()
            self.assertEqual(turn(False), 'the helper')
        self.assertEqual(asked, ['xcrun'])

    def test_the_app_says_the_words_this_script_waits_for(self):
        text = (shared_files.LIB / 'tablet_turn.py').read_text(encoding='utf-8')
        self.assertIn("log('%s%%s' %% ('sideways' if pages else 'upright'))" % sim.TURNED, text)

    def test_a_set_up_that_never_ends_is_said(self):
        with tempfile.TemporaryDirectory() as folder, self.assertRaisesRegex(RuntimeError, 'not over'):
            self.go(Path(folder))

    def test_nothing_signs_in_plays_or_loads(self):
        commands = ' '.join(command for page in sim.PAGES for command in page[1]).lower()
        for word in ('playmedia', 'download', 'sign', 'token', 'trakt', 'action=own_play'):
            self.assertNotIn(word, commands)

    def test_the_rows_are_the_app_s(self):
        text = (shared_files.LIB / 'portrait.py').read_text(encoding='utf-8')
        first = int(re.search(r'(?m)^INFO_ID=(\d+)', text)[1])
        rows = re.findall(r"\('(\w+)','", text[text.index('INFO_ROWS=('):text.index('INFO_OPT_IN')])
        self.assertEqual(first + rows.index('collection'), sim.COLLECTION)

    def test_the_helper_goes_into_this_copy_and_into_kodi_s_list(self):
        with tempfile.TemporaryDirectory() as folder:
            home = Path(folder) / 'AppData/AppHome'
            (home / 'addons' / sim.BOOT).mkdir(parents=True)
            (home / 'addons' / sim.BOOT / 'addon.xml').write_text('<addon/>')
            lib = home / 'addons' / sim.BOOT / 'resources/lib'
            (lib / '__pycache__').mkdir(parents=True)
            for name in ('hosted_sources', 'independent_sites', 'sports_sources_prefetch'):
                (lib / (name + '.py')).write_bytes((shared_files.LIB / (name + '.py')).read_bytes())
                (lib / '__pycache__' / (name + '.cpython-311.opt-1.pyc')).write_bytes(b'old')
            (home / 'system').mkdir()
            (home / 'system/addon-manifest.xml').write_text('<addons>\n  <addon>a</addon>\n</addons>')
            sim.add_helper(Path(folder))
            self.assertIn('<addon>script.kodi.look</addon>\n</addons>', (home / 'system/addon-manifest.xml').read_text())
            self.assertEqual(ET.parse(home / 'addons/script.kodi.look/addon.xml').getroot().get('id'), 'script.kodi.look')
            self.assertEqual((home / 'addons/script.kodi.look' / sim.FILM_IN_KODI.rsplit('/', 1)[1]).read_bytes(), sim.FILM.read_bytes())
            self.assertEqual(list((lib / '__pycache__').iterdir()), [])
            said, clock = [], [0.0]
            stand = {'own_pipeline': types.SimpleNamespace(line=lambda log, text: said.append(text))}
            with mock.patch.dict(sys.modules, stand), mock.patch.object(sys, 'path', [str(shared_files.LIB)] + sys.path):
                for name, call in (('hosted_sources', lambda it: it['_scan']({}, lambda *a: self.fail('a site is asked'), None, None, None, 30, None, None, False, True, {}, shelf=None, after_debrid=False, part='', note=True)),
                                   ('independent_sites', lambda it: it['search_all']({}, cancel=None, timeout=3, on_early=None))):
                    it = {'__name__': name, '__file__': str(lib / (name + '.py'))}
                    exec(compile((lib / (name + '.py')).read_text(encoding='utf-8'), name, 'exec'), it)
                    it['time'] = types.SimpleNamespace(monotonic=lambda: clock[0], sleep=lambda s: clock.__setitem__(0, clock[0] + s))
                    self.assertFalse((call(it) or ('', []))[1])
            self.assertEqual(len(said), 2)
            self.assertFalse(any(sim.ASKED.search('own: ' + text) for text in said))
            self.assertTrue(sim.ASKED.search('Kodi iOS own: hosted: asked in all: 4khdhub 17, addon 1'))
            for line in ('Kodi iOS Sports own: search: 75 threads alive', 'Kodi iOS Sports: prefetch: espn:NBA:1 search started (600 s after it went live)'): self.assertTrue(sim.ASKED.search(line))
            asked_for = []      # a game that runs and would be searched: in this copy nobody asks who has it
            with mock.patch.object(sys, 'path', [str(shared_files.LIB)] + sys.path):
                it = {'__name__': 'sports_sources_prefetch', '__file__': str(lib / 'sports_sources_prefetch.py')}
                exec(compile((lib / 'sports_sources_prefetch.py').read_text(encoding='utf-8'), 'sports_sources_prefetch', 'exec'), it)
                it['Prefetch'](lambda *a: asked_for.append(a), lambda: False, lambda text: None).tick()
            self.assertEqual(asked_for, [])
            look = home / 'addons/script.kodi.look'
            self.assertEqual(sorted(path.stem for path in (look / 'titles').iterdir()), sorted(sim.TITLES))
            asked = []
            with mock.patch.dict(sys.modules, {'xbmcgui': types.SimpleNamespace(Dialog=lambda: types.SimpleNamespace(select=lambda *a: asked.append(a)))}):
                exec(compile((look / 'letters.py').read_text(encoding='utf-8'), 'letters.py', 'exec'), {})
            self.assertEqual(asked, [('日本語 中文', list(sim.TITLES))])
            ran = []
            sent = sim.base64.urlsafe_b64encode(json.dumps(['ActivateWindow(home)', 'RunScript(a,b)', 'Action(Info)', 'ActivateWindow(videoosd)', 'Dialog.Close(videoosd,true)']).encode()).decode()
            with mock.patch.dict(sys.modules, {'xbmc': types.SimpleNamespace(executebuiltin=lambda *a: ran.append(a))}), mock.patch.object(sys, 'argv', ['x', sent]):
                exec(compile((home / 'addons/script.kodi.look/default.py').read_text(), 'default.py', 'exec'), {})
            self.assertEqual(ran, [('ActivateWindow(home)', True), ('RunScript(a,b)', False), ('Action(Info)', False), ('ActivateWindow(videoosd)', False), ('Dialog.Close(videoosd,true)', True)])      # Python stands still while Kodi waits for a page that stays open


if __name__ == '__main__':
    unittest.main()
