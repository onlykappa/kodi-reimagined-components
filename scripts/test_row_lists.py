"""The rows that know the person (1.7, section 6): made-up people with made-up films, a made-up TMDb, Trakt and Simkl. Nothing here asks a real site.

python scripts/test_row_lists.py --table    prints, for each person, what every row shows and why."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import datetime
import json
import os
import re
import shutil
import sys
import tempfile
import time
import types
import unittest
import urllib.parse
from pathlib import Path
from unittest import mock
import shared_files

ROOT = Path(__file__).resolve().parents[1]
WATCH = ROOT / 'migration/import-overlays/plugin.video.kodi.ios.watch/resources/lib'
sys.path[:0] = [str(shared_files.LIB), str(WATCH)]
import row_history                                        # noqa: E402
import row_lists                                          # noqa: E402
import row_makers                                         # noqa: E402
import row_tmdb                                           # noqa: E402
import row_worker                                         # noqa: E402
import simkl_api                                          # noqa: E402

sys.modules.setdefault('xbmc', types.SimpleNamespace(getInfoLabel=lambda name: 'English'))      # the language question; without it Python looks for Kodi at every title

NOW = float(int(time.time()))
DAY = 86400
TODAY = datetime.date.today()
MOODS = ('Space', 'Crime', 'Comedy', 'War', 'Horror', 'Anime')      # title N belongs to mood N % 6; every recommendation stays in its mood, so a table shows at once where a tip came from
FILMS = range(100, 340)
SHOWS = range(1000, 1240)


def day(ago):
    return (TODAY - datetime.timedelta(days=ago)).isoformat()


def stamp(ago):
    return time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(NOW - ago * DAY))


def mood(number):
    return MOODS[int(number) % 6]


def name(kind, number):
    return '%s %s %s' % (mood(number), 'film' if kind == 'movie' else 'show', number)


class TMDb(object):
    """Film or show N recommends the next 20 of its own mood. 7 in every 100 are rated badly, 3 are not out yet."""
    def __init__(self):
        self.down, self.calls, self.slow = False, [], 0.0
        self.new = {}      # show -> [(season, episode, days ago)]

    def title(self, kind, n):
        out = {'id': n, 'vote_count': 10 if n % 100 < 4 else 900, 'vote_average': 5.1 if n % 100 in (4, 5, 6) else 7.4, 'original_language': 'ja' if mood(n) == 'Anime' else 'en',
               'genre_ids': [16] if mood(n) == 'Anime' else [18], 'overview': 'About %d.' % n, 'poster_path': '/p%d.jpg' % n, 'backdrop_path': '/b%d.jpg' % n}
        when = day(-20) if n % 100 in (97, 98, 99) else '2015-03-01'
        out.update({'title': name(kind, n), 'release_date': when} if kind == 'movie' else {'name': name(kind, n), 'first_air_date': when})
        return out

    def get(self, url):
        parts = urllib.parse.urlsplit(url)
        path, query = parts.path[2:], dict(urllib.parse.parse_qsl(parts.query))
        self.calls.append(path)
        time.sleep(self.slow)
        if self.down:
            raise OSError('no answer')
        found = re.match(r'/trending/(movie|tv)/week', path)
        if found:
            first = (FILMS if found.group(1) == 'movie' else SHOWS)[0] + 20 * (int(query['page']) - 1)
            return json.dumps({'results': [self.title(found.group(1), n) for n in range(first, first + 20)]})
        found = re.match(r'/(movie|tv)/(\d+)/recommendations', path)
        if found:
            kind, n = found.group(1), int(found.group(2))
            return json.dumps({'results': [self.title(kind, m) for m in range(n + 6 + 120 * (int(query['page']) - 1), n + 6 + 120 * int(query['page']), 6) if m in (FILMS if kind == 'movie' else SHOWS)]})
        found = re.match(r'/tv/(\d+)/season/(\d+)', path)
        if found:
            return json.dumps({'episodes': [{'season_number': s, 'episode_number': e, 'air_date': day(ago), 'name': 'Part %d' % e, 'runtime': 45}
                                            for s, e, ago in self.new.get(int(found.group(1)), []) if s == int(found.group(2))]})
        found = re.match(r'/(movie|tv)/(\d+)', path)
        kind, n = found.group(1), int(found.group(2))
        out = self.title(kind, n)
        out.update(genres=[{'id': 16 if mood(n) == 'Anime' else 18, 'name': mood(n)}], images={'logos': [{'file_path': '/l%d.png' % n, 'iso_639_1': 'en', 'vote_average': 5}], 'backdrops': []})
        if kind == 'tv' and self.new.get(n):
            rows = sorted(self.new[n])
            s, e, ago = [r for r in rows if r[2] >= 0][-1]
            out.update(last_episode_to_air={'season_number': s, 'episode_number': e, 'air_date': day(ago)}, seasons=[{'season_number': s, 'air_date': day(200), 'episode_count': len(rows)}])
        return json.dumps(out)


class Trakt(object):
    """What TMDb Helper's lists answer."""
    def __init__(self):
        self.mark, self.down = '', False
        self.recommended, self.watched, self.dropped, self.watchlist, self.episodes, self.calls = {}, {}, {}, {}, {}, []

    def row(self, kind, n, seen=0):
        out = {'label': name(kind, n), 'path': 'plugin://plugin.video.themoviedb.helper/?info=play&tmdb_type=%s&tmdb_id=%d' % (kind, n), 'folder': kind == 'tv', 'ids': {'tmdb': str(n)},
               'info': {'mediatype': 'movie' if kind == 'movie' else 'tvshow', 'title': name(kind, n), 'year': 2015}, 'props': {'tmdb_id': str(n)}}
        if seen:
            out['info']['playcount'] = seen
        return out

    def listing(self, url):
        self.calls.append(url)
        if self.down:
            raise RuntimeError('Kodi did not answer')
        query = dict(urllib.parse.parse_qsl(url.split('?')[1]))
        kind, page = query['tmdb_type'], int(query.get('page') or 1)
        if query['info'] == 'episodes':
            return [{'label': 'x', 'path': 'x', 'info': {'mediatype': 'episode', 'episode': e, 'playcount': 1}} for e in self.episodes.get((int(query['tmdb_id']), int(query['season'])), ())]
        rows = {'trakt_recommendations': self.recommended, 'trakt_history': self.watched, 'trakt_dropped': self.dropped, 'trakt_watchlist': self.watchlist}[query['info']].get(kind, [])
        out = [self.row(kind, n) for n in rows[20 * (page - 1):20 * page]]
        return out + ([{'label': 'Next page', 'path': 'next', 'folder': True}] if len(rows) > 20 * page else [])


