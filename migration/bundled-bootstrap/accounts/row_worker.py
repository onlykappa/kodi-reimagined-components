"""Keeps the person's rows fresh while nobody waits for them (row_lists.py has the names). One thread, one row after the other.

How often each service is asked, for a row that is on in some page:
  TMDb     trending 6 h; recommended 12 h, or 10 minutes after something was watched but not more than every 2 h; new episodes 3 h or when a bell is switched
  Trakt    recommended as above, its own rows 6 h; one list of 20 is one question to TMDb Helper, which keeps answers itself (Trakt allows 500 in 5 minutes)
  Simkl    "did anything change" at most every 30 minutes, in practice with each renewal; its tips per title are public pages that do not count; the week file every 6 h
A service that does not answer: 5, 15, then 60 minutes until the next try, and the saved titles stay. Nothing is made while a video plays or one is being opened: what is
under way is dropped then and made later. The first row is made 50 s after the start at the earliest (shared_jobs.py, service.py). Python 3.8."""
import hashlib
import json
import os
import time

import row_history
import row_lists
import row_makers
import row_tmdb

LOOK = 15
STILL = 20
OPENING = 45        # = shared_jobs.OPENING
EVERY = {'trending': 6 * 3600, 'recommended': 12 * 3600, 'new_episodes': 3 * 3600, 'trakt_recommended': 6 * 3600, 'trakt_watchlist': 6 * 3600, 'simkl_plan': 3 * 3600, 'simkl_trending': 6 * 3600,
         'anime_trending': 6 * 3600}
SETTLE, NOT_SOONER, AGAIN = 600, 2 * 3600, 600
WAITS = (300, 900, 3600)
GIVE_UP = 3 * 86400      # Trakt silent for longer: Recommended is made without it
HELPER = 'plugin://plugin.video.themoviedb.helper/?info=%s&tmdb_type=%s'
SIMKL_WEEK = 'https://data.simkl.in/discover/trending/week_100.json'
SIMKL_TITLE = 'https://api.simkl.com/%s/%s'


