"""The TV version's near tests: the answers, the keys, and what the builder changes in its copy. No Kodi, no network.

  python scripts/test_tv.py

TV_APP=<folder of a finished app> adds the looks into that app."""
import ast
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import types
import unittest
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import shared_files
import tv_keys
import tv_payload
import tv_questions

WIDE = ROOT / tv_payload.WIDE


class Questions(unittest.TestCase):
    def test_every_question_is_answered(self):
        self.assertEqual([], tv_questions.undecided())

    def test_answers(self):
        text = "a = os.name == 'nt'\nb = os.name != 'nt'\nc = _os_name.name=='nt'\nd = xbmc.getCondVisibility('System.Platform.Windows')\ne = p2p_switch.windows()\n"
        self.assertEqual('a = True\nb = False\nc = False\nd = True\ne = False\n', tv_questions.answer(text, 'PPSPN'))
        self.assertEqual('a = False\nb = True\n', tv_questions.answer(text[:text.index('c =')], 'SN'))

    def test_too_few_or_too_many_answers_are_refused(self):
        for says in ('', 'PP'):
            with self.assertRaises(tv_questions.Undecided):
                tv_questions.answer("x = os.name == 'nt'", says)

    def test_a_new_changed_or_gone_question_is_named(self):
        with tempfile.TemporaryDirectory() as folder:
            place = Path(folder) / 'migration/windows/one.py'
            place.parent.mkdir(parents=True)
            place.write_text("import os\nif os.name == 'nt': pass\n", encoding='utf-8')
            rows = tv_questions.asked(folder)['migration/windows/one.py']
            good = {'migration/windows/one.py': ['P', tv_questions.mark(rows)]}
            self.assertEqual([], tv_questions.undecided(folder, good))
            self.assertEqual(1, len(tv_questions.undecided(folder, {})))
            place.write_text("import os\n\n\nif os.name == 'nt': pass      # a word\n", encoding='utf-8')      # moved, and a remark: the same question
            self.assertEqual([], tv_questions.undecided(folder, good))
            place.write_text("import os\nif os.name != 'nt': pass\n", encoding='utf-8')
            self.assertIn('a question changed', tv_questions.undecided(folder, good)[0])
            place.write_text("import os\n", encoding='utf-8')
            self.assertIn('asks nothing any more', tv_questions.undecided(folder, good)[0])

    def test_peers_are_never_on(self):
        table = tv_questions.load()
        self.assertEqual({}, {n: a for n, a in table.items() if n.startswith(tv_questions.PEERS) and not n.endswith('p2p_leave.py')})      # that one only closes a film before the next
        for name, rows in tv_questions.asked().items():
            for (line, text), letter in zip(rows, tv_questions.letters(name, rows, table)):
                if 'p2p_switch' in text and not name.endswith('wide_page.py'):
                    self.assertNotEqual('S', letter, '%s:%d' % (name, line))

    def test_each_group_of_answers_says_why(self):
        """migration/tv/QUESTIONS.md is what another coder reads before a letter is added."""
        names = {'deck-picker': 'deck-picker', 'import-overlays': 'watch', 'windows': 'windows'}
        table, groups = tv_questions.load(), set()
        for name, rows in tv_questions.asked().items():
            parts = name.split('/')
            groups |= {(names.get(parts[1], parts[2]), letter) for letter in tv_questions.letters(name, rows, table)}
        said = [tuple(cell.strip() for cell in line.split('|')[1:4]) for line in (ROOT / 'migration/tv/QUESTIONS.md').read_text(encoding='utf-8').splitlines() if line.count('|') == 4][2:]
        self.assertEqual([], sorted(groups - {row[:2] for row in said}))
        self.assertEqual([], sorted({row[:2] for row in said} - groups))
        self.assertTrue(all(row[2] for row in said))


class Keys(unittest.TestCase):
    def setUp(self):
        self.source = (ROOT / 'migration/windows/keymaps/desktop.xml').read_text(encoding='utf-8')
        self.root = ET.fromstring(tv_keys.remote(self.source))

    def key(self, window, name):
        return [k.text for w in self.root.findall(window) for k in w.findall('keyboard/' + name)]

    def test_no_mouse_and_no_typing(self):
        self.assertEqual([], list(self.root.iter('mouse')))
        self.assertEqual([], [k.tag for k in self.root.iter() if k.get('mod')])
        self.assertEqual([], self.key('VirtualKeyboard', 'return') + self.key('window1105', 'return') + self.key('global', 'v'))

    def test_siri(self):
        root = ET.fromstring(tv_keys.siri(self.source))
        keys = {w.tag: {b.get('id'): b.text for b in w.iter('button')} for w in root}
        self.assertEqual(('OSD', 'OSD', 'Stop'), tuple(keys['FullscreenVideo'][n] for n in ('1', '8', '6')))
        for press, swipe in (('3', '10'), ('4', '11')):
            self.assertEqual(keys['FullscreenVideo'][press], keys['FullscreenVideo'][swipe])
        self.assertEqual('Back', keys['Home']['6'])      # the page says where it goes
        self.assertIn('busydialog', keys)

    def test_back(self):
        self.assertEqual(['Back'], self.key('VirtualKeyboard', 'backspace'))
        for window in ('FullscreenVideo', 'Home', 'window1103', 'window1105', 'busydialog'):
            self.assertTrue(self.key(window, 'backspace'), window)
            self.assertEqual(self.key(window, 'backspace'), self.key(window, 'browser_back'), window)

    def test_the_player_is_the_pcs(self):
        theirs = ET.fromstring(self.source)
        for name in ('up', 'down', 'left', 'right', 'backspace'):
            self.assertEqual([k.text for w in theirs.findall('FullscreenVideo') for k in w.findall('keyboard/' + name)], self.key('FullscreenVideo', name))

    def test_changed_keys_stop_the_build(self):
        with self.assertRaises(ValueError):
            tv_keys.remote(self.source.replace('<up>OSD</up>', '<up>noop</up>'))