class Simkl(object):
    """Simkl's door (simkl_api.default_request)."""
    def __init__(self):
        self.down, self.refused, self.calls = False, False, []
        self.titles, self.moved, self.removed = [], 1, 1      # titles: (group, number, status, rated, days ago)

    def request(self, method, url, headers=None, body=None):
        parts = urllib.parse.urlsplit(url)
        query = dict(urllib.parse.parse_qsl(parts.query))
        self.calls.append((method, parts.path, 'date_from' in query, 'Authorization' in (headers or {})))
        assert method == 'GET' and query['client_id'], 'only reading'
        if self.down:
            raise OSError('no answer')
        if parts.path.endswith('week_100.json'):
            return 200, {'movies': [{'title': 't', 'ids': {'tmdb': str(n)}} for n in range(300, 330)], 'tv': [{'title': 't', 'ids': {'tmdb': str(n)}} for n in range(1200, 1230)],
                         'anime': [{'title': 't', 'anime_type': kind, 'genres': genres, 'ids': {'tmdb': str(n)}} for n, kind, genres in (
                             (1013, 'tv', []), (1019, 'ona', ['Action']), (1013, 'tv', []), (1025, 'movie', []), (1031, 'tv', ['Hentai']), (1104, 'tv', []), (1097, 'tv', []))]}
        found = re.match(r'/(movies|tv)/(\d+)$', parts.path)
        if found:      # people who watched N also liked N+60, N+66 ...; Simkl's own number is TMDb's + 5000
            n = int(found.group(2)) - 5000
            return 200, {'users_recommendations': [{'title': 't', 'type': 'movie' if found.group(1) == 'movies' else 'tv', 'ids': {'simkl': m + 5000, 'tmdb': str(m)}} for m in range(n + 60, n + 84, 6)]}
        if self.refused:
            return 401, {'error': 'user_token_failed'}
        if parts.path == '/sync/activities':
            return 200, {'all': 'moved %d' % self.moved, **{g: {'removed_from_list': self.removed} for g in ('tv_shows', 'anime', 'movies')}}
        if parts.path == '/sync/all-items':
            out = {}
            for group, n, status, rated, ago in self.titles if 'date_from' not in query else self.titles[-1:]:
                block = 'movie' if group == 'movies' else 'show'
                out.setdefault(group, []).append({'status': status, 'user_rating': rated, 'last_watched_at': None if status == 'plantowatch' else stamp(ago), 'added_to_watchlist_at': stamp(ago),
                                                  'last_watched': 'S01E03' if group == 'shows' and status == 'watching' else None, block: {'title': name('movie' if group == 'movies' else 'tv', n), 'ids': {'simkl': n + 5000, 'tmdb': str(n)}}})
            return 200, out or None
        raise AssertionError('not expected: ' + parts.path)


