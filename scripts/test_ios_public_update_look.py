"""The look at the update from a public app (ios_public_update_look.py), with a stand-in for the Mac and for Kodi."""
import contextlib, io, json, tempfile, types, unittest
from pathlib import Path
from unittest import mock

import ios_public_update_look as public
import shared_files
look = public.look
LOAD = ' T:1    info <general>:   load skin from: /Users/runner/x/addons/skin.arctic.fuse.3/ (version: 3.4.8)\n'
FOLDER = ' T:1    info <general>: Loading custom window XMLs from skin path /Users/runner/x/addons/skin.arctic.fuse.3/%s\n'


def loaded(*folders):
    return LOAD + ''.join(FOLDER % one for one in folders)


def look_saver(path):
    return path.read_text().split('>')[2].split('<')[0]


class Mac:
    """An app on a simulated iPad. knows: at which start, and from which turn in it, Kodi knows the folder `tablet`."""
    def __init__(self, temp, device='ipad', knows=(1, 1), old_runs=True, page_fails='', lost=False, missing=False, asked=False, welcome=False, turns=True, saves='interfacesettings'):
        self.temp, self.device, self.knows, self.old_runs, self.page_fails = Path(temp), device, knows, old_runs, page_fails
        self.lost, self.missing, self.asked, self.welcome, self.turns, self.saves, self.page_open = lost, missing, asked, welcome, turns, saves, ''
        self.data, self.clock, self.start, self.turned, self.window, self.saver, self.wide = self.temp / 'data', 0.0, 0, 0, 10000, 'x', False
        self.pictures, self.old, self.helpers, self.opened = [], [], [], []
        self.favourites, self.again = [], 0
        self.settings = self.data / 'userdata/guisettings.xml'
        self.settings.parent.mkdir(parents=True)
        self.write('screensaver.dim')
        self.packed = self.temp / 'new/Kodi.app/addons' / public.SKIN
        self.own = self.data / 'addons' / public.SKIN
        for root in (self.packed, self.own):
            for name in ('tablet/Home.xml', 'media/ours.png', '1080i/Other.xml'):
                if root is self.packed or not (missing and name == 'media/ours.png'):
                    (root / name).parent.mkdir(parents=True, exist_ok=True)
                    (root / name).write_text('same' if name[0] != '1' else str(root is self.own))
        (self.packed / 'extras').mkdir()
        (self.packed / public.LIST).write_text(json.dumps({'tablet/Home.xml': 'a', 'media/ours.png': 'b'}))

    def log(self, text):
        with open(self.data / 'kodi.log', 'a', encoding='utf-8') as handle:
            handle.write(text)

    def write(self, value):
        self.settings.write_text('<settings version="2"><setting id="screensaver.mode">%s</setting></settings>' % value)

    def builtins(self, *commands):
        self.page_open = commands[-1]

    def say(self, *command, **_):
        """simctl: an app installed over another one gets a new folder with all that was in the old one."""
        if command[:3] == ('xcrun', 'simctl', 'install'):
            new = self.temp / 'data-of-the-newer-app'
            self.data.rename(new)
            self.settings, self.own, self.data = new / self.settings.relative_to(self.data), new / self.own.relative_to(self.data), new
        return str(self.data)

    def launch(self, made, out, helper, step):
        self.helpers.append(helper)
        again, self.again = not self.again, 1      # the first start here is the older app's second one
        self.start, self.turned, self.window = self.start + (not again), 0, 11000 if self.welcome and not again and not self.start else 10000
        self.saver, self.ours = look_saver(self.settings), (self.settings.parent / 'addon_data' / look.BOOT / 'settings.xml').read_text()      # a started Kodi knows only what is in its files
        if not again and self.lost == 'setting':
            self.saver = 'screensaver.dim'
        if not again and self.lost == 'ours':
            self.ours = ''
        if not again and self.lost == 'file':
            (self.settings.parent / 'addon_data' / look.BOOT / public.BESIDE).unlink(missing_ok=True)
        if not again and self.lost == 'favourite':
            self.favourites = []
        self.log(loaded('portrait', '1080i') + 'Kodi iOS startup timeline: 8.9 s\n' + ('own: hosted: asked in all: 4khdhub 1\n' if self.asked and self.start == 1 else ''))

    def turn(self, wide):
        if not self.turns:
            raise RuntimeError('the screen did not turn')
        self.wide = wide
        if wide:
            self.turned += 1
        self.log(look.TURNED + ('sideways' if wide else 'upright') + '\n' + loaded(*((['tablet'] if (self.start, self.turned) >= self.knows else []) if wide else ['portrait']), '1080i'))
        return "Apple's menu"

    def rpc(self, method, params=None):
        if method == 'GUI.GetProperties':
            return {'currentwindow': {'id': self.window, 'label': 'x'}}
        if method == 'Settings.SetSettingValue':
            self.saver = params['value']
        if method == 'Favourites.AddFavourite':
            self.favourites.append({'title': params['title']})
        if method == 'Favourites.GetFavourites':
            return {'favourites': self.favourites or None}
        if method == 'XBMC.GetInfoLabels':
            return {params['labels'][0]: 'true' if 'id="%s">true<' % public.OURS in self.ours else 'false'}
        if method == 'Settings.GetSettingValue':
            return {'value': self.saver}
        if method == 'Input.Back':
            self.window = 10000
            if self.page_open == 'ActivateWindow(%s)' % self.saves:      # only Back writes the file
                self.write(self.saver)

    def page(self, name, commands, seconds, row, picture, prefix=''):
        self.opened.append(prefix + name)
        picture(prefix + name)
        return {'page': prefix + name, **({'failed': 'another window is open'} if prefix + name == self.page_fails else {})}

    def main(self, older, device, out, pages):
        """ios_simulator.main with an app that is there already."""
        self.old.append(Path(older).stem)
        out.mkdir(parents=True)
        self.work = out.parent / ('work-' + device)
        self.work.mkdir()
        if device == 'ipad':
            (self.work / 'turn.dylib').write_text('x')
        result = {'made': 'made', 'steps': [], 'pages': [], 'wrong': []}
        ready = self.data / look.BOOT / 'startup-ready.json'
        if self.old_runs is True or self.old_runs == self.old[-1]:
            ready.parent.mkdir(parents=True, exist_ok=True)
            ready.write_text('{}')
            self.log('3 copies made or refreshed\n')
        try:
            look.tour(self.data, lambda name: self.pictures.append(name) or 99, result['steps'].append, result, self.turn if device == 'ipad' else None)
        except Exception as error:
            result['stopped'] = '%s: %s' % (type(error).__name__, error)
        return result

    def go(self, *older):
        time = types.SimpleNamespace(monotonic=lambda: self.clock, sleep=lambda seconds: setattr(self, 'clock', self.clock + seconds))
        menus = []
        def menu(words, picture, small, result, step):
            menus.append(self.wide)
            result['menu'] = {'seen': True}
        with mock.patch.multiple(look, rpc=self.rpc, builtins=self.builtins, time=time, main=self.main, start=self.launch, open_page=self.page, tour=None, LOOKS=look.LOOKS,
                                 add_helper=lambda app: None, unpack=lambda ipa, work: (self.temp / 'new/Kodi.app', []), sign=lambda *a: None, say=self.say), \
             mock.patch.object(public, 'time', time), mock.patch.object(public.subtitles, 'english', lambda app: None), mock.patch.object(public.subtitles, 'tour', menu), contextlib.redirect_stdout(io.StringIO()):
            result = public.main('new.ipa', self.device, self.temp / 'run/look', *(older or ('1373.ipa', '1379.ipa')))
        self.menus = menus
        self.assert_same = json.loads((self.temp / 'run/look/result.json').read_text(encoding='utf-8'))
        return result