class SignIn(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import importlib.util
        spec = importlib.util.spec_from_file_location('tv_signin_card', str(ROOT / 'migration/tv/ui/signin.py'))
        cls.part = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.part)

    def test_each_card(self):
        for spec in self.part.specs():
            text = self.part.window(spec)
            root = ET.fromstring(text)
            buttons = [c.get('id') for c in root.iter('control') if c.get('type') == 'button']
            self.assertEqual(1, buttons.count(str(spec['cancel'])), spec['file'])
            self.assertNotIn(str(spec['open']), buttons, spec['file'])      # no browser on a TV
            self.assertEqual(str(spec['cancel']), root.find('defaultcontrol').text)
            self.assertIn(self.part.PLACES[spec['file']], text)
            self.assertNotIn('Copy code', text)
            self.assertTrue(all(int(c.findtext('width')) >= 220 for c in root.iter('control') if 'New code' in (c.findtext('label') or '')))      # 176 cut it off
            for kind, ident in (spec['hidden'],) + tuple(spec['extra']):      # the add-on's own code writes into these
                self.assertTrue([c for c in root.iter('control') if c.get('id') == str(ident) and c.get('type') == kind], (spec['file'], ident))

    def test_all_fits_the_card(self):
        for spec in self.part.specs():
            group = [c for c in ET.fromstring(self.part.window(spec)).iter('control') if c.get('type') == 'group'][0]
            for c in group.iter('control'):
                if c is not group and c.findtext('left') and c.findtext('width'):
                    self.assertLessEqual(int(c.findtext('left')) + int(c.findtext('width')), self.part.CARD_W)
                    self.assertLessEqual(int(c.findtext('top')) + int(c.findtext('height')), self.part.CARD_H)


class Google(unittest.TestCase):
    """Google's sign-in for TVs, against made-up answers."""
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.state, self.clock, self.asked = Path(folder.name) / 'state.json', [100.0], []
        self.google = {'__name__': 'google_on_a_tv', '__file__': str(self.state)}
        text = shared_files.find('google_direct').read_text(encoding='utf-8') + (ROOT / 'migration/tv/shared/google_code.py').read_text(encoding='utf-8')
        exec(compile(text, 'google_direct.py', 'exec'), self.google)
        self.google['log'] = lambda text: None

    def post(self, *answers):
        answers = list(answers)

        def one(url, fields):
            self.asked.append((url, fields))
            answer = answers.pop(0)
            if isinstance(answer, Exception):
                raise answer
            return answer
        return one

    CODE = (200, {'device_code': 'D', 'user_code': 'ABCD-EFGH', 'verification_url': 'https://www.google.com/device', 'expires_in': 1800, 'interval': 5})

    def begin(self, answer=CODE):
        return self.google['create_pin'](cfg=('id', 'secret'), now=lambda: self.clock[0], post=self.post(answer))

    def look(self, info, post):
        return self.google['fetch'](info, cfg=('id', 'secret'), now=lambda: self.clock[0], post=post, path=str(self.state))

    def test_a_code_then_the_tokens(self):
        info = self.begin()
        self.assertEqual(('ABCD-EFGH', 'https://www.google.com/device', 1800), (info['user_code'], info['url'], info['expires_in']))
        post = self.post((428, {'error': 'authorization_pending'}), (403, {'error': 'slow_down'}), OSError('away'), (200, {'access_token': 'a', 'refresh_token': 'r', 'expires_in': 3599}))
        self.assertEqual({}, self.look(info, post))
        self.assertEqual(1, len(self.asked))      # not before Google's own pause is over
        for wait, asked in ((5, 2), (5, 3), (5, 3), (5, 4)):      # "slow down" makes the pause longer; no connection for a moment ends nothing
            self.clock[0] += wait
            self.assertEqual({}, self.look(info, post))
            self.assertEqual(asked, len(self.asked))
        self.clock[0] += 10
        self.assertEqual('r', self.look(info, post)['refresh_token'])
        self.assertTrue(self.google['owns']('r', str(self.state)))      # else it would never be renewed
        self.assertNotIn('"r"', self.state.read_text(encoding='utf-8'))
        self.assertRaises(RuntimeError, self.look, info, post)

    def test_it_says_why_not(self):
        g = self.google
        g['config'] = lambda path=None: None
        self.assertRaises(g['ConfigError'], g['create_pin'])
        self.assertRaises(g['Refused'], self.begin, (401, {'error': 'invalid_client'}))
        self.assertRaises(g['NoAnswer'], self.begin, OSError('away'))
        for error, kind in (('access_denied', 'Stopped'), ('expired_token', 'Stopped'), ('invalid_client', 'Refused')):
            info = self.begin()
            self.clock[0] += 5
            self.assertRaises(g[kind], self.look, info, self.post((403, {'error': error})))

    def test_only_the_tvs_own_client(self):
        env = tv_payload.google_values({'GOOGLE_DESKTOP_CLIENT_ID': 'pc', 'GOOGLE_DESKTOP_CLIENT_SECRET': 'pc', 'GOOGLE_TV_CLIENT_ID': 'tv', 'A': 'b'})
        self.assertEqual({'GOOGLE_DESKTOP_CLIENT_ID': 'tv', 'GOOGLE_DESKTOP_CLIENT_SECRET': '', 'A': 'b'}, env)


