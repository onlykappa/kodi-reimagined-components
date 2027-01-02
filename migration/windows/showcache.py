"""PC #122 (tester's prototype, made permanent by the coder; Windows package only, copied into TMDb Helper's resources by scripts/windows_payload.py): TMDb Helper show pages from a saved listing (a "stale while revalidate" cache of the SEASONS and EPISODES folders).

Why: a show page makes two plugin calls (seasons, then the season). Even with every TMDb Helper cache warm, each call is 0.3 to 0.6 s of Python start plus its own database work,
and an 830-episode season is 5 s (63 database reads per episode). Kodi's window cache only helps the second visit. This saves what the plugin handed to Kodi (the same data
TMDb Helper's ListItem objects hold) in the profile and replays it at once, before the heavy imports, then refreshes it in the background when it is older than REFRESH.

Hook (resources/plugin.py of plugin.video.themoviedb.helper, 4 lines, see HANDOFF): serve() first, install() before Router, nothing else changes.
Only info=seasons / info=episodes of tmdb_type=tv, and info=cast / info=crew of a film or a show (build_people), are cached, nothing with a container_update / container_refresh side effect. Compatible with Kodi's embedded Python 3.8.
"""
import hashlib
import json
import os
import threading
import time
import re
import weakref

KINDS = ('seasons', 'episodes')
PEOPLE = ('cast', 'crew')      # a title's people: nothing in them is the person's own, so TMDb's answer is the whole list and TMDb Helper never rebuilds it
PEOPLE_KEYS = {'info', 'tmdb_type', 'tmdb_id', 'reload'}
MAX_PEOPLE = 250        # as many as TMDb Helper gives at once
REFRESH = 600           # seconds: older than this, the saved listing is still shown, and a refresh starts behind it
REFRESH_EPISODES = 30   # the episodes carry watched marks and resume points, so they are refreshed sooner (and cleared when a video stops, see forget_episodes)
FRESH = 12 * 3600       # seconds: a list TMDb was not asked for in this time is asked for before it is shown (one request, about half a second): this week's episode, a new season
WAIT = 1.0              # seconds such an opening waits for TMDb; a later answer is saved for the next one. The pass after the start (show_warm) asks for most of them before a tap does
FEWER = 2               # an answer that lacks more rows than this of the saved list is taken for a mistake
AGAIN = 600             # seconds until TMDb is asked once more when it gave no answer
MAX_ITEMS = 300         # a bigger season (830 episodes = 16 MB, a 13 s first write) is not saved; the live build is used
KEEP = 3 * 86400        # seconds: older than this it is not used at all
AHEAD = 'reload=warm'     # show_warm asks with this: a listing made ready for a tap that may come. _key leaves it out, so it is the page's own saved file
BYPASS = 'ShowCache.Bypass'
PENDING = 'KodiWindows.ShowCache.Pending'
FOLDER = 'showcache'
GIVE_UP = 'KodiWindows.GiveUp'     # = held_back.GIVE_UP, Home: the address of the list the person pressed Back on while it loads
MAX_FILES = 400         # the folder is trimmed to this many saved listings (oldest first)


def _params(paramstring):
    out = {}
    for part in (paramstring or '').split('&&')[0].lstrip('?').split('&'):
        if '=' in part:
            k, v = part.split('=', 1)
            out[k] = v
    return out


def cacheable(paramstring):
    p = _params(paramstring)
    if p.get('info') in PEOPLE:
        return p.get('tmdb_type') in ('movie', 'tv') and p.get('tmdb_id', '').isdigit() and not set(p) - PEOPLE_KEYS and '&&' not in (paramstring or '')
    return p.get('info') in KINDS and p.get('tmdb_type') == 'tv' and bool(p.get('tmdb_id')) and '&&' not in (paramstring or '')


def _key(paramstring):
    """The same listing asked with its parameters in another order (the page asks them alphabetically, the seasons list names them as TMDb Helper's own links do) is one saved file."""
    parts = sorted(x for x in (paramstring or '').lstrip('?').split('&') if x and not x.startswith('reload='))   # show_watch's ask-again number: the same answer
    return hashlib.sha1('&'.join(parts).encode('utf-8')).hexdigest()[:20]


def _path(paramstring):
    import xbmcvfs
    base = xbmcvfs.translatePath('special://profile/addon_data/plugin.video.themoviedb.helper/' + FOLDER)
    return os.path.join(base, _key(paramstring) + '.json')


def _sig():
    """What a saved listing depends on besides its address: whether Trakt is signed in (watched marks, ratings) and Kodi's language. A change makes saved listings stale at once."""
    import xbmc
    return '%s|%s' % (_window().getProperty('TraktIsAuth') or '', xbmc.getLanguage(xbmc.ISO_639_1))


def _window():
    import xbmcgui
    return xbmcgui.Window(10000)


def _miss(reason):
    """Why a cacheable list was built live (PC #124: only hits were logged, so a slow open could not be explained)."""
    try:
        import xbmc
        xbmc.log('showcache: miss, built live (%s)' % reason, xbmc.LOGINFO)
    except Exception:
        pass


_LOCKS, _LOCKS_GUARD = {}, threading.Lock()


def _lock(key):
    with _LOCKS_GUARD:
        return _LOCKS.setdefault(key, threading.Lock())


def _save(path, data):
    """Written whole or not at all, under a name of its own. Two opens of the same show built it at the same time (the page and a warm-up) and both wrote the same file: the result was
    two JSON documents back to back ("Extra data"), unreadable, so the episodes the seasons had saved ahead were never found and TMDb was asked again (LOTR, build 153: 1 s lost)."""
    tmp = '%s.%d.%d.tmp' % (path, os.getpid(), threading.get_ident())
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump(data, f)
        os.replace(tmp, path)
    except (IOError, OSError):
        try:
            os.remove(tmp)
        except OSError:
            pass