class Renewer(object):
    """`world` is what it asks (Kodi's in World below, made-up ones in the tests):
    key() TMDb's key; trakt() '' or a mark of the account; simkl the simkl_api module; listing(url) -> TMDb Helper's titles in ios_cache's shape; public(url) -> a page of Simkl that needs no sign-in;
    rpc(method, params) Kodi's Library; busy() a film plays or opens; use() 'trakt' | 'simkl' | ''; changed(row, at_once) the row loads again, at once or when nobody is in it; get TMDb's own door or None."""
    def __init__(self, profile, world, log=lambda text: None, clock=time.time):
        self.profile, self.world, self.log, self.clock = str(profile), world, log, clock
        self.state = os.path.join(self.profile, row_lists.STATE)
        self.again, self.known, self.settled = set(), {}, None      # known: when and for whom each row was made, so a look does not read the files again
        self.tries, self.noted, self.left = {}, {}, {}
        self.lists = {}
        self.client = row_tmdb.Client(self.profile, '', getattr(world, 'get', None), clock)

    # -- who and what --

    def whose(self):
        api = self.world.simkl
        return {'trakt': self.world.trakt(), 'simkl': (api.whose(self.state) or 'signed') if api.signed_in(self.state) else ''}      # 'signed': a sign-in from before 1.5 has no mark

    def _made(self, row, kind):
        """{'at', 'source', 'whose', 'full'} of the saved row, {} without one."""
        if (row, kind) not in self.known:
            kept = row_lists.load(self.profile, row, kind)
            self.known[(row, kind)] = {'at': kept['at'], 'source': kept['source'], 'whose': kept.get('whose') or {}, 'full': bool(kept['items'])} if kept else {}
        return self.known[(row, kind)]

    def _mine(self, kept, now):
        one = kept.get('simkl') or ''
        return kept.get('trakt', '') == now['trakt'] and (one == now['simkl'] or bool(one and now['simkl']) and self.world.simkl.is_mine(self.state, one))

    def wanted(self):
        """[(row, kind)] of the rows that are on in some page, the ones Home needs first."""
        out = []
        asked = [(row_lists.row_of(row.get('path')), page) for page in row_lists.LISTS for row in row_lists.page_rows(self.profile, page)]
        for name, page in asked + row_lists.wishes(self.profile, self.clock()):
            out += [(name, kind) for kind in (('tv',) if name in row_lists.SHOWS else row_lists.KINDS[page]) if name]
        return list(dict.fromkeys(out))

    def _stamp_of(self, row):
        """Something that changes when the row should be made again before its time."""
        if row not in ('recommended', 'new_episodes'):
            return ''
        history = row_history.History()
        row_history.here(self.profile, history)
        if row == 'recommended':
            return history.signature()
        return json.dumps([sorted(row_makers.followed(self._shows())), sorted(history.last.items())])      # not the file's time: the bell writes it at every check

    def _shows(self):
        return row_lists.read_json(os.path.join(self.state, 'followed-shows.json'), {}).get('shows') or {}

    def due(self, row, kind, now):
        count, until = self.tries.get((row, kind), (0, 0))
        if now < until:
            return False
        kept = self._made(row, kind)
        if not kept or (row, kind) in self.again or not 0 <= now - kept['at'] < EVERY[row]:
            return True
        stamp, before = self._stamp_of(row), self.noted.get((row, kind))
        if before is None:
            before = self.noted[(row, kind)] = (stamp, 0)
        if stamp == before[0]:
            return False
        if row != 'recommended':
            return True
        if not before[1]:
            self.noted[(row, kind)] = (before[0], now)      # seen now: let the evening's watching settle
            return False
        return now - before[1] >= SETTLE and now - kept['at'] >= NOT_SOONER

    # -- making --

    def history(self, now):
        """(History, Simkl's titles). A service that does not answer leaves what is known from before."""
        found, titles, api = row_history.History(), {}, self.world.simkl
        row_history.here(self.profile, found)
        try:
            row_history.library(self.world.rpc, found)
        except Exception as error:      # noqa: BLE001
            self.log('rows: the Library did not answer (%s)' % type(error).__name__)
        if api.signed_in(self.state):
            try:
                titles = row_history.simkl_library(self.profile, api, now)
            except api.Problem as problem:
                self.log('rows: Simkl did not answer (%s)' % problem.kind)
                titles = row_history.simkl_kept(self.profile, api)
            row_history.add_simkl(titles, found)
        if self.world.trakt():
            pages = 10 if api.signed_in(self.state) else 3      # Trakt's own list leaves out what was seen; the one made here for Simkl needs to know it
            for kind in ('movie', 'tv'):
                try:
                    row_history.add_trakt(self._trakt_list('trakt_history', kind, pages), self._trakt_list('trakt_dropped', kind), now, found)
                except Exception as error:      # noqa: BLE001
                    self.log("rows: Trakt's history did not come (%s)" % type(error).__name__)
        return found, titles

    def _trakt_list(self, info, kind, pages=row_makers.TRAKT_PAGES):
        """One list of TMDb Helper's, page by page. Kept for AGAIN seconds: films, shows and two rows are made from the same ones."""
        asked = (self.world.trakt(), info, kind, pages)
        at, kept = self.lists.get(asked, (0, None))
        if kept is not None and 0 <= self.clock() - at < AGAIN:
            return list(kept)
        out = self._read_list(info, kind, pages)
        self.lists = {k: v for k, v in self.lists.items() if k[0] == asked[0]}
        self.lists[asked] = (self.clock(), out)
        return list(out)

    def _read_list(self, info, kind, pages):
        taken = row_lists.Taken()
        out = []
        for page in range(1, pages + 1):
            try:
                rows = self.world.listing(HELPER % (info, kind) + ('&page=%d' % page if page > 1 else ''))
                more = taken.take([i for i in rows if row_lists.key_of(i)], 100)
            except Exception:
                if not out:
                    raise
                break
            out += more
            if all(row_lists.key_of(i) for i in rows):      # no "Next page" at the end
                break
        return out

    def _public(self, path, number):
        query = 'client_id=%s&app-name=%s&app-version=%s' % (self.world.simkl.client_id(), self.world.simkl.APP_NAME, self.world.simkl.app_version())
        return self.world.public((path if number is None else SIMKL_TITLE % (path, number)) + '?' + query)

    def _seen_at_trakt(self, show, season):
        rows = self.world.listing((HELPER % ('episodes', 'tv')) + '&tmdb_id=%s&season=%s' % (show, season))
        return {int(i['info']['episode']) for i in rows if (i.get('info') or {}).get('episode') and row_history.was_watched(i)}

    def make(self, row, kind, now):
        """-> (titles, source); raises when what it needs did not answer."""
        world, self.client.key = self.world, self.world.key()
        trakt, simkl = world.trakt(), world.simkl.signed_in(self.state)
        if row == 'trending':
            return row_makers.trending(kind, self.client)
        if row == 'simkl_trending':
            return row_makers.simkl_trending(kind, lambda: self._public(SIMKL_WEEK, None), self.client)
        if row == 'anime_trending':
            return row_makers.anime_trending(lambda: self._public(SIMKL_WEEK, None), self.client)
        if row == 'new_episodes':
            history = row_history.History()
            row_history.here(self.profile, history)
            if simkl:
                row_history.add_simkl(row_history.simkl_kept(self.profile, world.simkl), history)
            return row_makers.new_episodes(self._shows(), history, self.client, self._seen_at_trakt if trakt else None)
        if row == 'simkl_plan':
            return row_makers.simkl_plan(kind, row_history.simkl_library(self.profile, world.simkl, now), self.client)
        if row == 'trakt_watchlist':
            items = self._trakt_list('trakt_watchlist', kind, 2)
            return items[:row_lists.SPARE], 'trakt'
        ready = (lambda: self._trakt_list('trakt_recommendations', kind)) if trakt else None
        history, _ = self.history(now)
        if row == 'trakt_recommended':
            items = row_makers.without(ready(), history.out)
            if not items and self._made(row, kind).get('full'):      # a row that was there does not go because of one empty answer
                raise row_makers.Nothing('Trakt gave no titles')
            return items, 'trakt'
        related = lambda k, number: self._public('movies' if k == 'movie' else 'tv', number)
        kept = self._made(row, kind)
        good = bool(kept) and kept['full'] and 'trakt' in kept['source'] and now - kept['at'] < GIVE_UP
        return row_makers.recommended(kind, history, self.client, world.use(), ready, simkl, related, now, kept=good)

    def people(self):
        """Somebody signed in or out, or as somebody else: what was made for the one before goes. -> the rows that changed. A sign-out counts when two looks see it. Recommended is not
        taken away then but made again at once from what is left, so its place is never empty."""
        now, gone = self.whose(), set()
        for name in ('trakt', 'simkl'):
            self.left[name] = 0 if now[name] else self.left.get(name, 0) + 1
        troubles = {name: 'sign_in' for name in ('trakt', 'simkl') if not now[name]}
        if now['simkl'] and self.world.simkl.needs_sign_in(self.state):
            troubles['simkl'] = 'sign_in'
        if troubles != row_lists.troubles(self.profile):
            row_lists.write_json(os.path.join(self.profile, row_lists.FOLDER, 'troubles.json'), troubles)
            gone.update(row_lists.SERVICE)
        if now == self.settled:
            return gone
        waits = False
        for row in ('recommended',) + tuple(row_lists.SERVICE):
            for kind in ('movie', 'tv'):
                before = self._made(row, kind).get('whose')
                if before is None or self._mine(before, now):
                    continue
                lost = [name for name in ('trakt', 'simkl') if before.get(name) and not now[name]]
                other = [name for name in ('trakt', 'simkl') if before.get(name) and now[name] and not self._mine(dict(now, **{name: before[name]}), now)]
                if not other and any(self.left[name] < 2 for name in lost):
                    waits = True
                    continue
                if row == 'recommended' and not other:
                    if (row, kind) not in self.again:      # also for a service that came new
                        self.again.add((row, kind))
                        self.tries.pop((row, kind), None)
                elif row in row_lists.SERVICE and row_lists.SERVICE[row] not in lost + other:
                    continue      # the other service changed: nothing to do with this row
                elif row_lists.remove(self.profile, row, kind):
                    self.tries.pop((row, kind), None)
                    self.known.pop((row, kind), None)
                    gone.add(row)
        if not waits:
            self.settled = now
        return gone

    def step(self):
        """One look: at most one row is made. -> its name, or ''."""
        now = self.clock()
        row_history.note_episode(self.profile)
        for row in sorted(self.people()):
            self.world.changed(row, True)
        who = self.whose()
        for row, kind in self.wanted():
            service = row_lists.SERVICE.get(row)
            if service and not who[service] or not self.due(row, kind, now):
                continue
            if self.world.busy():
                return ''
            stamp, began = self._stamp_of(row), time.monotonic()
            try:
                items, source = self.make(row, kind, now)
            except Exception as error:      # noqa: BLE001 - the saved titles stay
                if self.world.busy():
                    return ''      # a film goes first; this was no fault of the service
                count = self.tries.get((row, kind), (0, 0))[0]
                self.tries[(row, kind)] = (count + 1, now + max(WAITS[min(count, len(WAITS) - 1)], float(getattr(error, 'wait', 0) or 0)))
                self.log('rows: %s (%s) not renewed: %s' % (row, kind, getattr(error, 'kind', '') or type(error).__name__))
                return row
            if self.world.busy():
                return ''      # a film came in between: part of the answers may be missing
            self.tries.pop((row, kind), None)
            self.again.discard((row, kind))
            self.noted[(row, kind)] = (stamp, 0)
            if self.whose() != who:
                return row      # somebody else signed in meanwhile: not theirs
            first = not self._made(row, kind).get('full')
            self.known.pop((row, kind), None)
            if row_lists.save(self.profile, row, kind, items, source, who, now):
                self.world.changed(row, first)
            self.log('rows: %s (%s) made from %s: %d titles in %.1f s' % (row, kind, source, len(items), time.monotonic() - began))
            return row
        return ''