class Parts(unittest.TestCase):
    def test_a_part_goes_whole_and_the_rest_stays(self):
        text = 'def run():\n    try:\n        import gone\n        gone.go()\n    except Exception:\n        pass\n    try:\n        import kept\n    except Exception:\n        pass\n'
        new = tv_payload.without_parts(text, ('gone',))
        self.assertNotIn('import gone', new)
        self.assertIn('import kept', new)
        with self.assertRaises(ValueError):
            tv_payload.without_parts(text, ('never_there',))

    def test_dropped_add_ons_are_not_kept_either(self):
        """The last step stopped here on 2027-01-01, after 13 minutes of building."""
        import json
        with tempfile.TemporaryDirectory() as folder:
            addons = Path(folder) / 'addons'
            for name in tv_payload.DROPPED:
                (addons / name).mkdir(parents=True)
            receipt = Path(folder) / 'payload-provenance.json'
            receipt.write_text(json.dumps({'changed': ['script.trakt'] + list(tv_payload.DROPPED)}), encoding='utf-8')
            fake, before = types.ModuleType('windows_initialize'), sys.modules.get('windows_initialize')
            seen = []
            fake._stage = lambda app, source: seen.append(json.loads(receipt.read_text(encoding='utf-8'))['changed'])
            sys.modules['windows_initialize'], outside = fake, tv_payload.outside
            tv_payload.outside = lambda addons: None
            try:
                tv_payload.stage(addons, Path(folder) / 'app', True)
            finally:
                tv_payload.outside = outside
                sys.modules.pop('windows_initialize')
                if before is not None:
                    sys.modules['windows_initialize'] = before
            self.assertEqual([['script.trakt']], seen)
            self.assertEqual([], list(addons.iterdir()))

    def test_an_exact_text_is_asked_for(self):
        self.assertEqual('b', tv_payload.once('a', 'a', 'b', 'x'))
        for text in ('', 'aa'):
            with self.assertRaises(ValueError):
                tv_payload.once(text, 'a', 'b', 'x')


