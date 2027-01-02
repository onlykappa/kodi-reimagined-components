"""What the person watched, began and stopped, for the rows that are made from it (row_makers.py): this app's own record, Kodi's Library, Simkl's list and Trakt's history. Reading only.

How often: this device's files at every renewal. Simkl: one small question ("did anything change?", /sync/activities) per renewal and never twice within ASK_AGAIN; only when it says yes the
changes since last time, and the whole list only the first time or after titles were taken off it. That is 20 of the 500 questions a day a free account has. Trakt: through TMDb Helper, which
has its own copy and its own limits. Names and numbers stay in this profile's folder and never go into the log. No Kodi in here. Python 3.8."""
import calendar
import os
import time

import row_lists

LIBRARY = 'simkl-library.json'
SEEN = 'last-episodes.json'
ASK_AGAIN = 30 * 60
HALF = 60 * 86400        # a title counts half as much for every two months since it was watched
LEAST = 0.15             # but old favourites still count
BEGUN = 0.5              # a title left before its middle says nothing good: it is no tip any more, and no tips are made from it
FINISHED = 0.92          # = ios_continue.FINISHED
SEEDS = 8                # titles asked about, for films and for shows


def epoch(text):
    try:
        return calendar.timegm(time.strptime(str(text)[:19], '%Y-%m-%dT%H:%M:%S'))
    except ValueError:
        return 0


class History(object):
    """watched: {(kind, number): when}. out: titles that are no tip any more (watched, begun, stopped). seeds: what tips are made from. last: {show: (season, episode)}."""
    def __init__(self):
        self.watched, self.out, self.liked, self.simkl, self.last, self.names = {}, set(), {}, {}, {}, {}

    def saw(self, kind, number, when, liked=1.0, name='', simkl=None):
        if not str(number or '').isdigit():
            return
        key = (kind, str(number))
        self.out.add(key)
        self.watched[key] = max(float(when or 0), self.watched.get(key, 0))
        self.liked[key] = liked if liked != 1.0 else self.liked.get(key, 1.0)
        if name:
            self.names[key] = name
        if simkl:
            self.simkl[key] = simkl

    def stopped(self, kind, number):
        if str(number or '').isdigit():
            self.out.add((kind, str(number)))
            self.liked[(kind, str(number))] = 0.0

    def at_episode(self, number, season, episode):
        place = (int(season), int(episode))
        self.last[str(number)] = max(place, self.last.get(str(number), place))

    def seeds(self, kind, now, most=SEEDS):
        """[(number, weight)], what counts most first: watched lately and liked. A title rated low or stopped is none."""
        rows = []
        for key, when in self.watched.items():
            weight = max(LEAST, 0.5 ** (max(0, now - when) / HALF)) * self.liked.get(key, 1.0)
            if key[0] == kind and weight > 0:
                rows.append((key[1], weight, when))
        rows.sort(key=lambda r: (-r[1], -r[2], r[0]))
        return [(number, weight) for number, weight, _ in rows[:most]]

    def signature(self):
        """Changes when something was watched or stopped."""
        return '%d.%d' % (len(self.out), int(max(self.watched.values() or [0])))


# ---- this device ---------------------------------------------------------------------------------------------

def here(profile, history):
    data = row_lists.read_json(os.path.join(str(profile), row_lists.WATCH, 'continue.json'), {})
    for key, when in (data.get('done') or {}).items():
        part = str(key).split(':')
        if part[0] == 'movie' and len(part) > 1:
            history.saw('movie', part[1], when)
    for key, when in (data.get('show_done') or {}).items():
        if str(key).startswith('tmdb:'):
            history.saw('tv', key[5:], when)
    hidden = data.get('hidden') or {}
    for key, entry in (data.get('items') or {}).items():
        kind, number, place = 'movie' if entry.get('kind') == 'movie' else 'tv', str(entry.get('tmdb_id') or ''), float(entry.get('position') or 0)
        if number.isdigit():
            history.names[(kind, number)] = entry.get('tvshowtitle') or entry.get('title') or ''
            if place > 0 and place >= BEGUN * float(entry.get('total') or 1e9) and key not in hidden:
                history.saw(kind, number, entry.get('played'), 0.6 if kind == 'movie' and (kind, number) not in history.watched else 1.0)
            elif place > 0:
                history.out.add((kind, number))
    for key, when in hidden.items():      # Remove from Continue Watching: not wanted now, unless it was played again since
        part = str(key).split(':')
        entry = (data.get('items') or {}).get(key) or {}
        if len(part) > 1 and part[0] in ('movie', 'episode') and float(entry.get('played') or 0) <= float(when or 0):
            kind = 'movie' if part[0] == 'movie' else 'tv'
            if (kind, part[1]) not in history.watched:
                history.stopped(kind, part[1])
    for number, place in row_lists.read_json(os.path.join(str(profile), row_lists.FOLDER, SEEN), {}).items():
        history.at_episode(number, *place)


def note_episode(profile):
    """Which episode was just finished: Continue Watching keeps only the last title that stopped, so the worker looks every time. True when it is new."""
    last = row_lists.read_json(os.path.join(str(profile), row_lists.WATCH, 'continue.json'), {}).get('just_stopped') or {}
    number, total = str(last.get('tmdb_id') or ''), float(last.get('total') or 0)
    if last.get('kind') != 'episode' or not number.isdigit() or not total or float(last.get('position') or 0) < FINISHED * total:
        return False
    where = os.path.join(str(profile), row_lists.FOLDER, SEEN)
    kept = row_lists.read_json(where, {})
    try:
        place = [int(last['season']), int(last['episode'])]
    except (KeyError, TypeError, ValueError):
        return False
    if kept.get(number, [0, 0]) >= place:
        return False
    row_lists.write_json(where, dict(kept, **{number: place}))
    return True