def _read(path, people=False):
    """The saved listing. People that are too old, or in another language, count as not saved: TMDb is asked again at once, never TMDb Helper."""
    with open(path, encoding='utf-8') as f:
        data = json.load(f)
    if people and (time.time() - data['t'] > KEEP or str(data.get('sig')).split('|')[-1] != _sig().split('|')[-1]):
        raise ValueError('old')
    return data


OPEN_FIRST = 'KodiIOS.OpenFirst'      # until when (unix seconds) an opening goes before the rows of the page behind it (plugin.video.kodi.ios.watch default.py, behind_the_opening)
PAGE_ROWS = ('cast', 'crew', 'collection', 'recommendations', 'similar', 'videos', 'reviews', 'posters', 'fanart')      # a title page's rows: nothing a person pressed
ROW_WAITS = 4


def opening_first(paramstring):
    """Kodi runs all scripts under one lock. Four rows of a film's page began after Play was pressed, and the Stream or Download sheet took 8.1 s for 1.2 s of work (laptop, 2026-12-31).
    A Play says here, before its heavy imports, that it goes first; such a row waits until the sheet can be read (ios_watch_dialog clears the note), 4 s at most."""
    try:
        info, home, now = _params(paramstring).get('info'), _window(), time.time()
        if info == 'play':
            home.setProperty(OPEN_FIRST, '%.3f' % (now + 8))
        elif info in PAGE_ROWS and now < float(home.getProperty(OPEN_FIRST) or 0) < now + 60:
            import xbmc
            monitor = xbmc.Monitor()
            while time.time() < min(now + ROW_WAITS, float(home.getProperty(OPEN_FIRST) or 0)) and not monitor.waitForAbort(.1):
                pass
    except Exception:      # a row that cannot ask loads as before
        pass


_LINES = weakref.WeakSet()      # the connections of this interpreter, and of no other add-on


def note_lines():
    """From here on every connection made in this interpreter is known. Called where one may be made; a saved list needs none."""
    import socket
    if getattr(socket.socket, 'noted', False):
        return
    real = socket.socket.__init__

    def init(self, *args, **more):
        real(self, *args, **more)
        _LINES.add(self)
    socket.socket.__init__, socket.socket.noted = init, True


def _list(url):
    """An address as what it asks for: Kodi's label and the plugin's arguments may write it differently."""
    from urllib.parse import parse_qsl
    base, _, asked = str(url or '').partition('?')
    return base.rstrip('/'), sorted(parse_qsl(asked, keep_blank_values=True))


class Back:
    """`with Back(sys.argv):` round everything TMDb Helper does for one list. Back pressed while that list loads: Kodi hears "no list" from here, at once.

    Kodi must not cancel this script itself. It then waits 5 s for it, and nothing can interrupt a script inside a network call: a line that stays silent for longer took Kodi down
    (c0000409, seen 2027-01-02; the crash held_back.py was made for). Answered first, Kodi waits for nobody, and the page before comes back. What is asked already may end by itself; what
    it finds is saved for the next opening. A Back that goes past the keyboard (a remote-control app) does reach Kodi: then every connection of this script is closed, so it is free
    long before the 5 s are over. Lists that load behind a page (the rows of Home) are never the one named in GIVE_UP."""
    LOOK = 0.1
    CUT = 3.0           # seconds; Kodi waits 5
    LAST = 0.5          # seconds the end of a list waits at most for its own watcher (it hears it at once)
    now = watch = None

    def __init__(self, argv):
        self.handle, self.url = int(argv[1]), argv[0] + argv[2]
        self.done, self.gone, self.before, self.caller = threading.Event(), False, None, threading.current_thread()

    def look(self):
        try:
            import xbmc
            home, mine, kodi = _window(), _list(self.url), xbmc.Monitor()
            while not self.done.wait(self.LOOK):
                if kodi.abortRequested():
                    return self.cut()
                named = home.getProperty(GIVE_UP)
                if named and _list(named) == mine:
                    import xbmcplugin
                    self.gone = True
                    xbmcplugin.endOfDirectory(self.handle, succeeded=False, cacheToDisc=False)
                    xbmc.log('showcache: Back while the list was loading, given up', xbmc.LOGINFO)
                    return
        except Exception:      # held_back.py then does what it did before
            pass

    def cut(self):
        """Kodi is ending this script: nothing in it waits for the internet any more. Again and again for a moment, as a question may be put a second time."""
        end = time.monotonic() + self.CUT
        while time.monotonic() < end:
            for line in list(_LINES):
                try:
                    line._real_close()      # close() would wait for whoever reads from it
                except Exception:
                    pass
            others = [t for t in threading.enumerate() if t not in (self.caller, threading.current_thread(), threading.main_thread())
                      and not isinstance(t, threading._DummyThread) and t.is_alive()]
            if self.done.wait(self.LOOK) and not others:
                return

    def __enter__(self):
        self.before, Back.now = Back.now, self
        if self.handle >= 0:
            self.watch = threading.Thread(target=self.look, name='showcache-back', daemon=True)
            self.watch.start()
        return self

    def __exit__(self, *error):
        self.done.set()
        Back.now = self.before
        if self.watch:      # Kodi looks for threads at the end of a script and sleeps 0.1 s when it sees one: every list ended that much later (seen 2027-01-02)
            self.watch.join(self.LAST)


def given_up():
    return bool(Back.now and Back.now.gone)


