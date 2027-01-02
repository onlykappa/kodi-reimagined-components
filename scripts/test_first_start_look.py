import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import contextlib, io, json, tempfile, types, unittest
from pathlib import Path
from unittest import mock
import xml.etree.ElementTree as ET

import first_start_look as look
import shared_files

LINES = ('Starting Kodi (21.3)', 'load skin from: /app/skin', 'load skin from: /phone/skin', 'Kodi iOS startup: 12 rows and heroes filled from the lists shipped in the app',
         'script.skinvariables - update_xml: 5.1', 'load skin from: /phone/skin', 'Kodi iOS startup: Home rows ready after 9 s', look.CHECKLIST)
AGAIN = ('script.skinvariables - update_xml: 7.0', 'load skin from: /phone/skin')


def log(*lines):
    return '\n'.join('2027-01-01 10:00:%02d.000 T:1 info <general>: %s' % (number, line) for number, line in enumerate(lines)) + '\n'


class Log(unittest.TestCase):
    def test_a_right_start_is_green_and_its_times_are_told(self):
        red, told = look.judge_log('a line without a time\n' + log(*LINES, 'Starting nothing'))
        self.assertEqual(red, [])
        self.assertEqual((told['seconds from opening to Home with its rows'], told['the skin was loaded'], told['rows and heroes from the lists in the app']), (6.0, 3, 12))

    def test_the_rows_built_again_are_red_twice(self):
        red, told = look.judge_log(log(*LINES, *AGAIN))
        self.assertEqual((len(red), told['loaded after the checklist']), (2, 1))

    def test_each_fault_is_named(self):
        for gone, words in (('load skin from: /app', 'loaded 2 times'), ('12 rows', 'no row was filled'), ('update_xml', 'own build is not in the log'), (look.CHECKLIST, 'did not reach')):
            red, _ = look.judge_log(log(*[line for line in LINES if gone not in line]))
            self.assertEqual(len(red), 1, gone)
            self.assertIn(words, red[0])
        self.assertIn('no row was filled', look.judge_log(log(*[line.replace('12 rows', '0 rows') for line in LINES]))[0][0])

    def test_slow_is_not_red(self):
        slow = log(*LINES).replace(' 10:00:06', ' 10:09:06').replace(' 10:00:07', ' 10:09:07')
        self.assertEqual(look.judge_log(slow)[0], [])

    def test_the_words_are_still_those_of_the_app(self):
        """A line with new words would make the look red, or worse, blind."""
        app = '\n'.join(path.read_text(encoding='utf-8') for _, path in shared_files.walk('migration/bundled-bootstrap'))
        for words in ('first-run checklist page', 'Home rows %s after %.1f s', "'ready'", 'rows and heroes filled from the lists shipped in the app', "'KodiIOS.Activating'", 'busy: closed %s after %.0f s'):
            self.assertTrue(words in app, words)


class Circle(unittest.TestCase):
    def looks(self, circle, card=None, box=None, end=10):
        return [(at / 5, circle[0] <= at / 5 < circle[1], card is not None and at / 5 >= card, box is not None and at / 5 >= box) for at in range(end * 5)]

    def test_it_stays_until_the_card(self):
        self.assertEqual(look.judge_circle(self.looks((.4, 7.4), 7.4))[0], [])
        self.assertEqual(look.judge_circle(self.looks((.4, 7), 7.6))[0], [])      # one hands over to the other

    def test_what_is_red(self):
        for looks, words in ((self.looks((.4, 3), 7.4), 'went 4.4 s before'), (self.looks((.4, 3)), 'did not come, and the circle went 3.0 s'), (self.looks((.4, 99)), 'did not come'),
                             (self.looks((.4, 3), None, 3), 'a message came'), (self.looks((99, 99), 7), 'no circle'), (self.looks((.4, 2), 2), 'was not late')):
            red, _ = look.judge_circle(looks)
            self.assertEqual(len(red), 1)
            self.assertIn(words, red[0])


class Course(unittest.TestCase):
    """A made-up Kodi from its start on."""
    def go(self, again=False, circle=7.0, reaches=True, site=False, leaves=True, message=False):
        now, state = [0.0], {'window': 10000, 'page': True, 'played': None, 'ran': [], 'lines': list(LINES if reaches else LINES[:4]), 'pictures': []}

        def rpc(method, params=None):
            since = now[0] - state['played'] if state['played'] is not None else -1
            if now[0] < 5:
                raise ConnectionRefusedError
            if method == 'Input.Back':
                state['page'] = False
            if method == 'GUI.GetProperties' and message and 'ActivateWindow(home)' in state['ran'] and now[0] > state['home'] + 10:
                return {'currentwindow': {'id': 12002}}
            if method == 'GUI.GetProperties':
                return {'currentwindow': {'id': 11100 if state['page'] else state['window']}}
            if method == 'XBMC.GetInfoLabels':
                return {name: '' for name in params['labels']}
            if method == 'XBMC.GetInfoBooleans':
                return {one: {look.CIRCLE: 0 <= since < circle, look.CARD: since >= 7, look.BOX: False}[one] for one in params['booleans']}

        def run(command):
            state['ran'].append(command)
            if command == 'ActivateWindow(settings)' and leaves:
                state['window'] = 10004
            if command == 'ActivateWindow(home)':
                state['window'], state['home'] = 10000, now[0]
                state['lines'] += AGAIN if again else ()
            if command == look.PLAY:
                state['played'] = now[0]
                state['lines'] += ['own: find site=knaben found=2'] if site else []
        found = look.course(rpc, run, lambda: log(*state['lines']), state['pictures'].append, lambda seconds: now.__setitem__(0, now[0] + seconds), lambda: now[0])
        return found, state

    def test_the_whole_way(self):
        (red, told), state = self.go()
        self.assertEqual(red, [])
        self.assertEqual(state['ran'], ['ActivateWindow(settings)', 'ActivateWindow(home)', look.PLAY])
        self.assertEqual(state['pictures'], ['checklist', 'home', 'circle', 'card'])
        self.assertAlmostEqual(told['the card came after'], 7, delta=.3)

    def test_each_fault(self):
        for fault, count in (({'again': True}, 2), ({'circle': 3.0}, 1), ({'reaches': False}, 1), ({'site': True}, 1), ({'leaves': False}, 1), ({'message': True}, 1)):
            self.assertEqual(len(self.go(**fault)[0][0]), count, fault)