class Copy(unittest.TestCase):
    """What the builder makes of this checkout. One copy for all of these: it takes half a minute."""

    @classmethod
    def setUpClass(cls):
        cls.folder = Path(tempfile.mkdtemp(prefix='tv-copy-'))
        cls.copy = cls.folder / 'source'
        cls.count = tv_payload.tv_copy(cls.copy)
        cls.wide = cls.copy / tv_payload.WIDE

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.folder, ignore_errors=True)

    def test_nothing_asks_any_more(self):
        self.assertEqual({}, tv_questions.asked(self.copy))

    def test_librarys_chosen_row_has_the_white_line(self):
        text = (self.copy / 'migration/windows/ui/hubs.py').read_text(encoding='utf-8')
        self.assertIn('focusring.image(8, 6, W - 2 * M - 16, LIBRARY_ROW - 12, 36, ident)', text)
        says = subprocess.run([sys.executable, '-X', 'utf8', '-B', '-c', "import sys;sys.path.insert(0, 'migration/windows/ui');import hubs;print(hubs._library_row(5000, True).count('focus_36.png'), hubs._library_row(5000, False).count('focus_36.png'))"],
                              cwd=self.copy, capture_output=True, text=True)
        self.assertEqual('1 0', says.stdout.strip(), says.stderr[-500:])

    def test_back_on_home(self):
        """The real menu and rings, and a row: Home tab -> the exit card, Movies and TV -> the Home tab. A row change draws Home again with the same step."""
        ring = '<control type="group"><left>%s</left><control type="button" id="%s"><left>0</left><top>0</top><width>108</width><height>108</height></control></control>'
        made = subprocess.run([sys.executable, '-X', 'utf8', '-B', '-c', """import sys
sys.path[:0] = ['migration/windows/ui', 'scripts']
import header, home
tab = ''.join('<control type="button" id="%%d"/>' %% n for n in range(101, 108))
page = '<window><controls>' + tab + '<control type="button" id="4001"/>' + home.to_home_tab('movies', '<control type="list" id="15001"></control>') + '</controls></window>'
print(header.place(page, '<window>' + %r + '</window>'))""" % (ring % ('786', '9207') + ring % ('918', '9206'))], cwd=self.copy, capture_output=True, text=True)
        says = {}
        for node in ET.fromstring(made.stdout or '<a>%s</a>' % made.stderr[-900:].replace('<', '')).iter('control'):
            if node.get('id'):
                says[node.get('id')] = [(one.get('condition'), one.text) for one in node.findall('onback')]
        empty = 'String.IsEmpty(Window(home).Property(Portrait.Tab))'
        first = [(empty, 'RunScript(service.kodi.windows.bootstrap,exit)'), ('!' + empty, 'ClearProperty(Portrait.Tab,home)')]
        self.assertEqual(first, says['4001'])
        for ident in [str(n) for n in range(101, 108)] + ['9206', '9207', '9209']:
            self.assertEqual(first + [(None, '101')], says[ident], ident)
        self.assertEqual([(None, 'ClearProperty(Portrait.Tab,home)'), (None, '101')], says['15001'])
        self.assertNotIn('onback', (ROOT / 'migration/windows/ui/header.py').read_text(encoding='utf-8'))      # the PC's stays

    def test_one_exit_card_at_a_time(self):
        self.assertIn('tv_exit.once(exit_page.show)', (self.wide / 'service.py').read_text(encoding='utf-8'))
        sys.path.insert(0, str(ROOT / 'migration/tv/service'))
        self.addCleanup(sys.path.remove, str(ROOT / 'migration/tv/service'))
        import tv_exit
        props, shown, clock = {}, [], [100.0]
        home = types.SimpleNamespace(getProperty=lambda key: props.get(key, ''), setProperty=props.__setitem__, clearProperty=lambda key: props.pop(key, None))
        again = lambda: shown.append(tv_exit.once(lambda: shown.append('second'), home, lambda: clock[0]))
        self.assertTrue(tv_exit.once(again, home, lambda: clock[0]))
        self.assertEqual([False], shown)      # pressed again while the first is on its way
        self.assertTrue(tv_exit.once(lambda: None, home, lambda: clock[0]))      # closed: at once again
        props[tv_exit.ASKED] = '100.0'      # Kodi took the card away: never cleared
        clock[0] = 104.0
        self.assertTrue(tv_exit.once(lambda: None, home, lambda: clock[0]))

    def test_this_checkout_stays_as_it_is(self):
        self.assertIn('PC', (ROOT / 'migration/windows/keymaps/desktop.xml').read_text(encoding='utf-8'))
        self.assertTrue(tv_questions.asked())

    def test_every_file_reads(self):
        import warnings
        wrong = []
        with warnings.catch_warnings():
            warnings.simplefilter('ignore')
            for folder in (self.wide, self.copy / shared_files.OLD):
                for path in folder.rglob('*.py'):
                    try:
                        compile(path.read_text(encoding='utf-8'), str(path), 'exec')
                    except SyntaxError as error:
                        wrong.append('%s: %s' % (path.name, error))
        self.assertEqual([], wrong)

    def test_the_service_starts_nothing_of_windows(self):
        text = (self.wide / 'service.py').read_text(encoding='utf-8')
        for name in tv_payload.NOT_HERE:
            self.assertNotIn('import ' + name, text)
        for name in ('tv_room', 'tv_quit', 'tv_profile', 'tv_start', 'tv_skin'):
            self.assertIn(name, text)
            self.assertTrue((self.wide / (name + '.py')).is_file())
        for name in tv_payload.PC_ONLY:
            self.assertEqual(1, len(next(n for n in ast.parse(text).body if isinstance(n, ast.FunctionDef) and n.name == name).body), name)

    def test_the_wide_parts_load_without_windows(self):
        """Every module the service starts by itself is loaded as on a system that has no Windows calls."""
        import ctypes
        import importlib.util
        started = set()
        for name in ('service.py', 'runtime.py'):
            for node in ast.walk(ast.parse((self.wide / name).read_text(encoding='utf-8'))):
                if isinstance(node, ast.Import):
                    started |= {a.name for a in node.names if (self.wide / (a.name + '.py')).is_file()}
        lib = self.folder / 'lib'
        shared_files.lay(self.copy, lib)
        before, path, modules = {n: getattr(ctypes, n, None) for n in ('windll', 'WinDLL', 'WINFUNCTYPE')}, list(sys.path), dict(sys.modules)
        name_before = os.name
        wrong = []
        try:
            for name in before:
                if hasattr(ctypes, name):
                    delattr(ctypes, name)
            for name in ('msvcrt', 'winreg'):
                sys.modules[name] = None
            for name in ('xbmc', 'xbmcgui', 'xbmcaddon', 'xbmcvfs', 'xbmcplugin'):
                fake = types.ModuleType(name)
                fake.__getattr__ = lambda key: type(key, (), {})
                sys.modules[name] = fake
            sys.path[:0] = [str(self.wide), str(lib / 'resources/lib'), str(lib)]
            for name in sorted(started):
                spec = importlib.util.spec_from_file_location('tv_' + name, str(self.wide / (name + '.py')))
                try:
                    spec.loader.exec_module(importlib.util.module_from_spec(spec))
                except Exception as error:      # noqa: BLE001 - each is named
                    wrong.append('%s: %s %s' % (name, type(error).__name__, error))
        finally:
            for name, value in before.items():
                if value is not None:
                    setattr(ctypes, name, value)
            sys.path[:] = path
            for name in set(sys.modules) - set(modules):
                del sys.modules[name]
            sys.modules.update(modules)
        self.assertEqual(name_before, os.name)
        self.assertGreater(len(started), 20)
        self.assertEqual([], wrong)

    def test_setup_asks_nothing_for_peer_to_peer(self):
        code = ('import sys,glob\nsys.path[:0]=[sys.argv[1]+"/scripts"]+[p for p in glob.glob(sys.argv[1]+"/migration/bundled-bootstrap/*/")]\nimport firstrun,setup_items\n'
                'print("home" in firstrun.keys(True), firstrun.counted(True), [i[0] for i in setup_items.items(True)])')
        said = subprocess.run([sys.executable, '-c', code, str(self.copy)], capture_output=True, text=True)
        self.assertEqual("False ('alldebrid', 'drive', 'trakt') ['drive', 'alldebrid', 'trakt', 'subtitles', 'notify']", said.stdout.strip(), said.stderr[-500:])
        page = (self.copy / 'migration/windows/ui/onboarding.py').read_text(encoding='utf-8')
        self.assertNotIn('P2P VPN', page)
        self.assertIn('HOME = -1', page)

    def test_exit_card(self):
        code = ('import sys\nsys.path[:0]=[sys.argv[1]+"/scripts",sys.argv[1]+"/migration/windows/ui",sys.argv[1]+"/migration/windows"]\nimport exitcard\nprint(exitcard.window())')
        said = subprocess.run([sys.executable, '-X', 'utf8', '-c', code, str(self.copy)], capture_output=True, text=True, encoding='utf-8')
        page = ET.fromstring(said.stdout.strip().encode('utf-8')) if said.returncode == 0 else self.fail(said.stderr[-600:])
        ids = {c.get('id') for c in page.iter('control') if c.get('id')}
        self.assertEqual({'9803', '9804', '9813', '9814', '9821', '9822'}, ids)
        self.assertEqual('9803', page.findtext('defaultcontrol'))
        for c in page.iter('control'):
            for way in ('onup', 'ondown'):
                if c.findtext(way):
                    self.assertIn(c.findtext(way), ids)
        self.assertNotIn('taskbar', said.stdout)

    def test_no_list_names_a_dropped_add_on(self):
        for name, what in (('addons_data', 'INTEGRATED'), ('addons_data', 'KEPT'), ('addons_data', 'UPDATABLE'), ('addon_selfupdate', 'IDS')):
            import importlib.util
            spec = importlib.util.spec_from_file_location('tv_' + name, str(self.wide / (name + '.py')))
            part = importlib.util.module_from_spec(spec)
            sys.path.insert(0, str(self.wide))
            try:
                spec.loader.exec_module(part)
            finally:
                sys.path.pop(0)
            self.assertEqual(set(), set(getattr(part, what)) & set(tv_payload.DROPPED), name + '.' + what)

    def test_words(self):
        english = {n: text for n, _, text, _ in self.words(self.wide / 'resources/language/resource.language.en_gb/strings.po')}
        self.assertEqual([], [t for t in english.values() if 'this PC' in t or 'This PC' in t or 'iPhone' in t and 'this' in t.lower().split('iphone')[0][-6:]])
        keys = {n: text for n, _, text, _ in self.words(self.wide / 'resources/language/english.po')}
        self.assertEqual(set(english), set(keys))      # the numbers the pages use are the same
        self.assertTrue(any('This PC' in text for text in keys.values()))      # and the code still finds its words

    def test_words_given_out(self):
        import importlib.util
        path = shared_files.find('reimagined_words', self.copy)
        spec = importlib.util.spec_from_file_location('tv_words', str(path))
        part = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(part)
        self.assertEqual('Saved on this TV', part.t('Saved on this PC'))
        self.assertEqual(('Today', 'x'), part.t(('Today', 'x')))      # the History page hands over its days like this

    def words(self, path):
        sys.path.insert(0, str(shared_files.LIB))
        try:
            import reimagined_words
            return reimagined_words.entries(str(path))
        finally:
            sys.path.pop(0)

    def test_every_service_gives_its_address(self):
        for name in ('debrid_signin_ui', 'torbox_signin_ui', 'more_signin_ui', 'simkl_signin_ui'):
            self.assertIn("['signin']['url'] = ", shared_files.find(name, self.copy).read_text(encoding='utf-8'))
        self.assertIn('tv_code.show', shared_files.find('signin_sheet', self.copy).read_text(encoding='utf-8'))
        self.assertIn('def library(xbmcvfs=None):\n    return None', (self.copy / 'migration/windows/native_open.py').read_text(encoding='utf-8'))

    def test_locks_go_to_the_apps_own_storage(self):
        for name in ('file_lock', 'cast', 'sports_jet'):
            self.assertIn('android_lock.place(', shared_files.find(name, self.copy).read_text(encoding='utf-8'))
        self.assertTrue(shared_files.find('android_lock', self.copy).is_file())