def serve(argv):
    """True when the saved listing was handed to Kodi (the plugin is then done). argv is sys.argv of the plugin."""
    try:
        handle, paramstring = int(argv[1]), argv[2][1:]
        opening_first(paramstring)
        if _params(paramstring).get('info') == WARM_INFO:
            warm_connection(handle)
            return True
        if not cacheable(paramstring):
            return False
        key = _key(paramstring)
        win = _window()
        if win.getProperty(BYPASS) == key:      # the background refresh: build it live and save it (Kodi gives it the handle -1; the mark left standing sent the next opening to the live build)
            win.clearProperty(BYPASS)
            return refresh_big(paramstring)
        if handle < 0:
            return False
        path = _path(paramstring)
        people = _params(paramstring)['info'] in PEOPLE
        built = False
        try:
            data = _read(path, people)
        except (IOError, OSError, ValueError):
            with _lock(key):                # a second open of the same listing waits for the first and reads what it saved (the page and a warm-up built the same seasons twice at once)
                try:
                    data = _read(path, people)
                except (IOError, OSError, ValueError):
                    data = direct(paramstring)      # nothing saved: TMDb's own web service answers in 0.3-0.6 s, TMDb Helper's build takes 5-8 s (owner 2026-12-15: a show page took 15 s)
                    if not data:
                        if given_up():
                            return True             # nobody waits for the long build
                        raise
                    built = True
                    for extra_params, extra in data.pop('extra', None) or []:
                        if extra and extra.get('items'):
                            extra['t'] = time.time() - REFRESH_EPISODES - 1       # season 1 came with the seasons: saved too, the first tap on a season is then instant
                            _save(_path(extra_params), extra)
                    data['t'] = time.time() - REFRESH - 1       # saved as already old: the next open shows it at once and TMDb Helper builds the full one (watched marks, Trakt) behind that open.
                    if people:
                        prune(os.path.dirname(path))
                    _save(path, data)                           # Not a refresh now: TMDb Helper's interpreter is shared, a build started here made the next tap wait 5-8 s behind it.
        same = not people and bool(data.get('items')) and data.get('sig') == _sig()
        late = None
        if same and not built and time.time() - max(data['t'], data.get('fresh') or 0) > FRESH:
            late = freshen(paramstring, path, data)
        age = time.time() - max(data['t'], data.get('fresh') or 0)
        if age > KEEP or not data.get('items') or not people and data.get('sig') != _sig():
            _miss('stale (age %.0f s)' % age if age > KEEP else 'empty' if not data.get('items') else 'sign-in or language changed')
            return False
        t0 = time.perf_counter()
        if given_up():
            return True
        replay(handle, data)
        import xbmc
        xbmc.log('showcache: served %d items in %.3f s (age %.0f s)' % (len(data['items']), time.perf_counter() - t0, age), xbmc.LOGINFO)
        unbuilt, ahead = time.time() - data['t'], AHEAD in paramstring.split('&')      # since TMDb Helper's own build, which alone knows Trakt's marks
        if ahead:
            due = bool(str(data.get('sig')).split('|')[0]) and unbuilt > FRESH          # signed in to Trakt: twice a day at most
        else:
            due = unbuilt > (REFRESH_EPISODES if _params(paramstring).get('info') == 'episodes' else REFRESH)
        if not people and not built and due:
            # Never start another invocation of this provider from inside the
            # foreground listing. Its full rebuild can hold the next season
            # behind it even though endOfDirectory has already returned.
            # Only for a person's own opening: each show made ready after the start had TMDb Helper build it again, eight in 40 s, and a tap waited behind one (5.7 s).
            win.setProperty(PENDING, paramstring)
        if late:
            late()              # the page is shown already
        return True
    except Exception as error:
        _miss('no saved file' if isinstance(error, (IOError, OSError)) else 'unreadable (%s)' % type(error).__name__)
        return False


def _row(item):
    """(season, episode) of a row TMDb knows too, or None for one that TMDb Helper adds itself: its "Groups" folder carries the number of the last season."""
    info = item.get('infolabels') or {}
    if info.get('mediatype') == 'episode':
        return info.get('season'), info.get('episode')
    return (info.get('season'), None) if _params(str(item.get('url')).partition('?')[2]).get('info') == 'episodes' else None


def freshen(paramstring, path, data):
    """TMDb's own answer over a saved list: new episodes and seasons come in, names, dates and pictures are renewed, and what only TMDb Helper's build knows of a row (Trakt's marks) stays.
    No answer in WAIT seconds: the saved list is shown as it is. -> then what is left to do once it is shown: wait for the late answer and save it. Without WAIT it could be 13 s
    (DIRECT_TIMEOUT twice for the show, 5 more for the season). No answer at all: TMDb is asked again in AGAIN seconds."""
    told = []
    asking = threading.Thread(target=lambda: told.append(direct(paramstring)), name='showcache-fresh', daemon=True)
    asking.asks_for = threading.get_ident()     # the connection this thread has open already: a new one takes up to 2 s inside Kodi
    asking.start()
    asking.join(WAIT)
    if not asking.is_alive():
        renew(path, data, told[0] if told else None)
        return None

    def late():
        asking.join(3 * DIRECT_TIMEOUT + 2)
        if asking.is_alive():       # it keeps that connection; the next opening makes its own
            let_go(asking.asks_for)
        try:
            renew(path, dict(data), told[0] if told else None)
        except Exception as error:
            _miss('late answer not used (%s)' % type(error).__name__)
    return late


def renew(path, data, answer):
    had = {_row(d): d for d in data['items'] if _row(d)}
    if answer and len(set(had) - {_row(new) for new in answer['items']}) > FEWER:
        answer = None           # asked again in AGAIN seconds; TMDb Helper's own build, behind a person's opening, brings a list that really got shorter
    if answer:
        items = []
        for new in answer['items']:
            old = had.get(_row(new))
            if old:
                facts = {k: v for k, v in new['infolabels'].items() if v and k not in ('path', 'playcount')}
                row = dict(old, infolabels=dict(old.get('infolabels') or {}, **facts), art=dict(old.get('art') or {}, **new['art']))
                if facts.get('mediatype') == 'episode':
                    row['label'] = new['label']
                new = row
            items.append(new)
        at = len(items)         # TMDb Helper's own rows stay before the row they stood before ("Groups" before the specials), else at the end
        for old in reversed(data['items']):
            if _row(old):
                at = next((i for i, d in enumerate(items) if _row(d) == _row(old)), at)
            else:
                items.insert(at, old)
        data['items'] = items
    data['fresh'] = time.time() if answer else time.time() - FRESH + AGAIN
    _save(path, data)