def library(rpc, history):
    """Films and shows of Kodi's own Library that were watched. rpc(method, params) -> the result."""
    seen = {'field': 'playcount', 'operator': 'greaterthan', 'value': '0'}
    for method, group, kind, rule in (('VideoLibrary.GetMovies', 'movies', 'movie', seen), ('VideoLibrary.GetTVShows', 'tvshows', 'tv', None)):
        wanted = {'properties': ['uniqueid', 'lastplayed'] + (['watchedepisodes'] if kind == 'tv' else [])}
        if rule:
            wanted['filter'] = rule
        for row in rpc(method, wanted).get(group) or []:
            if kind == 'movie' or row.get('watchedepisodes'):
                history.saw(kind, (row.get('uniqueid') or {}).get('tmdb'), epoch(str(row.get('lastplayed') or '').replace(' ', 'T')), name=row.get('label') or '')


# ---- Simkl -----------------------------------------------------------------------------------------------------

def _simkl_titles(data, now):
    """An answer of /sync/all-items -> {'movie:603': {...}}. A film Simkl keeps as anime is left out: its TMDb number can be the show's (simkl_api.watched)."""
    out = {}
    for group, kind, block in (('movies', 'movie', 'movie'), ('shows', 'tv', 'show'), ('anime', 'tv', 'show')):
        for row in (data or {}).get(group) or []:
            title = row.get(block) or {}
            ids = title.get('ids') or {}
            if str(ids.get('tmdb') or '').isdigit() and row.get('anime_type') != 'movie':
                out['%s:%s' % (kind, ids['tmdb'])] = {'status': row.get('status') or '', 'rated': row.get('user_rating') or 0, 'at': epoch(row.get('last_watched_at')), 'name': title.get('title') or '',
                                                      'added': epoch(row.get('added_to_watchlist_at')), 'simkl': ids.get('simkl'), 'last': row.get('last_watched') or '', 'group': group}
    return out


def simkl_library(profile, api, now):
    """The person's list at Simkl, kept here and brought up to date. Raises simkl_api.Problem; the list that is kept stays as it was."""
    where = os.path.join(str(profile), row_lists.FOLDER, LIBRARY)
    state = os.path.join(str(profile), row_lists.STATE)
    kept = row_lists.read_json(where, {})
    if kept and not api.is_mine(state, kept.get('whose')):
        kept = {}      # somebody else's
    if kept and 0 <= now - float(kept.get('asked') or 0) < ASK_AGAIN:
        return kept['titles']
    news = api._call(state, 'GET', '/sync/activities') or {}
    removed = [(news.get(group) or {}).get('removed_from_list') for group in ('tv_shows', 'anime', 'movies')]
    titles = kept.get('titles') or {}
    if not kept or removed != kept.get('removed'):
        titles = _simkl_titles(api._call(state, 'GET', '/sync/all-items'), now)
    elif news.get('all') != kept.get('all'):
        titles = dict(titles, **_simkl_titles(api._call(state, 'GET', '/sync/all-items', params=[('date_from', kept['all'])]), now))
    row_lists.write_json(where, {'whose': api.whose(state), 'asked': now, 'all': news.get('all'), 'removed': removed, 'titles': titles})
    return titles


def simkl_kept(profile, api):
    """The same list without asking, for when Simkl does not answer."""
    kept = row_lists.read_json(os.path.join(str(profile), row_lists.FOLDER, LIBRARY), {})
    return kept.get('titles') or {} if kept and api.is_mine(os.path.join(str(profile), row_lists.STATE), kept.get('whose')) else {}


def add_simkl(titles, history):
    for slot, row in titles.items():
        kind, number = slot.split(':')
        rated = float(row.get('rated') or 0)
        if row['status'] == 'plantowatch':
            history.out.add((kind, number))      # on the person's own list already: no tip (Trakt leaves those out too)
        if row['status'] == 'dropped':
            history.stopped(kind, number)
        elif row['status'] in ('completed', 'watching', 'hold') and (row.get('at') or row['status'] == 'completed'):
            history.saw(kind, number, row.get('at'), 0.0 if 0 < rated <= 5 else 1.5 if rated >= 9 else 1.1 if rated >= 7 else 0.0 if row['status'] == 'hold' else 1.0, row.get('name'), row.get('simkl'))
        place = str(row.get('last') or '')
        if row.get('group') == 'shows' and place[:1] == 'S' and 'E' in place:      # an anime is numbered Simkl's own way: not TMDb's place
            season, _, episode = place[1:].partition('E')
            if season.isdigit() and episode.isdigit():
                history.at_episode(number, season, episode)


# ---- Trakt -----------------------------------------------------------------------------------------------------

def was_watched(item):
    """TMDb Helper marks what the person saw at Trakt on every title it lists."""
    return bool(int((item.get('info') or {}).get('playcount') or 0)) or str((item.get('props') or {}).get('watchedepisodes') or '0') not in ('', '0')


def add_trakt(watched, stopped, now, history):
    """`watched`: Trakt's history, the newest first. Its days are not given in a list, so the place in the list stands for them (a week each)."""
    for n, item in enumerate(watched):
        key = row_lists.key_of(item)
        if key:
            history.saw(key[0], key[1], now - n * 7 * 86400, name=item.get('label') or '')
    for item in stopped:
        key = row_lists.key_of(item)
        if key:
            history.stopped(*key)