class Person(object):
    """One made-up person with a folder of their own."""
    def __init__(self, rows=None):
        self.profile = tempfile.mkdtemp(prefix='rows-')
        self.state = os.path.join(self.profile, row_lists.STATE)
        os.makedirs(self.state)
        self.tmdb, self.trakt_site, self.simkl_site = TMDb(), Trakt(), Simkl()
        self.now, self.use_, self.told, self.library = NOW, '', [], {}
        self.key_, self.said, self.film = 'made-up', [], False
        self.pages(rows or {})
        self.simkl, self.get = simkl_api, self.tmdb.get
        self.worker = row_worker.Renewer(self.profile, self, self.said.append, lambda: self.now)

    def pages(self, rows):
        always = ('recommended', 'trending', 'new_episodes')
        for page, file in row_lists.LISTS.items():
            names = rows.get(page, always + tuple(rows.get('all', ())))
            self.write('addon_data/script.skinvariables/nodes/skin.arctic.fuse.3/skinvariables-shortcut-%s.json' % file, [{'path': row_lists.path(n, page), 'disabled': ''} for n in names])

    def write(self, where, data):
        row_lists.write_json(os.path.join(self.profile, where), data)

    # what row_worker asks
    def key(self): return self.key_
    def trakt(self): return self.trakt_site.mark
    def use(self): return self.use_
    def busy(self): return self.film
    def listing(self, url): return self.trakt_site.listing(url)
    def changed(self, row, at_once): self.told.append((row, at_once))

    def public(self, url):
        return self.simkl_site.request('GET', url)[1]

    def rpc(self, method, params):
        return self.library.get(method, {})

    # what happens to the person
    def sign_simkl(self, account='one'):
        simkl_api.save_token(self.state, 'made-up ' + account, account)

    def played(self, kind, number, ago=1, done=True, hidden=False, season=1, episode=1):
        where = os.path.join(self.profile, row_lists.WATCH, 'continue.json')
        data = row_lists.read_json(where, {})
        key = 'movie:%d::' % number if kind == 'movie' else 'episode:%d:%d:%d' % (number, season, episode)
        at = self.now - ago * DAY
        entry = {'kind': 'movie' if kind == 'movie' else 'episode', 'tmdb_id': str(number), 'title': name(kind, number), 'tvshowtitle': name(kind, number) if kind == 'tv' else '', 'season': season,
                 'episode': episode, 'position': 3600, 'total': 3600 if done else 7000, 'played': at}
        if done:
            data.setdefault('done', {})[key] = at
            if kind == 'tv':
                data.setdefault('show_done', {})['tmdb:%d' % number] = at
                data['just_stopped'] = dict(entry, key=key, at=at)
        else:
            data.setdefault('items', {})[key] = entry
        if hidden:
            data.setdefault('hidden', {})[key] = at + 60
        row_lists.write_json(where, data)

    def follow(self, **shows):
        """follow(s1006=[(season, episode, days ago)])"""
        data = {}
        for show, rows in shows.items():
            number = int(show[1:])
            self.tmdb.new[number] = rows
            data[str(number)] = {'name': name('tv', number), 'alert': True, 'auto': False}
        self.write(row_lists.STATE + '/followed-shows.json', {'shows': data})

    def settle(self, most=40):
        for n in range(most):
            if not self.worker.step():
                return self
        raise AssertionError('the worker never rests')

    def later(self, seconds):
        self.now += seconds
        return self

    def row(self, row, page):
        return row_lists.shown(self.profile, row, page, self.now)

    def numbers(self, row, page):
        return [int(row_lists.key_of(i)[1]) for i in self.row(row, page)['items']]

    def close(self):
        shutil.rmtree(self.profile, ignore_errors=True)


# ---- the people of the table -----------------------------------------------------------------------------------

def much():
    p = Person({'all': ('trakt_recommended', 'trakt_watchlist')})
    p.trakt_site.mark, p.use_ = 'person-a', 'trakt'
    p.trakt_site.watched = {'movie': list(range(100, 160, 2)), 'tv': list(range(1000, 1040, 2))}
    p.trakt_site.dropped = {'tv': [1044]}
    p.trakt_site.recommended = {'movie': list(range(130, 200)), 'tv': list(range(1030, 1100))}
    p.trakt_site.watchlist = {'movie': [200, 205, 210], 'tv': [1200]}
    p.trakt_site.episodes = {(1006, 2): (1, 2)}
    p.played('movie', 161, 2), p.played('movie', 163, 1, done=False), p.played('tv', 1041, 3, done=False, hidden=True)
    p.follow(s1006=[(2, 1, 20), (2, 2, 13), (2, 3, 6), (2, 4, -1)], s1011=[(1, 5, 2)], s1012=[(4, 1, 90)])
    return p


def new():
    return Person()


def trakt_only():
    p = Person({'all': ('trakt_recommended', 'trakt_watchlist')})
    p.trakt_site.mark, p.use_ = 'person-b', 'trakt'
    p.trakt_site.watched = {'movie': [121, 127], 'tv': [1008]}
    p.trakt_site.recommended = {'movie': [133, 121, 139, 145], 'tv': [1014, 1020]}
    p.trakt_site.watchlist = {'movie': [207]}
    return p


SIMKL_TITLES = [('movies', 114, 'completed', 10, 5), ('movies', 115, 'completed', 3, 2), ('movies', 116, 'dropped', 0, 9), ('movies', 120, 'completed', 0, 400), ('movies', 208, 'plantowatch', 0, 3),
                ('movies', 209, 'plantowatch', 0, 1), ('shows', 1007, 'watching', 8, 4), ('shows', 1010, 'dropped', 0, 30), ('anime', 1013, 'completed', 9, 20), ('shows', 1202, 'plantowatch', 0, 2)]


