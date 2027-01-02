"""The anime page (Kodi Reimagined 1.7): RunScript(service.kodi.ios.bootstrap,anime) for the page of its own, RunScript(service.kodi.ios.bootstrap,anime,tv) inside TV.

The window is windows/ui/anime.py, the lists are anime_lists.py. The saved lists are on the page as it opens; older ones are asked for again behind them. The page is a
window, not a dialog: a show opens over it and Back comes back to the same place. It ends when Home is shown again or another anime page has been opened."""
import json
import os
import sys
import threading
import time
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, 'resources', 'lib'))
import anime_lists as lists
from reimagined_words import t, tmdb_language

OWN, INSIDE = 'IOSAnime.xml', 'IOSAnimeTV.xml'
COLUMN, PLAY, INFO, AGAIN, SHOWS, ANIME = 9000, 4001, 4002, 4010, 4020, 4021
WATCHING, NEW, POPULAR, SEASON, KINDS = 5001, 5002, 5003, 5004, 5005
BACK_KEYS = (9, 10, 92)
HOME = 10000
TOKEN = 'KodiAnime.Page'            # the page that is open last: an older one ends itself
CONTINUE = 'plugin://plugin.video.kodi.ios.watch/?action=continue&type=all'
PLAY_EPISODE = 'plugin://plugin.video.themoviedb.helper/?info=play&tmdb_type=tv&tmdb_id=%s&season=%s&episode=%s'
GRID = 'plugin://plugin.video.kodi.ios.watch/?action=cached&key=%s'
CARRIED = {name.lower(): name for name in ('KodiIOS.Left', 'KodiIOS.ShowPath', 'tvshow.tmdb_id', 'tmdb_id', 'tmdb_type')}      # Kodi answers with these names in small letters
KEPT = 3 * 86400                # the grid takes a copy up to three days old (ios_cache.KEEP)
LISTINGS = 'special://profile/addon_data/plugin.video.kodi.ios.watch/listings/'


def line_of(show):
    """'Animation · Comedy · 2026 · 2 Seasons'."""
    seasons = show['seasons']
    parts = show['genres'][:3] + [show['year']] + ([t('1 Season') if seasons == 1 else t('%d Seasons') % seasons] if seasons else [])
    return u'  \u00b7  '.join(part for part in parts if part)


def came_out(show, today):
    """'Episode 9 · Today'."""
    return u'%s \u00b7 %s' % (t('Episode %s') % show['episode'], t(lists.day_word(show['day'], today)))


def watched(result):
    """[(kind, TMDb id, item)] out of Kodi's answer for the Continue Watching list."""
    out = []
    for item in (result or {}).get('files') or ():
        more = item.get('customproperties') or {}
        kind = 'movie' if item.get('type') == 'movie' else 'tv'
        ident = str((more.get('tmdb_id') if kind == 'movie' else more.get('tvshow.tmdb_id')) or '')
        if ident.isdigit() and item.get('file'):
            out.append((kind, ident, item))
    return out


def first_play(show, cards):
    """What Play on the big picture opens: where somebody is in that show, else its first episode."""
    for kind, ident, item in cards:
        if kind == 'tv' and ident == str(show['id']):
            return item['file']
    return PLAY_EPISODE % (show['id'], 1, 1)


def most_watched(profile):
    """The TMDb ids of this week's most watched anime, saved by the rows' worker (row_lists.py, from Simkl), and asks it to keep them fresh. Empty while there are none."""
    try:
        import row_lists
        row_lists.wish(profile, 'anime_trending', 'anime')
        keys = [row_lists.key_of(item) for item in row_lists.get(profile, 'anime_trending', 'anime')['items']]
    except Exception:       # not there yet, or a broken file: TMDb's popular ones stand in the row
        return []
    return [key[1] for key in keys if key and key[0] == 'tv']


def third_row(rows, expected=False):
    """(its shows or None when they have not come yet, True when they are Simkl's most watched). Simkl's rule: the row's name must say Simkl then."""
    if 'trending' not in rows and 'popular' not in rows:    # still empty cards: under the name the row is going to have
        return None, expected
    trending = rows.get('trending') or []
    return (trending, True) if len(trending) >= lists.ENOUGH else (rows.get('popular'), False)


def key_of(url):
    """ios_cache.row_key of the watch add-on."""
    import hashlib
    return 'r' + hashlib.sha1(url.encode('utf-8')).hexdigest()[:15]


