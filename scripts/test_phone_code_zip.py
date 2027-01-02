"""Fewer files in the iPhone app: our own modules are one zip, and every script finds them as before (scripts/phone_code_zip.py)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import compileall, json, py_compile, shutil, subprocess, sys, tempfile, unittest, zipfile
from pathlib import Path
sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import phone_code_zip as packer, shared_files, tablet_addon, test_tablet_home_rows as tablet_rows

TAG = sys.implementation.cache_tag


class Packed(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        """The app's add-on as the packer lays it, compiled as the packer does, with the real modules."""
        folder = tempfile.TemporaryDirectory(); cls.addClassCleanup(folder.cleanup)
        cls.app = Path(folder.name).resolve() / 'Kodi.app'; cls.addons = cls.app / 'AppData/AppHome/addons'; cls.boot = cls.addons / packer.BOOT; cls.lib = cls.boot / 'resources/lib'
        shared_files.lay(ROOT, cls.boot)
        for name in ('import-overlays/plugin.video.kodi.ios.watch',): shutil.copytree(ROOT / 'migration' / name, cls.addons / 'plugin.video.kodi.ios.watch')
        tablet_addon.make(cls.addons)
        cls.before = {p.stem for p in cls.lib.glob('*.py')}
        (cls.app / 'Frameworks/lib/python3.11').mkdir(parents=True); cls.cache = cls.addons / 'skin.arctic.fuse.3/extras/portrait/texture-cache.json'; cls.cache.parent.mkdir(parents=True)
        (cls.cache).write_text(json.dumps({'rev': 'abc', 'items': {}}))
        packer.hook(cls.app); compileall.compile_dir(cls.lib, quiet=2, optimize=1, invalidation_mode=py_compile.PycInvalidationMode.UNCHECKED_HASH)
        cls.told = packer.run(cls.app, TAG); cls.left = {p.stem for p in cls.lib.glob('*.py')}; cls.moved = cls.before - cls.left
    def ask(self, code, *flags):
        """In a fresh Python with the start file, as Kodi starts a script; the folder is named as our scripts name it."""
        start = (self.app / packer.START).read_text(encoding='utf-8')
        body = 'import sys,os\nexec(compile(%r,"sitecustomize","exec"))\nLIB=%r\nsys.path.insert(0,LIB)\n%s' % (start, self.lib.as_posix(), code)
        ran = subprocess.run([sys.executable, '-I', '-O', '-B', *flags, '-c', body], capture_output=True, text=True, encoding='utf-8', timeout=60)
        self.assertEqual(ran.returncode, 0, ran.stderr[-1500:]); return ran.stdout.strip()
    def test_most_of_our_code_is_in_the_zip_and_nothing_is_lost(self):
        with zipfile.ZipFile(self.lib.with_name('lib.zip')) as z: names = set(z.namelist())
        self.assertEqual({n[:-3] for n in names if n.endswith('.py')}, self.moved); self.assertEqual(len(names), 2 * len(self.moved)); self.assertEqual(self.told['files'], len(names)); self.assertGreater(len(names), 800)
    def test_a_script_finds_a_packed_and_an_unpacked_module_and_both_say_their_place(self):
        self.assertIn('notices', self.moved); self.assertIn('pages', self.left)
        out = self.ask('import notices,importlib.util as u\nprint(notices.__file__==os.path.join(LIB,"notices.py"),type(notices.__loader__).__name__,u.find_spec("pages").origin.endswith("pages.py"),u.find_spec("no_such_thing_of_ours"))')
        self.assertEqual(out, 'True zipimporter True None')
    def test_the_folder_may_be_named_with_two_strokes(self):
        """Kodi ends an add-on's path with a stroke, and the watch add-on puts '/resources/lib' behind it: in the look of 2027-01-02 every Play said "No module named 'own_play'"."""
        for name in (self.boot.as_posix() + '//resources/lib', self.boot.as_posix() + '//resources/lib/', self.boot.as_posix() + '/./resources/lib'):
            with self.subTest(name=name):
                out = self.ask('sys.path[0]=%r\nimport importlib.util as u\nprint(*[u.find_spec(n).origin==os.path.join(LIB,n+".py") for n in ("own_play","let_go","pick_list")])' % name); self.assertEqual(out, 'True True True')
    def test_the_compiled_copy_is_what_runs(self):
        broken = self.lib.with_name('lib.zip'); good = broken.read_bytes(); self.addCleanup(broken.write_bytes, good)
        with zipfile.ZipFile(broken) as z: parts = {n: z.read(n) for n in z.namelist()}
        with zipfile.ZipFile(broken, 'w') as z:
            for n, data in parts.items(): z.writestr(n, b'(' if n.endswith('.py') else data)
        self.assertEqual(self.ask('import notices\nprint(1)'), '1')
    def test_every_packed_module_can_be_read_by_python(self):
        code = ('bad={}\nfor m in %r:\n try:importlib.util.find_spec(m).loader.get_code(m)\n except Exception as e:bad[m]=repr(e)[:90]\nprint(bad)') % sorted(self.moved)
        self.assertEqual(self.ask('import importlib.util\n' + code), '{}')
    def test_an_ipad_s_sideways_home_is_drawn_with_the_packed_code(self):
        """A row switched off stayed on sideways Home: a drawing step opens page_guard.py as a file, and it was in the zip (run 53278609343)."""
        self.assertIn('page_guard', self.left)
        case = tablet_rows.Case('now'); case.setUp(); self.addCleanup(case.doCleanups)      # its skin and a person's rows
        case.without('Netflix Originals')
        args = [str(path) for path in (self.addons / tablet_addon.NAME, case.skin, case.profile, self.lib, self.addons / tablet_addon.NAME / tablet_rows.tablet_home.BUILD, self.addons / 'plugin.video.kodi.ios.watch', case.temp)]
        self.assertIn('Includes_Portrait', self.ask('sys.argv[1:]=%r\n%s' % (args, tablet_rows.DRAW)))
        self.assertNotIn(b'with_networks=213', case.now()['tablet/Includes_Portrait.xml'])
    def test_what_is_opened_by_its_file_stays(self):
        for name in ('portrait', 'pages', 'player_osd', 'settings_page', 'picture_osd', 'sports_game_feed', 'how_it_works_rows', 'choice_sheet', 'navigation', 'page_words'): self.assertIn(name, self.left)
    def test_a_new_one_that_is_opened_by_its_file_stays_too(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); lib = root / packer.BOOT / 'resources/lib'; lib.mkdir(parents=True); other = root / 'plugin.x'; other.mkdir()
            for n in 'abcdef': (lib / (n + '.py')).write_text('X=1\n')
            (lib / 'g.py').write_text("open(folder+'/a.py')\nb.__file__\n"); (lib / 'h.py').write_text("def one(n): return n+'.py'\none('c')\n"); (other / 'x.py').write_text("# %s\nload('d.py')\n" % packer.BOOT); (other / 'y.py').write_text("load('e.py')\n")
            self.assertEqual(packer.stays(root), set('abcd'))
    def test_the_number_of_the_ready_made_pictures_is_the_one_they_were_stamped_with(self):
        import importlib.util as path
        spec = path.spec_from_file_location('portrait_packed', shared_files.LIB / 'portrait.py'); module = path.module_from_spec(spec); spec.loader.exec_module(module)
        self.assertEqual(module.texture_rev(self.lib), 'abc'); self.assertNotEqual(module.texture_rev(shared_files.LIB), 'abc')
    def test_another_folder_of_the_same_kind_is_left_to_python(self):
        self.assertEqual(self.ask('import importlib\nfor p in (LIB.replace("ios.bootstrap","other"),os.path.dirname(LIB)):\n try:sys.path_hooks[0](p);print("taken")\n except ImportError:print("no")'), 'no\nno')


class Build(unittest.TestCase):
    def test_the_app_is_built_with_it_in_this_order(self):
        text = (ROOT / 'scripts/build_customized_ipa.py').read_text(encoding='utf-8'); build = text[text.index('\ndef build('):]
        places = [build.index(part) for part in ('phone_code_zip.hook(staged)', 'precompile(staged)', 'phone_code_zip.run(staged,PYC_TAG)', 'phone_python_zip.run(staged', 'unsigned(staged,', 'phone_code_zip.check(z,base)')]; self.assertEqual(places, sorted(places))


if __name__ == '__main__': unittest.main()
