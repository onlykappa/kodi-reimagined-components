"""The show page's "Upcoming" (board detail-01-movie-and-show, "Future episodes"): what the app's bell knows, shown in the page's right half instead of on a sheet of its own.

run(['open', 'tmdb=..', 'title=..']) shows it (again: closes it); run(['alert']) and run(['auto']) flip the show's two switches. Windows calls it as
RunScript(service.kodi.windows.bootstrap,upcoming,..). ring=False: the ring is never moved (a phone). The looking up, the wording and the
switches are the shared ones (anticipated.py). Written for the page (ui/showpage.py UP): KodiWin.Up.<n>.day, month, title, sub, chip; WaitTitle, WaitBody; Alert, Auto. Python 3.8."""
from importlib import import_module as module
import json
import time

from reimagined_words import t

ROWS = 4
UP = 'KodiWin.Up.%s'
VIEW = 'KodiWinUpcoming'      # on the videos window: the right half shows this
ALERT, BUTTON = 9131, 9112
ASKED_FROM = ('9112', '9007', '9121')      # Upcoming, the Next line, the round button of an episode still to come
OPENED, DOUBLE = UP % 'Opened', .7           # when it was opened; a press so soon after is the same one
BUSY = UP % 'Busy'                          # the show TMDb is being asked about


def rows(bell, episodes):
    """The board's words: "In 14 days" with a capital."""
    out = bell.sheet_rows(episodes)[:ROWS]
    return [dict(row, chip=row['chip'][:1].upper() + row['chip'][1:]) for row in out]


def facts(bell, lookup, tmdb):
    """(the next episode, the episodes to come, the season announced without a date, whether it was looked up)."""
    try:
        info = lookup.upcoming(tmdb)
        return info, (lookup.episodes(tmdb) or [info]) if info else [], None if info else lookup.waiting(tmdb)
    except Exception:      # noqa: BLE001  no network: the page says so in place of rows
        return None, [], None


def doubled(window, now=None):
    """True when the press belongs to the one that opened this: the answer can come between the two halves of a double press, and the second would close the page again or, with the ring
    already on "Alert me", turn that on."""
    try:
        return 0 <= (time.time() if now is None else now) - float(window.getProperty(OPENED) or 0) < DOUBLE
    except ValueError:
        return False


def wipe(window):
    for n in range(ROWS):
        for key in ('day', 'month', 'title', 'sub', 'chip'):
            window.clearProperty(UP % ('%d.%s' % (n + 1, key)))
    for key in ('WaitTitle', 'WaitBody', 'Show'):
        window.clearProperty(UP % key)


def write(window, bell, info, episodes, wait, state):
    shown = rows(bell, episodes) if info else []
    for n in range(ROWS):
        for key in ('day', 'month', 'title', 'sub', 'chip'):
            window.setProperty(UP % ('%d.%s' % (n + 1, key)), shown[n][key] if n < len(shown) else '')
    words = ('', '') if shown else bell.waiting_texts(wait) if wait else (t('No new episodes announced'), t('There is no upcoming episode for this show right now.'))
    window.setProperty(UP % 'WaitTitle', words[0])
    window.setProperty(UP % 'WaitBody', words[1])
    switches(window, state)


def switches(window, state):
    window.setProperty(UP % 'Alert', '1' if state['alert'] else '')
    window.setProperty(UP % 'Auto', '1' if state['auto'] else '')


def flip(bell, profile, window, which, log):
    """Turns a switch for the show that is shown. Returns the new state."""
    show = json.loads(window.getProperty(UP % 'Show') or '{}')
    if not show:
        return None
    state, want = bell.switches(profile, show['tmdb']), None
    if which == 'auto' and not state['auto']:
        try:
            want = module('episode_watch').library_preference(profile, show['title'])
        except Exception:      # noqa: BLE001
            want = {'quality': '1080p'}
    state = bell.flip(profile, show['tmdb'], show['title'], which, show['start'], want, waiting=show['waiting'])
    if which == 'alert' and show['episodes']:
        try:
            bell.schedule_alerts(show['tmdb'], show['title'], show['episodes'], state['alert'])
        except Exception as error:      # noqa: BLE001
            log('Kodi upcoming: no notice planned (%s)' % type(error).__name__)
    switches(window, state)
    if window.getProperty(bell.PROP_TMDB) == show['tmdb']:
        window.setProperty(bell.PROP_ON, 'true' if state['on'] else '')
    return state


def run(argv, xbmc=None, xbmcgui=None, xbmcvfs=None, bell=None, lookup=None, ring=True):
    if xbmc is None:
        import xbmc
        import xbmcgui
        import xbmcvfs
    bell = bell or module('anticipated')
    what, args = (argv or ['open'])[0], dict(a.split('=', 1) for a in argv[1:] if '=' in a)
    window, page = xbmcgui.Window(10000), xbmcgui.Window(10025)
    profile = xbmcvfs.translatePath('special://profile/')
    log = lambda text: xbmc.log(text, xbmc.LOGINFO)
    if doubled(window):
        return None
    if what in ('alert', 'auto'):
        return flip(bell, profile, window, what, log)
    tmdb, title = args.get('tmdb', '').strip(), args.get('title', '').strip()
    if tmdb and window.getProperty(BUSY) == tmdb:      # pressed again while it is being looked up
        page.setProperty(VIEW, '1')
        return None
    if page.getProperty(VIEW):
        page.clearProperty(VIEW)
        return None
    if not tmdb.isdigit():
        return None
    here = xbmc.getInfoLabel('Container.FolderPath')
    window.setProperty(BUSY, tmdb)
    window.setProperty(OPENED, '%.2f' % time.time())
    wipe(window)
    page.setProperty(VIEW, '1')      # the page answers at once, the circle turns until TMDb has
    if ring and xbmc.getInfoLabel('System.CurrentControlID') == '9121':      # its row slides away
        xbmc.executebuiltin('SetFocus(%d)' % BUTTON)
    try:
        return ask(xbmc, window, page, bell, lookup, profile, tmdb, title, here, ring)
    finally:
        if window.getProperty(BUSY) == tmdb:
            window.clearProperty(BUSY)


def ask(xbmc, window, page, bell, lookup, profile, tmdb, title, here, ring=True):
    if lookup is None:
        key = module('source_match').tmdb_key()
        lookup = bell.Lookup(key) if key else None
    info, episodes, wait = facts(bell, lookup, tmdb)
    if window.getProperty(BUSY) != tmdb:      # another show was asked for meanwhile
        return None
    start = info or {'season': (wait or {}).get('season', 1), 'episode': 1}      # what following begins with
    window.setProperty(UP % 'Show', json.dumps({'tmdb': tmdb, 'title': title, 'start': start, 'waiting': bool(wait and not info), 'episodes': episodes}))
    state = bell.switches(profile, tmdb)
    window.clearProperty(BUSY)
    write(window, bell, info, episodes, wait, state)
    xbmc.sleep(60)
    if ring and page.getProperty(VIEW) and xbmc.getInfoLabel('Container.FolderPath') == here and xbmc.getInfoLabel('System.CurrentControlID') in ASKED_FROM:
        xbmc.executebuiltin('SetFocus(%d)' % ALERT)      # only for somebody who waited there
    seen = [bell.out_key(row) for row in (lookup.released(tmdb) if lookup else [])]      # a second question: nobody waits for it
    if seen:      # looking here is seeing them: the red dot goes
        bell.mark_seen(profile, tmdb, seen)
    if window.getProperty(bell.PROP_TMDB) == tmdb:
        window.clearProperty(bell.PROP_DOT)
    return episodes
