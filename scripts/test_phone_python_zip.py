"""Fewer files in the iPhone app: Python's own library is one zip, and compiled copies nobody reads are not packed (scripts/phone_python_zip.py)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import compileall, py_compile, shutil, subprocess, sys, sysconfig, tempfile, unittest, zipfile
from pathlib import Path
sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import phone_python_zip as packer

TAG = sys.implementation.cache_tag
REAL = Path(sysconfig.get_path('stdlib'))


class Packed(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.app = Path(folder.name) / 'Kodi.app'
        self.library = self.app / 'Frameworks/lib/python3.11'
        self.library.mkdir(parents=True)

    def put(self, name, text='X = 1\n', root=None):
        path = (root or self.library) / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding='utf-8')
        return path

    def compile(self, where=None):
        compileall.compile_dir(where or self.app, quiet=2, optimize=1, invalidation_mode=py_compile.PycInvalidationMode.UNCHECKED_HASH)

    def files(self):
        return {p.relative_to(self.library).as_posix() for p in self.library.rglob('*') if p.is_file()}

    def test_a_script_finds_the_whole_library_in_the_zip_and_nothing_is_compiled_again(self):
        for name in ('json', 're', 'logging', 'collections', 'encodings', 'importlib', 'xml', 'email', 'urllib', 'http', 'asyncio', 'concurrent'):
            shutil.copytree(REAL / name, self.library / name, ignore=lambda folder, names: [n for n in names if n == '__pycache__' or '.' in n and not n.endswith('.py')])
        for path in REAL.glob('*.py'):
            shutil.copyfile(path, self.library / path.name)
        self.compile()
        before = sum(1 for _ in self.library.rglob('*.py*'))
        told = packer.library(self.app, TAG)
        self.assertEqual(self.files(), {'os.py'})
        self.assertEqual(told['files'], before)
        zipped = self.app / packer.ZIP
        with zipfile.ZipFile(zipped) as z:
            self.assertEqual({i.compress_type for i in z.infolist()}, {zipfile.ZIP_STORED})      # read as fast as a file, and before zlib is there
            # A source that no longer compiles: if a script got past the compiled copy, it would stop here.
            broken = zipped.with_name('broken.zip')
            with zipfile.ZipFile(broken, 'w') as b:
                for i in z.infolist():
                    b.writestr(i.filename, b'(' if i.filename.endswith('.py') else z.read(i.filename))
        code = ('import sys\nsys.path[:0]=[%r]\nimport json.decoder,logging,xml.dom.minidom,email.message,urllib.parse,http.client,asyncio,traceback,concurrent.futures\n'
                'for m in (json.decoder,logging,asyncio,http.client): assert m.__file__.startswith(%r),m.__file__\n'
                'assert json.loads("[1]")==[1]\nassert logging.getLogger().findCaller()[2]=="<module>"\n'
                'try: json.loads("x")\nexcept ValueError: print(traceback.format_exc())')
        for where in (zipped, broken):
            ran = subprocess.run([sys.executable, '-I', '-S', '-O', '-B', '-X', 'frozen_modules=off', '-c', code % (str(where), str(where))], capture_output=True, text=True)
            self.assertEqual(ran.returncode, 0, ran.stderr[-1500:])
            self.assertIn('JSONDecodeError', ran.stdout)
            if where == zipped:
                self.assertIn('raise JSONDecodeError("Expecting value"', ran.stdout)             # a log shows the line of the source as before

    def test_what_is_read_by_its_path_stays_a_file(self):
        stay = {'lib2to3/fixes/fix_a.py', 'idlelib/help.html', 'ensurepip/_bundled/pip.whl', 'venv/scripts/common/activate', 'turtledemo/turtle.cfg', 'config-3.11-darwin/Makefile', 'site-packages/easy-install.pth',
                'site-packages/Cryptodome/a.py', 'LICENSE.txt'}
        for name in stay | {'json/a.py', 'email/architecture.rst'}:
            self.put(name)
        packer.library(self.app, TAG)
        self.assertEqual(self.files(), stay | {'email/architecture.rst'})

    def test_a_package_with_a_file_nobody_knows_stops_the_build_before_anything_moves(self):
        self.put('json/a.py')
        for new in ('json/table.bin', 'json/fast.so'):
            path = self.put(new)
            before = self.files()
            with self.assertRaisesRegex(ValueError, new.split('/')[1]):
                packer.library(self.app, TAG)
            self.assertEqual(self.files(), before)
            self.assertFalse((self.app / packer.ZIP).exists())
            path.unlink()

    def test_the_same_library_makes_the_same_zip(self):
        made = []
        for stamp in (1_600_000_000, 1_700_000_000):
            _os.utime(self.put('json/a.py'), (stamp, stamp))
            packer.library(self.app, TAG)
            made.append((self.app / packer.ZIP).read_bytes())
            (self.app / packer.ZIP).unlink()
        self.assertEqual(*made)

    def test_only_copies_kodi_never_reads_go(self):
        addon = self.app / 'AppData/AppHome/addons/x'
        keep = [self.put(n, root=addon) for n in ('a.py', '__pycache__/a.cpython-311.opt-1.pyc', '__pycache__/alone.cpython-311.pyc', 'b.pyc')]
        gone = self.put('__pycache__/a.cpython-311.pyc', root=addon)
        self.assertEqual(packer.unread(self.app), 1)
        self.assertFalse(gone.exists())
        self.assertTrue(all(p.is_file() for p in keep))          # the only copy there is stays, whatever its name


class Build(unittest.TestCase):
    def test_the_app_is_built_with_it_and_the_finished_file_is_asked(self):
        text = (ROOT / 'scripts/build_customized_ipa.py').read_text(encoding='utf-8')
        build = text[text.index('\ndef build('):]
        places = [build.index(part) for part in ('precompile(staged)', 'phone_python_zip.run(staged', 'unsigned(staged,', 'phone_python_zip.check(z)')]
        self.assertEqual(places, sorted(places))

    def test_a_finished_app_without_it_is_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            app, ipa = Path(folder) / 'Kodi.app', Path(folder) / 'a.ipa'
            for name in ('os.py', '__pycache__/os.cpython-311.opt-1.pyc', 'json/decoder.py', 'json/__pycache__/decoder.cpython-311.opt-1.pyc', 'encodings/__init__.py', 'encodings/__pycache__/__init__.cpython-311.opt-1.pyc'):
                path = app / 'Frameworks/lib/python3.11' / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b'x')
            for packed in (False, True):
                if packed:
                    packer.run(app)
                with zipfile.ZipFile(ipa, 'w') as z:
                    for path in app.rglob('*'):
                        if path.is_file():
                            z.write(path, 'Payload/Kodi.app/' + path.relative_to(app).as_posix())
                with zipfile.ZipFile(ipa) as z:
                    if packed:
                        packer.check(z)
                    else:
                        with self.assertRaises(ValueError):
                            packer.check(z)


if __name__ == '__main__':
    unittest.main()