class World(object):
    """Kodi's side."""
    get = None
    rest = staticmethod(lambda seconds: False)      # the service's own wait: longer while a page opens

    def __init__(self, xbmc, xbmcgui, xbmcvfs, xbmcaddon, profile, cache):
        import simkl_api
        self.xbmc, self.xbmcaddon, self.profile, self.cache, self.simkl = xbmc, xbmcaddon, str(profile), cache, simkl_api
        self.home, self.waiting = xbmcgui.Window(10000), set()

    def key(self):
        import source_match
        return source_match.tmdb_key()

    def trakt(self):
        import accounts
        import setup_state
        if not setup_state.trakt_state(self.xbmc, self.xbmcaddon)[0]:
            return ''
        for service in list(accounts.SERVICES) + list(accounts.TRAKT_HELPERS):      # a name is only used to see that it is another one: the file holds a mark of it
            if service['key'] == 'trakt':
                try:
                    name = self.xbmcaddon.Addon(service['addon']).getSetting(service['logins'][0][1])
                except Exception:      # noqa: BLE001
                    name = ''
                return hashlib.sha256(('trakt ' + name).encode('utf-8')).hexdigest()[:12]
        return 'trakt'

    def busy(self):
        """A video plays or one was asked for and has no picture yet (as shared_jobs.opening)."""
        if self.xbmc.getCondVisibility('Player.HasMedia'):
            return True
        try:
            return 0 <= time.time() - float(self.home.getProperty('KodiIOS.OpenWanted') or 0) < OPENING
        except ValueError:
            return False

    def use(self):
        import watch_history_choice
        return watch_history_choice.read(os.path.join(self.profile, row_lists.STATE))

    def rpc(self, method, params):
        answer = json.loads(self.xbmc.executeJSONRPC(json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params})))
        if 'error' in answer:
            raise RuntimeError('Kodi did not answer')
        return answer.get('result') or {}

    def listing(self, url):
        if self.rest(.2) or self.busy():
            raise LookupError('not now')
        return self.cache.from_rpc(self.rpc('Files.GetDirectory', {'directory': url, 'media': 'video', 'properties': self.cache.PROPERTIES}))

    def public(self, url):
        status, data = self.simkl.default_request('GET', url)
        if status != 200:
            raise LookupError('Simkl answered %s' % status)
        return data

    def changed(self, row, at_once):
        self.waiting.add(row)
        self.tell([row] if at_once else ())

    def tell(self, now=()):
        """A row that loads again while somebody goes through it would move under their hands: wait until nothing was pressed for STILL seconds, or a page other than Home is open."""
        quiet = self.xbmc.getGlobalIdleTime() >= STILL or not self.xbmc.getCondVisibility('Window.IsVisible(home)')
        for row in sorted(self.waiting if quiet else set(now) & self.waiting):
            self.home.setProperty(row_lists.STAMP + row, str(int(time.time() * 1000)))
            self.waiting.discard(row)


def run(xbmc, xbmcgui, xbmcvfs, xbmcaddon, monitor, profile, log):
    """Until Kodi closes."""
    import importlib.util
    where = xbmcvfs.translatePath(xbmcaddon.Addon('plugin.video.kodi.ios.watch').getAddonInfo('path')) + '/resources/lib/ios_cache.py'
    spec = importlib.util.spec_from_file_location('ios_cache', where)
    cache = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cache)
    world = World(xbmc, xbmcgui, xbmcvfs, xbmcaddon, profile, cache)
    renewer = Renewer(profile, world, log)
    world.rest = monitor.waitForAbort
    closing = getattr(monitor, 'abortRequested', lambda: False)
    renewer.client.stop = lambda: closing() or world.busy()
    wait = 1
    while not monitor.waitForAbort(wait):
        wait = LOOK
        if world.busy():
            row_history.note_episode(renewer.profile)
            continue
        world.tell()
        if renewer.step():
            wait = 1      # the next row that is due, if there is one