def simkl_only():
    p = Person({'all': ('simkl_plan', 'simkl_trending')})
    p.sign_simkl()
    p.use_, p.simkl_site.titles = 'simkl', list(SIMKL_TITLES)
    p.follow(s1007=[(1, 3, 9), (1, 4, 2)], s1013=[(1, 9, 4)])
    return p


def both():
    p = Person({'all': ('trakt_recommended', 'trakt_watchlist', 'simkl_plan', 'simkl_trending')})
    p.trakt_site.mark, p.use_ = 'person-c', 'simkl'
    p.sign_simkl()
    p.simkl_site.titles = list(SIMKL_TITLES)
    p.trakt_site.watched = {'movie': [121], 'tv': [1008]}
    p.trakt_site.recommended = {'movie': [126, 114, 132] + list(range(151, 199, 6)), 'tv': [1019] + list(range(1032, 1080, 6))}      # 126 and 132 are also what Simkl's side finds; 114 was seen at Simkl
    p.trakt_site.watchlist = {'movie': [207]}
    return p


def down():
    """All services stop answering after one good day."""
    p = both().settle()
    p.tmdb.down = p.trakt_site.down = p.simkl_site.down = True
    return p.later(20 * 3600).settle()


def down_first():
    """Trakt does not answer from the first day on; this app has seen two films."""
    p = trakt_only()
    p.trakt_site.down = True
    p.played('movie', 112, 1), p.played('movie', 113, 2)
    return p


def ended():
    """Both sign-ins run out after one good day."""
    p = both().settle()
    p.trakt_site.mark, p.simkl_site.refused = '', True
    return p.later(20 * 3600).settle().later(15).settle()


PEOPLE = (('Much history (Trakt)', much), ('New person, nothing signed in', new), ('Trakt only, little history', trakt_only), ('Simkl only', simkl_only), ('Both, different answers', both),
          ('All services down after a good day', down), ('Trakt down from the first day', down_first), ('Both sign-ins ran out', ended))


class Case(unittest.TestCase):
    def setUp(self):
        self.people = []
        self.patch = [mock.patch.dict(os.environ, {'SIMKL_CLIENT_ID': 'made-up'}), mock.patch.object(simkl_api, 'default_request', lambda *a, **k: self.site.request(*a, **k))]
        for p in self.patch:
            p.start()
            self.addCleanup(p.stop)

    def person(self, make):
        found = make_person(self, make)
        self.addCleanup(found.close)
        return found


def make_person(holder, make):
    """Simkl's door leads to the newest person's site."""
    first = Person.__init__

    def begin(self, *a, **k):
        first(self, *a, **k)
        holder.site = self.simkl_site
    with mock.patch.object(Person, '__init__', begin):
        return make()