def refresh_big(paramstring):
    """A daily show's season (up to 3,366 episodes) is over MAX_ITEMS: TMDb Helper built every row of it behind each visit, for half a minute and 125 MB, and nothing of it was ever saved.
    TMDb's own answer, one request, is saved again instead; Kodi's watched marks are put on when it is shown. False: an ordinary listing, which TMDb Helper builds as before."""
    path = _path(paramstring)
    try:
        if _params(paramstring).get('info') != 'episodes' or len(_read(path).get('items') or []) <= MAX_ITEMS:
            return False
    except (IOError, OSError, ValueError):
        return False
    data = direct(paramstring)
    if data:
        _save(path, data)
    return True


def refresh_pending(xbmc):
    """Refresh one saved listing only after navigation has been idle on Home."""
    if not xbmc.getCondVisibility('Window.IsActive(home) + System.IdleTime(10) + !Player.HasVideo + !System.HasActiveModalDialog'):
        return False
    win = _window()
    params = win.getProperty(PENDING)
    if not params or not cacheable(params):
        return False
    win.clearProperty(PENDING)
    win.setProperty(BYPASS, _key(params))
    xbmc.executebuiltin('RunPlugin(plugin://plugin.video.themoviedb.helper/?%s)' % params)
    return True


DIRECT_TIMEOUT = 4
WARM_INFO = 'ios_tls_warm'


def warm_connection(handle):
    """The service asks for this once after Kodi starts: this interpreter then holds its TLS context and an open connection to TMDb, so the first show page does not pay the
    2-5 s of setting them up (measured in Kodi: first request 2.1-5.5 s, later ones 1.0-1.3 s)."""
    began = time.perf_counter()
    steps = []
    try:
        import socket
        import ssl
        t = time.perf_counter()
        _CONNECTION.get('context') or _CONNECTION.setdefault('context', _context(ssl))
        steps.append('tls context %.2f s' % (time.perf_counter() - t))
        t = time.perf_counter()
        socket.getaddrinfo('api.themoviedb.org', 443)
        steps.append('lookup %.2f s' % (time.perf_counter() - t))
        t = time.perf_counter()
        _get('https://api.themoviedb.org/3/configuration?api_key=%s' % _api_key())
        steps.append('first request %.2f s' % (time.perf_counter() - t))
    except Exception:
        pass
    try:
        import xbmc
        import xbmcplugin
        xbmcplugin.endOfDirectory(handle, succeeded=True, cacheToDisc=False)   # an empty listing, not a failed one: succeeded=False made Kodi log an error at every start ("Error getting ...ios_tls_warm...tmdb_id=0")
        xbmc.log('showcache: TMDb connection ready in %.2f s (%s)' % (time.perf_counter() - began, ', '.join(steps)), xbmc.LOGINFO)
    except Exception:
        pass
IMG = 'https://image.tmdb.org/t/p/'


def _api_key():
    try:
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tmdbhelper', 'lib', 'api', 'api_keys', 'tmdb.py'), encoding='utf-8') as f:   # this file sits in the add-on's resources folder
            import re
            found = re.search(r"API_KEY\s*=\s*['\"]([0-9a-f]{20,})['\"]", f.read())
        return found.group(1) if found else ''
    except (IOError, OSError):
        return ''


_CONNECTION = {}


def _asks_for():
    return getattr(threading.current_thread(), 'asks_for', None) or threading.get_ident()


def let_go(whose):
    """Their connections are still waited on: the next question makes new ones."""
    for slot in [s for s in list(_CONNECTION) if s[1:] in ((whose,), ((whose, 'season'),))]:
        _CONNECTION.pop(slot, None)


def _context(ssl):
    """A TLS context that trusts Kodi's own certificate bundle. The default context loads the whole Windows certificate store, which took 2-12 s inside Kodi (measured: the first
    request of a session); the bundle file loads in a fraction of a second. Falls back to the default context when the file is missing."""
    try:
        import xbmcvfs
        bundle = xbmcvfs.translatePath('special://xbmc/system/certs/cacert.pem')
        if os.path.isfile(bundle):
            return ssl.create_default_context(cafile=bundle)
    except Exception:
        pass
    return ssl.create_default_context()


def _get(url, opener=None):
    """One GET of a TMDb web address, JSON back. The connection and the TLS context are kept between calls (TMDb Helper's interpreter lives on, reuselanguageinvoker):
    setting up TLS inside Kodi took about 2 s for one small request, the second request on the same connection 0.1 s."""
    if opener is not None:
        with opener(url, timeout=DIRECT_TIMEOUT) as response:
            return json.loads(response.read().decode('utf-8'))
    import http.client
    import ssl
    from urllib.parse import urlsplit
    note_lines()
    parts = urlsplit(url)
    slot = (parts.netloc, _asks_for())     # a connection is used by one thread at a time (asks_for: freshen, whose caller waits, and the season asked beside its show)
    target = parts.path + ('?' + parts.query if parts.query else '')
    for attempt in (0, 1):
        connection = _CONNECTION.get(slot)
        if connection is None:
            context = _CONNECTION.get('context') or _CONNECTION.setdefault('context', _context(ssl))
            connection = _CONNECTION[slot] = http.client.HTTPSConnection(parts.netloc, timeout=DIRECT_TIMEOUT, context=context)
        try:
            connection.request('GET', target, headers={'Accept': 'application/json', 'User-Agent': 'KodiReimagined'})
            response = connection.getresponse()
            body = response.read()
            if response.status != 200:
                raise IOError('TMDb answered %d' % response.status)
            return json.loads(body.decode('utf-8'))
        except Exception:
            _CONNECTION.pop(slot, None)     # a stale connection: one more try on a fresh one
            try:
                connection.close()
            except Exception:
                pass
            if attempt:
                raise


def _image(path, size):
    return IMG + size + path if path else ''