class Page(unittest.TestCase):
    def setUp(self):
        sys.path.insert(0, str(ROOT / 'migration/tv/service'))
        import tv_page
        self.place = tv_page.Place()

    def test_a_lost_episode_comes_back(self):
        self.place.look('show', (60, 3), (9002, 0), 10)
        self.assertIsNone(self.place.back(0))          # still loading
        self.place.look('show', (9002, 0), (9002, 0), 12)
        self.assertEqual((60, 3), self.place.back(13))

    def test_down_into_a_list_that_is_still_empty(self):
        self.place.look('show', (60, 0), (9001, 0), 10, 0)
        self.assertIsNone(self.place.back(0))
        self.assertEqual((60, 1), self.place.back(8))

    def test_what_a_key_did_stays(self):
        self.place.look('show', (60, 1), (9002, 0), 10)      # Up from the first episode
        self.assertIsNone(self.place.lost)
        self.place.look('show', (60, 3), (9002, 0), 10)
        self.place.look('show', (9002, 0), (61, 1), 11)      # the person went on
        self.assertIsNone(self.place.lost)
        self.place.look('show', (60, 3), (9002, 0), 10)
        self.place.look('show', (9002, 0), (9002, 0), 40)    # too long ago
        self.assertIsNone(self.place.lost)
        self.place.look('show', (60, 3), (9002, 0), 10)
        self.place.look('other', (9002, 0), (9002, 0), 11)
        self.assertIsNone(self.place.lost)


class Apple(unittest.TestCase):
    def test_the_list_of_files(self):
        import hashlib
        import json
        import tv_apple
        with tempfile.TemporaryDirectory() as folder:
            home = Path(folder)
            (home / 'a.py').write_bytes(b'new')
            (home / 'same.py').write_bytes(b'same')
            (home / 'x.dylib').write_bytes(tv_apple.unsigned.MACHO + b'program')
            same = hashlib.sha256(b'same').hexdigest()
            (home / 'windows-manifest.json').write_text(json.dumps({'files': {'a.py': 'old', 'same.py': same, 'x.dylib': 'old'}}))
            self.assertEqual(['a.py'], tv_apple.relist(home))
            self.assertEqual({'a.py': hashlib.sha256(b'new').hexdigest(), 'same.py': same}, json.loads((home / 'windows-manifest.json').read_text())['files'])
            (home / 'a.py').unlink()
            self.assertRaises(OSError, tv_apple.relist, home)      # a file that is listed and missing stops the build


class BackOnHome(unittest.TestCase):
    """tv_back_patch.py on a few made-up bytes with the real program's order."""
    def code(self, compared):
        call = bytes.fromhex('edace197')
        return b'\0' * 64 + call + compared + bytes.fromhex('1f00086ba1000054') + call * 3 + bytes.fromhex('6001003633008052') + b'\0' * 32

    def test_one_number(self):
        import tv_back_patch as back
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'Kodi'
            path.write_bytes(self.code(back.HOME))
            self.assertEqual('patched', back.patch(path))
            self.assertEqual(self.code(back.NONE), path.read_bytes())
            self.assertEqual('already', back.patch(path))
            for other in (b'another program', self.code(back.HOME) * 2, self.code(bytes.fromhex('08e38452'))):
                path.write_bytes(other)
                self.assertRaises(ValueError, back.patch, path)
                self.assertEqual(other, path.read_bytes())


