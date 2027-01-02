"""TMDb for the person's rows: lists, one title's words and pictures, and an item in the shape of ios_cache's copies.

How often: a list is asked when its row is renewed (row_worker.EVERY); a title's own page once in DAYS days, however many rows it is in. Six at a time; TMDb names about 40 a second as its
limit, and a row made the first time is about 60. Nothing about the person is sent: only TMDb's numbers. No Kodi in here but the language (reimagined_words). Python 3.8."""
import concurrent.futures
import datetime
import json
import os
import time
import urllib.parse

import row_lists

TMDB = 'https://api.themoviedb.org/3'
IMAGE = 'https://image.tmdb.org/t/p/'
HELPER = 'plugin://plugin.video.themoviedb.helper/?info='
SECONDS = 10
AT_ONCE = 6
DAYS = 14
TITLES = 800


class Client(object):
    """ask(path, **query) -> TMDb's answer. `get(url)` returns the text."""
    def __init__(self, profile, key, get=None, clock=time.time):
        self.profile, self.key, self.get, self.clock, self.asked = str(profile), key, get or self._get, clock, 0
        self.stop = lambda: False      # True: Kodi closes or a film goes first, nothing more is asked
        self.where = os.path.join(self.profile, row_lists.FOLDER, 'titles.json')

    @staticmethod
    def _get(url):
        import web_name
        with web_name.urlopen(url, timeout=SECONDS) as answer:
            return answer.read().decode('utf-8')

    def ask(self, path, **query):
        import reimagined_words
        if not self.key:
            raise LookupError('no TMDb key')
        if self.stop():
            raise LookupError('not now')
        self.asked += 1
        return reimagined_words.tmdb(self.get, '%s%s?%s' % (TMDB, path, urllib.parse.urlencode(sorted(dict(query, api_key=self.key).items()))))

    def many(self, calls):
        """[(path, query)] -> the answers in the same order; None for one that failed. When all failed the last error is raised: no network is not "nothing found".
        After two rounds without one answer the rest is not asked: with no network each would wait its SECONDS."""
        if not calls:
            return []
        errors, came = [], []

        def one(call):
            try:
                if len(errors) >= 2 * AT_ONCE and not came:
                    raise errors[-1]
                answer = self.ask(call[0], **call[1])
                came.append(1)
                return answer
            except Exception as error:      # noqa: BLE001 - counted below
                errors.append(error)
                return None
        with concurrent.futures.ThreadPoolExecutor(AT_ONCE) as pool:
            out = list(pool.map(one, calls))
        if len(errors) == len(calls):
            raise errors[-1]
        return out

    def titles(self, wanted):
        """[(kind, number)] -> {(kind, number): item}. A title TMDb does not give is not in it."""
        import reimagined_words
        language = reimagined_words.tmdb_language()
        kept, now = row_lists.read_json(self.where, {}), self.clock()
        slot = lambda key: '%s:%s:%s' % (key[0], key[1], language)
        fresh = lambda key: now - float((kept.get(slot(key)) or {}).get('at') or 0) < DAYS * 86400
        wanted = list(dict.fromkeys(wanted))
        missing = [key for key in wanted if not fresh(key)]
        try:
            answers = self.many([('/%s/%s' % key, {'append_to_response': 'images', 'include_image_language': (language[:2] + ',' if language else '') + 'en,null'}) for key in missing])
        except Exception:
            if not any(slot(key) in kept for key in wanted):
                raise
            answers = []      # an old page of a title is better than no row
        for key, data in zip(missing, answers):
            if data and data.get('id'):
                kept[slot(key)] = {'at': now, 'item': item(key[0], data, language[:2])}
        if any(answers):
            row_lists.write_json(self.where, dict(sorted(kept.items(), key=lambda kv: -float(kv[1].get('at') or 0))[:TITLES]))
        return {key: json.loads(json.dumps(kept[slot(key)]['item'])) for key in wanted if slot(key) in kept}


def day_of(data):
    return str(data.get('release_date') or data.get('first_air_date') or '')


def is_out(data, today=None):
    """Out by today. A title without a date is not (TMDb's unnamed projects)."""
    day = day_of(data)
    return bool(day) and day <= (today or datetime.date.today()).isoformat()


def good(data, votes=50, least=6.0):
    """Enough people rated it, and well enough, to be put to somebody as a tip."""
    return not data.get('adult') and int(data.get('vote_count') or 0) >= votes and float(data.get('vote_average') or 0) >= least


