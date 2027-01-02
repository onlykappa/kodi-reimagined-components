"""Fewer files in the iPhone app (1.6), step 2: most of our own modules lie in one zip, resources/lib.zip, beside the folder they came from.

Nobody has to ask for them in another way: every script, and every add-on that borrows ours, puts resources/lib on its path. hook() is a small start file in Python's own library (site runs it in
every script's interpreter); with it that one folder is looked in first, and then the zip beside it. A module from the zip still says it lies in the folder (__file__), so what it finds from there
(build.json, pictures, other files) is found as before.

What somebody opens by its file name stays a file: stays() reads the finished code for that, each time the app is packed, so a new one cannot be forgotten."""
import io
import json
import re
import zipfile
from pathlib import Path

BOOT = 'service.kodi.ios.bootstrap'
START = 'Frameworks/lib/python3.11/sitecustomize.py'
REV = 'packed-rev.txt'          # portrait.texture_rev reads it: the folder no longer holds all the code the number stands for
WHEN = (2020, 1, 1, 0, 0, 0)
HOOK = '''"""Kodi Reimagined: resources/lib of our add-on is a folder and the zip beside it (scripts/phone_code_zip.py)."""
import os
import posixpath
import sys
import zipimport      # all of it here: an import inside _ours would ask _ours again
from importlib.machinery import SOURCE_SUFFIXES, FileFinder, SourceFileLoader


def _ours(path):
    folder = posixpath.normpath(path)      # also '...bootstrap//resources/lib': Kodi ends an add-on's path with a stroke
    if not folder.endswith('%s/resources/lib') or not os.path.isfile(folder + '.zip'):
        raise ImportError('not ours')

    class Both:
        def __init__(self):
            self.files, self.zip = FileFinder(folder, (SourceFileLoader, SOURCE_SUFFIXES)), zipimport.zipimporter(folder + '.zip')

        def find_spec(self, name, target=None):
            spec = self.files.find_spec(name)
            if spec is not None and spec.loader is not None:
                return spec
            packed = self.zip.find_spec(name)
            if packed is None:
                return spec
            packed.origin = os.path.join(folder, name.rpartition('.')[2] + '.py')      # what the module says of its own place
            return packed

        def invalidate_caches(self):
            self.files.invalidate_caches()
    return Both()


sys.path_hooks.insert(0, _ours)
''' % BOOT
NAMED = re.compile(r'''(\w+)\.py['"]''')
ATTRIBUTE = re.compile(r'\b(\w+)\.__file__')
JOINED = re.compile(r'''\+\s*['"]\.py['"]''')
ITSELF = re.compile(r'__file__\)*\.(read|stat|with_name)')
WORD = re.compile(r'''['"](\w+)['"]''')


def hook(app):
    """Before precompile(), so the start file is compiled with the rest."""
    path = Path(app) / START
    if path.exists():
        raise ValueError('Python has a start file already: ' + START)
    path.write_text(HOOK, encoding='utf-8')


def addons(app):
    found = [p for p in Path(app).rglob('AppHome/addons') if p.is_dir()]
    if len(found) != 1:
        raise ValueError('Expected one folder of add-ons, got %r' % found)
    return found[0]


def stays(root):
    """The modules of ours that somebody opens by their file. root: the app's add-ons."""
    lib = root / BOOT / 'resources/lib'
    names, keep = {p.stem for p in lib.glob('*.py')}, set()
    for path in root.rglob('*.py'):
        text = path.read_text(encoding='utf-8', errors='replace')
        ours = BOOT in path.parts
        if not ours and BOOT not in text and 'shared_files' not in text:      # the drawing steps of a tablet's sideways Home ask for our folder by that name (tapcircle.py and page_guard.py, run 53278609343)
            continue
        keep |= set(NAMED.findall(text)) | set(ATTRIBUTE.findall(text))
        if JOINED.search(text):          # name + '.py': whatever it is called with is named in the same file
            keep |= set(WORD.findall(text))
        if ours and path.parent == lib and ITSELF.search(text):
            keep.add(path.stem)
    return keep & names


def run(app, tag):
    """After precompile(). -> how many files went into the zip."""
    root = addons(app)
    lib = root / BOOT / 'resources/lib'
    target = lib.with_name('lib.zip')
    if target.exists() or not (Path(app) / START).is_file():
        raise ValueError('Our code is packed already, or its start file is missing')
    keep, files = stays(root), {}
    for path in sorted(lib.glob('*.py')):
        made = lib / '__pycache__' / ('%s.%s.opt-1.pyc' % (path.stem, tag))
        if path.stem not in keep and made.is_file():      # what did not compile stays as it is
            files[path.name], files[path.stem + '.pyc'] = path, made
    if not files:
        raise ValueError('None of our code can be packed')
    cache = root / 'skin.arctic.fuse.3/extras/portrait/texture-cache.json'
    if cache.is_file():
        (lib / REV).write_text(json.loads(cache.read_text(encoding='utf-8'))['rev'] + '\n', encoding='utf-8')
    made = io.BytesIO()
    with zipfile.ZipFile(made, 'w', zipfile.ZIP_STORED) as z:
        for name in sorted(files):
            z.writestr(zipfile.ZipInfo(name, WHEN), files[name].read_bytes())
    target.write_bytes(made.getvalue())
    for path in files.values():
        path.unlink()
    return {'files': len(files), 'left': sorted(keep), 'bytes': target.stat().st_size}


def check(ipa, base):
    """On the finished app (an open ZipFile). base: where its add-ons' parent folder is."""
    lib = '%s/addons/%s/resources/lib' % (base, BOOT)
    names = set(ipa.namelist())
    if lib + '.zip' not in names:
        raise ValueError('Our own code is not packed: ' + lib + '.zip')
    with zipfile.ZipFile(io.BytesIO(ipa.read(lib + '.zip'))) as z:
        packed = {n for n in z.namelist() if n.endswith('.py')}
        bare = [n for n in packed if n + 'c' not in z.namelist()]
    twice = [n for n in packed if lib + '/' + n in names]
    if not packed or bare or twice:
        raise ValueError('Our own code is packed wrong: ' + ', '.join((bare + twice)[:5]))
    with zipfile.ZipFile(io.BytesIO(ipa.read('Payload/Kodi.app/Frameworks/lib/python311.zip'))) as z:
        if 'sitecustomize.pyc' not in z.namelist():
            raise ValueError('The start file that finds our packed code is missing')