class Rows(Case):
    def test_films_on_movies_shows_on_tv_both_in_turn_on_home(self):
        p = self.person(much).settle()
        kinds = lambda page: [i['info']['mediatype'] for i in p.row('recommended', page)['items']]
        self.assertEqual({'movie'}, set(kinds('movies')))
        self.assertEqual({'tvshow'}, set(kinds('tv')))
        self.assertEqual(['movie', 'tvshow'] * 10, kinds('home'))
        self.assertEqual(20, len(kinds('movies')))

    def test_nothing_watched_begun_dropped_or_removed_is_a_tip(self):
        p = self.person(much).settle()
        films, shows = p.numbers('recommended', 'movies') + p.numbers('trakt_recommended', 'movies'), p.numbers('recommended', 'tv') + p.numbers('trakt_recommended', 'tv')
        self.assertFalse(set(films) & (set(range(100, 160, 2)) | {161, 163}))
        self.assertFalse(set(shows) & (set(range(1000, 1040, 2)) | {1041, 1044}))
        p = self.person(simkl_only).settle()
        self.assertFalse(set(p.numbers('recommended', 'movies')) & {114, 115, 116, 120})
        self.assertFalse(set(p.numbers('recommended', 'tv')) & {1007, 1010, 1013})

    def test_no_title_twice_on_a_page(self):
        for make in (much, both, simkl_only):
            p = self.person(make).settle()
            for page in row_lists.LISTS:
                seen = [n for r in row_lists.page_rows(p.profile, page) for n in p.numbers(row_lists.row_of(r['path']), page)]
                self.assertEqual(len(seen), len(set(seen)), (make.__name__, page))
                self.assertGreater(len(seen), 20)

    def test_a_title_in_continue_watching_is_not_below_it(self):
        p = self.person(new)
        p.settle()
        top = p.numbers('trending', 'movies')[0]
        p.played('movie', top, 0, done=False)
        self.assertNotIn(top, p.numbers('trending', 'movies'))

    def test_what_was_just_watched_is_gone_at_once(self):
        p = self.person(much).settle()
        first = p.numbers('recommended', 'movies')[0]
        p.played('movie', first, 0)
        asked = len(p.tmdb.calls) + len(p.trakt_site.calls)
        self.assertNotIn(first, p.numbers('recommended', 'movies'))
        self.assertEqual(20, len(p.numbers('recommended', 'movies')))      # a spare one takes the place
        self.assertEqual(asked, len(p.tmdb.calls) + len(p.trakt_site.calls))

    def test_a_new_person_has_no_recommendations_but_trending(self):
        p = self.person(new)
        self.assertEqual('making', p.row('recommended', 'home')['state'])
        p.settle()
        self.assertEqual(('nothing', []), (p.row('recommended', 'home')['state'], p.row('recommended', 'home')['items']))
        self.assertEqual(20, len(p.row('trending', 'home')['items']))
        p.played('movie', 110, 0)
        p.later(60).settle(), p.later(3 * 3600).settle()
        self.assertEqual({'Comedy'}, {mood(n) for n in p.numbers('recommended', 'movies')})      # 110 is a comedy

    def test_tips_are_good_and_out(self):
        for make in (simkl_only, both):
            p = self.person(make).settle()
            made = [i for k in ('movie', 'tv') for i in row_lists.load(p.profile, 'recommended', k)['items'] if 'votes' in i['info']]
            self.assertTrue(made)
            for item in made:
                self.assertGreaterEqual(int(item['info']['votes']), 50)
                self.assertGreaterEqual(item['info']['rating'], 6)
                self.assertLessEqual(item['info']['premiered'], TODAY.isoformat())

    def test_low_rated_titles_are_no_reason(self):
        p = self.person(simkl_only).settle()
        self.assertEqual({'Space'}, {mood(n) for n in p.numbers('recommended', 'movies')})      # 114 and 120; 115 got a 3
        self.assertTrue(all(i['props'].get('because') for i in p.row('recommended', 'movies')['items']))

    def test_a_well_liked_title_comes_before_a_so_so_one(self):
        item = lambda rating, votes: {'info': {'rating': rating, 'votes': str(votes)}}
        self.assertGreater(row_makers._liked(item(7.9, 14000)), 1.5 * row_makers._liked(item(6.3, 3000)))
        self.assertGreater(row_makers._liked(item(7.9, 14000)), row_makers._liked(item(7.9, 60)))

    def test_one_title_does_not_fill_the_row(self):
        history = row_history.History()
        history.saw('movie', 101, NOW), history.saw('movie', 102, NOW - 90 * DAY)
        votes = row_makers._order({str(n): [(1.0 / (3 + n), '101')] for n in range(30)} | {str(100 + n): [(.35 / (3 + n), '102')] for n in range(30)})
        self.assertGreaterEqual(sum(1 for _, seed in votes[:20] if seed == '102'), 4)

    def test_both_services_what_both_name_comes_first(self):
        p = self.person(both).settle()
        row = p.row('recommended', 'movies')
        self.assertEqual('simkl+trakt', row['source'])
        self.assertEqual({126, 132}, set(p.numbers('recommended', 'movies')[:2]))
        self.assertNotIn(114, p.numbers('recommended', 'movies'))      # Trakt names it, Simkl knows it was watched
        self.assertTrue({'Crime'} <= {mood(n) for n in p.numbers('recommended', 'movies')})

    def test_a_short_list_at_trakt_is_filled_up(self):
        p = self.person(trakt_only).settle()
        self.assertEqual([133, 139, 145], p.numbers('recommended', 'movies')[:3])
        self.assertGreater(len(p.numbers('recommended', 'movies')), 10)

    def test_new_episodes(self):
        p = self.person(much).settle()
        cards = [(i['props']['tvshow.tmdb_id'], i['info']['season'], i['info']['episode']) for i in p.row('new_episodes', 'home')['items']]
        self.assertEqual([('1011', 1, 5), ('1006', 2, 3)], cards)      # the anime counts; 1006: 1 and 2 were seen at Trakt, 4 is not out; 1012's is three months old
        self.assertEqual([('1011', 1, 5), ('1006', 2, 3)], [(i['props']['tvshow.tmdb_id'], i['info']['season'], i['info']['episode']) for i in p.row('new_episodes', 'tv')['items']])
        p.played('tv', 1011, 0, season=1, episode=5)
        p.later(60).settle()
        self.assertEqual([1006], p.numbers('new_episodes', 'home'))

    def test_new_episodes_from_this_app_alone(self):
        p = self.person(new)
        p.follow(s1006=[(2, 1, 20), (2, 2, 13), (2, 3, 6)])
        p.settle()
        self.assertEqual(3, p.row('new_episodes', 'home')['items'][0]['info']['episode'])      # never seen any: the newest
        p.played('tv', 1006, 0, season=2, episode=1)
        p.later(60).settle()
        card = p.row('new_episodes', 'home')['items'][0]
        self.assertEqual((2, '2'), (card['info']['episode'], card['props']['new_episodes']))      # the next one, and two are waiting

    def test_a_row_without_a_title_left_says_so(self):
        p = self.person(trakt_only).settle()
        self.assertEqual('nothing', p.row('trakt_recommended', 'movies')['state'])      # its three titles stand in Recommended
        self.assertEqual('nothing', p.row('new_episodes', 'movies')['state'])

    def test_an_address_is_read_back(self):
        for row in row_lists.ROWS:
            self.assertEqual(row, row_lists.row_of(row_lists.path(row, 'home')))
        self.assertEqual('', row_lists.row_of('plugin://plugin.video.themoviedb.helper/?info=trending_week&row=trending'))
        with self.assertRaises(ValueError):
            row_lists.get('x', '../secret', 'home')


