# -*- coding: utf-8 -*-
"""The anime page's lists (Kodi Reimagined 1.7, board anime-01): from TMDb, saved on the device, so the page opens with the last ones at once.

Every show on it has gone through anime_sure.verdict first: a show whose episodes cannot be told apart for certain is left out, in every row and in the kinds.
The answer for a show is kept (`known`) until its seasons change, so a later look costs one short question for each show. 610 answers come with the app
(anime_known.json, written by scripts/anime_numbers.py).

No Kodi in here: start/anime.py draws the page and gives the folder and the key. Compatible with Python 3.8."""
import concurrent.futures
import datetime
import json
import os
import re
import threading
import time
import urllib.parse

import anime_match
import anime_sure

TMDB = 'https://api.themoviedb.org/3'
SHOW_PAGE = 'plugin://plugin.video.themoviedb.helper/?info=seasons&tmdb_type=tv&tmdb_id=%s'
KIND_LIST = 'plugin://plugin.video.themoviedb.helper/?info=discover&tmdb_type=tv&with_id=True&with_genres=16,%d&with_original_language=ja'     # names a kind's saved copy
PICTURES = 'https://image.tmdb.org/t/p/'
FORMAT = 1
FRESH = 3 * 3600            # as the Home rows (ios_cache.MAX_AGE): older lists are shown, and asked for again behind them
LATELY = 7 * 86400          # the kinds take a show from TMDb's list without asking for it when its answer is not older
NO = 'no'                   # the kept answer for what somebody watches and is no anime
RECHECK = 30 * 86400        # a show's numbering is looked at again after this, also when its seasons look the same
ASKING = 8                  # questions at a time
PATIENCE = 1.5              # seconds the first page of a kind waits for the others
ROW = 20
PAGE = ('new', 'trending', 'popular', 'season')      # the rows as they stand on the page
HEROES = 5                  # the big picture is one of so many, another every day
NEW_DAYS = 7
TRENDING = 30               # of the most watched ones this many are looked at, for a row of 20
ENOUGH = 6                  # fewer of them make no row: TMDb's popular ones stand there
JAPANESE = {'with_genres': '16', 'with_original_language': 'ja', 'without_genres': '10762', 'include_adult': 'false', 'sort_by': 'popularity.desc'}
KINDS = ((10759, 'Action & Adventure'), (35, 'Comedy'), (18, 'Drama'), (10765, 'Sci-Fi & Fantasy'), (9648, 'Mystery'), (10751, 'Family'))
LATIN = re.compile(u'[A-Za-z\u00c0-\u024f]')


class NoAnswer(Exception):
    """TMDb could not be reached."""


