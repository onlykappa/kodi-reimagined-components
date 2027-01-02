"""Compile Kodi's Python library, our own parts and the other add-ons to bytecode in the background (PC #122; all of them since 1.6).

Kodi never writes .pyc files for add-ons, so `addons/` had no `__pycache__` at all and every TMDb Helper call (a show page makes two: the seasons, then the season) compiled its 371 files from
source before doing anything: 1.8 to 7 s per call, 0.3 to 0.7 s once compiled (tester, measured). An explicit compileall run works with Kodi's own interpreter. The first run takes about 22 s,
later ones about 7 s (stale files only). Compatible with Kodi's embedded Python 3.8 (one worker).

Until 1.6 only TMDb Helper and the script modules were done. Our own two parts (1,464 files), the watch add-on and Kodi's Python library (877 files) had none (the 1.5 test copy, 2026-12-31): each row of
Home, each page and each job starts a new Python, which then made os, json, threading and our own modules from their text again, all of them under one lock.
"""
import os
import time
import json
import sys
import hashlib


FIRST = ('service.kodi.windows.bootstrap', 'service.kodi.ios.bootstrap', 'plugin.video.kodi.ios.watch', 'plugin.video.themoviedb.helper')      # what every start and every page uses
COVERS = 2      # raise it when more folders are compiled: the note of an earlier, smaller pass then no longer counts
NO_CODE = ('skin.', 'resource.', 'webinterface.')
NEVER = {'__pycache__', 'test', 'tests', 'idlelib', 'lib2to3', 'ensurepip', 'tkinter', 'turtledemo'}      # of Python's library: nothing in Kodi asks for these
ZIP_DATE = (2026, 1, 1, 0, 0, 0)      # windows_package.py gives every file of the portable zip this one time


def names(addons):
    found = [n for n in os.listdir(addons) if not n.startswith(NO_CODE) and os.path.isdir(os.path.join(addons, n))]
    return sorted(found, key=lambda n: (FIRST.index(n) if n in FIRST else len(FIRST), n))


def folders(addons):
    """Python's own library first: everything imports it."""
    library = os.path.join(os.path.dirname(addons), 'system', 'python', 'Lib')
    return ([library] if os.path.isdir(library) else []) + [os.path.join(addons, name) for name in names(addons)]


def pyc_count(addons):
    """How many .pyc files these folders hold (a before / after count shows whether a run wrote anything new or only checked)."""
    total = 0
    for folder in folders(addons):
        for _, _, files in os.walk(folder):
            total += sum(1 for f in files if f.endswith('.pyc'))
    return total


def compile_one(path):
    """Python compares a .pyc with its source's time and size. Files of the unpacked portable zip all have the same time, so there it compares the content: else a new version's file of
    the same size would run as the old one. `force`: compileall leaves a file alone when only the time fits, so one that 1.5 compiled by time would have stayed for good."""
    import compileall
    import py_compile
    mode = py_compile.PycInvalidationMode
    mode = mode.CHECKED_HASH if time.localtime(os.path.getmtime(path))[:6] == ZIP_DATE else mode.TIMESTAMP
    if compileall.compile_file(path, quiet=2, force=mode is py_compile.PycInvalidationMode.CHECKED_HASH, invalidation_mode=mode):
        return True
    try:
        py_compile.compile(path, doraise=True, quiet=2, invalidation_mode=mode)
    except py_compile.PyCompileError:
        pass      # text of Python 2 in an add-on: no later start can do it either
    except OSError:
        # Windows takes no path past 259 characters, and Python writes to a name about 16 longer first: in an app folder that lies very deep this file stays text, at every start alike.
        from importlib.util import cache_from_source
        return len(os.path.abspath(cache_from_source(path))) + 16 > 259
    return True


def run(addons, abort, log, clock=time.time, compile_dir=None, marker=None):
    """Compile each add-on folder; stops when abort() says Kodi is closing. Returns how many were compiled. Never raises."""
    try:
        identity = None
        if marker:
            manifest = os.path.join(os.path.dirname(addons), 'windows-manifest.json')
            try:
                with open(manifest, 'rb') as stream:
                    identity = [sys.implementation.cache_tag, hashlib.sha256(stream.read()).hexdigest(), COVERS]
                with open(marker, encoding='utf-8') as stream:
                    if json.load(stream) == identity:
                        log('Kodi Windows precompile: this package already compiled; skipped directory scan')
                        return 0
            except (OSError, ValueError):
                pass
        if compile_dir is None:
            def compile_dir(folder):      # file by file, so a page that is opening gets its turn (abort waits for it: give_way.py)
                fine = True
                for place, inside, files in os.walk(folder):
                    inside[:] = sorted(n for n in inside if n not in NEVER)
                    for name in sorted(files):
                        if name.endswith('.py'):
                            if abort():
                                return False
                            if not compile_one(os.path.join(place, name)):
                                if fine:
                                    log('Kodi Windows precompile: cannot be written, so the next start tries again: %s' % os.path.relpath(os.path.join(place, name), os.path.dirname(folder)))
                                fine = False
                return fine
        began, done, success = clock(), 0, True
        before = pyc_count(addons)
        for folder in folders(addons):
            if abort():
                success = False
                break
            if os.path.isdir(folder):
                if compile_dir(folder) is False:
                    success = False
                done += 1
        after = pyc_count(addons)
        log('Kodi Windows precompile: %d folders compiled in %.1f s (%d .pyc files before, %d after: %s)' % (
            done, clock() - began, before, after, 'wrote %d new' % (after - before) if after > before else 'nothing new, only checked'))
        if marker and identity and success and done and not abort():
            try:
                os.makedirs(os.path.dirname(marker), exist_ok=True)
                with open(marker + '.tmp', 'w', encoding='utf-8') as stream:
                    json.dump(identity, stream)
                os.replace(marker + '.tmp', marker)
            except OSError:
                pass
        return done
    except Exception as error:
        log('Kodi Windows precompile failed: ' + type(error).__name__)
        return 0
