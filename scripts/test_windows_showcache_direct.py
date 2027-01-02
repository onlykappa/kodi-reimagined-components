import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'migration' / 'windows'))
import showcache  # noqa: E402

SHOW = {'name': 'Demo', 'poster_path': '/p.jpg', 'backdrop_path': '/b.jpg', 'overview': 'about', 'status': 'Ended', 'genres': [{'name': 'Drama'}], 'networks': [{'name': 'Net'}],
        'episode_run_time': [45], 'external_ids': {'imdb_id': 'tt1', 'tvdb_id': 9, 'wikidata_id': None}, 'images': {'logos': [{'file_path': '/l.png'}]},
        'seasons': [{'season_number': 0, 'name': 'Specials', 'episode_count': 2}, {'season_number': 2, 'name': 'Season 2', 'episode_count': 3, 'air_date': '2020-01-02', 'poster_path': '/s2.jpg'},
                    {'season_number': 1, 'name': 'Season 1', 'episode_count': 4, 'air_date': '2019-05-06'}]}
SEASON = {'name': 'Season 1', 'poster_path': '/s1.jpg', 'episodes': [
    {'episode_number': 1, 'name': 'Pilot', 'overview': 'x', 'runtime': 50, 'air_date': '2019-05-06', 'still_path': '/e1.jpg', 'vote_average': 7.5, 'vote_count': 4},
    {'episode_number': 2, 'name': 'Two', 'air_date': ''}]}


def get(url):
    return SEASON if '/season/' in url else SHOW