def season_days(today):
    """The first and the last day of the season a day is in: January, April, July and October start one."""
    first = datetime.date(today.year, 3 * ((today.month - 1) // 3) + 1, 1)
    after = datetime.date(first.year + first.month // 10, (first.month + 2) % 12 + 1, 1)
    return first, after - datetime.timedelta(days=1)


def questions(today):
    """{row: what TMDb is asked}."""
    first, last = season_days(today)
    return {'new': dict(JAPANESE, **{'air_date.gte': str(today - datetime.timedelta(days=NEW_DAYS - 1)), 'air_date.lte': str(today)}),
            'popular': dict(JAPANESE, **{'air_date.gte': '%d-01-01' % (today.year - 3), 'vote_count.gte': '200'}),
            'season': dict(JAPANESE, **{'air_date.gte': str(first), 'air_date.lte': str(last)})}


def is_anime(details):
    """A Japanese animation, and none for adults only: Simkl's most watched and somebody's Continue Watching can hold one ("Overflow", 2027-01-01)."""
    return not details.get('adult') and details.get('original_language') == 'ja' and any(genre.get('id') == 16 for genre in details.get('genres') or ())


def name_of(details):
    """The show's name in letters the app has: TMDb gives the Japanese name where it has no English one, and then often a Latin one among the further names."""
    name = details.get('name') or details.get('original_name') or ''
    if LATIN.search(name):
        return name
    others = (details.get('alternative_titles') or {}).get('results') or ()
    for country in ('US', 'GB', 'JP'):
        for other in others:
            if other.get('iso_3166_1') == country and LATIN.search(other.get('title') or ''):
                return other['title']
    return name


def show_of(details):
    """What the page and the kinds need of a show."""
    last = details.get('last_episode_to_air') or {}
    return {'id': details['id'], 'name': name_of(details), 'plot': details.get('overview') or '', 'year': (details.get('first_air_date') or '')[:4],
            'genres': [genre['name'] for genre in details.get('genres') or () if genre.get('name')],
            'kinds': details.get('genre_ids') or [genre['id'] for genre in details.get('genres') or () if genre.get('id')], 'poster': details.get('poster_path') or '',
            'picture': details.get('backdrop_path') or '', 'seasons': len(anime_sure.regular(details)), 'popularity': details.get('popularity') or 0,
            'day': last.get('air_date') or '', 'season': last.get('season_number') or 0, 'episode': last.get('episode_number') or 0, 'still': last.get('still_path') or ''}


def same_seasons(kept, sizes):
    """The seasons are those the answer was given for; only the last one may have grown."""
    return len(kept) == len(sizes) and kept[:-1] == sizes[:-1] and kept[-1:] <= sizes[-1:]


class Lists:
    """`ask(path, query)` gives TMDb's answer or raises; `folder` keeps what was found."""

    def __init__(self, ask, folder, shipped=None, now=time.time, today=None):
        self.ask, self.folder, self.now = ask, folder, now
        self.today = today or (lambda: datetime.date.fromtimestamp(self.now()))
        self.table = anime_match.load()
        self.known = dict(shipped or {})
        self.known.update(self._load('anime_known.json').get('known') or {})
        self.shows, self.seen = {}, {}

    # --- files
    def _load(self, name):
        try:
            with open(os.path.join(self.folder, name), encoding='utf-8') as file:
                data = json.load(file)
            return data if isinstance(data, dict) and data.get('format') == FORMAT else {}
        except (OSError, ValueError):
            return {}

    def _save(self, name, data):
        """Whole or not at all: a half-written list would empty the page at the next start."""
        os.makedirs(self.folder, exist_ok=True)
        path = os.path.join(self.folder, name)
        with open(path + '.new', 'w', encoding='utf-8') as file:
            json.dump(dict(data, format=FORMAT), file, ensure_ascii=False, separators=(',', ':'))
        os.replace(path + '.new', path)

    def saved(self, language=''):
        """(the last lists or None, they are fresh). Lists in another language are not shown."""
        data = self._load('anime_page.json')
        rows = data.get('rows')
        if data.get('language') != language or not isinstance(rows, dict) or not rows.get('popular'):
            return None, False
        return data, 0 <= self.now() - data.get('time', 0) < FRESH and data.get('day') == str(self.today())

    # --- TMDb
    def _each(self, work, things):
        """work(thing) for all of them, a few at a time, in their order. One that fails is None; nothing answered at all is NoAnswer."""
        things = list(things)

        def one(thing):
            try:
                return work(thing)
            except Exception:
                return None
        with concurrent.futures.ThreadPoolExecutor(ASKING) as pool:
            out = list(pool.map(one, things))
        if things and all(answer is None for answer in out):
            raise NoAnswer()
        return out

    def found(self, query, pages=2, first=1):
        """The ids TMDb lists for a question, in its order."""
        answers = self._each(lambda page: self.ask('/discover/tv', dict(query, page=str(page))), range(first, first + pages))
        ids = []
        for answer in answers:
            for row in (answer or {}).get('results') or ():
                if row.get('id') and row['id'] not in ids:
                    ids.append(row['id'])
                    self.seen[str(row['id'])] = row
        return ids

    def sure(self, details):
        """True when the show's episodes can be told apart (anime_sure.verdict), from the kept answer while its seasons are the same."""
        ident, sizes = str(details['id']), [size for _, size in anime_sure.regular(details)]
        kept = self.known.get(ident)
        rows = self.table.get(ident)
        if kept and kept['w'] != NO and self.now() - kept['t'] < RECHECK and bool(rows) == (kept['w'] == 'table' or bool(kept.get('r'))) and same_seasons(kept['s'], sizes):
            return kept['w'] != 'off'
        from source_match import runs_on
        listed = [number for number, _ in anime_sure.regular(details)]
        seasons = {}
        for number in listed:
            answer = self.ask('/tv/%s/season/%d' % (ident, number), {})
            seasons[number] = [(row['episode_number'], row.get('air_date')) for row in answer.get('episodes') or ()]
        word, _ = anime_sure.verdict(details, seasons, rows, runs_on(details, dict(anime_sure.regular(details))))
        self.known[ident] = {'w': word, 's': sizes, 't': int(self.now())}
        if rows:
            self.known[ident]['r'] = 1
        return word != 'off'

    def show(self, ident):
        """The show, or False when it is no anime or not sure enough. Raises when TMDb does not answer."""
        ident = str(ident)
        if ident not in self.shows:
            details = self.ask('/tv/' + ident, {'append_to_response': 'alternative_titles'})
            if not is_anime(details):
                self.known[ident] = {'w': NO, 's': [], 't': int(self.now())}
            self.shows[ident] = show_of(details) if is_anime(details) and self.sure(details) else False
        return self.shows[ident]

    def listed(self, ids):
        return [show for show in self._each(self.show, ids) if show and show['name'] and show['poster']]

    # --- the page
    def refresh(self, language='', trending=(), step=None):
        """Ask for the rows again and keep them. NoAnswer leaves the kept ones as they are. `trending`: the TMDb ids of what people watch most this week, the first one
        first (row_lists' anime_trending, from Simkl). `step({'hero', 'rows'})` is told what there is each time something has come: the big picture, then row by row."""
        self.shows = {}
        today = self.today()
        asked = questions(today)
        ids = dict(zip(asked, self._each(self.found, asked.values())))
        if not ids.get('popular'):
            raise NoAnswer()
        ids['trending'] = [int(ident) for ident in trending if str(ident).isdigit()][:TRENDING]
        since = str(today - datetime.timedelta(days=NEW_DAYS - 1))
        rows, known = {}, {}

        best = (ids.get('season') or [])[:2 * HEROES] if step else []
        order = list(dict.fromkeys(ident for row in [best] + [ids.get(name) or [] for name in PAGE] for ident in row))

        def one(ident):
            try:
                return self.show(ident)
            except Exception:
                return None
        with concurrent.futures.ThreadPoolExecutor(ASKING) as pool:     # one line for all rows, in the page's order: no row waits for the last show of the row before it
            shows = {ident: pool.submit(one, ident) for ident in order}

            def some(idents):
                return [show for show in (shows[ident].result() for ident in idents or ()) if show and show['name'] and show['poster']]
            if best:
                ready = self.ready({'season': some(best), 'popular': []})
                if len(ready) == HEROES:                                # the same one the whole page will have
                    known = {'hero': self.hero({'season': ready, 'popular': []}, today)}
                    step(dict(known, rows={}))
            for name in PAGE:
                found = some(ids.get(name))
                if name == 'new':
                    found = [show for show in found if since <= show['day'] <= str(today) and (show['still'] or show['picture'])]
                    found = sorted(sorted(found, key=lambda show: -show['popularity']), key=lambda show: show['day'], reverse=True)
                rows[name] = found[:ROW]
                if step:
                    step(dict(known, rows=dict(rows)))
        data = {'time': self.now(), 'day': str(today), 'language': language, 'rows': rows}
        if not data['rows']['popular']:
            raise NoAnswer()
        data['hero'] = self.hero(data['rows'], today)
        data['faces'] = self.faces(data['rows'])
        self._save('anime_page.json', data)
        self._save('anime_known.json', {'known': dict(self.known)})
        return data

    def kind_page(self, genre, page):
        """One of TMDb's pages for a kind; None when it did not answer."""
        try:
            ids = self.found(dict(JAPANESE, **{'with_genres': '16,%d' % genre, 'vote_count.gte': '20'}), 1, page)
            return [show for show in self._each(self.brief, ids) if show and show['name'] and show['poster']]
        except Exception:
            return None

    def kind_soon(self, genre, stop, done, pages=3, patience=PATIENCE):
        """A kind for somebody who waits: (shows, whether they are all). The pages are asked side by side; the first that comes is shown, with those that come within
        `patience` seconds after it. None when `stop()` says nobody waits any more. `done(shows)` gets the whole kind if it was not all there yet."""
        parts, lock, late = {}, threading.Condition(), []

        def joined():
            out = []
            for page in sorted(parts):
                out += [show for show in parts[page] or () if show['id'] not in [other['id'] for other in out]]
            return out

        def one(page):
            shows = self.kind_page(genre, page)
            with lock:
                parts[page] = shows
                lock.notify_all()
                last = bool(late) and len(parts) == pages and None not in parts.values()
            if last:
                done(joined())

        for page in range(1, pages + 1):
            threading.Thread(target=one, args=(page,), daemon=True).start()
        first = None
        with lock:
            while len(parts) < pages and not stop():
                if first is None and any(parts.values()):
                    first = time.monotonic()
                if first is not None and time.monotonic() - first >= patience:
                    break
                lock.wait(0.1)
            if stop():
                return None
            shows, whole = joined(), len(parts) == pages and None not in parts.values()
            if len(parts) < pages:
                late.append(True)
        if not shows and not whole:
            raise NoAnswer()
        self._save('anime_known.json', {'known': dict(self.known)})
        return shows, whole

    def faces(self, rows):
        """{kind: picture} for the kinds none of the shows on the page has: its best known show that may be listed."""
        here, out = set(genre for row in rows.values() for show in row if show['picture'] for genre in show['kinds']), {}
        for genre, _ in KINDS:
            if genre not in here:
                try:
                    shows = self.kind(genre, 1)
                except NoAnswer:
                    continue
                out[str(genre)] = next((show['picture'] for show in shows if show['picture']), '')
        return out

    @staticmethod
    def ready(rows):
        return [show for show in rows['season'] + rows['popular'] if show['picture'] and show['plot']][:HEROES]

    def hero(self, rows, today):
        """The big picture: another of the five best known shows of the season every day."""
        ready = self.ready(rows)
        return ready[today.toordinal() % len(ready)] if ready else None

    def brief(self, ident):
        """A show for the kinds: as TMDb's list gave it when its numbering was looked at lately, else asked for."""
        kept, row = self.known.get(str(ident)), self.seen.get(str(ident)) or {}
        if str(ident) in self.shows or not kept or self.now() - kept['t'] > LATELY or not LATIN.search(row.get('name') or ''):
            return self.show(ident)
        return show_of(row) if kept['w'] not in (NO, 'off') else False

    def kind(self, genre, pages=3):
        """The shows of one kind, best known first."""
        query = dict(JAPANESE, **{'with_genres': '16,%d' % genre, 'vote_count.gte': '20'})
        shows = [show for show in self._each(self.brief, self.found(query, pages)) if show and show['name'] and show['poster']]
        self._save('anime_known.json', {'known': dict(self.known)})
        return shows

    def belongs(self, thing):
        """Whether what somebody is watching is anime: ('tv' or 'movie', id). A show must be sure enough, as everywhere on the page; a film has no episodes to mix up."""
        kind, ident = thing[0], str(thing[1])
        kept = self.known.get(ident if kind == 'tv' else 'm' + ident)
        if kept and self.now() - kept['t'] < RECHECK:
            return kept['w'] not in (NO, 'off')
        if kind == 'tv':
            return bool(self.show(ident))
        found = is_anime(self.ask('/movie/' + ident, {}))
        self.known['m' + ident] = {'w': 'film' if found else NO, 's': [], 't': int(self.now())}
        return found

    def watching(self, things):
        """Those of them that belong on the page. Without an answer one is left out until the next look."""
        before, things = len(self.known), list(things)
        try:
            out = [thing for thing, yes in zip(things, self._each(self.belongs, things)) if yes]
        except NoAnswer:
            return []
        if len(self.known) != before:
            self._save('anime_known.json', {'known': dict(self.known)})
        return out


def grid(shows, url, key, now):
    """A kind's shows as the saved copy the poster grid reads (ios_cache.parse in the watch add-on)."""
    items = [{'label': show['name'], 'path': SHOW_PAGE % show['id'], 'folder': True, 'ids': {'tmdb': str(show['id'])},
              'info': dict({'mediatype': 'tvshow', 'title': show['name'], 'tvshowtitle': show['name'], 'plot': show['plot']}, **({'year': int(show['year'])} if show['year'].isdigit() else {})),
              'art': {name: value for name, value in (('poster', picture(show['poster'], 'w780')), ('fanart', picture(show['picture'], 'original')),
                                                      ('landscape', picture(show['picture'], 'w780'))) if value},
              'props': {'tmdb_id': str(show['id']), 'tmdb_type': 'tv'}} for show in shows]
    return {'format': 1, 'key': key, 'url': url, 'time': now, 'items': items}


def asker(read, key, language=''):
    """ask(path, query) for Lists; `read(url)` gives the text."""
    def ask(path, query):
        words = dict(query, api_key=key, language=language or 'en-US')
        data = json.loads(read('%s%s?%s' % (TMDB, path, urllib.parse.urlencode(words))))
        if language and 'overview' in data and not data['overview']:            # no story in this language: the English one
            data['overview'] = json.loads(read('%s%s?%s' % (TMDB, path, urllib.parse.urlencode({'api_key': key, 'language': 'en-US'})))).get('overview') or ''
        return data
    return ask


def picture(path, size):
    return PICTURES + size + path if path else ''


def day_word(day, today):
    """'Today', 'Yesterday' or the day of the week, in English (start/anime.py translates it)."""
    when = anime_sure.day(day)
    if not when:
        return ''
    ago = (today - when).days
    return {0: 'Today', 1: 'Yesterday'}.get(ago) or when.strftime('%A')