class FirstStart(unittest.TestCase):
    """migration/tv/service/tv_start.py: the cover of the first start goes, whatever happens to the pages over it."""
    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, str(ROOT / 'migration/tv/service'))
        import tv_start
        cls.start = tv_start

    def sheet(self, run, top, shown=True, rounds=10 ** 6):
        said, cleared, left = [], [], [rounds]

        def wait(seconds):
            left[0] -= 1
            time.sleep(.002)
            return left[0] < 0
        xbmc = types.SimpleNamespace(getCondVisibility=lambda _: bool(top()), getInfoLabel=lambda _: '/a/b/1080i/' + top())
        home = types.SimpleNamespace(getProperty=lambda _: 'true' if shown else '', clearProperty=cleared.append)
        return self.start.sheet(run, xbmc, home, types.SimpleNamespace(waitForAbort=wait), said.append), cleared, said

    def test_pages_that_end_by_themselves(self):
        done = []
        self.assertEqual((True, [], []), self.sheet(lambda: done.append(time.sleep(.1)), lambda: 'IOSOnboarding.xml'))
        self.assertEqual(1, len(done))

    def test_pages_that_kodi_took_away(self):
        """Their script never comes back (run 53261207072)."""
        for top in ('IOSGettingReady.xml', ''):
            stay = threading.Event()
            self.addCleanup(stay.set)
            ended, cleared, said = self.sheet(stay.wait, lambda: top)
            self.assertEqual((False, ['KodiIOS.OnboardingOpen'], 1), (ended, cleared, len(said)))

    def test_a_person_may_take_all_the_time_there_is(self):
        for top, shown in (('IOSWelcome.xml', True), ('IOSSignInCode.xml', True), ('IOSGettingReady.xml', False)):      # the last: the welcome page is still on its way
            stay = threading.Event()
            self.addCleanup(stay.set)
            self.assertEqual((False, [], []), self.sheet(stay.wait, lambda: top, shown, 60))      # the end is Kodi's own: it closes

    def test_the_settings_get_a_second_try(self):
        tries, said = [], []

        def run():
            tries.append(1)
            if len(tries) < 3:
                raise RuntimeError('Skin preference readback failed: x')
            return 'in'
        quiet = types.SimpleNamespace(waitForAbort=lambda _: False)
        self.assertEqual(('in', 2), (self.start.steady(run, quiet, said.append), len(said)))

        def never():
            raise RuntimeError('no')
        self.assertRaises(RuntimeError, self.start.steady, never, quiet, said.append)


tv_skin_name = 'skin.arctic.fuse.3'