class Direct(unittest.TestCase):
    def test_seasons_in_order_with_specials_last(self):
        data = showcache.build_direct('info=seasons&tmdb_type=tv&tmdb_id=5', 'k', get)
        self.assertEqual([i['label'] for i in data['items']], ['Season 1', 'Season 2', 'Specials'])
        first = data['items'][0]
        self.assertEqual(first['url'], 'plugin://plugin.video.themoviedb.helper/?info=episodes&tmdb_type=tv&tmdb_id=5&season=1')
        self.assertTrue(first['is_folder'])
        self.assertEqual(first['infolabels']['episode'], 4)
        self.assertEqual(first['art']['tvshow.clearlogo'], 'https://image.tmdb.org/t/p/original/l.png')
        self.assertEqual(first['unique_ids']['tvshow.imdb'], 'tt1')
        self.assertNotIn('tvshow.wikidata', first['unique_ids'])
        self.assertEqual(data['props']['param.tmdb_id'], '5')

    def test_episodes_labelled_and_playable(self):
        data = showcache.build_direct('info=episodes&tmdb_type=tv&tmdb_id=5&season=1', 'k', get)
        self.assertEqual([i['label'] for i in data['items']], ['1x01. Pilot', '1x02. Two'])
        ep = data['items'][0]
        self.assertEqual(ep['url'], 'plugin://plugin.video.themoviedb.helper/?info=play&tmdb_type=tv&tmdb_id=5&season=1&episode=1')
        self.assertFalse(ep['is_folder'])
        self.assertEqual(ep['infolabels']['duration'], 3000)
        self.assertEqual(ep['art']['thumb'], 'https://image.tmdb.org/t/p/original/e1.jpg')
        self.assertEqual(data['category'], 'Season 1')
        self.assertEqual(data['props']['param.season'], '1')

    def test_seasons_also_bring_season_one(self):
        asked = []

        def counting(url):
            asked.append(url)
            return get(url)
        data = showcache.build_direct('info=seasons&tmdb_type=tv&tmdb_id=5', 'k', counting)
        (params, episodes), = data['extra']
        self.assertEqual(params, 'info=episodes&tmdb_type=tv&tmdb_id=5&season=1')
        self.assertEqual([i['label'] for i in episodes['items']], ['1x01. Pilot', '1x02. Two'])
        self.assertEqual(len(asked), 2)     # the show once, season 1 once

    def test_parameter_order_does_not_matter_for_the_saved_file(self):
        self.assertEqual(showcache._key('info=episodes&tmdb_type=tv&tmdb_id=5&season=1'), showcache._key('?info=episodes&season=1&tmdb_id=5&tmdb_type=tv'))
        self.assertNotEqual(showcache._key('info=episodes&tmdb_type=tv&tmdb_id=5&season=1'), showcache._key('info=episodes&tmdb_type=tv&tmdb_id=5&season=2'))

    def test_pictures_are_drawn_at_their_own_size(self):
        art = showcache.small_art({'thumb': 'https://image.tmdb.org/t/p/original/e.jpg', 'poster': 'https://image.tmdb.org/t/p/w780/p.jpg', 'fanart': 'https://image.tmdb.org/t/p/original/f.jpg',
                                   'icon': 'http://other/x/w780/y.jpg'})
        self.assertEqual(art['thumb'], 'https://image.tmdb.org/t/p/w300/e.jpg')
        self.assertEqual(art['poster'], 'https://image.tmdb.org/t/p/w342/p.jpg')
        self.assertEqual(art['fanart'], 'https://image.tmdb.org/t/p/original/f.jpg')
        self.assertEqual(art['icon'], 'http://other/x/w780/y.jpg')

    def test_a_films_cast_and_crew_come_in_one_answer(self):
        """Measured 2026-12-30, new person: TMDb Helper took 10.9 s for the first cast row and 7.1 s for the same one again."""
        asked = []

        def people(url):
            asked.append(url)
            return {'cast': [{'id': 7, 'name': 'Second', 'character': 'B', 'order': 1, 'profile_path': None}, {'id': 9, 'name': 'First', 'character': 'A', 'order': 0, 'profile_path': '/f.jpg'},
                             {'id': 9, 'name': 'First', 'character': 'A2', 'order': 4, 'profile_path': '/f.jpg'}, {'id': 3, 'name': 'No order', 'character': None}],
                    'crew': [{'id': 8, 'name': 'Boss', 'job': 'Director', 'department': 'Directing'}, {'id': 4, 'name': 'Pen', 'job': 'Writer', 'department': 'Writing'},
                             {'id': 8, 'name': 'Boss', 'job': 'Producer', 'department': 'Production'}]}
        data = showcache.build_direct('info=cast&tmdb_type=movie&tmdb_id=5', 'k', people)
        self.assertEqual(asked, ['https://api.themoviedb.org/3/movie/5/credits?api_key=k&language=en-US'])
        self.assertEqual([(i['label'], i['label2']) for i in data['items']], [('First', 'A / A2'), ('Second', 'B'), ('No order', '')])
        first = data['items'][0]
        self.assertEqual(first['url'], 'plugin://plugin.video.themoviedb.helper/?info=details&tmdb_type=person&tmdb_id=9')
        self.assertEqual({k: first['infoproperties'][k] for k in ('tmdb_id', 'tmdb_type', 'role', 'character')}, {'tmdb_id': 9, 'tmdb_type': 'person', 'role': 'A / A2', 'character': 'A / A2'})
        self.assertEqual(first['art'], {'thumb': 'https://image.tmdb.org/t/p/w500/f.jpg', 'icon': 'https://image.tmdb.org/t/p/w342/f.jpg'})
        self.assertEqual(data['items'][1]['art'], {})
        self.assertEqual(data['content'], 'actors')
        (params, crew), = data['extra']
        self.assertEqual(params, 'info=crew&tmdb_type=movie&tmdb_id=5')
        self.assertEqual([(i['label'], i['label2']) for i in crew['items']], [('Pen', 'Writer'), ('Boss', 'Director / Producer')])      # by number, as TMDb Helper lists them
        self.assertEqual(crew['items'][1]['infoproperties']['department'], 'Directing')

    def test_a_shows_people_are_those_of_all_its_seasons(self):
        url = []

        def people(address):
            url.append(address)
            return {'created_by': [{'id': 2, 'name': 'Maker', 'profile_path': '/m.jpg'}], 'aggregate_credits': {
                'cast': [{'id': 6, 'name': 'Same place', 'order': 3, 'roles': []}, {'id': 4, 'name': 'Lower number', 'order': 3, 'roles': []},
                         {'id': 1, 'name': 'Lead', 'order': 0, 'total_episode_count': 62, 'roles': [{'character': 'X'}, {'character': 'Y'}]}],
                'crew': [{'id': 2, 'name': 'Maker', 'department': 'Writing', 'jobs': [{'job': 'Writer'}, {'job': 'Story'}]}]}}
        data = showcache.build_direct('info=crew&tmdb_type=tv&tmdb_id=5', 'k', people)
        self.assertEqual(url, ['https://api.themoviedb.org/3/tv/5?api_key=k&language=en-US&append_to_response=aggregate_credits'])
        self.assertEqual([i['label2'] for i in data['items']], ['Creator / Writer / Story'])
        self.assertEqual([i['label'] for i in data['extra'][0][1]['items']], ['Lead', 'Lower number', 'Same place'])
        cast = data['extra'][0][1]['items'][0]
        self.assertEqual((cast['label2'], cast['infoproperties']['episodes']), ('X / Y', 62))
        self.assertNotIn('tvshow.tmdb_id', showcache.show_ids(data, data['items'][0]['infoproperties']))      # a person is not the show

    def test_only_plain_people_lists_are_answered(self):
        self.assertTrue(showcache.cacheable('info=cast&tmdb_type=movie&tmdb_id=5'))
        for other in ('info=cast&tmdb_type=movie&query=Heat&year=1995', 'info=cast&tmdb_type=tv&tmdb_id=5&season=1', 'info=cast&tmdb_type=person&tmdb_id=5', 'info=cast&tmdb_type=movie&tmdb_id=5&page=2',
                      'info=seasons&tmdb_type=movie&tmdb_id=5'):
            self.assertFalse(showcache.cacheable(other), other)

    def test_people_are_asked_again_from_tmdb_when_old_and_never_rebuilt_behind_the_page(self):
        import json, tempfile, time as clock
        from types import SimpleNamespace as NS
        from unittest.mock import patch
        for age, language, asks in ((60, 'en', 0), (showcache.REFRESH * 5, 'en', 0), (showcache.KEEP + 5, 'en', 1), (60, 'fr', 1)):
            with tempfile.TemporaryDirectory() as folder:
                path, window, calls = str(Path(folder) / 'x.json'), {}, []
                Path(path).write_text(json.dumps({'t': clock.time() - age, 'sig': 'signed in then|en', 'kind': 'cast', 'items': [{'label': 'old'}]}), encoding='utf-8')
                win = NS(getProperty=lambda k: window.get(k, ''), setProperty=window.__setitem__, clearProperty=lambda k: window.pop(k, None))
                fresh = {'t': clock.time(), 'sig': '|' + language, 'kind': 'cast', 'items': [{'label': 'new'}]}
                with patch.object(showcache, '_window', lambda: win), patch.object(showcache, '_path', lambda p: path), patch.object(showcache, '_sig', lambda: '|' + language), \
                        patch.object(showcache, 'direct', lambda p: calls.append(p) or dict(fresh)), patch.object(showcache, 'replay', lambda h, d: None), \
                        patch.dict(sys.modules, xbmc=NS(log=lambda *a: None, LOGINFO=1)):
                    self.assertTrue(showcache.serve(['', '3', '?info=cast&tmdb_type=movie&tmdb_id=5']))
                self.assertEqual((len(calls), window), (asks, {}), (age, language))

    def test_no_key_or_bad_id_gives_none(self):
        self.assertIsNone(showcache.build_direct('info=seasons&tmdb_type=tv&tmdb_id=5', '', get))
        self.assertIsNone(showcache.build_direct('info=seasons&tmdb_type=tv&tmdb_id=x', 'k', get))
        self.assertIsNone(showcache.build_direct('info=episodes&tmdb_type=tv&tmdb_id=5', 'k', get))