class PublicUpdate(unittest.TestCase):
    def go(self, **how):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        mac = Mac(temp.name, **how)
        return mac, mac.go()

    def test_every_turn_shows_our_pages(self):
        mac, result = self.go()
        self.assertEqual(result['wrong'], [])
        self.assertNotIn('stopped', result)
        self.assertEqual({name: found['folders'] for name, found in result['turns'].items()}, {
            'first-sideways-at-once': ['tablet', '1080i'], 'first-upright-again': ['portrait', '1080i'], 'first-sideways-later': ['tablet', '1080i'], 'first-upright-at-the-end': ['portrait', '1080i'],
            'second-sideways': ['tablet', '1080i'], 'second-upright-again': ['portrait', '1080i']})
        self.assertTrue(all(found['the app says so'] for found in result['turns'].values()))
        self.assertEqual(mac.opened, [prefix + name for prefix in ('first-', 'second-', 'second-side-') for name in public.NAMES])
        for name in ('older-home', 'first-sideways-at-once', 'first-sideways-later', 'second-sideways'):
            self.assertIn(name, mac.pictures)
        self.assertEqual((mac.old, mac.menus, result['public app'], result['public apps that could not be set up here']), (['1373'], [False], '1373.ipa', []))
        self.assertEqual([path.name for path in mac.helpers], ['turn.dylib'] * 3)
        self.assertEqual(sorted(path.name for path in (mac.temp / 'run/look').glob('kodi-*')), ['kodi-first.log', 'kodi-older-again.log', 'kodi-older.log'])
        self.assertIs(result['the newer app did its whole set-up again'], False)
        self.assertEqual(mac.assert_same, json.loads(json.dumps(result)))

    def test_a_turn_that_loads_only_the_old_skin_is_wrong_in_either_start(self):
        """1408 as it was: the app's own word was there, the pages were not (run 53180929380)."""
        for knows, names in (((1, 2), ['first-sideways-at-once']), ((2, 1), ['first-sideways-at-once', 'first-sideways-later']), ((3, 1), ['first-sideways-at-once', 'first-sideways-later', 'second-sideways'])):
            result = self.go(knows=knows)[1]
            self.assertEqual([text.split(':')[0] for text in result['wrong']], names)
            self.assertTrue(all("'folders': ['1080i']" in text and "'the app says so': True" in text for text in result['wrong']))

    def test_an_ipad_that_does_not_turn_is_wrong(self):
        wrong = self.go(turns=False)[1]['wrong']
        self.assertEqual(len(wrong), 3)
        self.assertIn('did not turn', wrong[0])

    def test_an_iphone_is_not_turned(self):
        mac, result = self.go(device='iphone')
        self.assertEqual((result['wrong'], result['turns'], mac.menus, mac.helpers), ([], {}, [], [None] * 3))
        self.assertEqual(mac.opened, [prefix + name for prefix in ('first-', 'second-') for name in public.NAMES])

    def test_what_the_old_look_checks_is_still_checked(self):
        self.assertEqual(self.go(missing=True)[1]['wrong'], ['not there after the update: media/ours.png'])
        self.assertIn('first: not Home but another page', self.go(welcome=True)[1]['wrong'][0])
        self.assertEqual(self.go(page_fails='second-film')[1]['wrong'], ['second-film: another window is open'])
        self.assertIn('a real site was asked (kodi-first.log)', self.go(asked=True)[1]['wrong'][0])
        told = self.go()[1]['update']
        self.assertEqual((told['our files in the package'], told['missing or other'], told['others that are not there'], told['others that differ']), (2, [], [public.LIST], 2))

    def test_what_a_person_would_miss(self):
        for lost, name in (('setting', "Kodi's own setting"), ('ours', "our add-on's setting"), ('file', 'the file beside our sign-ins'), ('favourite', 'the favourite')):
            self.assertEqual(self.go(lost=lost)[1]['wrong'], ['%s: lost in the update: %s' % (start, name) for start in ('first', 'second')])
        for saves in ('interfacesettings', 'settings'):
            result = self.go(saves=saves)[1]
            self.assertEqual((result['wrong'], set(result['the older app had'].values()), set(result['kept']['second'].values())), ([], {True}, {True}))

    def test_a_folder_that_is_gone_is_told_in_words(self):
        """Run 53192073433: only "StopIteration" stood there."""
        for error in (lambda: public.service_folder(Path('not-there')), lambda: public.theirs(Path('not-there'))):
            with self.assertRaisesRegex(LookupError, 'no userdata/guisettings.xml below the app.s folder .which is gone'):
                error()
        with tempfile.TemporaryDirectory() as temp, self.assertRaisesRegex(LookupError, 'which is there'):
            public.service_folder(Path(temp))

    def test_what_the_older_app_never_wrote_is_not_the_update_s_fault(self):
        """Run 53188213409."""
        wrong = self.go(saves='nothing')[1]['wrong']
        self.assertEqual(wrong, ["not judged, the older app itself did not have it after a start: Kodi's own setting"])

    def test_our_setting_goes_into_a_file_that_is_there(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp) / 'userdata/addon_data' / look.BOOT
            folder.mkdir(parents=True)
            (folder.parents[1] / 'guisettings.xml').write_text('<settings/>')
            (folder / 'settings.xml').write_text('<settings version="2"><setting id="last_tv">x</setting><setting id="%s" default="true">false</setting></settings>' % public.OURS)
            public.put(Path(temp))
            self.assertEqual([(one.get('id'), one.text) for one in public.ET.parse(folder / 'settings.xml').getroot()], [('last_tv', 'x'), (public.OURS, 'true')])
        self.assertIn('id="%s" type="boolean"' % public.OURS, (shared_files.LIB.parent / 'settings.xml').read_text(encoding='utf-8'))

    def test_the_other_public_app_is_taken_only_when_the_first_cannot_be_set_up(self):
        mac, result = self.go(old_runs='1379')
        self.assertEqual((mac.old, result['public app'], result['wrong']), (['1373', '1379'], '1379.ipa', []))
        self.assertIn('1373.ipa: RuntimeError: the public app: the first set-up was not over', result['public apps that could not be set up here'][0])
        self.assertTrue((mac.temp / 'run/look-1373/result.json').is_file())
        self.assertIn('stopped', self.go(old_runs=False)[1])

    def test_the_folders_of_the_last_load(self):
        self.assertEqual(public.folders(loaded('portrait', '1080i') + loaded('tablet', '1080i') + 'more\n'), ['tablet', '1080i'])
        self.assertEqual((public.folders('nothing'), public.folders(loaded('portrait') + LOAD)), ([], []))

    def test_version_1_gets_the_stand_in_it_has_a_place_for(self):
        with tempfile.TemporaryDirectory() as temp:
            lib = Path(temp) / 'addons' / look.BOOT / 'resources/lib'
            lib.mkdir(parents=True)
            (lib / 'independent_sites.py').write_text('x = 1\n')
            every = look.SEARCHES
            public.old_helper(Path(temp), look.no_sites)
            self.assertIn('no site is asked', (lib / 'independent_sites.py').read_text(encoding='utf-8'))
            self.assertIs(look.SEARCHES, every)
            with self.assertRaises(ValueError):      # the newer app still needs both
                look.no_sites(Path(temp))

    def test_the_names_are_the_app_s(self):
        self.assertEqual([one[0] for one in public.PAGES], list(public.NAMES))
        self.assertIn("stage('portrait_files')", (Path(__file__).resolve().parents[1] / 'migration/bundled-bootstrap/base/start/service.py').read_text(encoding='utf-8'))
        self.assertIn("LIST = '%s'" % public.LIST, (shared_files.LIB / 'skin_extras.py').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