class Points(Case):
    """What the Advisor asked for on 2027-01-01."""
    def test_nothing_is_made_while_a_film_plays_or_opens(self):
        p = self.person(both)
        p.film = True
        self.assertEqual('', p.worker.step())
        self.assertEqual(([], []), (p.tmdb.calls, p.trakt_site.calls))
        p.film = False
        real = p.trakt_site.listing

        def listing(url):      # the film is asked for in the middle of a row
            p.film = True
            raise LookupError('not now')
        p.trakt_site.listing = listing
        self.assertEqual('', p.worker.step())
        self.assertEqual({}, p.worker.tries)      # and it is made right after it, not 5 minutes later
        p.film, p.trakt_site.listing = False, real
        p.settle()
        self.assertTrue(p.numbers('recommended', 'movies'))

    def test_kodis_word_for_a_film_that_opens(self):
        said = {}
        xbmc = types.SimpleNamespace(getCondVisibility=lambda rule: said.get(rule, False))
        gui = types.SimpleNamespace(Window=lambda n: types.SimpleNamespace(getProperty=lambda name: said.get(name, '')))
        world = row_worker.World(xbmc, gui, None, None, '', None)
        self.assertFalse(world.busy())
        said['KodiIOS.OpenWanted'] = str(time.time() - 3)
        self.assertTrue(world.busy())
        said['KodiIOS.OpenWanted'] = str(time.time() - 60)
        self.assertFalse(world.busy())
        said['Player.HasMedia'] = True
        self.assertTrue(world.busy())

    def test_what_was_left_early_or_put_on_hold_makes_no_tips(self):
        p = self.person(new)
        p.played('movie', 110, 1)                       # a comedy, seen to the end
        p.played('movie', 111, 0, done=False)           # left just after its middle
        where = os.path.join(p.profile, row_lists.WATCH, 'continue.json')
        data = row_lists.read_json(where, {})
        data['items']['movie:111::']['position'] = 2000      # of 7000: left early
        row_lists.write_json(where, data)
        history = row_history.History()
        row_history.here(p.profile, history)
        self.assertEqual(['110'], [n for n, _ in history.seeds('movie', NOW)])
        self.assertIn(('movie', '111'), history.out)
        row_history.add_simkl({'movie:112': {'status': 'hold', 'at': NOW}, 'movie:113': {'status': 'completed', 'rated': 4, 'at': NOW}, 'movie:114': {'status': 'dropped', 'at': NOW}}, history)
        self.assertEqual(['110'], [n for n, _ in history.seeds('movie', NOW)])
        self.assertTrue({('movie', '112'), ('movie', '113'), ('movie', '114')} <= history.out)

    def test_one_title_gives_less_than_half_of_a_row(self):
        votes = {str(n): [(100.0 - n, 'a')] for n in range(40)}
        votes.update({str(100 + n): [(.001, 'b')] for n in range(15)})
        votes.update({str(200 + n): [(.0001, 'c')] for n in range(15)})
        seeds = [seed for _, seed in row_makers._order(votes)]
        self.assertEqual(9, seeds[:20].count('a'))
        self.assertEqual(70, len(seeds))

    def test_trending_on_home_is_mixed(self):
        p = self.person(new).settle()
        self.assertEqual(['movie', 'tvshow'] * 10, [i['info']['mediatype'] for i in p.row('trending', 'home')['items']])

    def test_anime_trending_for_a_page_with_a_list_of_its_own(self):
        p = self.person(new).settle()
        self.assertEqual('making', p.row('anime_trending', 'anime')['state'])      # the page asked: that is enough for the worker
        p.later(15).settle()
        self.assertEqual([1013, 1019, 1104], p.numbers('anime_trending', 'anime'))      # two seasons are one card; no film, nothing for adults, and 1097 is not out yet
        self.assertEqual('nothing', p.row('anime_trending', 'movies')['state'])
        p.later(8 * DAY).settle()
        self.assertEqual([], [w for w in p.worker.wanted() if w[0] == 'anime_trending'])      # nobody opened it for a week