class DeferredRefresh(unittest.TestCase):
    def test_cached_foreground_listing_queues_instead_of_reentering_the_provider(self):
        import json
        import tempfile
        import time
        from unittest.mock import Mock, patch
        params = 'info=seasons&tmdb_type=tv&tmdb_id=5'
        win = Mock()
        win.getProperty.return_value = ''
        xbmc = Mock()
        with tempfile.TemporaryDirectory() as folder:
            saved = Path(folder) / 'listing.json'
            saved.write_text(json.dumps({'t': time.time() - 700, 'sig': 'test', 'items': [{}]}))
            with patch.object(showcache, '_path', return_value=str(saved)), patch.object(showcache, '_sig', return_value='test'), patch.object(showcache, '_window', return_value=win), patch.object(showcache, 'replay') as replay, patch.dict(sys.modules, {'xbmc': xbmc}):
                self.assertTrue(showcache.serve(['plugin', '1', '?' + params]))
            replay.assert_called_once()
            win.setProperty.assert_called_once_with(showcache.PENDING, params)
            xbmc.executebuiltin.assert_not_called()

    def test_a_listing_made_ready_for_a_tap_is_not_built_again_behind_it(self):
        import json
        import tempfile
        import time
        from types import SimpleNamespace as NS
        from unittest.mock import patch
        params = 'info=episodes&tmdb_type=tv&tmdb_id=5&season=1'
        for asked, queued in ((params + '&reload=warm', {}), (params, {showcache.PENDING: params}), (params + '&reload=12', {showcache.PENDING: params + '&reload=12'})):
            with tempfile.TemporaryDirectory() as folder:
                path, window, shown = Path(folder) / 'x.json', {}, []
                path.write_text(json.dumps({'t': time.time() - 700, 'sig': '', 'items': [{}]}), encoding='utf-8')
                win = NS(getProperty=lambda k: window.get(k, ''), setProperty=window.__setitem__, clearProperty=lambda k: window.pop(k, None))
                with patch.object(showcache, '_window', lambda: win), patch.object(showcache, '_path', lambda p: str(path)), patch.object(showcache, '_sig', lambda: ''), \
                        patch.object(showcache, 'replay', lambda h, d: shown.append(h)), patch.dict(sys.modules, xbmc=NS(log=lambda *a: None, LOGINFO=1)):
                    self.assertTrue(showcache.serve(['', '3', '?' + asked]))
                self.assertEqual((shown, window), ([3], queued), asked)

    def served(self, asked, age, trakt='', answer=None, fresh=None):
        """One opening of a saved season with the episodes 1 and 2. -> (names shown, the saved list, what is queued, how often TMDb was asked)."""
        import json
        import tempfile
        import time
        from types import SimpleNamespace as NS
        from unittest.mock import patch

        def row(number, name, **more):
            return {'label': '4x%02d. %s' % (number, name), 'url': 'u%d' % number, 'art': {'thumb': name}, 'infolabels': dict({'mediatype': 'episode', 'season': 4, 'episode': number, 'title': name}, **more),
                    'infoproperties': {}}
        with tempfile.TemporaryDirectory() as folder:
            path, window, shown, calls = Path(folder) / 'x.json', {}, [], []
            saved = {'t': time.time() - age, 'sig': trakt + '|en', 'kind': 'episodes', 'items': [row(1, 'One', playcount=1), row(2, 'TBA')]}
            if fresh is not None:
                saved['fresh'] = time.time() - fresh
            path.write_text(json.dumps(saved), encoding='utf-8')
            new = answer and {'items': [row(i + 1, n, playcount=None) for i, n in enumerate(answer)]}
            win = NS(getProperty=lambda k: window.get(k, ''), setProperty=window.__setitem__, clearProperty=lambda k: window.pop(k, None))
            with patch.object(showcache, '_window', lambda: win), patch.object(showcache, '_path', lambda p: str(path)), patch.object(showcache, '_sig', lambda: trakt + '|en'), \
                    patch.object(showcache, 'direct', lambda p: calls.append(p) or new), patch.object(showcache, 'replay', lambda h, d: shown.extend(d['items'])), \
                    patch.dict(sys.modules, xbmc=NS(log=lambda *a: None, LOGINFO=1)):
                self.assertTrue(showcache.serve(['', '3', '?' + asked]))
            return shown, json.loads(path.read_text(encoding='utf-8')), window, len(calls)

    def test_this_weeks_episode_is_there_at_the_first_opening(self):
        import time
        page, hour = 'info=episodes&tmdb_type=tv&tmdb_id=5&season=4', 3600
        for asked in (page, page + '&reload=warm'):
            shown, saved, window, calls = self.served(asked, 13 * hour, answer=['One', 'Two', 'Three'])
            self.assertEqual([d['infolabels']['title'] for d in shown], ['One', 'Two', 'Three'])        # the new one, and the name that was not known yet
            self.assertEqual((shown[0]['infolabels']['playcount'], shown[1]['label'], shown[1]['art']['thumb']), (1, '4x02. Two', 'Two'))      # Trakt's mark stays on its row
            self.assertEqual((calls, saved['items'] == shown, abs(time.time() - saved['fresh']) < 5), (1, True, True))
            self.assertEqual(showcache.PENDING in window, asked == page)
            self.assertEqual(self.served(asked, 11 * hour, answer=['x'])[3], 0)                 # younger than 12 hours: as it is
            self.assertEqual(self.served(asked, 90 * hour, answer=['x'], fresh=hour)[3], 0)     # TMDb was asked an hour ago
            self.assertEqual(len(self.served(asked, 90 * hour, answer=['One', 'Two', 'Three'])[0]), 3)      # over KEEP too, without TMDb Helper's slow build

    def renewed(self, saved, answer):
        import time
        from unittest.mock import patch
        data = {'t': 0, 'items': saved}
        with patch.object(showcache, '_save', lambda path, d: None):
            showcache.renew('x', data, {'items': answer})
        return [d['label'] for d in data['items']], time.time() - data['fresh'] < 5

    def season(self, number, label='', info='episodes'):
        return {'label': label or 'Season %d' % number, 'url': 'plugin://x/?info=%s&tmdb_id=5&season=%d' % (info, number), 'art': {}, 'infolabels': {'mediatype': 'season', 'season': number}}

    def test_tmdb_helpers_own_rows_stay_and_hide_no_season(self):
        # "Groups" carries the number of the last season: it took the place of Season 2 (2027-01-01)
        one, two, three, special = self.season(1), self.season(2), self.season(3), self.season(0, 'Specials')
        groups, other = self.season(2, 'Groups', 'episode_groups'), self.season(2, 'Other', 'other')
        self.assertEqual(self.renewed([one, two, groups, special], [one, two, special]), (['Season 1', 'Season 2', 'Groups', 'Specials'], True))
        self.assertEqual(self.renewed([one, two, groups, other, special], [one, two, three, special])[0], ['Season 1', 'Season 2', 'Season 3', 'Groups', 'Other', 'Specials'])
        self.assertEqual(self.renewed([one, two, groups, other], [one, two, three])[0], ['Season 1', 'Season 2', 'Season 3', 'Groups', 'Other'])

    def test_an_answer_that_lacks_many_rows_is_taken_for_a_mistake(self):
        rows = [self.season(n) for n in range(1, 7)]
        names = [d['label'] for d in rows]
        self.assertEqual(self.renewed(rows, rows[:5]), (names[:5], True))      # TMDb took one away
        self.assertEqual(self.renewed(rows, rows[:3]), (names, False))         # three at once: the saved list stays, TMDb is asked again in ten minutes

    def test_without_an_answer_the_saved_list_is_shown_and_tmdb_is_left_alone_for_ten_minutes(self):
        import time
        shown, saved, _, calls = self.served('info=episodes&tmdb_type=tv&tmdb_id=5&season=4', 13 * 3600)
        self.assertEqual((len(shown), calls), (2, 1))
        self.assertAlmostEqual(time.time() - saved['fresh'], showcache.FRESH - showcache.AGAIN, delta=5)

    def test_a_slow_answer_is_waited_for_one_second_and_kept_for_the_next_opening(self):
        import json
        import tempfile
        import time
        from types import SimpleNamespace as NS
        from unittest.mock import patch
        self.assertEqual(showcache.WAIT, 1.0)

        def row(number):
            return {'label': str(number), 'url': 'u', 'art': {}, 'infolabels': {'mediatype': 'episode', 'season': 4, 'episode': number}, 'infoproperties': {}}
        for answer, kept in (([1, 2], 2), (None, 1)):
            with tempfile.TemporaryDirectory() as folder:
                path, shown, began = Path(folder) / 'x.json', [], time.monotonic()
                path.write_text(json.dumps({'t': time.time() - 13 * 3600, 'sig': '|en', 'kind': 'episodes', 'items': [row(1)]}), encoding='utf-8')
                win = NS(getProperty=lambda k: '', setProperty=lambda k, v: None, clearProperty=lambda k: None)
                with patch.object(showcache, '_window', lambda: win), patch.object(showcache, '_path', lambda p: str(path)), patch.object(showcache, '_sig', lambda: '|en'), \
                        patch.object(showcache, 'WAIT', 0.1), patch.object(showcache, 'direct', lambda p: time.sleep(0.6) or answer and {'items': [row(n) for n in answer]}), \
                        patch.object(showcache, 'replay', lambda h, d: shown.append((len(d['items']), time.monotonic() - began))), patch.dict(sys.modules, xbmc=NS(log=lambda *a: None, LOGINFO=1)):
                    self.assertTrue(showcache.serve(['', '3', '?info=episodes&tmdb_type=tv&tmdb_id=5&season=4']))
                self.assertEqual(shown[0][0], 1)            # the saved list, once
                self.assertLess(shown[0][1], 0.5)
                self.assertEqual(len(shown), 1)
                saved = json.loads(path.read_text(encoding='utf-8'))
                self.assertEqual(len(saved['items']), kept)
                self.assertAlmostEqual(time.time() - saved['fresh'], 0 if answer else showcache.FRESH - showcache.AGAIN, delta=5)

    def test_the_question_goes_over_the_connection_that_is_open_already(self):
        import http.client
        from types import SimpleNamespace as NS
        from unittest.mock import patch
        made = []

        class Line:
            def __init__(self, *a, **k):
                made.append(self)

            def request(self, *a, **k):
                pass

            def getresponse(self):
                return NS(status=200, read=lambda: b'{}')
        ask = lambda p=None: showcache._get('https://tmdb.example.invalid/3/tv/5')  # noqa: E731
        with patch.object(http.client, 'HTTPSConnection', Line), patch.object(showcache, '_context', lambda ssl: None), patch.object(showcache, '_CONNECTION', {}), \
                patch.object(showcache, 'direct', ask), patch.object(showcache, 'renew', lambda *a: None):
            ask()
            self.assertIsNone(showcache.freshen('x', 'y', {}))
            ask()
        self.assertEqual(len(made), 1)

    def lines(self):
        """The made-up connections _get opens, each with the addresses it was asked for."""
        import http.client
        import json
        from types import SimpleNamespace as NS
        from unittest.mock import patch
        made = []

        class Line:
            def __init__(self, *a, **k):
                self.asked = []
                made.append(self)

            def request(self, _method, target, **k):
                self.asked.append(target)

            def getresponse(self):
                return NS(status=200, read=lambda: json.dumps(SEASON if '/season/' in self.asked[-1] else SHOW).encode())

            def close(self):
                pass
        for each in (patch.object(http.client, 'HTTPSConnection', Line), patch.object(showcache, '_context', lambda ssl: None), patch.object(showcache, '_CONNECTION', {})):
            each.start()
            self.addCleanup(each.stop)
        return made

    def test_ten_shows_need_two_connections_not_eleven(self):
        made = self.lines()
        for show in range(10):
            self.assertTrue(showcache.build_direct('info=seasons&tmdb_type=tv&tmdb_id=%d' % (show + 1), 'k', showcache._get)['items'])
        self.assertEqual((len(made), sorted(len(x.asked) for x in made)), (2, [10, 10]))
        showcache.let_go(showcache._asks_for())
        self.assertEqual([k for k in showcache._CONNECTION if k != 'context'], [])

    def test_signed_in_to_trakt_the_preparing_has_old_lists_built_again_and_young_ones_not(self):
        page, hour = 'info=episodes&tmdb_type=tv&tmdb_id=5&season=4&reload=warm', 3600
        for trakt, age, queued in (('1', 13 * hour, True), ('1', 11 * hour, False), ('', 13 * hour, False)):
            self.assertEqual(showcache.PENDING in self.served(page, age, trakt, ['One', 'Two'])[2], queued, (trakt, age))
        self.assertTrue(showcache.PENDING in self.served(page, 13 * hour, '1', ['One', 'Two'], fresh=hour)[2])     # TMDb was asked, TMDb Helper's own build is still due

    def test_the_refresh_of_a_daily_show_asks_tmdb_once_and_an_ordinary_one_is_built_as_before(self):
        import json
        import tempfile
        from types import SimpleNamespace as NS
        from unittest.mock import patch
        params = 'info=episodes&tmdb_type=tv&tmdb_id=5&season=1'
        for length, answer, done, asks, first in ((3366, {'t': 9, 'items': ['new']}, True, 1, 'new'), (3366, None, True, 1, 'old'), (showcache.MAX_ITEMS, None, False, 0, 'old')):
            with tempfile.TemporaryDirectory() as folder:
                path, window, calls = Path(folder) / 'x.json', {showcache.BYPASS: showcache._key(params)}, []
                path.write_text(json.dumps({'t': 1, 'sig': '', 'items': ['old'] * length}), encoding='utf-8')
                win = NS(getProperty=lambda k: window.get(k, ''), setProperty=window.__setitem__, clearProperty=lambda k: window.pop(k, None))
                with patch.object(showcache, '_window', lambda: win), patch.object(showcache, '_path', lambda p: str(path)), patch.object(showcache, 'direct', lambda p: calls.append(p) or answer):
                    self.assertEqual(showcache.serve(['', '-1', '?' + params]), done)       # Kodi starts RunPlugin with the handle -1
                self.assertEqual((len(calls), window, json.loads(path.read_text(encoding='utf-8'))['items'][0]), (asks, {}, first), length)

    def test_refresh_waits_for_idle_home_and_consumes_the_pending_listing_once(self):
        from unittest.mock import Mock, patch
        xbmc, win = Mock(), Mock()
        params = 'info=episodes&tmdb_type=tv&tmdb_id=5&season=1'
        win.getProperty.return_value = params
        with patch.object(showcache, '_window', return_value=win):
            xbmc.getCondVisibility.return_value = False
            self.assertFalse(showcache.refresh_pending(xbmc))
            xbmc.executebuiltin.assert_not_called()
            xbmc.getCondVisibility.return_value = True
            self.assertTrue(showcache.refresh_pending(xbmc))
        win.clearProperty.assert_called_once_with(showcache.PENDING)
        win.setProperty.assert_called_once_with(showcache.BYPASS, showcache._key(params))
        xbmc.executebuiltin.assert_called_once()


