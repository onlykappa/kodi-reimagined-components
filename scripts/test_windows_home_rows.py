"""The PC's Home follows the person's rows (home_rows.py): titles and lists stay together, the package's page comes out again byte for byte, and an update does not undo it."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import textwrap
import types
import unittest
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import shared_files

LIB = Path(shared_files.LIB)
BOOT = ROOT / 'migration/windows/service.kodi.windows.bootstrap'
UI = ROOT / 'migration/windows/ui'
SEED = ROOT / 'migration/ios/userdata/addon_data/script.skinvariables'
sys.path.insert(0, str(LIB))
sys.path.insert(0, str(BOOT))
import home_rows
import layout_choice
import rows_editor
sys.path.remove(str(BOOT))
TMDB = 'plugin://plugin.video.themoviedb.helper/?info=%s&tmdb_type=%s'
DRAW = textwrap.dedent('''
    import sys
    sys.path.insert(0, sys.argv[1])
    import home_rows
    from pathlib import Path
    skin, profile, lib, build, trakt = sys.argv[2:]
    sys.path.insert(0, lib)
    print(home_rows.again(skin, profile, lib, build, trakt == '1'))
''')


def rows(skin, tab=5000):
    """[(title, the list that fills it, wide)] of the page on the disk, in order."""
    lists = dict(re.findall(r'<variable name="(Portrait_Cache_Row_[^"]+)">(.*?)</variable>', (skin / home_rows.LISTS).read_text(encoding='utf-8'), re.S))
    out = []
    for group in ET.parse(str(skin / home_rows.HOME)).getroot().iter('control'):
        kids = [c for c in group if c.tag == 'control']
        box = [c for c in kids if c.get('type') in ('list', 'fixedlist') and tab < int(c.get('id') or 0) < tab + 100]
        if group.get('type') != 'group' or len(box) != 1:
            continue
        source = box[0].findtext('content') or ''
        named = re.search(r'Portrait_Cache_Row_\w+', source)
        if named:
            source = ' '.join(re.findall(r'<value[^>]*>([^<]*)</value>', lists.get(named[0], '')))
        title = next(c.findtext('label') for c in kids if c.get('type') == 'label')
        out.append((title, source.replace('&amp;', '&'), group.findtext('height') != '470'))
    return out


class Case(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.skin, self.profile, self.addon = (Path(folder.name) / n for n in ('a/b/c/skin', 'profile', 'a/b/c/addon'))
        for part in ('1080i', 'portrait', 'extras/portrait', 'extras/windows'):
            (self.skin / part).mkdir(parents=True)
        (self.skin / 'extras/portrait/white.png').write_bytes(b'')
        (self.skin / 'extras/paper.json').write_text('{"whites": ["white.png"], "twins": [], "names": {}}', encoding='utf-8')      # light mode goes on the new page too
        (self.skin / '1080i/Font.xml').write_text('<fonts><fontset id="Default" /></fonts>', encoding='utf-8')
        (self.skin / '1080i/Includes.xml').write_text('<includes></includes>', encoding='utf-8')
        (self.skin / home_rows.ORIGINAL).write_text('<window><controls /></window>', encoding='utf-8')
        shutil.copytree(SEED, self.profile / 'addon_data/script.skinvariables')
        self.addon.mkdir()
        for name in ('home_rows.py', 'menu_order.py', 'layout_choice.py'):
            shutil.copyfile(BOOT / name, self.addon / name)
        home_rows.pack(self.addon, UI)
        shutil.copytree(BOOT / 'resources/language', self.addon / 'resources/language')
        self.draw()

    def draw(self, trakt=False):
        """As in the app: a program of its own, with nothing of the repository in reach."""
        run = subprocess.run([sys.executable, '-X', 'utf8', '-B', '-c', DRAW, str(self.addon), str(self.skin), str(self.profile), str(LIB), str(self.addon / home_rows.BUILD), '1' if trakt else '0'],
                             capture_output=True, text=True, encoding='utf-8', cwd=str(self.addon), stdin=subprocess.DEVNULL)
        self.assertEqual(run.returncode, 0, run.stderr[-2000:])
        return run.stdout

    def change(self, work, lst='homewidgets'):
        held = rows_editor.load(self.profile, lst)
        rows_editor.save(self.profile, lst, work(held))

    def at(self, held, label):
        return next(n for n, r in enumerate(held) if r['label'] == label)

    def pairs(self, tab=5000):
        return [(title, source) for title, source, _ in rows(self.skin, tab)]

    def test_the_skin_is_asked_for_by_its_own_folder(self):
        """A copy with portable_data: special://home is portable_data, and the skin lies beside it in addons (seen in Kodi 2027-01-01)."""
        addons = {'service.kodi.ios.bootstrap': 'C:/app/addons/service.kodi.ios.bootstrap', home_rows.SKIN: 'C:/app/addons/' + home_rows.SKIN}
        held = {name: sys.modules.get(name) for name in ('xbmcaddon', 'xbmcvfs')}
        sys.modules['xbmcaddon'] = types.SimpleNamespace(Addon=lambda ident: types.SimpleNamespace(getAddonInfo=lambda _: addons[ident]))
        sys.modules['xbmcvfs'] = types.SimpleNamespace(translatePath=lambda path: path.replace('special://home/', 'C:/app/portable_data/').replace('special://profile/', 'C:/app/portable_data/userdata/'))
        path = list(sys.path)
        try:
            skin, profile, _ = home_rows._places()
        finally:
            sys.path[:] = path
            for name, module in held.items():
                sys.modules.pop(name) if module is None else sys.modules.__setitem__(name, module)
        self.assertEqual((skin, profile), ('C:/app/addons/' + home_rows.SKIN, 'C:/app/portable_data/userdata/'))

    def test_a_row_switched_off_takes_its_title_along(self):
        before = self.pairs()
        self.change(lambda held: [rows_editor.set_on(r, r['label'] != 'Netflix Originals') for r in held])
        self.draw()
        after = self.pairs()
        self.assertEqual(len(after), len(before) - 1)
        gone = [pair for pair in before if 'with_networks=213' in pair[1]]
        self.assertEqual(len(gone), 1)
        self.assertEqual(after, [pair for pair in before if pair not in gone])

    def test_new_moved_and_renamed_rows(self):
        def work(held):
            held = rows_editor.add(held, 'Trending & <Mine>', TMDB % ('trending_week', 'movie'))
            held = rows_editor.rename(held, self.at(held, 'HBO Originals'), 'My HBO')
            return rows_editor.move_shown(held, self.at(held, 'Netflix Original Movies'), -1)
        self.change(work)
        self.draw()
        now = rows(self.skin)
        self.assertEqual([t for t, s, _ in now if 'with_networks=49' in s], ['My HBO'])
        self.assertEqual([t for t, s, _ in now if 'info=trending_week' in s], ['Trending & <Mine>'])
        films, shows = (next(n for n, (_, s, _) in enumerate(now) if mark in s) for mark in ('with_companies=178464', 'with_networks=213'))
        self.assertLess(films, shows)

    def test_poster_or_wide_and_the_other_tabs(self):
        tv = self.pairs(25000)
        self.change(lambda held: rows_editor.set_style(held, self.at(held, 'Popular Movies'), ''), '1102widgets')
        self.draw()
        self.assertEqual([wide for _, s, wide in rows(self.skin, 15000) if 'sort_by=popularity.desc' in s and 'with_' not in s], [True])
        self.assertEqual(self.pairs(25000), tv)

    def test_the_lists_it_came_with_give_the_page_it_came_with(self):
        names = [home_rows.HOME, home_rows.LISTS]
        before = [(self.skin / n).read_bytes() for n in names]
        self.change(lambda held: held[:4])
        self.assertIn('Home.xml', self.draw())
        self.assertNotEqual([(self.skin / n).read_bytes() for n in names], before)
        rows_editor.restore(self.profile, 'homewidgets')
        self.draw()
        self.assertEqual([(self.skin / n).read_bytes() for n in names], before)

    def test_trakt_rows_only_when_signed_in(self):
        mine = lambda: [s for _, s in self.pairs() if 'trakt_becauseyouwatched' in s]
        self.assertEqual(len(mine()), 0)
        self.draw(trakt=True)
        self.assertEqual(len(mine()), 2)

    def test_when_the_start_has_to_draw(self):
        need = lambda trakt=False: home_rows.needed(self.skin, self.profile, trakt)
        self.assertFalse(need())                                     # nobody changed a row: never
        home_rows.note(self.profile).unlink()
        self.assertFalse(need())
        package = (self.skin / home_rows.HOME).read_bytes()
        self.change(lambda held: held[:5])
        self.assertTrue(need())
        self.draw()
        self.assertFalse(need())
        self.assertTrue(need(True))                                  # signed in to Trakt since
        (self.skin / home_rows.HOME).write_bytes(package)            # an update
        self.assertTrue(need())
        self.draw()
        self.assertFalse(need())

    def test_all_files_or_none(self):
        before = {n: (self.skin / n).read_bytes() for n in (home_rows.HOME, home_rows.LISTS)}
        real, calls = os.replace, []

        def fails(a, b):
            calls.append(b)
            if len(calls) == 2:
                raise PermissionError('held')
            real(a, b)
        home_rows.os.replace = fails
        try:
            with self.assertRaises(PermissionError):
                home_rows.write(self.skin, {home_rows.LISTS: b'<a/>', home_rows.HOME: b'<b/>'})
        finally:
            home_rows.os.replace = real
        self.assertEqual({n: (self.skin / n).read_bytes() for n in before}, before)
        self.assertEqual(list(self.skin.rglob('*.new')), [])

    def test_the_drawing_steps_need_nothing_else(self):
        for name in home_rows.PARTS:      # Kodi's Python is 3.8
            import ast
            ast.parse((UI / (name + '.py')).read_text(encoding='utf-8'), feature_version=(3, 8))
        ast.parse((BOOT / 'home_rows.py').read_text(encoding='utf-8'), feature_version=(3, 8))
        build = (ROOT / 'scripts/windows_initialize.py').read_text(encoding='utf-8')
        self.assertIn('home_rows.pack(', build)
        self.assertIn('home_rows.at_start(', (BOOT / 'service.py').read_text(encoding='utf-8'))

    def test_a_layout_asks_for_one_drawing_and_the_way_back_for_another(self):
        needed = lambda: home_rows.needed(self.skin, self.profile)
        package = (self.skin / home_rows.HOME).read_bytes()
        home_rows.note(self.profile).unlink()
        self.assertFalse(needed())                                          # nothing chosen: nothing is done
        layout_choice.save(self.profile, {'size': 'large'})
        self.assertTrue(needed())
        self.draw()
        self.assertFalse(needed())
        layout_choice.save(self.profile, {})
        self.assertTrue(needed())
        self.draw()
        self.assertEqual(((self.skin / home_rows.HOME).read_bytes(), needed()), (package, False))

    def test_a_layout_file_nobody_can_read_is_todays_look(self):
        path = self.profile / layout_choice.FILE
        path.parent.mkdir(parents=True, exist_ok=True)
        for text, home in (('nonsense', 'big'), ('[1]', 'big'), ('{"home": "other", "menu": "side"}', 'big'), ('{"home": "shift"}', 'shift')):
            path.write_text(text, encoding='utf-8')
            self.assertEqual(layout_choice.load(self.profile)['home'], home)
        self.assertEqual(layout_choice.save(self.profile, {'home': 'big'}), layout_choice.DEFAULT)
        self.assertFalse(path.exists())

    @unittest.skipUnless(os.environ.get('KODI_BUILT_SKIN'), 'needs a built package')
    def test_the_package_s_own_page(self):
        """The real skin of a package, drawn again with the rows it came with: byte for byte the same."""
        built = Path(os.environ['KODI_BUILT_SKIN'])
        for part in ('1080i', 'portrait'):
            shutil.rmtree(str(self.skin / part))
            shutil.copytree(built / part, self.skin / part)
        shutil.copyfile(built / home_rows.ORIGINAL, self.skin / home_rows.ORIGINAL)
        seeds = 'plugin.video.kodi.ios.watch/resources/seeds/listings.json'      # the rows' first pictures
        (self.skin.parent / seeds).parent.mkdir(parents=True)
        shutil.copyfile(built.parent / seeds, self.skin.parent / seeds)
        self.assertEqual(self.draw().strip(), '[]')


if __name__ == '__main__':
    unittest.main()