def _language():
    """TMDb's code for Kodi's language; English when it is not one of ours."""
    import xbmc
    return {'es': 'es-ES', 'fr': 'fr-FR', 'de': 'de-DE', 'it': 'it-IT', 'pt': 'pt-PT'}.get(xbmc.getLanguage(xbmc.ISO_639_1), 'en-US')


def _word(english):
    """The app's word in the chosen language (the shared lib of the bootstrap add-on); English when it is not there."""
    try:
        import sys
        import xbmcvfs
        lib = xbmcvfs.translatePath('special://xbmc/addons/service.kodi.ios.bootstrap/resources/lib')
        if lib not in sys.path:
            sys.path.append(lib)
        from reimagined_words import t
        return t(english)
    except Exception:
        return english


def _with_english(get):
    """get() for another language: a plot TMDb does not have in it is taken from the English answer."""
    def fetch(url):
        data = get(url)
        if '&language=en-US' in url:
            return data
        parts = [data] + list(data.get('episodes') or []) + [v for k, v in data.items() if k.startswith('season/')]
        if not any('overview' in p and not p['overview'] for p in parts):
            return data
        english = get(re.sub(r'&language=[a-z]{2}-[A-Z]{2}', '&language=en-US', url))

        def fill(mine, theirs):
            for field in ('overview', 'name'):
                if not mine.get(field) and theirs.get(field):
                    mine[field] = theirs[field]
            for group, ident in (('episodes', 'episode_number'), ('seasons', 'season_number')):
                other = {row.get(ident): row for row in theirs.get(group) or []}
                for row in mine.get(group) or []:
                    fill(row, other.get(row.get(ident)) or {})
            for name, value in mine.items():
                if name.startswith('season/'):
                    fill(value, theirs.get(name) or {})
        fill(data, english)
        return data
    return fetch


def build_people(p, key, get, sig='', language='en-US'):
    """The cast or the crew of a film or a show, as TMDb Helper lists them (castmember.py, crewmember.py): one row a person, their roles joined. TMDb gives both in one answer, so
    the other list comes along ('extra'). TMDb Helper needed 4 to 19 s for one of these rows (PC, 2026-12-30)."""
    kind, tmdb, show = p['info'], p['tmdb_id'], p['tmdb_type'] == 'tv'
    address = 'https://api.themoviedb.org/3/%s/%s' % (p['tmdb_type'], tmdb)
    answer = get('%s%s?api_key=%s&language=%s%s' % (address, '' if show else '/credits', key, language, '&append_to_response=aggregate_credits' if show else ''))
    if show:        # who made the show stands with the show, the rest with its seasons
        makers = [dict(x, department='Creator', jobs=[{'job': 'Creator'}]) for x in answer.get('created_by') or []]
        answer = answer.get('aggregate_credits') or {}
        answer = dict(answer, crew=makers + list(answer.get('crew') or []))

    def listing(info):
        roles, job = ('roles', 'character') if info == 'cast' else ('jobs', 'job')
        rows = {}
        for one in answer.get(info) or []:
            if not isinstance(one.get('id'), int) or not one.get('name'):
                continue
            row = rows.setdefault(one['id'], dict(one, said=[]))
            row['said'] += [x[job] for x in (one.get(roles) or [] if show else [one]) if x.get(job)]
        order = lambda x: (x['order'] if info == 'cast' and isinstance(x.get('order'), int) else 9999, x['id'])     # noqa: E731  (the crew by number, as TMDb Helper lists it)
        items = []
        for row in sorted(rows.values(), key=order)[:MAX_PEOPLE]:
            role, photo = ' / '.join(row['said']), row.get('profile_path')
            properties = {'role': role, 'tmdb_id': row['id'], 'tmdb_type': 'person', 'dbtype': 'person'}
            properties.update({'character': role, 'episodes': row.get('total_episode_count')} if info == 'cast' else {'job': role, 'department': row.get('department')})
            items.append({'label': row['name'], 'label2': role, 'url': 'plugin://plugin.video.themoviedb.helper/?info=details&tmdb_type=person&tmdb_id=%d' % row['id'],
                          'art': {'thumb': _image(photo, 'w500'), 'icon': _image(photo, 'w342')} if photo else {}, 'infolabels': {'title': row['name'], 'mediatype': 'person'},
                          'unique_ids': {'tmdb': row['id']}, 'cast': [], 'stream_details': {}, 'infoproperties': properties, 'context_menu': [], 'is_folder': True})
        return {'t': time.time(), 'sig': sig, 'kind': info, 'items': items, 'category': '', 'content': 'actors', 'sort': [], 'update': False,
                'props': {'param.info': info, 'param.tmdb_type': p['tmdb_type'], 'param.tmdb_id': tmdb}, 'direct': True}
    data, other = listing(kind), 'crew' if kind == 'cast' else 'cast'
    data['extra'] = [('info=%s&tmdb_type=%s&tmdb_id=%s' % (other, p['tmdb_type'], tmdb), listing(other))]
    return data