class ShowIds(unittest.TestCase):
    def test_a_direct_listing_gets_the_shows_tmdb_id_when_served(self):
        data = showcache.build_direct('info=seasons&tmdb_type=tv&tmdb_id=5', 'k', get)
        props = showcache.show_ids(data, data['items'][0]['infoproperties'])
        self.assertEqual(props['tvshow.tmdb_id'], '5')
        self.assertEqual(props['dbtype'], 'season')

    def test_a_helper_built_value_is_kept(self):
        data = {'props': {'param.tmdb_id': '5', 'param.tmdb_type': 'tv'}}
        self.assertEqual(showcache.show_ids(data, {'tvshow.tmdb_id': 9})['tvshow.tmdb_id'], 9)
        self.assertEqual(showcache.show_ids({'props': {}}, {'dbtype': 'season'}), {'dbtype': 'season'})


class ConnectionWarm(unittest.TestCase):
    def test_the_warm_up_ends_as_an_empty_listing_not_an_error(self):
        # succeeded=False made Kodi log "Error getting ...ios_tls_warm...tmdb_id=0" at every start
        from unittest import mock
        plugin, kodi = mock.Mock(), mock.Mock()
        with mock.patch.dict(sys.modules, {'xbmcplugin': plugin, 'xbmc': kodi}), mock.patch.object(showcache, '_get', return_value={}), \
                mock.patch.object(showcache, '_api_key', return_value='k'), mock.patch('socket.getaddrinfo'):
            showcache.warm_connection(7)
        plugin.endOfDirectory.assert_called_once()
        self.assertTrue(plugin.endOfDirectory.call_args.kwargs.get('succeeded'))


if __name__ == '__main__':
    unittest.main()
