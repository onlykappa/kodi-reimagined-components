"""The PC's Home, Movies and TV rows follow the person's own rows (Settings > Customisation > Rows). Compatible with Kodi's embedded Python 3.8.

The PC's Home page is drawn when the package is made, with the title of every row in it. A change of the rows only moved the lists that fill them, so the titles stood over the wrong
films: with "Netflix Originals" off, "Disney+ Originals" showed Prime Video (2027-01-01). Now the page is drawn again here, with the package's own drawing steps (home_build/, copied in by
scripts/windows_initialize.py), and the page and its lists are only ever written together. An update brings the package's Home back, so the start looks whether it has to be drawn again.
Somebody who never changed a row keeps the package's page: nothing is done for them.

RunScript(service.kodi.windows.bootstrap,home_rows) draws and loads the skin again. It runs as a script of its own: the drawing steps have module names other scripts use too.
"""
import contextlib
import hashlib
import importlib
import io
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import types

import layout_choice

ID = 'service.kodi.windows.bootstrap'
SKIN = 'skin.arctic.fuse.3'
BUILD = 'home_build'
PARTS = ('capsule', 'column', 'dpad', 'focusring', 'header', 'home', 'lookcolour', 'menuorder', 'paper', 'reimagined_wordsui', 'screenshape', 'scrollbars', 'shifthome', 'sidemenu', 'startup', 'tapcircle', 'tvpill', 'wheel')      # of migration/windows/ui
STEPS = (('home', 'install'), ('wheel', 'install'), ('header', 'install'), ('screenshape', 'fill_height'), ('dpad', 'install'), ('dpad', 'install_focus'), ('capsule', 'install'),
         ('scrollbars', 'install'), ('tapcircle', 'install'), ('tvpill', 'install'), ('startup', 'cover'), ('screenshape', 'fill_height'), ('reimagined_wordsui', 'translate_skin'), ('lookcolour', 'install'), ('paper', 'install'))
HOME, LISTS, ORIGINAL = '1080i/Home.xml', '1080i/Includes_Portrait.xml', 'windows-original-Home.xml'
NOTE = 'home-rows.json'
CALL = 'RunScript(%s,home_rows)' % ID


def pack(addon, source, build=BUILD):
    """The package's part: the drawing steps beside this file. `source` is migration/windows/ui."""
    target = Path(addon) / build
    target.mkdir(exist_ok=True)
    for name in PARTS:
        shutil.copyfile(Path(source) / (name + '.py'), target / (name + '.py'))


def _lists(profile):
    import rows_editor
    return [rows_editor.path_of(profile, lst) for _, _, lst in rows_editor.TABS]


def changed(profile):
    """True when this person changed a row once: rows_editor keeps the list as it was before the first change."""
    import rows_editor
    return any((Path(profile) / (rows_editor.DEFAULTS % lst)).is_file() for _, _, lst in rows_editor.TABS)


def state(skin, profile, trakt=False, pages=(HOME, LISTS)):
    """What the page on the disk was made from, and the page itself. Another value than the one noted: draw again."""
    digest = hashlib.sha1((b'trakt' if trakt else b'') + layout_choice.word(layout_choice.load(profile)).encode('ascii'))
    for path in _lists(profile) + [Path(skin) / name for name in pages]:
        digest.update(path.read_bytes() if path.is_file() else b'-')
        digest.update(b'|')
    return digest.hexdigest()


def note(profile):
    return Path(profile) / 'addon_data' / ID / NOTE


def needed(skin, profile, trakt=False, pages=(HOME, LISTS), asked=False):
    """asked: somebody has looked already whether this person has rows of their own."""
    layout = layout_choice.word(layout_choice.load(profile))
    try:
        noted = json.loads(note(profile).read_text(encoding='utf-8'))
        last, drawn = noted.get('state'), noted.get('layout') or ''
    except (OSError, ValueError, AttributeError):
        last, drawn = None, ''
    if not asked and not changed(profile) and not layout and not drawn:      # the package's own page; `drawn`: another layout was there, and today's is chosen again
        return False
    return last != state(skin, profile, trakt, pages)


def _steps(build, lib):
    """{name: module} of the drawing steps. What they ask the repository for stands in for it here: the shared folder, and the show page's pictures, which the skin has."""
    for name, parts in (('shared_files', {'LIB': Path(lib)}), ('show', {'row_pictures': dict})):
        sys.modules[name] = module = types.ModuleType(name)
        module.__dict__.update(parts)
    out = {}
    for name in ('reimagined_wordsui',) + PARTS:
        for folder in (str(lib), str(build)):      # the drawing steps first: startup.py is the name of a shared script too
            while folder in sys.path:
                sys.path.remove(folder)
            sys.path.insert(0, folder)
        out[name] = importlib.import_module(name)
        if Path(out[name].__file__).resolve().parent != Path(build).resolve():
            raise ImportError(name + ' is not the drawing step')
        if name == 'reimagined_wordsui':      # first: the others ask it for words while they load
            out[name].LANGUAGE_DIR = Path(build).resolve().parent / 'resources/language'
    return out