class MadeUpKodi:
    """What tv_simulator asks of Kodi and of the Mac, in one small game: pages, cards, a film with a clock that the look's own waiting moves."""
    FIRST = {'welcome': ('9200', '9202'), 'list': ('9100', '9101')}
    NAMES = {'welcome': ('', 'IOSWelcome.xml', ''), 'list': ('', 'IOSOnboarding.xml', ''), 'cover': ('', 'IOSGettingReady.xml', '9300'), 'home': ('Home', 'Home.xml', '101'), 'tab': ('Home', 'Home.xml', '102'), 'play': ('Home', 'Home.xml', '4001'), 'info': ('Info', 'DialogVideoInfo.xml', '8'), 'search': ('Search', 'Custom_1105_Search.xml', '5101'), 'keys': ('Keyboard', 'DialogKeyboard.xml', '300'),
             'page': ('Page', 'MyVideoNav.xml', '50'), 'power': ('Home', 'Home.xml', '9209'), 'exit': ('Exit', 'IOSExit.xml', '9803'), 'osd': ('Controls', 'VideoOSD.xml', '7112'),
             'full': ('Film', 'VideoFullScreen.xml', ''), 'get': ('Card', 'IOSWatchGet.xml', '9821'), 'quality': ('Card', 'IOSStreamQuality.xml', '9801'), 'choice': ('Card', 'IOSChoiceSheet.xml', '9811')}

    def __init__(self, apple):
        self.apple, self.now, self.stack, self.moves, self.film, self.stopped, self.word, self.letters, self.kept = apple, 1000.0, ['home'], 0, None, True, '', '', 0
        self.first, self.at, self.again = True, '9200', 0

    def start(self, *_):
        self.stack = ['home', 'welcome'] if self.first else ['home']
        self.first, self.at = False, '9200'
        return self.now

    def sleep(self, seconds):
        self.now += seconds
        if self.film is not None and not self.stopped:
            self.film += seconds
            if self.stack[-1] == 'osd' and self.now - self.seen > 5:      # the controls hide, and the film has an end
                self.stack.pop()
            if self.film > 45:
                self.film, self.stack = None, [page for page in self.stack if page not in ('osd', 'full')]

    def play(self, at=0.5):
        self.stack.append('full')
        self.film, self.stopped = at, False

    def key(self, key):
        top = self.stack[-1]
        self.moves += 1
        if top in self.FIRST:
            high, low = self.FIRST[top]
            if key != 'Select':
                self.at = {'Down': low, 'Up': high, 'Left': '9200'}.get(key, self.at)
            elif self.at == '9200':
                self.stack.pop()
                if top == 'welcome':
                    self.stack.append('list')
                    self.at = '9100'
            if key == 'Back':
                self.stack.pop()
        elif top == 'keys' and key == 'Down':
            self.low = True
        elif top == 'home' and key == 'Down':
            self.stack.append('play')
        elif top in ('home', 'play') and key == 'Back':
            self.stack.append('exit')
        elif key == 'Back':
            if top == 'full':
                self.kept, self.film = self.film, None
            if len(self.stack) > 1:
                self.stack.pop()
        elif top == 'full' and key in ('Left', 'Right'):
            self.film += 10 if key == 'Right' else -10
        elif key == 'Select':
            if top == 'osd':
                self.stopped = not self.stopped
            elif top == 'keys' and self.low:      # done
                self.word = self.letters
                self.stack.pop()
            elif top == 'keys':
                self.letters += 'a'
            elif top == 'choice':
                self.stack.pop()
                self.play(self.kept)
            elif top == 'quality':
                self.stack.pop()
                self.play()
            else:
                follows = {'full': 'osd', 'info': 'get', 'get': 'quality', 'search': 'keys', 'power': 'exit', 'play': 'get', 'continue': 'choice', 'results': 'page'}[top]
                if top == 'get':
                    self.stack.pop()
                self.stack.append(follows)
                self.seen = self.now
                self.low, self.letters = False, ''

    def builtins(self, *commands):
        for command in commands:
            if command == 'ActivateWindow(home)':
                self.stack = ['home']
            elif command.startswith('PlayMedia('):
                self.play()
            elif command.startswith(('ActivateWindow(', 'ReplaceWindow(')):
                self.stack.append('search' if '1105' in command else 'info' if 'info=details' in command else 'page')
            elif command.endswith(',home_rows)'):
                own = self.data / 'addons' / tv_skin_name / '1080i/Home.xml'
                own.parent.mkdir(parents=True)
                own.write_text('drawn again')
            elif command.startswith('RunScript('):
                self.stack.append('list')
            elif command.startswith('Dialog.Close'):
                while self.stack[-1] in ('welcome', 'list', 'osd', 'keys', 'get', 'quality', 'choice', 'exit'):
                    self.stack.pop()
            elif command.startswith('SetProperty(Portrait.Tab,'):
                self.stack.append('tab')
            elif command == 'SetFocus(4001)':
                self.stack.append('play')
            elif command in ('SetFocus(9209)', 'SetFocus(5001)', 'SetFocus(5200)'):
                self.stack.append({'9': 'power', '1': 'continue', '0': 'results'}[command[-2]])

    def rpc(self, method, params=None):
        params = params or {}
        if method == 'XBMC.GetInfoLabels':
            return {name: self.label(name) for name in sorted(params['labels'])}      # Kodi sorts them
        if method == 'GUI.GetProperties':
            return {'currentwindow': {'id': {'home': 10000, 'tab': 10000, 'play': 10000, 'exit': 10000, 'welcome': 10000, 'list': 10000, 'search': 11105, 'results': 11105, 'keys': 11105}.get(self.stack[-1], 10025)}}
        if method == 'Player.GetActivePlayers':
            return [] if self.film is None else [{'playerid': 1, 'type': 'video'}]
        if method == 'Player.GetProperties':
            at = self.film
            return {'speed': 0 if self.stopped else 1, 'time': {'hours': 0, 'minutes': 0, 'seconds': int(at), 'milliseconds': int(at % 1 * 1000)}}
        if method == 'Input.SendText':
            self.word = params['text']
            return 'OK'
        self.key(method.split('.')[1])
        return 'OK'

    def label(self, name):
        known = self.NAMES.get({'continue': 'home', 'results': 'search'}.get(self.stack[-1], self.stack[-1]))
        if name == 'System.CurrentControlID' and self.stack[-1] in self.FIRST:
            return self.at
        if name == 'Window.Property(xmlfile)' and self.stack[-1] in self.FIRST:
            return '/Users/mac/a name/' + known[1]
        if self.stack[-1] == 'keys' and name.startswith(('System.', 'Window.Property')):      # Apple's own keyboard: Kodi knows no window
            return ''
        if name in ('System.CurrentWindow', 'Window.Property(xmlfile)', 'System.CurrentControlID'):
            return known[('System.CurrentWindow', 'Window.Property(xmlfile)', 'System.CurrentControlID').index(name)]
        if name == 'System.CurrentControl':
            return str(self.moves)
        if name.startswith('Control.GetLabel('):
            return self.letters
        if name == 'Container(5001).NumItems':
            return '1' if self.kept else '0'
        if name.endswith('(Portrait.Tab)'):
            return 'movies' if self.stack[-1] == 'tab' else ''
        return self.word if 'Search.Query' in name else ('3' if self.word else '0') if 'NumItems' in name else ''

    def say(self, *command, **_):
        words = [str(part) for part in command]
        if 'get_app_container' in words:
            return str(self.data.parent if words[-1] == 'data' else self.box)
        if 'screenshot' in words:
            self.sleep(7)      # as slow as on GitHub's Mac
        if words[0] == 'osascript':
            if 'keystroke' in words[4]:
                self.letters = words[-1]
            elif self.apple:
                self.key({code: key for key, code in self.codes.items()}[int(words[4].split('keyCode(')[1].split(')')[0])])
        return {'pgrep': '77', 'ps': '512000', 'vmmap': 'Physical footprint:         410.5M\nPhysical footprint (peak):  502.0M'}.get(words[0], self.app if 'launchctl' in words else '{}' if 'list' in words else '')


def made_up_look(look, apple):
    """A whole look (tv_simulator.main) against MadeUpKodi. -> its result, and that Kodi."""
    from unittest import mock
    import contextlib
    import io
    kodi, phone = MadeUpKodi(apple), look.phone
    kodi.codes, kodi.app = look.CODES, look.NAME
    real = look.Path.read_bytes
    clock = types.SimpleNamespace(sleep=kodi.sleep, monotonic=lambda: kodi.now, time=lambda: kodi.now)

    def within(seconds, true):
        end = kodi.now + seconds
        while not true():
            if kodi.now > end:
                return False
            kodi.sleep(1)
        return True
    with tempfile.TemporaryDirectory() as folder, mock.patch.multiple(phone, say=kodi.say, rpc=kodi.rpc, builtins=kodi.builtins, within=within, sign=lambda *_: None, keep=lambda *_: None,
                                                                     start=kodi.start, colours=lambda _: 99), \
            mock.patch.multiple(look, time=clock, shut=lambda _: 'closed', first_run_again=lambda _: setattr(kodi, 'first', True), prepare=lambda *_: [], unpack=lambda ipa, work: (Path(work), [], look.NAME), choose=lambda _: ({'name': 'TV', 'identifier': 't'}, {'name': 'tvOS', 'identifier': 'o'})), \
            mock.patch.object(look.Path, 'read_bytes', lambda path: real(path) if path.suffix in ('.xml', '.json') else b''), contextlib.redirect_stdout(io.StringIO()):
        kodi.data, kodi.box = Path(folder) / 'data/Kodi', Path(folder) / 'box'
        lists = kodi.data / 'userdata/addon_data/script.skinvariables/nodes' / tv_skin_name
        lists.mkdir(parents=True)
        (lists / 'skinvariables-shortcut-homewidgets.json').write_text(json.dumps([{'label': 'Trending', 'path': 'plugin://plugin.video.themoviedb.helper/?info=trending_week&tmdb_type=movie'}]))
        (kodi.box / 'addons' / tv_skin_name / '1080i').mkdir(parents=True)
        (kodi.box / 'addons' / tv_skin_name / '1080i/Home.xml').write_text('as shipped')
        (kodi.box / 'windows-manifest.json').write_text('{}')
        ipa = Path(folder) / 'a.ipa'
        ipa.write_bytes(b'x')
        return look.main(ipa, Path(folder) / 'out'), kodi