class Services(Case):
    def test_down_keeps_every_saved_row(self):
        good = self.person(lambda: both().settle())
        rows = [(r, page) for page in row_lists.LISTS for r in ('recommended', 'trending', 'trakt_recommended', 'trakt_watchlist', 'simkl_plan', 'simkl_trending')]
        before = {r: good.numbers(*r) for r in rows}
        bad = self.person(down)
        self.assertEqual(before, {r: bad.numbers(*r) for r in rows})
        self.assertEqual(20 * 3600, round(bad.row('trending', 'home')['age'], -2))
        self.assertTrue(all(before[(r, page)] for page in row_lists.LISTS for r in ('recommended', 'trending', 'simkl_plan')))

    def test_down_is_not_asked_again_and_again(self):
        p = self.person(down)
        asked = len(p.tmdb.calls), len(p.trakt_site.calls), len(p.simkl_site.calls)
        for _ in range(10):
            p.later(15).settle()
        self.assertEqual(asked, (len(p.tmdb.calls), len(p.trakt_site.calls), len(p.simkl_site.calls)))
        p.tmdb.down = p.trakt_site.down = p.simkl_site.down = False
        p.later(3600).settle()
        self.assertLess(p.row('trending', 'home')['age'], 60)

    def test_no_network_does_not_wait_for_every_title(self):
        p = self.person(new)
        p.tmdb.down = True
        with self.assertRaises(OSError):
            p.worker.client.key = 'x'
            p.worker.client.many([('/movie/%d' % n, {}) for n in range(100, 170)])
        self.assertLessEqual(len(p.tmdb.calls), 18)

    def test_trakt_down_from_the_first_day(self):
        p = self.person(down_first).settle()
        row = p.row('recommended', 'movies')
        self.assertEqual(('ready', 'history'), (row['state'], row['source']))
        self.assertEqual('making', p.row('trakt_watchlist', 'movies')['state'])

    def test_simkl_asks_little(self):
        p = self.person(simkl_only).settle()
        count = lambda: [(path, since) for _, path, since, own in p.simkl_site.calls if own]
        self.assertEqual([('/sync/activities', False), ('/sync/all-items', False)], count())
        p.later(13 * 3600).settle()
        self.assertEqual(['/sync/activities'], [path for path, _ in count()[2:]])      # nothing moved: the list is not asked
        p.simkl_site.moved += 1
        p.simkl_site.titles.append(('movies', 222, 'plantowatch', 0, 0))
        p.later(13 * 3600).settle()
        self.assertEqual([('/sync/activities', False), ('/sync/all-items', True)], count()[3:])      # only what is new
        self.assertEqual(222, p.numbers('simkl_plan', 'movies')[0])
        p.simkl_site.removed += 1
        p.simkl_site.titles = p.simkl_site.titles[:5]
        p.later(13 * 3600).settle()
        self.assertEqual([208], p.numbers('simkl_plan', 'movies'))

    def test_a_day_of_a_free_simkl_account(self):
        p = self.person(simkl_only).settle()
        for _ in range(24 * 2):
            p.later(1800).settle()
        self.assertLess(len([1 for c in p.simkl_site.calls if c[3]]), 30)      # of 500

    def test_trakt_is_asked_once_for_each_list(self):
        p = self.person(both).settle()
        self.assertEqual(len(set(p.trakt_site.calls)), len(p.trakt_site.calls))

    def test_one_empty_answer_does_not_empty_the_trakt_row(self):
        p = self.person(much).settle()
        before = p.numbers('trakt_recommended', 'movies')
        p.trakt_site.recommended = {}
        p.later(13 * 3600).settle()
        self.assertEqual(before, p.numbers('trakt_recommended', 'movies'))

    def test_only_reading(self):
        for make in (much, both):
            p = self.person(make).settle()
            self.assertFalse([c for c in p.simkl_site.calls if c[0] != 'GET'])
            self.assertTrue(all(re.search(r'info=(trakt_(recommendations|history|dropped|watchlist)|episodes)&', url) for url in p.trakt_site.calls))

    def test_sign_ins_ran_out(self):
        p = self.person(ended)
        self.assertEqual('sign_in', p.row('simkl_plan', 'movies')['state'])
        self.assertEqual([209, 208], p.numbers('simkl_plan', 'movies'))      # the last list stays
        self.assertEqual(('sign_in', []), (p.row('trakt_watchlist', 'movies')['state'], p.row('trakt_watchlist', 'movies')['items']))
        row = p.row('recommended', 'movies')
        self.assertEqual(('ready', 'simkl'), (row['state'], row['source']))      # without Trakt's half
        self.assertEqual(20, len(row['items']))

    def test_a_short_sign_out_is_waited_for(self):
        p = self.person(much).settle()
        mark, p.trakt_site.mark = p.trakt_site.mark, ''
        p.worker.step()
        self.assertTrue(p.numbers('trakt_watchlist', 'movies'))
        p.trakt_site.mark = mark
        p.settle()
        self.assertTrue(p.numbers('trakt_watchlist', 'movies'))

    def test_another_person_sees_nothing_of_the_one_before(self):
        p = self.person(simkl_only).settle()
        self.assertTrue(p.numbers('simkl_plan', 'movies'))
        p.sign_simkl('two')
        p.simkl_site.titles = [('movies', 117, 'completed', 9, 1)]
        gone = p.worker.people()
        self.assertTrue({'simkl_plan', 'recommended'} <= gone)
        self.assertEqual([], p.numbers('recommended', 'movies') + p.numbers('simkl_plan', 'movies'))
        p.settle()
        self.assertEqual({'War'}, {mood(n) for n in p.numbers('recommended', 'movies')})

    def test_signing_in_renews_at_once_without_an_empty_row(self):
        p = self.person(new)
        p.played('movie', 110, 1)
        p.settle()
        p.sign_simkl()
        p.simkl_site.titles = list(SIMKL_TITLES)
        p.worker.people()
        self.assertTrue(p.numbers('recommended', 'movies'))
        p.later(15).settle()
        self.assertEqual('simkl', p.row('recommended', 'movies')['source'])

    def test_a_row_moves_only_when_its_titles_changed(self):
        p = self.person(new).settle()
        p.told.clear()
        p.later(7 * 3600).settle()
        self.assertEqual([], p.told)

    def test_names_stay_out_of_the_log(self):
        p = self.person(both).settle()
        text = '\n'.join(p.said)
        self.assertTrue(text)
        self.assertFalse(re.search(r'film \d|show \d|person-|made-up', text), text)