def draw(skin, profile, lib, build, trakt=False, original=None, beside=None, finish=None, colours=True, temp=None):
    """{file under the skin: bytes}: the Home page and the lists that fill it. Nothing in the skin changes here.
    For a tablet (tablet_home.py): the stock Home and the add-on with the first pictures from where they lie there, and finish(file name, text, steps) -> the text as a tablet has it.
    colours: False leaves out a chosen colour and light mode, as the tablet's package does. temp: the folder to draw in; Android has none of its own (run 53272381487)."""
    skin, steps = Path(skin), _steps(build, lib)
    steps['home'].LAYOUT = layout_choice.load(profile)
    import portrait
    pictures, leaves_out, seeds = portrait.png, steps['home'].needs_trakt, steps['home'].load_seeds
    portrait.png = lambda *_, **__: b''      # every picture is in the skin
    steps['home'].load_seeds = lambda _: seeds(Path(beside).parent / SKIN if beside else skin)      # the rows' first pictures stand beside the real skin
    if trakt:
        steps['home'].needs_trakt = lambda *_: False
    try:
        with tempfile.TemporaryDirectory(dir=temp) as folder:
            room = Path(folder) / 'skin'
            for part in ('1080i', 'portrait', 'extras/portrait'):
                (room / part).mkdir(parents=True)
            shutil.copyfile(original or skin / ORIGINAL, room / HOME)
            shutil.copyfile(skin / '1080i/Font.xml', room / '1080i/Font.xml')
            if colours:
                shutil.copyfile(skin / '1080i/Includes.xml', room / '1080i/Includes.xml')      # the colours' variables are in it already
            shutil.copyfile(skin / 'extras/portrait/white.png', room / 'extras/portrait/white.png')
            if colours and (skin / 'extras/paper.json').is_file():
                shutil.copyfile(skin / 'extras/paper.json', room / 'extras/paper.json')      # what light mode needs to know (paper.py)
            for name, data in portrait.row_files(room, profile).items():
                (room / name).write_bytes(data)
            for name, step in STEPS if colours else [one for one in STEPS if one[0] not in ('lookcolour', 'paper')] + [('lookcolour', 'unmarked')]:
                with contextlib.redirect_stdout(io.StringIO()):
                    getattr(steps[name], step)(room)
            out = {name: (room / name).read_bytes() for name in (LISTS, HOME)}
            if finish:
                out = {name: finish(Path(name).name, data.decode('utf-8'), steps).encode('utf-8') for name, data in out.items()}
    finally:
        portrait.png, steps['home'].needs_trakt, steps['home'].load_seeds = pictures, leaves_out, seeds
    import xml.etree.ElementTree as ET
    for data in out.values():
        ET.fromstring(data)
    return out


def write(skin, files):
    """All of them or none: a page over other lists is the fault this file repairs. -> the names that were different."""
    skin = Path(skin)
    new = [name for name, data in files.items() if not (skin / name).is_file() or (skin / name).read_bytes() != data]
    held = {name: (skin / name).read_bytes() if (skin / name).is_file() else None for name in new}
    for name in new:
        (skin / (name + '.new')).write_bytes(files[name])
    try:
        for name in new:
            os.replace(str(skin / (name + '.new')), str(skin / name))
    except OSError:
        for name, data in held.items():
            if data is not None:
                (skin / name).write_bytes(data)
            with contextlib.suppress(OSError):
                (skin / (name + '.new')).unlink()
        raise
    return new


def again(skin, profile, lib, build, trakt=False):
    """Draw, write, note. -> the names that were different."""
    new = write(skin, draw(skin, profile, lib, build, trakt))
    remember(skin, profile, trakt)
    return new


def remember(skin, profile, trakt=False, pages=(HOME, LISTS)):
    place = note(profile)
    place.parent.mkdir(parents=True, exist_ok=True)
    place.write_text(json.dumps({'state': state(skin, profile, trakt, pages), 'layout': layout_choice.word(layout_choice.load(profile))}), encoding='utf-8')


def _places():
    import xbmcaddon
    import xbmcvfs
    lib = os.path.join(xbmcaddon.Addon('service.kodi.ios.bootstrap').getAddonInfo('path'), 'resources', 'lib')
    if lib not in sys.path:
        sys.path.insert(0, lib)
    return xbmcaddon.Addon(SKIN).getAddonInfo('path'), xbmcvfs.translatePath('special://profile/'), lib


def _trakt(xbmc):
    try:
        import setup_state
        import xbmcaddon
        return bool(setup_state.trakt_state(xbmc, xbmcaddon)[0])
    except Exception:
        return False


def at_start(xbmc, monitor, log, limit=12):
    """After an update the package's Home is back: draw the person's own again, and wait for it, so the rows are loaded once."""
    try:
        skin, profile, _ = _places()
        if not needed(skin, profile, _trakt(xbmc)):
            return False
        log('Kodi Windows rows: Home is drawn again with the rows of this person')
        xbmc.executebuiltin(CALL)
        for _ in range(limit * 4):
            if monitor.waitForAbort(0.25) or not needed(skin, profile, _trakt(xbmc)):
                break
        return True
    except Exception as error:
        xbmc.log('Kodi Windows rows not looked through: %s %s' % (type(error).__name__, str(error)[:120]), xbmc.LOGWARNING)
        return False


def main():
    import time
    import xbmc
    started = time.time()
    try:
        skin, profile, lib = _places()
        new = again(skin, profile, lib, os.path.join(os.path.dirname(os.path.abspath(__file__)), BUILD), _trakt(xbmc))
    except Exception as error:      # Home stays as it is, its lists too
        xbmc.log('Kodi Windows rows: Home not drawn again: %s %s' % (type(error).__name__, str(error)[:160]), xbmc.LOGERROR)
        return
    if new:
        for _ in range(7200):      # a film goes on undisturbed
            if not xbmc.getCondVisibility('Player.HasVideo'):
                break
            if xbmc.Monitor().waitForAbort(1):
                return
        xbmc.executebuiltin('ReloadSkin()')
    xbmc.log('Kodi Windows rows: Home drawn again, %d files (%.1f s)' % (len(new), time.time() - started), xbmc.LOGINFO)