def run():
    import xbmc
    import xbmcgui
    import xbmcvfs
    import source_match
    import web_name
    home = xbmcgui.Window(10000)
    folder = xbmcvfs.translatePath('special://profile/addon_data/service.kodi.ios.bootstrap/')
    profile = xbmcvfs.translatePath('special://profile/')
    language = tmdb_language()
    inside = 'tv' in sys.argv[1:]
    log = lambda text, level=xbmc.LOGINFO: xbmc.log('Kodi anime page: ' + text, level)

    def read(url):
        with web_name.urlopen(url, timeout=8) as answer:
            return answer.read(4 * 1024 * 1024).decode('utf-8')

    def shipped():
        try:
            with open(os.path.join(os.path.dirname(os.path.abspath(lists.__file__)), 'anime_known.json'), encoding='utf-8') as file:
                return json.load(file)['known']
        except (OSError, ValueError, KeyError):
            return {}

    def rpc(method, params):
        return json.loads(xbmc.executeJSONRPC(json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params}))).get('result')

    class Page(xbmcgui.WindowXML):
        def onInit(self):
            if getattr(self, 'begun', 0):               # Back from a show: everything stands as it was, only Continue Watching may have moved on
                threading.Thread(target=self.safe, args=(self.continue_row,), daemon=True).start()
                return
            self.begun, self.data, self.cards, self.rows, self.busy, self.gone, self.opening, self.drawn = time.time(), None, [], {}, False, False, None, {}
            self.token = '%.3f' % self.begun
            home.setProperty(TOKEN, self.token)
            self.lists = lists.Lists(lists.asker(read, source_match.tmdb_key(), language), folder, shipped())
            data, fresh = self.lists.saved(language)
            if data:
                self.draw(data)
            else:
                self.setProperty('state', 'load')
            threading.Thread(target=self.safe, args=(self.fill, fresh), daemon=True).start()
            threading.Thread(target=self.watch, daemon=True).start()

        def safe(self, work, *args):
            try:
                work(*args)
            except Exception:
                if not self.gone:
                    log('stopped: %s' % traceback.format_exc()[-900:], xbmc.LOGERROR)

        def watch(self):
            """Ends the page once it can no longer be come back to: Kodi forgets every window behind Home."""
            monitor, times = xbmc.Monitor(), 0
            while not self.gone and not monitor.waitForAbort(0.5):
                times = times + 1 if xbmcgui.getCurrentWindowId() == HOME else 0
                if times > 1 or home.getProperty(TOKEN) != self.token:
                    break
            if not self.gone:
                self.leave()

        def stay(self):
            """No kind is being opened any more: the circle goes."""
            self.opening = None
            self.setProperty('opening', '')

        def leave(self):
            self.gone = True
            self.close()

        # --- filling
        def fill(self, fresh):
            first = threading.Thread(target=self.safe, args=(self.continue_row,), daemon=True)
            first.start()
            if not fresh or (not self.data['rows'].get('trending') and most_watched(profile)):
                self.ask()

        def ask(self):
            if self.busy:
                return
            self.busy, begun = True, time.time()
            try:
                data = self.lists.refresh(language, most_watched(profile), None if self.data else self.draw_some)
                log('lists asked for in %.1f s' % (time.time() - begun))
                if not self.gone:
                    self.draw(data)
            except lists.NoAnswer:
                log('TMDb did not answer after %.1f s' % (time.time() - begun), xbmc.LOGWARNING)
                if self.gone:
                    return
                if self.data and 'day' not in self.data:        # some rows had come before: they stay, the empty cards go
                    self.draw(dict(self.data, rows={name: self.data['rows'].get(name) or [] for name in lists.PAGE}))
                elif not self.data:
                    self.setProperty('state', 'none')
                    xbmc.sleep(100)
                    self.setFocusId(AGAIN)
            finally:
                self.busy = False

        def draw_some(self, data):
            if not self.gone:
                self.draw(data)

        def draw(self, data):
            """What there is. A row that has not come yet stands there with its name and empty cards."""
            new = not self.data
            self.data, hero, rows = data, data.get('hero'), data['rows']
            if hero:
                for name, value in (('title', hero['name']), ('line', line_of(hero)), ('plot', hero['plot']), ('fanart', lists.picture(hero['picture'], 'original' if 'day' in data else 'w1280'))):      # the small one while rows still come
                    self.setProperty('hero.' + name, value)
            today = self.lists.today()
            self.show_row(NEW, rows.get('new'), lambda show: self.item(show, came_out(show, today), show['day'] == str(today)), str(today))
            third, simkl = third_row(rows, 'day' not in data and len(most_watched(profile)) >= lists.ENOUGH)
            self.setProperty('trending', '1' if simkl else '')
            self.show_row(POPULAR, third, self.item)
            self.show_row(SEASON, rows.get('season'), self.item)
            if new or 'season' in rows:
                self.kinds(rows, data.get('faces') or {})
            self.setProperty('state', 'ok')
            if new:
                xbmc.sleep(50)                          # the column is drawn from the next picture on
                self.setFocusId(PLAY)

        def item(self, show, line='', new=False):
            row = xbmcgui.ListItem(label=show['name'], path=lists.SHOW_PAGE % show['id'], offscreen=True)
            wide = lists.picture(show['still'] or show['picture'], 'w780') if line else lists.picture(show['picture'], 'w780')
            row.setArt({'poster': lists.picture(show['poster'], 'w500'), 'landscape': wide, 'fanart': lists.picture(show['picture'], 'w1280')})
            row.setProperties({'KodiIOS.Left': line, 'new': '1' if new else ''})
            return row

        def show_row(self, ident, shows, item, day=''):
            """The row, when it holds something else than it does now. None: not there yet."""
            want = (day, shows)
            if self.drawn.get(ident) != want:
                self.drawn[ident] = want
                self.put(ident, [xbmcgui.ListItem(offscreen=True) for _ in range(5 if ident == NEW else 7)] if shows is None else [item(show) for show in shows])

        def put(self, ident, items):
            """New items in a row, the chosen one staying where it was."""
            row = self.getControl(ident)
            place = row.getSelectedPosition() if row.size() else 0
            if not items and self.getFocusId() == ident:
                self.setFocusId(PLAY)                   # the row goes
            row.reset()
            row.addItems(items)
            if 0 < place < len(items):
                row.selectItem(place)

        def kinds(self, rows, faces):
            """Each kind with the picture of another show that is on the page, else of its best known one (`faces`)."""
            shows, taken, items = [show for name in ('trending', 'popular', 'season', 'new') for show in rows.get(name) or ()], set(), []
            for genre, name in lists.KINDS:
                row = xbmcgui.ListItem(label=t(name), offscreen=True)
                row.setProperty('genre', str(genre))
                found = next((show for show in shows if genre in show['kinds'] and show['picture'] and show['id'] not in taken), None)
                if found:
                    taken.add(found['id'])
                face = found['picture'] if found else faces.get(str(genre))
                if face:
                    row.setArt({'landscape': lists.picture(face, 'w780')})
                items.append(row)
            self.put(KINDS, items)

        def continue_row(self):
            found = watched(rpc('Files.GetDirectory', {'directory': CONTINUE, 'media': 'video', 'properties': ['title', 'showtitle', 'season', 'episode', 'art', 'resume', 'year', 'customproperties']}))
            wanted = set(self.lists.watching([(kind, ident) for kind, ident, _ in found]))
            self.cards = [card for card in found if card[:2] in wanted]
            items = []
            for kind, _, card in self.cards:
                more = card.get('customproperties') or {}
                row = xbmcgui.ListItem(label=card.get('label') or card.get('title') or '', path=card['file'], offscreen=True)
                row.setArt({name: value for name, value in (card.get('art') or {}).items() if value})
                row.setProperties({CARRIED[name.lower()]: str(value) for name, value in more.items() if name.lower() in CARRIED})
                tag, place = row.getVideoInfoTag(), card.get('resume') or {}
                tag.setMediaType('movie' if kind == 'movie' else 'episode')
                if place.get('total'):
                    tag.setResumePoint(float(place.get('position') or 0), float(place['total']))
                items.append(row)
            if not self.gone:
                self.put(WATCHING, items)

        # --- what somebody does
        def onAction(self, action):
            if action.getId() in BACK_KEYS and self.opening:
                self.stay()
            elif action.getId() in BACK_KEYS:
                home.clearProperty('Portrait.Tab')      # Back goes to Home, as from every tab
                self.leave()

        def onClick(self, control):
            try:
                self.clicked(control)
            except Exception:
                log('click %s: %s' % (control, traceback.format_exc()[-900:]), xbmc.LOGERROR)

        def clicked(self, control):
            self.stay()                                 # the newest press counts
            hero = (self.data or {}).get('hero')
            if control == PLAY and hero:
                xbmc.executebuiltin('PlayMedia("%s")' % first_play(hero, self.cards))
            elif control == INFO and hero:
                self.open(lists.SHOW_PAGE % hero['id'])
            elif control == WATCHING:
                xbmc.executebuiltin('PlayMedia("%s")' % self.getControl(control).getSelectedItem().getPath())
            elif control in (NEW, POPULAR, SEASON):
                path = self.getControl(control).getSelectedItem().getPath()
                if path:                                # an empty card opens nothing
                    self.open(path)
            elif control == KINDS:
                genre = int(self.getControl(control).getSelectedItem().getProperty('genre'))
                self.opening = mine = object()
                threading.Thread(target=self.safe, args=(self.open_kind, genre, mine), daemon=True).start()
            elif control in (SHOWS, SHOWS + 10):
                home.setProperty('Portrait.Tab', 'tv')
                home.setProperty('Portrait.Seen.tv', '1')
                xbmc.executebuiltin('ActivateWindow(Home)')
            elif control == AGAIN:
                self.setProperty('state', 'load')
                threading.Thread(target=self.safe, args=(self.fill, False), daemon=True).start()

        def open(self, path, title=''):
            home.setProperty('Portrait.Title', title)   # the heading of the poster grid
            xbmc.executebuiltin('ActivateWindow(Videos,"%s",return)' % path)

        def open_kind(self, genre, mine):
            """The poster grid the app has, on a list of our own: only shows that are sure enough. A copy of the last three hours is taken as it is. `mine`: this wish; another
            press, Back or leaving the page puts something else in `opening`, and then nothing opens."""
            url = lists.KIND_LIST % genre
            key = key_of(url)
            path, now = os.path.join(xbmcvfs.translatePath(LISTINGS), key + '.json'), time.time()
            over = lambda: self.gone or self.opening is not mine

            def keep(shows, when):
                os.makedirs(os.path.dirname(path), exist_ok=True)
                with open(path + '.tmp', 'w', encoding='utf-8') as file:
                    json.dump(lists.grid(shows, url, key, when), file, separators=(',', ':'))
                os.replace(path + '.tmp', path)
            try:
                with open(path, encoding='utf-8') as file:
                    kept = json.load(file).get('time') or 0
            except (OSError, ValueError):
                kept = 0
            show = lambda: self.open(GRID % key, t(dict(lists.KINDS)[genre]))
            try:
                if lists.FRESH <= now - kept < KEPT:            # an older copy is shown at once and asked for again behind it
                    if not over():
                        show()
                        self.stay()
                    try:
                        found = self.lists.kind_soon(genre, lambda: self.gone, lambda shows: None, patience=30)
                        if found and found[0] and found[1]:
                            keep(found[0], time.time())
                    except lists.NoAnswer:
                        pass
                    return
                if not 0 <= now - kept < lists.FRESH:
                    self.setProperty('opening', '1')
                    try:
                        found = self.lists.kind_soon(genre, over, lambda shows: keep(shows, time.time()))
                        if not found:
                            log('kind %d: left after %.1f s' % (genre, time.time() - now))
                            return
                        shows, whole = found
                        if shows:
                            kept = now if whole else now - lists.FRESH      # a part: shown now, asked again the next time
                            keep(shows, kept)
                        log('kind %d: %d shows in %.1f s%s' % (genre, len(shows), time.time() - now, '' if whole else ', the rest is late'))
                    except lists.NoAnswer:
                        log('kind %d: TMDb did not answer' % genre, xbmc.LOGWARNING)
                if over():
                    return
                if now - kept < KEPT:
                    show()
                else:
                    xbmcgui.Dialog().notification(t('No anime found'), t('Check your internet, then try again.'))
            finally:
                if self.opening is mine:
                    self.stay()

    page = Page(INSIDE if inside else OWN, HERE, 'Default', '1080i')
    page.doModal()
    page.gone = True
    if home.getProperty(TOKEN) == getattr(page, 'token', ''):
        home.clearProperty(TOKEN)
    del page


if __name__ == '__main__':
    run()
