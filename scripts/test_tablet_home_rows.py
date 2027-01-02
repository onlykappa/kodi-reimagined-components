"""Sideways Home on a tablet follows the person's rows (migration/tablet/tablet_home.py): titles and lists stay together, an update does not undo it, and a phone does nothing."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import ast
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import textwrap
import types
import unittest
from unittest import mock

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import tablet_addon
import test_windows_home_rows as pc
import page_turn
import portrait
import skin_extras
sys.path.insert(1, str(ROOT / 'migration/tablet'))
import tablet_home
home_rows, rows_editor = pc.home_rows, pc.rows_editor
PAGE, LISTS = tablet_home.PAGES
DRAW = textwrap.dedent('''
    import sys
    sys.path.insert(0, sys.argv[1])
    skin, profile, lib, build, watch, temp = sys.argv[2:]
    import tempfile
    tempfile._candidate_tempdir_list = lambda: [temp + '/none']      # Android has no such folder
    sys.path.insert(1, lib)
    import tablet
    tablet.here = lambda *_: (1750, 2800)      # this is a tablet
    import tablet_home
    print(tablet_home.again(skin, profile, lib, build, watch, temp=temp))
''')


class Case(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.skin, self.profile, addons = (Path(folder.name) / name for name in ('a/b/c/skin', 'profile', 'app/addons'))
        self.temp = Path(folder.name) / 'kodi temp'
        self.temp.mkdir()
        for part in ('1080i', 'portrait', 'extras/portrait', 'tablet'):
            (self.skin / part).mkdir(parents=True)
        (self.skin / 'extras/portrait/white.png').write_bytes(b'')
        (self.skin / '1080i/Font.xml').write_text('<fonts><fontset id="Default" /></fonts>', encoding='utf-8')
        (self.skin / tablet_home.STOCK).write_text('<window><controls /></window>', encoding='utf-8')
        (self.skin / '1080i/Includes_Portrait.xml').write_text('the upright pages have their own', encoding='utf-8')
        shutil.copytree(pc.SEED, self.profile / 'addon_data/script.skinvariables')
        tablet_addon.make(addons)
        self.addon, self.watch = addons / tablet_addon.NAME, addons / 'plugin.video.kodi.ios.watch'
        self.draw()
        skin_extras.write_list(self.skin, tablet_home.PAGES)
        (self.skin / skin_extras.DRAWN).unlink()
        home_rows.note(self.profile).unlink()
        self.package = {name: (self.skin / name).read_bytes() for name in (*tablet_home.PAGES, skin_extras.LIST)}

    def draw(self):
        """As in the app: a program of its own, with nothing of the repository in reach."""
        run = subprocess.run([sys.executable, '-X', 'utf8', '-B', '-c', DRAW, *map(str, (self.addon, self.skin, self.profile, pc.LIB, self.addon / tablet_home.BUILD, self.watch, self.temp))],
                             capture_output=True, text=True, encoding='utf-8', cwd=str(self.addon), stdin=subprocess.DEVNULL)
        self.assertEqual(run.returncode, 0, run.stderr[-2000:])
        self.assertEqual(os.listdir(self.temp), [])
        return run.stdout.strip()

    def change(self, work):
        rows_editor.save(self.profile, 'homewidgets', work(rows_editor.load(self.profile, 'homewidgets')))

    def without(self, label):
        self.change(lambda held: [rows_editor.set_on(row, row['label'] != label) for row in held])

    def pairs(self):
        with mock.patch.multiple(home_rows, HOME=PAGE, LISTS=LISTS):
            return [(title, source) for title, source, _ in pc.rows(self.skin)]

    def now(self):
        return {name: (self.skin / name).read_bytes() for name in tablet_home.PAGES}

    def needed(self):
        return home_rows.needed(self.skin, self.profile, False, tablet_home.PAGES, asked=True)

    def update(self, package=None):
        package = package or self.package
        return skin_extras.bring(package.__getitem__, self.skin, skin_extras.sha(package[skin_extras.LIST]))

    def newer(self):
        """The next app's page: another one, with its list."""
        new = dict(self.package, **{PAGE: self.package[PAGE] + b'<!-- newer -->'})
        new[skin_extras.LIST] = json.dumps({name: skin_extras.sha(new[name]) for name in tablet_home.PAGES}).encode()
        return new

    def test_a_row_switched_off_goes_with_its_title_and_comes_back(self):
        before = self.pairs()
        self.assertGreater(len(before), 5)
        self.without('Netflix Originals')
        self.draw()
        gone = [pair for pair in before if 'with_networks=213' in pair[1]]
        self.assertEqual(len(gone), 1)
        self.assertEqual(self.pairs(), [pair for pair in before if pair not in gone])
        self.assertTrue(rows_editor.restore(self.profile, 'homewidgets'))      # Restore Default Rows
        self.draw()
        self.assertEqual(self.now(), {name: self.package[name] for name in tablet_home.PAGES})
        self.assertEqual(self.draw(), '[]')

    def test_no_name_of_a_colour_the_tablet_does_not_have(self):
        """A chosen colour and light mode are Windows' own so far: their names stand in no file of a phone package, and a page with one would have no background."""
        for name, data in self.now().items():
            for word in (b'$VAR[Look_', b'Paper_', b' look="'):
                self.assertNotIn(word, data, name)
        self.assertIn('windows_apply_ui.apply(skin, colours=False)', (pc.ROOT / 'scripts/tablet_pages.py').read_text(encoding='utf-8'))

    def test_moved_renamed_and_new_rows(self):
        def work(held):
            held = rows_editor.add(held, 'Trending & <Mine>', pc.TMDB % ('trending_week', 'movie'))
            held = rows_editor.rename(held, next(n for n, row in enumerate(held) if row['label'] == 'HBO Originals'), 'My HBO')
            return rows_editor.move_shown(held, next(n for n, row in enumerate(held) if row['label'] == 'Netflix Original Movies'), -1)
        before = self.pairs()      # by what fills them: a known title stands there as its number in the word list
        self.change(work)
        self.draw()
        now = self.pairs()
        self.assertEqual(len(now), len(before) + 1)
        self.assertEqual([title for title, source in now if 'with_networks=49' in source], ['My HBO'])
        self.assertEqual([title for title, source in now if 'info=trending_week' in source], ['Trending & <Mine>'])
        films, shows = (next(n for n, (_, source) in enumerate(now) if mark in source) for mark in ('with_companies=178464', 'with_networks=213'))
        self.assertLess(films, shows)

    def test_it_is_a_tablet_s_page_and_the_others_are_left_alone(self):
        text = (self.skin / PAGE).read_text(encoding='utf-8')
        for gone in (tablet_home.EXIT, tablet_home.P2P_WORDS):
            self.assertNotIn(gone, text)
        self.assertIn('<onload condition="String.IsEqual(Window(Home).Property(Portrait.Tab),movies)">', text)
        self.assertRaises(ValueError, tablet_home.no_ring_yet, text)      # its first button hands the ring on to nothing any more
        self.assertEqual((self.skin / tablet_home.STOCK).read_text(encoding='utf-8'), '<window><controls /></window>')
        self.assertEqual((self.skin / '1080i/Includes_Portrait.xml').read_text(encoding='utf-8'), 'the upright pages have their own')

    def test_an_update_brings_its_page_and_the_rows_go_into_it(self):
        self.without('Netflix Originals')
        self.draw()
        mine = self.pairs()
        new = self.newer()
        self.assertEqual(self.update(new), {'written': 2, 'taken away': 0, 'left as the person has it': 0})
        self.assertEqual((self.skin / PAGE).read_bytes(), new[PAGE])
        self.assertTrue(self.needed())
        self.draw()
        self.assertEqual(self.pairs(), mine)
        self.assertFalse(self.needed())
        self.assertIsNone(self.update(new))      # the next start: nothing

    def test_a_page_the_person_wrote_stays_as_before(self):
        (self.skin / PAGE).write_text('<window>mine</window>', encoding='utf-8')
        self.assertEqual(self.update(self.newer())['left as the person has it'], 1)

    def test_cut_off_while_drawing_everything_is_still_ours(self):
        self.without('Netflix Originals')
        self.draw()
        files = {PAGE: b'<a/>', LISTS: b'<b/>'}
        for written in (0, 1, 2):
            with self.subTest(written=written), self.assertRaises(KeyboardInterrupt):
                with skin_extras.drawing(self.skin, files):
                    for name in list(files)[:written]:
                        (self.skin / name).write_bytes(files[name])
                    raise KeyboardInterrupt
            (self.skin / skin_extras.LIST).write_text('{}', encoding='utf-8')      # an update finds it so
            self.assertEqual(self.update()['left as the person has it'], 0)
            self.assertEqual(self.now(), {name: self.package[name] for name in tablet_home.PAGES})
            self.draw()

    def test_only_a_tablet_asks_for_it(self):
        for turned, page, wanted in ((None, True, 0), ((1920, 1200), False, 0), ((1920, 1200), True, 1)):
            asked = []
            (self.skin / PAGE).unlink(missing_ok=True)
            if page:
                (self.skin / PAGE).write_bytes(b'<window/>')
            xbmc = types.SimpleNamespace(LOGINFO=1, log=lambda *_: None, getCondVisibility=lambda _: False, getInfoLabel=lambda _: '1')
            with mock.patch.multiple(portrait, TURNED=turned, row_files=lambda *_: {}, write=lambda *_: [], fingerprint=lambda *_: ''):
                portrait.refresh_rows(xbmc, asked.append, str(self.skin), str(self.profile))
            self.assertEqual(asked, ['RunScript(service.kodi.windows.bootstrap,home_rows)'] * wanted)

    def test_the_start_asks_only_for_somebody_with_rows_of_their_own(self):
        asked, said = [], []
        xbmc = types.SimpleNamespace(executebuiltin=asked.append)
        with mock.patch.dict(sys.modules, xbmcvfs=types.SimpleNamespace(translatePath=lambda _: str(self.profile))):
            page_turn.rows_at_start(xbmc, said.append)
            self.assertEqual(asked, [])
            self.without('Netflix Originals')
            page_turn.rows_at_start(xbmc, said.append)
        self.assertEqual((asked, said), (['RunScript(service.kodi.windows.bootstrap,home_rows,start)'], []))
        with mock.patch.dict(sys.modules, xbmcvfs=None):
            page_turn.rows_at_start(xbmc, said.append)      # never stops the turn loop
        self.assertEqual(len(said), 1)

    def run_main(self, word, tablet=(1750, 2800), pages='sideways', film=0):
        """-> (drawn, what Kodi was told)"""
        drawn, told, waits = [], [], [film]

        def plays(_):
            waits[0] -= 1
            return waits[0] >= 0
        kodi = dict(xbmc=types.SimpleNamespace(LOGINFO=1, LOGERROR=4, log=lambda *_: None, executebuiltin=told.append, getCondVisibility=plays, Monitor=lambda: types.SimpleNamespace(waitForAbort=lambda _: False)),
                    xbmcaddon=types.SimpleNamespace(Addon=lambda _: types.SimpleNamespace(getAddonInfo=lambda _: 'watch')),
                    xbmcvfs=types.SimpleNamespace(translatePath=lambda path: 'KODI:' + path),
                    xbmcgui=types.SimpleNamespace(Window=lambda _: types.SimpleNamespace(getProperty=lambda _: pages)))
        import tablet as size
        with mock.patch.dict(sys.modules, kodi), mock.patch.object(size, 'here', lambda *_: tablet), mock.patch.object(tablet_home, 'again', lambda *given: drawn.append(given[-1]) or ['x']), \
                mock.patch.multiple(home_rows, _places=lambda: (str(self.skin), str(self.profile), str(pc.LIB)), _trakt=lambda _: False):
            tablet_home.main(word)
        self.assertLessEqual(set(drawn), {'KODI:special://temp/'})      # Android has no folder of its own for it
        return len(drawn), told

    def test_the_command(self):
        self.assertEqual(self.run_main('', tablet=None), (0, []))      # a phone has the same add-on
        self.assertEqual(self.run_main(''), (1, ['ReloadSkin()']))
        self.assertEqual(self.run_main('', pages='upright'), (1, []))      # the turn loads it
        self.assertEqual(self.run_main('', film=3), (1, ['ReloadSkin()']))
        home_rows.remember(self.skin, self.profile, False, tablet_home.PAGES)
        self.assertEqual(self.run_main('start'), (0, []))
        self.without('Netflix Originals')
        self.assertEqual(self.run_main('start'), (1, ['ReloadSkin()']))

    def test_kodi_s_python_can_read_it(self):
        for path in (Path(tablet_home.__file__), Path(page_turn.__file__), Path(skin_extras.__file__), pc.BOOT / 'home_rows.py'):
            ast.parse(path.read_text(encoding='utf-8'), feature_version=(3, 8))

    @unittest.skipUnless(os.environ.get('KODI_BUILT_ADDONS'), 'needs the add-ons of a built package')
    def test_the_package_s_own_page(self):
        """The real skin of a package, drawn again with the rows it came with: byte for byte the same (but for the line ends of a PC)."""
        built = Path(os.environ['KODI_BUILT_ADDONS'])
        self.skin, self.watch = self.skin.parent / 'real', built / self.watch.name
        for part in ('1080i', 'portrait', 'tablet', 'extras/portrait'):
            shutil.copytree(built / 'skin.arctic.fuse.3' / part, self.skin / part)
        before = self.now()
        self.draw()
        self.assertEqual({name: data.replace(b'\r\n', b'\n') for name, data in self.now().items()}, before)


if __name__ == '__main__':
    unittest.main()