class Page(Case):
    def test_the_route_lists_the_saved_titles(self):
        import ios_rows
        p = self.person(much).settle()
        listed, done, said = [], [], {}

        class Tag(object):
            def __getattr__(self, name):
                return lambda *a: None

        class Item(object):
            def __init__(self, label='', path='', offscreen=True): self.label = label
            def getVideoInfoTag(self): return Tag()
            def __getattr__(self, name): return lambda *a: None
        gui = types.SimpleNamespace(ListItem=Item, Window=lambda n: types.SimpleNamespace(setProperty=said.__setitem__))
        xbmc = types.SimpleNamespace(log=lambda *a: None, LOGWARNING=2, LOGINFO=1)
        plugin = types.SimpleNamespace(addDirectoryItems=lambda h, rows, n: listed.extend(rows), setContent=lambda *a: None, endOfDirectory=lambda *a, **k: done.append(k['succeeded']))
        addon = types.SimpleNamespace(Addon=lambda i: types.SimpleNamespace(getAddonInfo=lambda w: 'nowhere'))
        vfs = types.SimpleNamespace(translatePath=lambda path: p.profile if path == 'special://profile/' else path)
        with mock.patch.dict(sys.modules, {'xbmc': xbmc, 'xbmcgui': gui, 'xbmcplugin': plugin, 'xbmcaddon': addon, 'xbmcvfs': vfs}):
            self.assertEqual(20, ios_rows.directory(1, {'row': 'recommended', 'page': 'movies'}))
            self.assertEqual(0, ios_rows.directory(1, {'row': '../../x', 'page': 'movies'}))
        self.assertEqual(([True, True], 'ready'), (done, said['KodiIOS.RowState.recommended.movies']))
        self.assertTrue(listed[0][0].startswith('plugin://plugin.video.themoviedb.helper/?info=play'))

    def test_the_watch_addon_knows_the_route(self):
        text = (WATCH.parents[1] / 'default.py').read_text(encoding='utf-8')
        self.assertLess(text.index("'?action=row&'"), text.index('from ios_watch_routes import choices'))      # fast: before what it does not need
        self.assertTrue(row_lists.path('trending', 'tv').startswith('plugin://plugin.video.kodi.ios.watch/?action=row&'))

    def test_an_item_is_shaped_as_a_saved_helper_row(self):
        item = row_tmdb.item('tv', json.loads(TMDb().get('https://x/3/tv/1006')))
        self.assertEqual({'label', 'path', 'folder', 'info', 'art', 'ids', 'props', 'menu'}, set(item))
        self.assertEqual('plugin://plugin.video.themoviedb.helper/?info=seasons&tmdb_type=tv&tmdb_id=1006', item['path'])
        self.assertTrue(item['folder'])


def table():
    holder = types.SimpleNamespace(site=None)
    with mock.patch.dict(os.environ, {'SIMKL_CLIENT_ID': 'made-up'}), mock.patch.object(simkl_api, 'default_request', lambda *a, **k: holder.site.request(*a, **k)):
        for title, make in PEOPLE:
            p = make_person(holder, make).settle()
            print('\n### %s\n\n| Page | Row | State | Made from | Titles | First titles |\n|---|---|---|---|---|---|' % title)
            for page in row_lists.LISTS:
                for r in row_lists.page_rows(p.profile, page):
                    row = row_lists.row_of(r['path'])
                    found = p.row(row, page)
                    print('| %s | %s | %s | %s | %d | %s |' % (page, row, found['state'], found['source'], len(found['items']), ', '.join(
                        i['label'] + (' S%dE%d' % (i['info']['season'], i['info']['episode']) if i['info']['mediatype'] == 'episode' else '') + (' (because of %s)' % i['props']['because'] if i.get('props', {}).get('because') else '')
                        for i in found['items'][:5])))
            p.close()


if __name__ == '__main__':
    table() if '--table' in sys.argv else unittest.main()