def is_anime(data):
    genres = list(data.get('genre_ids') or []) + [g.get('id') for g in data.get('genres') or []]
    return 16 in genres and data.get('original_language') == 'ja'


def _best(pictures, language, plain=False):
    """The picture in the person's language, else English, then the best liked. plain: one without words on it."""
    order = (None,) if plain else (language or 'en', 'en')
    rows = [p for p in pictures or [] if p.get('file_path') and p.get('iso_639_1') in order]
    rows.sort(key=lambda p: (order.index(p.get('iso_639_1')), -float(p.get('vote_average') or 0)))
    return rows[0]['file_path'] if rows else ''


def item(kind, data, language=''):
    """One title as TMDb Helper's rows have it (the same link, the same long-press lines)."""
    film, number = kind == 'movie', str(data['id'])
    name, day = str(data.get('title' if film else 'name') or ''), day_of(data)
    images = data.get('images') or {}
    runs = data.get('runtime') if film else (data.get('episode_run_time') or [0])[0]
    info = {'mediatype': 'movie' if film else 'tvshow', 'title': name, 'year': int(day[:4]) if day[:4].isdigit() else 0, 'genre': [g['name'] for g in data.get('genres') or [] if g.get('name')],
            'plot': data.get('overview') or '', 'premiered': day, 'duration': int(runs or 0) * 60, 'tagline': data.get('tagline') or '', 'playcount': 0,
            'originaltitle': data.get('original_title' if film else 'original_name') or '', 'rating': float(data.get('vote_average') or 0), 'votes': str(data.get('vote_count') or 0),
            'studio': [s['name'] for s in data.get('production_companies' if film else 'networks') or [] if s.get('name')]}
    if not film:
        info['tvshowtitle'] = name
    art = {'poster': ('w780', data.get('poster_path')), 'fanart': ('w1280', data.get('backdrop_path')), 'landscape': ('w1280', _best(images.get('backdrops'), language)),
           'clearlogo': ('original', _best(images.get('logos'), language))}
    what = 'play' if film else 'seasons'
    address = '%s%s&tmdb_type=%s&tmdb_id=%s' % (HELPER, what, kind, number)
    props = {'tmdb_id': number, 'tmdb_type': kind, 'item.info': what, 'item.tmdb_id': number, 'item.tmdb_type': kind, 'dbtype': info['mediatype'],
             'original_language': str(data.get('original_language') or '')}
    if film:
        props['isplayable'] = 'true'
    if is_anime(data):
        props['anime'] = 'true'
    menu = [['$ADDON[plugin.video.themoviedb.helper 32322]', 'RunPlugin(%s&ignore_default=true)' % address]] if film else []
    menu.append(['$ADDON[plugin.video.themoviedb.helper 32476]', 'Runscript(plugin.video.themoviedb.helper,set_chosenplayer=%s,tmdb_type=%s,tmdb_id=%s)' % (name, kind, number)])
    return {'label': name, 'path': address, 'folder': not film, 'info': {k: v for k, v in info.items() if v or k == 'playcount'},
            'art': {k: IMAGE + size + file for k, (size, file) in art.items() if file}, 'ids': {'tmdb': number}, 'props': props, 'menu': menu}


def episode_item(show, number, episode, more=0):
    """The card of a new episode: the show's pictures, the episode's place; it plays as the bell's Watch does. `show` is the show's item, `episode` anticipated.released's row."""
    season, count = int(episode['season']), int(episode['episode'])
    name = show['info']['title']
    art = dict(show.get('art') or {})
    for picture in ('poster', 'fanart', 'landscape', 'clearlogo'):
        if art.get(picture):
            art['tvshow.' + picture] = art[picture]
    props = {'tvshow.tmdb_id': number, 'dbtype': 'episode', 'isplayable': 'true', 'KodiIOS.ShowPath': show['path'], 'subtitle': 'S%d, E%d' % (season, count), 'new_episodes': str(more + 1)}
    if (show.get('props') or {}).get('anime'):
        props['anime'] = 'true'
    return {'label': name, 'path': '%splay&tmdb_type=tv&tmdb_id=%s&season=%d&episode=%d' % (HELPER, number, season, count), 'folder': False, 'art': art, 'props': props,
            'info': {k: v for k, v in {'mediatype': 'episode', 'title': episode.get('name') or name, 'tvshowtitle': name, 'season': season, 'episode': count, 'premiered': episode['date'],
                                       'duration': int(episode.get('runtime') or 0) * 60, 'plot': show['info'].get('plot'), 'genre': show['info'].get('genre')}.items() if v}}