def build_direct(paramstring, key, get, sig='', language='en-US'):
    """The saved-listing dict for info=seasons / info=episodes of a TV show, built from TMDb's web service (one request for seasons, one per season for episodes) instead of
    TMDb Helper's own build. None on any failure. No watched marks or Trakt data: the full build runs behind it (serve) and replaces it."""
    p = _params(paramstring)
    tmdb, info = p.get('tmdb_id', ''), p.get('info')
    if key and info in PEOPLE and cacheable(paramstring):
        return build_people(p, key, get, sig, language)
    if not key or not tmdb.isdigit() or info not in KINDS:
        return None
    base = 'https://api.themoviedb.org/3/tv/%s' % tmdb
    season_detail, errors = {}, []
    waiting = None
    memo, raw_get = {}, get

    def get(url):
        if url not in memo:
            memo[url] = raw_get(url)
        return memo[url]
    first = p.get('season', '') if info == 'episodes' else '1'      # the seasons page also asks season 1 now: the first tap on a season is then instant
    if first.isdigit():
        def fetch_season():
            try:
                season_detail.update(get('%s/season/%s?api_key=%s&language=%s' % (base, first, key, language)))
            except Exception as error:
                errors.append(error)
        waiting = threading.Thread(target=fetch_season, daemon=True)
        waiting.asks_for = (_asks_for(), 'season')      # a connection of its own that is kept too: each show made a new one for its season (up to 2 s inside Kodi) and left it open
        waiting.start()     # the season and the show are asked side by side
    show = get('%s?api_key=%s&language=%s&append_to_response=external_ids,images&include_image_language=en,null' % (base, key, language))
    title = show.get('name') or ''
    logos = (show.get('images') or {}).get('logos') or []
    shared = {'tvshow.poster': _image(show.get('poster_path'), 'w780'), 'tvshow.fanart': _image(show.get('backdrop_path'), 'original'),
              'tvshow.landscape': _image(show.get('backdrop_path'), 'original'), 'fanart': _image(show.get('backdrop_path'), 'original'),
              'landscape': _image(show.get('backdrop_path'), 'original')}
    if logos:
        shared['clearlogo'] = shared['tvshow.clearlogo'] = _image(logos[0].get('file_path'), 'original')
    shared = {k: v for k, v in shared.items() if v}
    ids = {'tmdb': int(tmdb), 'tvshow.tmdb': int(tmdb)}
    for k, v in (show.get('external_ids') or {}).items():
        if v:
            ids['tvshow.' + k.replace('_id', '')] = str(v)
    genres = [g['name'] for g in show.get('genres') or [] if g.get('name')]
    studios = [c['name'] for c in show.get('networks') or [] if c.get('name')]
    year = str(show.get('first_air_date') or '')[:4]      # an episode row carries the show's year, as TMDb Helper's own build does: a tap needs it (episode_open)
    year = {'tvshow.year': year} if year.isdigit() else {}
    runtime = (show.get('episode_run_time') or [0])[0] or 0
    items = []
    if info == 'seasons':
        seasons = sorted((x for x in show.get('seasons') or [] if isinstance(x.get('season_number'), int)), key=lambda x: (x['season_number'] == 0, x['season_number']))
        for sx in seasons:
            number = sx['season_number']
            url = 'plugin://plugin.video.themoviedb.helper/?info=episodes&tmdb_type=tv&tmdb_id=%s&season=%d' % (tmdb, number)
            art = dict(shared)
            poster = _image(sx.get('poster_path'), 'w780') or shared.get('tvshow.poster', '')
            art.update({'poster': poster, 'icon': poster})
            label = sx.get('name') or (_word('Specials') if number == 0 else _word('Season %d') % number)
            infolabels = {'mediatype': 'season', 'season': number, 'title': label, 'tvshowtitle': title, 'plot': sx.get('overview') or show.get('overview') or '', 'path': url,
                          'playcount': 0, 'episode': sx.get('episode_count') or 0, 'status': show.get('status') or '', 'genre': genres, 'studio': studios, 'duration': runtime * 60}
            if sx.get('air_date'):
                infolabels['premiered'] = sx['air_date']
                infolabels['year'] = int(sx['air_date'][:4])
            if sx.get('vote_average'):
                infolabels['rating'] = sx['vote_average']
            items.append({'label': label, 'label2': '', 'url': url, 'art': art, 'infolabels': infolabels, 'unique_ids': ids, 'cast': [], 'stream_details': {}, 'infoproperties': {'dbtype': 'season'},
                          'context_menu': [], 'is_folder': True})
        data = {'t': time.time(), 'sig': sig, 'kind': 'seasons', 'items': items, 'category': '', 'content': 'seasons', 'sort': [], 'update': False,
                'props': {'param.info': 'seasons', 'param.tmdb_type': 'tv', 'param.tmdb_id': tmdb}, 'direct': True}
        if waiting is not None and any(x['season_number'] == 1 for x in seasons):
            waiting.join(DIRECT_TIMEOUT + 1)
            waiting.is_alive() and let_go(_asks_for())
            if season_detail and not errors:
                memo_get = lambda url: memo[url]    # noqa: E731  (both answers are already in hand)
                episodes = 'info=episodes&tmdb_type=tv&tmdb_id=%s&season=1' % tmdb
                data['extra'] = [(episodes, build_direct(episodes, key, memo_get, sig, language))]
        return data
    season = p.get('season', '')
    if not season.isdigit():
        return None
    waiting.join(DIRECT_TIMEOUT + 1)
    waiting.is_alive() and let_go(_asks_for())
    if errors or not season_detail:
        return None
    detail = season_detail
    poster = _image(detail.get('poster_path'), 'w780') or shared.get('tvshow.poster', '')
    for ep in detail.get('episodes') or []:
        number = ep.get('episode_number')
        if not isinstance(number, int):
            continue
        url = 'plugin://plugin.video.themoviedb.helper/?info=play&tmdb_type=tv&tmdb_id=%s&season=%s&episode=%d' % (tmdb, season, number)
        art = dict(shared)
        art.update({'poster': poster, 'season.poster': poster, 'icon': poster})
        if ep.get('still_path'):
            art['thumb'] = _image(ep['still_path'], 'original')
        label = '%sx%02d. %s' % (season, number, ep.get('name') or _word('Episode %d') % number)
        infolabels = {'mediatype': 'episode', 'episode': number, 'season': int(season), 'title': ep.get('name') or _word('Episode %d') % number, 'plot': ep.get('overview') or '', 'tvshowtitle': title,
                      'path': url, 'playcount': None, 'duration': (ep.get('runtime') or runtime) * 60, 'genre': genres, 'studio': studios, 'status': show.get('status') or ''}
        if ep.get('air_date'):
            infolabels['premiered'] = ep['air_date']
            infolabels['year'] = int(ep['air_date'][:4])
        if ep.get('vote_average'):
            infolabels['rating'] = ep['vote_average']
            infolabels['votes'] = ep.get('vote_count') or 0
        items.append({'label': label, 'label2': '', 'url': url, 'art': art, 'infolabels': infolabels, 'unique_ids': ids, 'cast': [], 'stream_details': {}, 'infoproperties': dict(year, dbtype='episode'),
                      'context_menu': [], 'is_folder': False})
    return {'t': time.time(), 'sig': sig, 'kind': 'episodes', 'items': items, 'category': detail.get('name') or _word('Season %s') % season, 'content': 'episodes', 'sort': [], 'update': False,
            'props': {'param.info': 'episodes', 'param.tmdb_type': 'tv', 'param.tmdb_id': tmdb, 'param.season': season}, 'direct': True}


