"""The folders Play on TV makes films in (kodi-windows-cast-* in Windows' temp folder): never fill the disk, and never leave them behind (Advisor, 2026-12-23: two films held 16 GB)."""
import os
import shutil
import tempfile
import time

PREFIX, OWNER = 'kodi-windows-cast-', 'owner.pid'
OURS = '\\service.kodi.windows.bootstrap\\bin\\ffmpeg.exe'
FLOOR = 5 * 1024 ** 3          # nothing more is made under this much free space
OLD = 12 * 3600                # a folder that names no owner (made before this) goes when nothing in it changed for this long
UNREAD = 3600                  # and one whose owner file is empty or cannot be read
TITLE, TEXT = 'This PC is almost full', 'Less than 5 GB is free, so no more of the film is made. Free some space, then send it again.'


def claim(folder):
    """The folder belongs to this Kodi: another copy that runs beside it leaves it alone."""
    try:
        with open(os.path.join(folder, OWNER), 'w') as handle:
            handle.write(str(os.getpid()))
    except OSError:
        pass


def full(folder, usage=shutil.disk_usage):
    try:
        return usage(folder).free < FLOOR
    except OSError:
        return False


def tell():
    try:
        import xbmcgui
        xbmcgui.Dialog().notification(TITLE, TEXT, xbmcgui.NOTIFICATION_WARNING, 10000)
    except Exception:   # noqa: BLE001
        pass


def _changed(folder):
    newest = os.path.getmtime(folder)
    for name in os.listdir(folder):
        newest = max(newest, os.path.getmtime(os.path.join(folder, name)))
    return newest


def holders(folder):
    """The pids of the programs that have a file in this folder open (Windows' Restart Manager)."""
    import ctypes
    from ctypes import wintypes
    rm = ctypes.WinDLL('rstrtmgr')

    class Row(ctypes.Structure):
        _fields_ = [('pid', wintypes.DWORD), ('started', wintypes.FILETIME), ('name', wintypes.WCHAR * 256), ('service', wintypes.WCHAR * 64), ('kind', ctypes.c_int), ('status', wintypes.ULONG),
                    ('session', wintypes.DWORD), ('restartable', wintypes.BOOL)]
    files = [os.path.join(folder, name) for name in os.listdir(folder)]
    session, key = wintypes.DWORD(), ctypes.create_unicode_buffer(33)
    if not files or rm.RmStartSession(ctypes.byref(session), 0, key):
        return []
    try:
        if rm.RmRegisterResources(session, len(files), (wintypes.LPCWSTR * len(files))(*files), 0, None, 0, None):
            return []
        needed, count, why, rows = wintypes.UINT(), wintypes.UINT(16), wintypes.DWORD(), (Row * 16)()
        return [row.pid for row in rows[:count.value]] if not rm.RmGetList(session, ctypes.byref(needed), ctypes.byref(count), rows, ctypes.byref(why)) else []
    finally:
        rm.RmEndSession(session)


def free(folder, system=None, who=holders, wait=0.5):
    """Ends our own ffmpeg of an earlier Kodi that still has this folder open: one held still when its Kodi was killed never ends by itself. Returns how many were ended."""
    ended = 0
    try:
        if system is None:
            import elementum_stale
            system = elementum_stale.Windows()
        for pid in who(folder):
            image = system.look(pid)[0]
            if image and system.long(image).lower().endswith(OURS):
                ended += 1 if system.end(pid) else 0
        if ended:
            time.sleep(wait)      # until Windows has closed its files
    except Exception:   # noqa: BLE001
        pass
    return ended


def sweep(alive, log=lambda text: None, temp=None, now=None, free=free):
    """At start: our folders that no running Kodi uses are removed. alive(pid) -> that program still runs. Returns how many went."""
    temp, gone = temp or tempfile.gettempdir(), 0
    for name in os.listdir(temp):
        folder = os.path.join(temp, name)
        if not name.startswith(PREFIX) or not os.path.isdir(folder) or os.path.islink(folder):
            continue
        try:
            try:
                with open(os.path.join(folder, OWNER)) as handle:
                    owner, age = int(handle.read()), UNREAD
            except FileNotFoundError:
                owner, age = 0, OLD
            except (OSError, ValueError):
                owner, age = 0, UNREAD
            if owner and (owner == os.getpid() or alive(owner)):
                continue
            if not owner and (now or time.time()) - _changed(folder) < age:
                continue
            free(folder)
            shutil.rmtree(folder, ignore_errors=True)
            gone += 0 if os.path.exists(folder) else 1
        except OSError:
            continue
    if gone:
        log('Kodi Windows play on TV: %d old film folder(s) removed' % gone)
    return gone
