"""The test-copy loader on a made-up copy: which files it writes and removes, and that Sir's own Kodi is refused."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

sys.dont_write_bytecode = True
import load_test_copy as c  # noqa: E402

LIB = 'migration/x/resources/lib'


class Plan(unittest.TestCase):
    def test_changed_new_and_gone_files_and_nothing_else(self):
        texts = {'same.py': b'same\n', 'changed.py': b'one\n', 'gone.py': b'gone\n'}
        old = {'%s/%s' % (LIB, name): c.blob_id(data) for name, data in texts.items()}
        new = {LIB + '/same.py': old[LIB + '/same.py'], LIB + '/changed.py': c.blob_id(b'two\n'), LIB + '/fresh.py': c.blob_id(b'new\n')}
        with tempfile.TemporaryDirectory() as folder:
            addons = Path(folder)
            lib = addons / 'service.x/resources/lib'
            lib.mkdir(parents=True)
            (lib / 'same.py').write_bytes(b'same\n')
            (lib / 'changed.py').write_bytes(b'one\r\n')      # the copy's line ends may be Windows ones
            (lib / 'gone.py').write_bytes(b'gone\n')
            (lib / 'made_by_the_build.py').write_bytes(b'not from the repository\n')
            write, gone = c.plan(addons, old, new)
        self.assertEqual(write, {lib / 'changed.py': LIB + '/changed.py', lib / 'fresh.py': LIB + '/fresh.py'})
        self.assertEqual(gone, [lib / 'gone.py'])

    def test_a_file_that_only_moved_in_the_source_is_no_change(self):
        """The shared files are sorted by subject (shared_files.py); the copy lies flat."""
        def run(*args):
            subprocess.run(['git', '-C', str(repo), '-c', 'user.name=t', '-c', 'user.email=t@t', '-c', 'core.autocrlf=false', *args], check=True, capture_output=True)
        with tempfile.TemporaryDirectory() as folder:
            repo, addons = Path(folder) / 'repo', Path(folder) / 'addons'
            shared = repo / c.shared_files.OLD
            (shared / 'resources/lib').mkdir(parents=True)
            for name in ('moved', 'changed', 'gone', 'stays'):
                (shared / 'resources/lib' / (name + '.py')).write_bytes(name.encode() + b'\n')
            (shared / 'page.py').write_bytes(b'page\n')
            run('init', '-q'); run('add', '-A'); run('commit', '-qm', 'flat')
            c.shared_files.lay(repo, addons / 'service.kodi.ios.bootstrap')
            for name in ('moved', 'changed'):
                (shared / 'tv').mkdir(exist_ok=True)
                (shared / 'resources/lib' / (name + '.py')).rename(shared / 'tv' / (name + '.py'))
            (shared / 'tv/start').mkdir()
            (shared / 'page.py').rename(shared / 'tv/start/page.py')
            (shared / 'tv/changed.py').write_bytes(b'changed again\n')
            (shared / 'tv/fresh.py').write_bytes(b'fresh\n')
            (shared / 'resources/lib/gone.py').unlink()
            run('add', '-A'); run('commit', '-qm', 'sorted')
            write, gone = c.plan(addons, c.tree(repo, 'HEAD~1'), c.tree(repo, 'HEAD'))
            lib = addons / 'service.kodi.ios.bootstrap/resources/lib'
            self.assertEqual({p.name for p in write}, {'changed.py', 'fresh.py'})
            self.assertEqual({p.parent for p in write}, {lib})
            self.assertEqual(gone, [lib / 'gone.py'])

    def test_a_file_that_is_not_the_sources_is_found(self):
        start, blobs = c.shared_files.OLD + '/', {}

        def blob(data):
            blobs[c.blob_id(data)] = data
            return c.blob_id(data)
        new = {start + 'resources/lib/%s.py' % n: blob(b'new\n') for n in ('right', 'between_two_commits', 'missing', 'app_state')}
        new.update({start + 'addon.xml': blob(b'<addon version="1"><visible>new</visible></addon>'), 'migration/windows/app_state.py': blob(b'pc\n'), start + 'resources/lib/library_page.py': blob(b'W = 1\nnew = 2\n'),
                    'migration/windows/service.kodi.windows.bootstrap/runtime.py': blob(b'new\n')})      # the PC's own add-on counts too
        with tempfile.TemporaryDirectory() as folder:
            boot = Path(folder) / 'service.kodi.ios.bootstrap'
            lib = boot / 'resources/lib'
            lib.mkdir(parents=True)
            (boot / 'addon.xml').write_bytes(b'<addon version="1.5.77"><visible>old</visible></addon>')
            wide = b'W = 9     # Windows desktop (ui/status.py)\n'
            for name, data in (('right', b'new\r\n'), ('between_two_commits', b'half\n'), ('app_state', b'pc\n'), ('library_page', wide + b'old = 2\n')):
                (lib / (name + '.py')).write_bytes(data)
            differ, build = c.compare(Path(folder), new, new, blobs.get)
            self.assertEqual(differ, {lib / 'between_two_commits.py': b'new\n', lib / 'missing.py': b'new\n', lib / 'library_page.py': wide + b'new = 2\n',
                                      Path(folder) / 'service.kodi.windows.bootstrap/runtime.py': b'new\n',
                                      boot / 'addon.xml': b"<?xml version='1.0' encoding='utf-8'?>\n<addon version=\"1.5.77\"><visible>new</visible></addon>"})
            self.assertEqual(build, [])
            for file, data in differ.items():
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_bytes(data)
            self.assertEqual(c.compare(Path(folder), dict(new, **{start + 'addon.xml': 'older'}), new, blobs.get), ({}, []))      # brought over: no tester is held for it
            (boot / 'addon.xml').write_bytes(b'cut off <addon')
            self.assertEqual(c.compare(Path(folder), new, new, blobs.get), ({}, ['service.kodi.ios.bootstrap/addon.xml']))      # no version number to keep: only a build can

    def test_the_addon_xml_of_a_copy_is_what_the_build_would_write(self):
        import windows_addon_xml as w
        root = Path(__file__).resolve().parents[1]
        text = {addon: (root / path).read_bytes() for addon, path in w.SOURCES.items()}
        shared = w.wanted('service.kodi.ios.bootstrap', text['service.kodi.ios.bootstrap'], b'<addon version="1.5.77"/>')
        self.assertIn(b'version="1.5.77"', shared)
        self.assertNotIn(b'xbmc.service', shared)      # the PC's own add-on starts it; two would run
        own = w.wanted('service.kodi.windows.bootstrap', text['service.kodi.windows.bootstrap'], b'<addon version="9"/>')
        self.assertIn(b'xbmc.service', own)
        for name in w.NEEDED:
            self.assertEqual(own.count(b'addon="%s"' % name.encode()), 1, name)
        for addon in text:      # a copy that is right stays byte for byte as it is
            once = w.wanted(addon, text[addon], b'<addon version="2"/>')
            self.assertIs(w.wanted(addon, text[addon], once), once)

    def test_pages_written_again_still_fill_a_taller_screen(self):
        """On a 3:2 screen a copy's keyboard, sheets and pages ended 200 short: the build pins them to the screen's foot after writing them, the loader did not."""
        tall = '<window><controls><control type="image"><left>0</left><top>0</top><width>1920</width>%s</control></controls></window>'
        page = "from pathlib import Path\ndef install(skin):\n    (Path(skin) / '1080i/One.xml').write_text(%r)\n" % (tall % '<height>1080</height>')
        with tempfile.TemporaryDirectory() as folder:
            repo, home = Path(folder) / 'repo', Path(folder) / 'home'
            ui, skin = repo / 'migration/windows/ui', home / 'addons/skin.arctic.fuse.3/1080i'
            ui.mkdir(parents=True), skin.mkdir(parents=True), (repo / 'scripts').mkdir()
            (ui / 'one_page_of_a_test.py').write_text(page)
            (ui / 'screenshape.py').write_bytes((Path(__file__).resolve().parents[1] / 'migration/windows/ui/screenshape.py').read_bytes())
            (repo / 'scripts/shared_files.py').write_text('')
            (skin / 'Left.xml').write_text(tall % '<height>1080</height>')      # left short by an earlier load
            for args in (('init', '-q'), ('add', '-A'), ('commit', '-qm', 'x')):
                subprocess.run(['git', '-C', str(repo), '-c', 'user.name=t', '-c', 'user.email=t@t', '-c', 'core.autocrlf=false', *args], check=True, capture_output=True)
            new = c.tree(repo, 'HEAD')
            same = {p: s for p, s in new.items() if 'one_page' not in p}
            names, files, failed = c.screens(repo, home, 'HEAD', same, new)
            self.assertEqual((names, failed), (['one_page_of_a_test'], []))
            self.assertEqual({f.name for f in files}, {'One.xml', 'Left.xml'})
            for name in ('One.xml', 'Left.xml'):
                self.assertEqual((skin / name).read_text(), tall % '<bottom>0</bottom>')
            self.assertEqual(c.screens(repo, home, 'HEAD', new, new), ([], [], []))

    def test_a_step_that_changes_its_page_more_each_time_is_left_out_and_named(self):
        """2026-12-31: the film grid of two copies had a quarter of its posters' size and every title four times, and the loader had said nothing."""
        with tempfile.TemporaryDirectory() as folder:
            skin = Path(folder)
            (skin / '1080i').mkdir()
            page, other = skin / '1080i/One.xml', skin / '1080i/New.xml'
            page.write_text('<a/>')

            def grows(where):
                other.write_text('<new/>')
                page.write_text(page.read_text() + '<b/>')

            def stops(where):
                grows(where)
                raise KeyError('half way')
            for step, error in ((grows, c.Spoils), (stops, KeyError)):
                with self.assertRaises(error):
                    c.written_again(step, skin)
                self.assertEqual((page.read_text(), other.exists()), ('<a/>', False))
            c.written_again(lambda where: page.write_text('<c/>'), skin)
            self.assertEqual(page.read_text(), '<c/>')

    def test_the_phones_bar_along_the_bottom_never_comes_back(self):
        """2026-12-31: Library and Search of a test copy had a second menu bar; the pages were written again without the step that hides it."""
        with tempfile.TemporaryDirectory() as folder:
            repo, home = Path(folder) / 'repo', Path(folder) / 'home'
            ui, skin = repo / 'migration/windows/ui', home / 'addons/skin.arctic.fuse.3/1080i'
            ui.mkdir(parents=True), skin.mkdir(parents=True), (repo / 'scripts').mkdir()
            (ui / 'tabbar.py').write_bytes((Path(__file__).resolve().parents[1] / 'migration/windows/ui/tabbar.py').read_bytes())
            (repo / 'scripts/shared_files.py').write_text('')
            (skin / 'Hub.xml').write_text('<window><controls><control type="group" id="9200"><description>Library tab bar</description><visible>x</visible></control></controls></window>')
            for args in (('init', '-q'), ('add', '-A'), ('commit', '-qm', 'x')):
                subprocess.run(['git', '-C', str(repo), '-c', 'user.name=t', '-c', 'user.email=t@t', '-c', 'core.autocrlf=false', *args], check=True, capture_output=True)
            new = c.tree(repo, 'HEAD')
            self.assertEqual(c.screens(repo, home, 'HEAD', new, new)[0], ['tabbar'])
            self.assertIn('<visible>false</visible>', (skin / 'Hub.xml').read_text())
            self.assertEqual(c.screens(repo, home, 'HEAD', new, new), ([], [], []))

    def built(self, folder, steps):
        """A small repository with its own build (windows_apply_ui.py) of the given steps, and a copy made by it."""
        repo, home = Path(folder) / 'repo', Path(folder) / 'home'
        ui, lib, skin = repo / 'migration/windows/ui', repo / 'lib', home / 'addons/skin.arctic.fuse.3'
        for path in (ui, lib, repo / 'scripts', repo / 'migration/ios/userdata', skin / '1080i'):
            path.mkdir(parents=True)
        (repo / 'scripts/shared_files.py').write_text("from pathlib import Path\nLIB = Path(__file__).resolve().parents[1] / 'migration/lib'\n")
        (repo / 'migration/lib').mkdir()
        (repo / 'migration/lib/navigation.py').write_text('def patch_skin(skin):\n    pass\n')
        (repo / 'migration/lib/startup.py').write_text('')      # the phone's file of the same name has no step
        (repo / 'migration/lib/portrait.py').write_text("def build(skin, seed):\n    (skin / 'portrait').mkdir()\n    (skin / '1080i/IOSOne.xml').write_text('first')\n")
        load = "import importlib.util\nfrom pathlib import Path\nUI = Path(__file__).resolve().parents[1] / 'migration/windows/ui'\ndef step(name):\n    spec = importlib.util.spec_from_file_location('windows_' + name, UI / (name + '.py'))\n    m = importlib.util.module_from_spec(spec)\n    spec.loader.exec_module(m)\n    return m\ndef apply(skin):\n"
        (repo / 'scripts/windows_apply_ui.py').write_text(load + ''.join("    step('%s').install(skin)\n" % name for name in steps))
        for name, text in steps.items():
            (ui / (name + '.py')).write_text(text)
        for args in (('init', '-q'), ('add', '-A'), ('commit', '-qm', 'x')):
            subprocess.run(['git', '-C', str(repo), '-c', 'user.name=t', '-c', 'user.email=t@t', '-c', 'core.autocrlf=false', *args], check=True, capture_output=True)
        return repo, home, skin, c.tree(repo, 'HEAD')

    def test_our_pages_and_home_are_drawn_from_their_first_state_by_every_step(self):
        """2027-01-01: Home and Favourites could not be written into a finished copy, and the queue's page was left old without a word."""
        add = "def install(skin):\n    f = skin / '1080i/%s'\n    t = f.read_text()\n    assert 'done' not in t, 'a finished page'\n    f.write_text(t + ' done')\n"
        with tempfile.TemporaryDirectory() as folder:
            repo, home, skin, new = self.built(folder, {'startup': add % 'Home.xml', 'favourites': add % 'IOSOne.xml'})
            (skin / 'windows-original-Home.xml').write_text('home')
            (skin / '1080i/Home.xml').write_text('an old home done')
            (skin / '1080i/IOSOne.xml').write_text('an old page done')
            (skin / '1080i/IOSGone.xml').write_text('no step draws it any more')
            names, files, failed = c.screens(repo, home, 'HEAD', new, new)
            self.assertEqual(failed, [])
            self.assertEqual(((skin / '1080i/Home.xml').read_text(), (skin / '1080i/IOSOne.xml').read_text()), ('home done', 'first done'))
            self.assertFalse((skin / '1080i/IOSGone.xml').exists())
            self.assertEqual(names, ['2 pages drawn from the beginning'])
            self.assertFalse((skin / 'drawn.json').exists())

    def test_one_of_kodis_own_pages_that_may_be_old_is_named(self):
        once = "def install(skin):\n    f = skin / '1080i/MyVideoNav.xml'\n    t = f.read_text()\n    if 'mark' not in t:\n        f.write_text(t + ' mark')\n"
        stops = "def install(skin):\n    (skin / '1080i/IOSOne.xml').write_text('half')\n    raise ValueError('not found')\n"
        with tempfile.TemporaryDirectory() as folder:
            repo, home, skin, new = self.built(folder, {'grid': once, 'other': stops})
            (skin / '1080i/MyVideoNav.xml').write_text('films mark')
            old = {p: 'other' if p.endswith('/grid.py') else s for p, s in new.items()}
            names, files, failed = c.screens(repo, home, 'HEAD', old, new)
            self.assertEqual((skin / '1080i/IOSOne.xml').read_text(), 'first')      # what the stopped step had begun is undone
            self.assertEqual(len(failed), 2, failed)
            self.assertRegex(failed[0], "^other .*ValueError: not found")
            self.assertRegex(failed[1], '^MyVideoNav.xml .*grid changed')
            self.assertEqual((skin / '1080i/MyVideoNav.xml').read_text(), 'films mark')

    def test_the_pcs_widths_come_back_when_a_copy_lost_them(self):
        step = "def install(skin):\n    pass\ndef patch_constants(lib):\n    f = lib / 'library_page.py'\n    f.write_text(f.read_text().replace('W = 1', 'W = 9     # Windows desktop (ui/status.py)'))\n"
        with tempfile.TemporaryDirectory() as folder:
            repo, home, skin, new = self.built(folder, {'status': step})
            page = home / 'addons/service.kodi.ios.bootstrap/resources/lib/library_page.py'
            page.parent.mkdir(parents=True)
            page.write_text('W = 1\n')
            self.assertIn('library_page.py (the widths of the PC)', c.screens(repo, home, 'HEAD', new, new)[0])
            self.assertEqual(page.read_text(), 'W = 9     # Windows desktop (ui/status.py)\n')
            self.assertNotIn('library_page.py (the widths of the PC)', c.screens(repo, home, 'HEAD', new, new)[0])      # once is enough

    def test_a_drawing_that_fails_says_so_and_leaves_the_copy_alone(self):
        with tempfile.TemporaryDirectory() as folder:
            repo, home, skin, new = self.built(folder, {})
            (repo / 'migration/lib/portrait.py').write_text("def build(skin, seed):\n    raise KeyError('no room')\n")
            subprocess.run(['git', '-C', str(repo), '-c', 'user.name=t', '-c', 'user.email=t@t', 'commit', '-qam', 'y'], check=True, capture_output=True)
            (skin / '1080i/IOSOne.xml').write_text('old')
            new = c.tree(repo, 'HEAD')
            names, files, failed = c.screens(repo, home, 'HEAD', new, new)
            self.assertEqual((names, files, (skin / '1080i/IOSOne.xml').read_text()), ([], [], 'old'))
            self.assertRegex(failed[0], '^ALL our pages .*no room')

    def test_a_copy_that_has_the_show_page_also_gets_the_new_address_of_its_season_chips(self):
        # 2026-12-31: only the include file was written, the page kept the old address, and a change was timed that was not there
        from types import SimpleNamespace
        show = SimpleNamespace(CHIP_SOURCE='Source', variables=lambda: '<includes/>')
        old = '<window><content target="videos">$INFO[Container.FolderPath]</content><content target="videos">$INFO[Container(50).ListItem.FolderPath]</content></window>'
        with tempfile.TemporaryDirectory() as folder:
            skin = Path(folder); (skin / '1080i').mkdir(); page = skin / '1080i/MyVideoNav.xml'; page.write_text(old, encoding='utf-8')
            for _ in range(2):      # a second load changes nothing more
                c._show_text(show, skin)
                self.assertEqual(page.read_text(encoding='utf-8'), old.replace('$INFO[Container.FolderPath]', '$VAR[Source]'))
            self.assertEqual((skin / '1080i/Includes_WindowsShow.xml').read_text(encoding='utf-8'), '<includes/>')

    def test_the_film_grid_can_be_written_again_and_a_page_spoiled_by_it_is_repaired(self):
        """2026-12-31: every further run made the posters 3/4 as big and wrote one more title under each."""
        with mock.patch.object(sys, 'path', [str(Path(c.__file__).resolve().parents[1] / 'migration/windows/ui')] + sys.path):
            import grid
        layout = '<%s width="337" height="800"><control type="group"><control type="image"><left>0</left><top>0</top><width>308</width><height>461</height></control></control></%s>'
        shared = '<window><controls><control type="group"><control type="panel" id="53"><left>54</left><top>200</top><width>972</width>' + ''.join(
            layout % (name, name) for name in ('itemlayout', 'focusedlayout')) + '</control><control type="label"><left>0</left><top>0</top><width>9</width><height>9</height><font>x</font><label>$VAR[Portrait_Page_Title]</label><visible>[Container.Content(movies)]</visible></control></control></controls></window>'
        with tempfile.TemporaryDirectory() as folder:
            page, own = (Path(folder) / name / 'MyVideoNav.xml' for name in ('1080i', 'portrait'))
            for file in (page, own):
                file.parent.mkdir()
                file.write_text(shared, encoding='utf-8')
            grid.install(folder)
            once = page.read_text(encoding='utf-8')
            self.assertIn('<width>231</width>', once)
            grid.install(folder)
            self.assertEqual(page.read_text(encoding='utf-8'), once)
            for _ in range(3):      # as the old step left it
                page.write_text(grid.place(page.read_text(encoding='utf-8')), encoding='utf-8')
            self.assertNotEqual(page.read_text(encoding='utf-8'), once)
            grid.install(folder)
            self.assertEqual(page.read_text(encoding='utf-8'), once)

    def test_the_side_menu_the_colour_and_light_come_last_in_the_builds_order(self):
        """The Live page is built anew after the single steps ran: it came back without the menu at the side (2027-01-02)."""
        last = ('sidepages', 'lookcolour', 'paper')
        for path, sign in (('scripts/windows_apply_ui.py', '%s.install(skin)'),):      # the loader draws with the build's own list
            text = (Path(c.__file__).resolve().parents[1] / path).read_text(encoding='utf-8')
            places = [text.rindex(sign % name) for name in last]
            self.assertEqual(places, sorted(places), path)

    def test_a_copy_that_has_light_mode_is_not_written_over(self):
        import contextlib, io      # noqa: E401
        note = Path(c.__file__).resolve().parents[1] / 'migration/windows/ui/paper.py'
        self.assertIn("'%s'" % c.LIGHT.split('/', 2)[2], note.read_text(encoding='utf-8'))
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder) / c.LIGHT; file.parent.mkdir(parents=True); file.write_text('{}', encoding='utf-8')
            said = io.StringIO()
            with mock.patch.object(sys, 'argv', ['x', '--update', '--holds', 'HEAD', '--dest', folder]), contextlib.redirect_stderr(said), self.assertRaises(SystemExit):
                c.main()
            self.assertIn('light mode already', said.getvalue())

    def test_sirs_own_kodi_is_refused(self):
        self.assertTrue(c.refused('C:/Users/x/Desktop/U13/addons'))
        self.assertFalse(c.refused('C:/Users/x/Kodi-1.4-BigTest/live15'))


if __name__ == '__main__':
    unittest.main()