class Simulator(unittest.TestCase):
    """The look in Apple's simulator (tv_simulator.py), as far as a PC can try it."""
    @classmethod
    def setUpClass(cls):
        import tv_simulator
        cls.look = tv_simulator

    def test_the_app_still_accepts_its_files_and_asks_no_site(self):
        import hashlib
        import json
        with tempfile.TemporaryDirectory() as folder:
            home = Path(folder) / 'Kodi.app/AppData/AppHome'
            lib = home / 'addons/service.kodi.ios.bootstrap/resources/lib'
            lib.mkdir(parents=True)
            (home / 'system').mkdir()
            (home / 'addons/service.kodi.ios.bootstrap/addon.xml').write_text('<addon/>')
            (home / 'system/addon-manifest.xml').write_text('<addons>\n</addons>')
            names = list(self.look.phone.SEARCHES) + list(self.look.SPORTS)
            for name in names:
                shutil.copy2(shared_files.find(name[:-3]), lib / name)
            (lib / 'same.py').write_text('1')
            files = [p for p in home.rglob('*') if p.is_file()]
            (home / 'windows-manifest.json').write_text(json.dumps({'files': {p.relative_to(home).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in files}}))
            changed = self.look.prepare(Path(folder), 'http://127.0.0.1:1/film.mp4')
            self.assertEqual(sorted(names + ['addon-manifest.xml']), sorted(Path(n).name for n in changed))
            for name, known in json.loads((home / 'windows-manifest.json').read_text())['files'].items():
                self.assertEqual(known, hashlib.sha256((home / name).read_bytes()).hexdigest(), name)
            for name in self.look.SPORTS:
                last = (lib / name).read_text(encoding='utf-8').rsplit('\ndef ', 1)[1]
                space = {}
                exec('def ' + last, space)
                self.assertRaises(OSError, space[last.split('(')[0]], 'https://example.invalid')

    def test_the_made_up_film_comes_in_pieces(self):
        import urllib.request
        server, address = self.look.serve()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        data = self.look.phone.FILM.read_bytes()
        with urllib.request.urlopen(address) as answer:
            self.assertEqual(data, answer.read())
        with urllib.request.urlopen(urllib.request.Request(address, headers={'Range': 'bytes=100-199'})) as answer:
            self.assertEqual((206, data[100:200], 'bytes 100-199/%d' % len(data)), (answer.status, answer.read(), answer.headers['Content-Range']))

    def test_a_look_from_start_to_end(self):
        """Against a made-up Kodi and a made-up Mac: every part runs, and nothing in the script itself goes wrong (GitHub's Mac gets one try)."""
        for apple in (True, False):
            with self.subTest("Apple's keys arrive" if apple else "only Kodi's channel"):
                result, kodi = made_up_look(self.look, apple)
                self.assertEqual([] if apple else ['search'], [line.split(':')[0] for line in result['wrong']], result['wrong'])      # no letters without the Mac's keys
                self.assertEqual("Apple's" if apple else "Kodi's channel", result['remote'])
                self.assertEqual({'IOSWatchGet.xml', 'IOSStreamQuality.xml'}, {card[1] for card in result['play']['cards']})
                self.assertEqual(['IOSChoiceSheet.xml'], [card[1] for card in result['continue']['cards']])
                self.assertEqual(7, len(result['back']['right']), result['back'])
                self.assertEqual({'Right moved by', 'Left moved by'}, {k for k in result['film'] if 'moved' in k})
                self.assertTrue(all(one['in memory'] for one in result['memory']))
                self.assertEqual(('Trending', 5), (result['own rows']['switched off'], len(result['own rows']['right'])))

    def test_every_page_ends_with_back(self):
        for name, commands, seconds, keys in self.look.PAGES:
            self.assertEqual('Back', keys[-1], name)
            self.assertLessEqual(set(keys), set(self.look.CODES))


@unittest.skipUnless(os.environ.get('TV_APP'), 'no finished app named')
class App(unittest.TestCase):
    app = Path(os.environ.get('TV_APP') or '.')

    def test_no_peers(self):
        self.assertEqual([], tv_payload.peers(self.app))

    def test_no_accounts(self):
        import windows_package
        self.assertEqual([], [n for n in windows_package.audit(self.app) if n.startswith('portable_data')])

    def test_the_pages_are_there(self):
        skin = self.app / 'addons/skin.arctic.fuse.3/1080i'
        for name in ('Home.xml', 'MyVideoNav.xml', 'DialogVideoInfo.xml', 'Settings.xml', 'VideoOSD.xml'):
            self.assertTrue((skin / name).is_file(), name)
        self.assertFalse(list(skin.glob('*.py')))

    def test_the_keys_are_the_remotes(self):
        for path in (self.app / 'system/keymaps/zz-windows-desktop.xml', self.app / 'portable_data/userdata/keymaps/windows-desktop.xml'):
            self.assertEqual([], list(ET.parse(path).getroot().iter('mouse')))


if __name__ == '__main__':
    unittest.main(verbosity=1)