def direct(paramstring):
    """build_direct for the running plugin (key from TMDb Helper's own folder, the saved sign-in/language signature). None on any failure: TMDb Helper builds it as before."""
    try:
        began = time.perf_counter()
        data = build_direct(paramstring, _api_key(), _with_english(_get), _sig(), _language())
        if data and data.get('items'):
            import xbmc
            names = [x.split('=')[0] for x in paramstring.lstrip('?').split('&') if x]
            xbmc.log('showcache: built %d items from TMDb directly in %.2f s (%s; %d saved with it)' % (len(data['items']), time.perf_counter() - began, ','.join(sorted(names)), len(data.get('extra') or [])), xbmc.LOGINFO)
            return data
    except Exception as error:
        try:
            import xbmc
            xbmc.log('showcache: direct build failed (%s: %s)' % (type(error).__name__, str(error)[:80]), xbmc.LOGINFO)
        except Exception:
            pass
    return None


SMALL = {'thumb': ('/original/', '/w300/'), 'poster': ('/w780/', '/w342/'), 'season.poster': ('/w780/', '/w342/'), 'tvshow.poster': ('/w780/', '/w342/'), 'icon': ('/w780/', '/w342/')}


def small_art(art):
    """Episode pictures were TMDb's full size originals (1920 wide, about 8 MB of video memory each once decoded) for a 300 pixel wide row picture, and posters 780 wide for a 340 wide one:
    scrolling the episode list stalled loading and resizing them (build 153, show page 12-26 frames per second against 47-59 on Home). The same pictures at the size they are drawn."""
    out = {}
    for key, value in (art or {}).items():
        swap = SMALL.get(key)
        if swap and isinstance(value, str) and value.startswith(IMG) and swap[0] in value:
            value = value.replace(swap[0], swap[1], 1)
        out[key] = value
    return out


def show_ids(data, props):
    """The show's TMDb id on every item, as TMDb Helper's own build sets it. The direct build (build_direct) left it out, and the PC show page reads
    Container(50).ListItem.Property(tvshow.tmdb_id) for its cast, crew, similar and videos rows and its Download button: on 59 of 85 saved shows those
    rows never appeared (PC 2026-12-18, C.I.D.). Filled in when served, so listings saved before this are fixed too."""
    tmdb = str((data.get('props') or {}).get('param.tmdb_id') or '')
    if data.get('kind') in PEOPLE or not tmdb or (data.get('props') or {}).get('param.tmdb_type', 'tv') != 'tv':
        return props
    out = dict(props)
    for key, value in (('tmdb_type', 'tv'), ('tmdb_id', tmdb), ('tvshow.tmdb_id', tmdb)):
        if out.get(key) in (None, ''):
            out[key] = value
    return out


def _episode_of(url):
    """(season, episode) of an episode's play address, else None."""
    p = _params((url or '').split('?', 1)[-1])
    return (p['season'], p['episode']) if p.get('info') == 'play' and p.get('season') and p.get('episode') else None


def kodi_marks(data, folder):
    """{(season, episode): (times watched, stopped at, length)}: what Kodi itself remembers about the episodes of this listing, from its own video database in `folder`, read only.
    A list on a page is not given these by Kodi (only its main list is), and TMDb Helper knows them only through Trakt, so without this the episode rows never showed a watched
    tick or a progress bar. {} on any trouble."""
    import sqlite3
    from urllib.request import pathname2url
    shows = {_params(d.get('url', '').split('?', 1)[-1]).get('tmdb_id', '') for d in data.get('items') or [] if _episode_of(d.get('url'))}
    if len(shows) != 1 or not min(shows).isdigit():
        return {}
    show = shows.pop()
    try:
        names = [n for n in os.listdir(folder) if n.startswith('MyVideos') and n.endswith('.db') and n[8:-3].isdigit()]
        path = os.path.join(folder, max(names, key=lambda n: int(n[8:-3])))
        db = sqlite3.connect('file:%s?mode=ro' % pathname2url(path), uri=True, timeout=0.2)
        try:
            rows = db.execute('SELECT f.strFilename, f.playCount, b.timeInSeconds, b.totalTimeInSeconds FROM files f LEFT JOIN bookmark b ON b.idFile = f.idFile AND b.type = 1 '
                              'WHERE f.strFilename LIKE ?', ('%%tmdb_id=%s%%' % show,)).fetchall()
        finally:
            db.close()
    except (OSError, ValueError, sqlite3.Error):
        return {}
    marks = {}
    for name, played, at, total in rows:
        key = _episode_of(name)
        if key and _params(name.split('?', 1)[-1]).get('tmdb_id') == show:
            had = marks.get(key, (0, 0, 0))
            marks[key] = (max(had[0], played or 0), at or had[1], total or had[2])
    return marks


def with_mark(d, mark):
    """A copy of a saved row with Kodi's own watched count and resume point put on it."""
    if not mark:
        return d
    played, at, total = mark
    out = dict(d, infoproperties=dict(d.get('infoproperties') or {}))
    if played:
        out['infolabels'] = dict(d.get('infolabels') or {}, playcount=played)
    if at and total:
        out['infoproperties'].update(ResumeTime=at, TotalTime=total)
    return out


