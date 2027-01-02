"""A skin that may be written to. Compatible with Kodi's embedded Python 3.8.

On an Apple TV the app's own folder is closed after it is installed. The ready-made pages are in it, so most people never need more. But a person who changes a row gets a Home page that is
drawn again (home_rows.py), and that has to be written somewhere. Then, and only then, the skin is copied once into the person's add-ons folder, where Kodi prefers it (the iPhone app does the
same at every first start). Where the app's folder is open, as on Android or a PC, nothing of this happens."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import uuid

SKIN = 'skin.arctic.fuse.3'
NOTE = 'tv-skin.json'      # in the copy: which package it was made from
MARK, STAMP = 'kodi-includes-built.json', 'addon_data/service.kodi.windows.bootstrap/skin_includes.json'      # service.py: INCLUDES_MARK and INCLUDES_STAMP
ASIDE = '.tv-skin-'


def places():
    """The app's own skin, and where the person's copy stands."""
    import xbmcvfs
    return tuple(Path(xbmcvfs.translatePath('special://%s/' % name)) / 'addons' / SKIN for name in ('xbmc', 'home'))


def package(theirs):
    """Another value after every update of the app."""
    for path in (theirs.parents[1] / 'windows-manifest.json', theirs / 'addon.xml'):
        if path.is_file():
            return hashlib.sha1(path.read_bytes()).hexdigest()
    return ''


def note(mine):
    try:
        return json.loads((mine / NOTE).read_text(encoding='utf-8')).get('package')
    except (OSError, ValueError, AttributeError):
        return None


def fresh(theirs, mine):
    return note(mine) == package(theirs) and (mine / 'addon.xml').is_file()


def now():
    """The skin whose pages are on the screen: the copy, or the app's own."""
    theirs, mine = places()
    return mine if fresh(theirs, mine) else theirs


def open_to_us(folder):
    """Tried, not asked: the answer about rights says nothing about Apple's own fence."""
    path = folder / '1080i' / (ASIDE + uuid.uuid4().hex)
    try:
        path.write_bytes(b'')
        path.unlink()
        return True
    except OSError:
        return False


def copy(theirs, mine):
    """Whole or not at all. The old copy stays until the new one is ready."""
    import xbmcvfs
    mine.parent.mkdir(parents=True, exist_ok=True)
    for left in mine.parent.glob(ASIDE + '*'):      # the app was closed while it copied
        shutil.rmtree(str(left), ignore_errors=True)
    new, old = (mine.parent / (ASIDE + uuid.uuid4().hex) for _ in range(2))
    try:
        shutil.copytree(str(theirs), str(new), copy_function=shutil.copyfile)
        accepted(new, Path(xbmcvfs.translatePath('special://profile/')) / STAMP)
        (new / NOTE).write_text(json.dumps({'package': package(theirs)}), encoding='utf-8')
        if mine.exists():
            os.replace(str(mine), str(old))
        try:
            os.replace(str(new), str(mine))
        except OSError:
            if old.exists():
                os.replace(str(old), str(mine))
            raise
    finally:
        for left in (new, old):
            shutil.rmtree(str(left), ignore_errors=True)


def accepted(skin, stamp):
    """The service had taken the ready-made pages as this person's but could not say so in the closed folder: it is said in the copy, or all pages would be built once more."""
    try:
        said, mark = json.loads(stamp.read_text(encoding='utf-8')), json.loads((skin / MARK).read_text(encoding='utf-8'))
        if 'baked' not in said and all(mark.get(key) == value for key, value in said.items()):
            (skin / MARK).write_text(json.dumps(said, sort_keys=True), encoding='utf-8')
    except (OSError, ValueError, AttributeError):
        pass


def told(mine, tries=80):
    """Kodi looks through its add-ons. -> whether it now takes the copy."""
    import xbmc
    import xbmcaddon
    import xbmcvfs
    xbmc.executebuiltin('UpdateLocalAddons')
    monitor = xbmc.Monitor()
    for _ in range(tries):
        try:
            if os.path.realpath(xbmcvfs.translatePath(xbmcaddon.Addon(SKIN).getAddonInfo('path'))) == os.path.realpath(str(mine)):
                return True
        except RuntimeError:      # between the old list and the new one
            pass
        if monitor.waitForAbort(0.25):
            break
    return False


def reload():
    import xbmc
    xbmc.executebuiltin('ReloadSkin()', True)
    xbmc.Monitor().waitForAbort(1)


def own(log, load=False):
    """A skin folder that may be written to, made now if there is none. load: the pages on the screen come from it when this returns; otherwise the caller loads the skin."""
    import time
    theirs, mine = places()
    if fresh(theirs, mine):
        return mine
    if open_to_us(theirs):
        return theirs
    began = time.monotonic()
    copy(theirs, mine)
    if not told(mine):
        shutil.rmtree(str(mine), ignore_errors=True)
        raise RuntimeError('Kodi does not take the copy of the skin')
    log('Kodi TV: the skin has a folder of its own now (%.1f s)' % (time.monotonic() - began))
    if load:
        reload()
    return mine


def renew(log):
    """At the start: an update of the app brought new pages, so the copy is made anew. The person's rows are drawn into it right after (home_rows.at_start)."""
    theirs, mine = places()
    if note(mine) is None or fresh(theirs, mine):
        return False
    try:
        copy(theirs, mine)
    except OSError as error:      # no room: the app's own pages are newer than the old copy
        shutil.rmtree(str(mine), ignore_errors=True)
        log('Kodi TV: no new copy of the skin: %s' % error)
    told(mine, 80 if mine.exists() else 8)
    reload()
    log('Kodi TV: the app is new, and so is the skin of its own')
    return True


def mark(write, path, value):
    """Said where it can be: in the app's closed folder it stays unsaid, and the ready-made pages are simply looked at again at the next start. -> whether it was said."""
    try:
        write(path, value)
        return True
    except OSError:
        return False
