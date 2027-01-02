"""Fewer files in the iPhone app (1.6).

An installer copies an app to the phone file by file and waits for three answers each time (open, write, close), however small the file is. 1410 had 19,939 files.

library(): Python's own library becomes one file, Frameworks/lib/python311.zip. Nothing has to be told about it: Python looks there first when Kodi has set PYTHONHOME (getpath.py),
and Python's own small Windows package is made the same way. Stored, not deflated: then it is read as fast as single files, and the app's own file is deflated anyway.
The sources go in beside the compiled copies, so a log still shows the line of a fault.
unread(): Kodi starts Python with PYTHONOPTIMIZE=1, so of two compiled copies it reads only name.cpython-311.opt-1.pyc. The other one came with the parts we build from."""
import io
import zipfile
from pathlib import Path

FOLDER = 'Frameworks/lib/python3.11'
ZIP = 'Frameworks/lib/python311.zip'
TAG = 'cpython-311'
# Read by their path or listed as a folder (script.module.future lists lib2to3's fixes), or not Python's library at all.
FILES = {'site-packages', 'lib-dynload', 'lib2to3', 'idlelib', 'ensurepip', 'venv', 'turtledemo', 'config-3.11-darwin'}
# Lies in packages that go into the zip, and nothing on a phone reads it. It stays where it is.
KNOWN = {'ctypes/macholib/README.ctypes', 'ctypes/macholib/fetch_macholib', 'ctypes/macholib/fetch_macholib.bat', 'distutils/README', 'distutils/command/command_template', 'email/architecture.rst', 'pydoc_data/_pydoc.css'}
LANDMARK = 'os.py'          # stays as a file too: it marks the folder as Python's for whoever looks for it there
WHEN = (2020, 1, 1, 0, 0, 0)


def library(app, tag=TAG):
    """-> how many files went into the zip. Everything is looked at before anything moves."""
    root, target = Path(app) / FOLDER, Path(app) / ZIP
    names, strange = {}, []
    for path in sorted(p for p in root.rglob('*') if p.is_file()):
        name = path.relative_to(root)
        if name.parts[0] in FILES:
            continue
        if path.suffix == '.py':
            names[name.as_posix()] = path
        elif path.suffix == '.pyc' and name.parts[-2:-1] == ('__pycache__',):
            stem, end = path.name.split('.', 1)
            if end == tag + '.opt-1.pyc':
                names[(name.parent.parent / (stem + '.pyc')).as_posix()] = path          # a zip has no __pycache__: zipimport looks beside the source
            else:
                strange.append(name.as_posix())
        elif len(name.parts) > 1 and name.as_posix() not in KNOWN:
            strange.append(name.as_posix())
    if strange or not names:
        raise ValueError("Python's library changed, look at phone_python_zip.py again: " + ', '.join(strange[:5] or ['it is empty']))
    made = io.BytesIO()
    with zipfile.ZipFile(made, 'w', zipfile.ZIP_STORED) as z:
        for name in sorted(names):
            z.writestr(zipfile.ZipInfo(name, WHEN), names[name].read_bytes())
    target.write_bytes(made.getvalue())
    for path in names.values():
        if path != root / LANDMARK:
            path.unlink()
    for folder in sorted((p for p in root.rglob('*') if p.is_dir()), reverse=True):
        if not any(folder.iterdir()):
            folder.rmdir()
    return {'files': len(names), 'bytes': target.stat().st_size}


def unread(app):
    """Takes the compiled copies out that have a second one beside them which Kodi reads. -> how many."""
    count = 0
    for path in sorted(Path(app).rglob('__pycache__/*.%s.pyc' % TAG)):
        if path.with_name(path.name[:-len('pyc')] + 'opt-1.pyc').is_file():
            path.unlink()
            count += 1
    return count


def run(app):
    """After precompile(): the last thing before the app is packed."""
    gone = unread(app)
    return dict(library(app), unread=gone)


def check(ipa):
    """On the finished app (an open ZipFile)."""
    base = 'Payload/Kodi.app/'
    names = set(ipa.namelist())
    if base + ZIP not in names:
        raise ValueError("Python's library is not packed: " + ZIP)
    with zipfile.ZipFile(io.BytesIO(ipa.read(base + ZIP))) as z:
        missing = {'os.pyc', 'encodings/__init__.pyc', 'json/decoder.pyc', 'json/decoder.py'} - set(z.namelist())
    twice = [n for n in names if n.startswith(base + FOLDER + '/json/')]
    if missing or twice:
        raise ValueError("Python's library is packed wrong: " + ', '.join(sorted(missing) + twice[:3]))