def season_rows(data):
    """The rows to show. TMDb Helper's own build ends a show's seasons with a "Groups" folder (its episode groups): as a season chip it listed rows that are not episodes."""
    items = data['items']
    if data.get('kind') != 'seasons':
        return items
    return [d for d in items if _params((d.get('url') or '').split('?', 1)[-1]).get('info') != 'episode_groups']


def airs_on(day, today=None):
    """'Fri 8 Jan' for an episode that is not out yet, else ''. The show page dims such a row and says when (ui/showpage.py AIRS). Made at every showing: a saved list grows old."""
    import datetime
    try:
        day = datetime.date(*(int(x) for x in str(day)[:10].split('-')))
    except (TypeError, ValueError):
        return ''
    if day <= (today or datetime.date.today()):
        return ''
    _word('')      # puts the shared words within reach
    try:
        from reimagined_words import day_month, t
        return '%s %s' % (t(day.strftime('%a')), day_month(day))
    except ImportError:
        return '%s %d %s' % (day.strftime('%a'), day.day, day.strftime('%b'))


def is_new(day, today=None):
    """True for an episode that came out in the last seven days: the show page says "new" behind its date (board detail-01). Its own date is enough, nothing is asked for it."""
    import datetime
    try:
        gone = ((today or datetime.date.today()) - datetime.date(*(int(x) for x in str(day)[:10].split('-')))).days
    except (TypeError, ValueError):
        return False
    return 0 <= gone < 7


def replay(handle, data):
    import xbmcgui
    import xbmcplugin
    from infotagger.listitem import ListItemInfoTag
    items = []
    marks = {}
    if data.get('kind') == 'episodes':
        import xbmcvfs
        marks = kodi_marks(data, xbmcvfs.translatePath('special://database/'))
    for d in season_rows(data):
        d = dict(d, infoproperties=dict(show_ids(data, d.get('infoproperties') or {})))
        d = with_mark(d, marks.get(_episode_of(d['url'])))
        airs = airs_on((d.get('infolabels') or {}).get('premiered')) if data.get('kind') == 'episodes' else ''
        if airs:
            d['infoproperties']['KodiWin.Airs'] = airs
        elif data.get('kind') == 'episodes' and is_new((d.get('infolabels') or {}).get('premiered')):
            d['infoproperties']['KodiWin.New'] = _word('new')
        li = xbmcgui.ListItem(label=d['label'], label2=d['label2'], path=d['url'], offscreen=True)
        li.setArt(small_art(d['art']))
        tag = ListItemInfoTag(li)
        tag.set_info(d['infolabels'])
        tag.set_unique_ids(d['unique_ids'])
        tag.set_cast(d['cast'])
        tag.set_stream_details(d['stream_details'])
        tag.set_resume_point(d['infoproperties'])
        li.setProperties({k: '%s' % v for k, v in d['infoproperties'].items() if v not in (None, '')})
        li.addContextMenuItems([tuple(x) for x in d['context_menu']])
        items.append((d['url'], li, d['is_folder']))
    for k, v in (data.get('props') or {}).items():
        xbmcplugin.setProperty(handle, k, v)
    xbmcplugin.addDirectoryItems(handle, items)
    xbmcplugin.setPluginCategory(handle, data.get('category') or '')
    xbmcplugin.setContent(handle, data.get('content') or '')
    for s in data.get('sort') or []:
        xbmcplugin.addSortMethod(handle, **s)
    xbmcplugin.endOfDirectory(handle, updateListing=bool(data.get('update')))


def install(paramstring):
    """Make the live run save its listing. Call before Router(...).run()."""
    note_lines()
    if not cacheable(paramstring):
        return
    from tmdbhelper.lib.items.container import ContainerDirectoryCommon as C
    original_add, original_finish = C.add_items, C.finish_container

    def add_items(self, items):
        try:
            self._showcache = [{
                'label': li.label, 'label2': li.label2, 'url': li.url, 'art': li.art, 'infolabels': li.infolabels, 'unique_ids': li.unique_ids,
                'cast': li.cast, 'stream_details': li.stream_details, 'infoproperties': li.infoproperties, 'context_menu': [list(x) for x in li.context_menu],
                'is_folder': li.is_folder} for li in items if li]
            json.dumps(self._showcache)     # must be plain data
        except Exception:
            self._showcache = None
        original_add(self, items)

    def finish_container(self):
        original_finish(self)
        try:
            if getattr(self, '_showcache', None) and len(self._showcache) <= MAX_ITEMS and not (self.container_update or self.container_refresh):
                path = _path(paramstring)
                os.makedirs(os.path.dirname(path), exist_ok=True)
                data = {'t': time.time(), 'sig': _sig(), 'kind': _params(paramstring).get('info'), 'items': self._showcache, 'category': self.plugin_category, 'content': self.container_content,
                        'sort': self.sort_methods, 'update': self.update_listing, 'props': self.property_params}
                _save(path, data)
                prune(os.path.dirname(path))
        except Exception:
            pass

    C.add_items, C.finish_container = add_items, finish_container


def forget_episodes(base):
    """Delete the saved episode listings under `base` (the showcache folder). Called by the service when a video stops, so watched marks and resume points show at the next open."""
    gone = 0
    try:
        for name in os.listdir(base):
            path = os.path.join(base, name)
            if not name.endswith('.json'):
                continue
            try:
                with open(path, encoding='utf-8') as f:
                    kind = json.load(f).get('kind')
            except (OSError, ValueError):
                kind = 'episodes'       # unreadable: drop it
            if kind == 'episodes':
                os.remove(path)
                gone += 1
    except OSError:
        pass
    return gone


def prune(base, keep=MAX_FILES):
    """Keep only the `keep` newest saved listings in `base`. Returns how many were removed."""
    gone = 0
    try:
        files = sorted((os.path.getmtime(os.path.join(base, n)), n) for n in os.listdir(base) if n.endswith('.json'))
        for _, name in files[:max(0, len(files) - keep)]:
            os.remove(os.path.join(base, name))
            gone += 1
    except OSError:
        pass
    return gone