class Three(unittest.TestCase):
    def test_three_starts_and_red_when_one_is(self):
        for wrong in (None, 2):
            asked = []

            def one(number):
                asked.append(number)
                if number == wrong:
                    raise OSError('gone')
                return [], {'the card came after': 7.0 + number}
            with tempfile.TemporaryDirectory() as out, contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(look.three(one, Path(out)), int(wrong is not None))
                kept = json.loads((Path(out) / 'result.json').read_text())
            self.assertEqual((asked, kept['passed']), ([1, 2, 3], wrong is None))
            self.assertIn('the middle', kept['lines'][-1])


class Phones(unittest.TestCase):
    def test_the_slow_play_is_a_right_add_on(self):
        self.assertEqual(ET.fromstring(look.SLOW_FILES['addon.xml']).get('id'), look.SLOW)
        compile(look.SLOW_FILES['default.py'], 'default.py', 'exec')
        self.assertEqual(len(ET.fromstring(look.listed(b'<addons><addon>a</addon></addons>'))), 2)
        with self.assertRaises(ValueError):
            look.listed(b'<addons/>')

    def test_android_installs_three_times_and_leaves_the_apps_files_alone(self):
        import android_rig as rig
        done, seen = [], {}
        with tempfile.TemporaryDirectory() as home:
            manifest = Path(home) / 'list.xml'
            manifest.write_bytes(b'<addons></addons>')
            quiet = rig.quiet

            def portrait(abi, assets, library):
                seen.update(rig.quiet({rig.MANIFEST: manifest, 'assets/a.py': manifest}, assets))
                return 'app.apk'
            with contextlib.ExitStack() as stack:
                for name, value in (('HOME', Path(home)), ('portrait', portrait), ('adb', lambda *args, **_: done.append(args[0]) or b''), ('as_root', lambda: None), ('calm', lambda _: None),
                                    ('no_boxes', lambda _: True), ('start', lambda *_: None)):
                    stack.enter_context(mock.patch.object(rig, name, value))
                stack.enter_context(mock.patch.object(look, 'course', lambda *_: ([], {})))
                stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
                self.assertEqual(look.main('android', 'x86', home, 'lib.so'), 0)
            self.assertIs(rig.quiet, quiet)
            self.assertEqual((done.count('install'), done.count('uninstall')), (3, 3))
            self.assertIs(seen['assets/a.py'], manifest)
            self.assertIn(look.SLOW.encode(), seen[rig.MANIFEST])
            self.assertEqual(len(list((Path(home) / 'evidence').glob('kodi-*.log'))), 3)

    def test_the_simulator_is_taken_away_also_after_a_fault(self):
        import ios_simulator as sim
        for fault in (False, True):
            said = []
            with tempfile.TemporaryDirectory() as home:
                def unpack(ipa, work):
                    app = Path(work) / 'Kodi.app'
                    (app / 'data/addons' / sim.BOOT).mkdir(parents=True)
                    (app / 'data/addons' / sim.BOOT / 'addon.xml').write_text('<addon/>')
                    (app / 'data/system').mkdir()
                    (app / 'data/system/addon-manifest.xml').write_text('<addons></addons>')
                    return app, []

                def say(*command, **_):
                    said.append(command[2])
                    if command[2] == 'boot' and fault:
                        raise RuntimeError('no')
                    return home if command[2] == 'get_app_container' else '{}' if command[2] == 'list' else 'made'
                with contextlib.ExitStack() as stack:
                    for name, value in (('unpack', unpack), ('say', say), ('choose', lambda *_: ({'name': 'a', 'identifier': 'a'}, {'name': 'b', 'identifier': 'b'})), ('start', lambda *_: 0), ('no_sites', lambda app: None)):
                        stack.enter_context(mock.patch.object(sim, name, value))
                    stack.enter_context(mock.patch.object(look, 'course', lambda *_: ([], {})))
                    stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
                    if fault:
                        with self.assertRaises(RuntimeError):
                            look.main('iphone', 'x.ipa', Path(home) / 'out')
                    else:
                        self.assertEqual(look.main('iphone', 'x.ipa', Path(home) / 'out'), 0)
                self.assertEqual((said.count('install'), said.count('uninstall'), said[-1]), (0, 0, 'delete') if fault else (3, 3, 'delete'))


if __name__ == '__main__':
    unittest.main()
