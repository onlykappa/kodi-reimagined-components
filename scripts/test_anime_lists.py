"""The anime page's lists, without Kodi and without the net (anime_lists.py, start/anime.py, windows/ui/anime.py)."""
import datetime
import importlib.util
import json
import sys
import time
import tempfile
import types
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / 'scripts'))
import shared_files  # noqa: E402
sys.path.insert(0, str(shared_files.LIB))
sys.path.insert(0, str(ROOT / 'migration/windows/ui'))
import anime_lists as lists  # noqa: E402

TODAY = datetime.date(2027, 1, 1)
NOW = 1798800000


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


page = load('anime_page_script', shared_files.BOOT / 'anime.py')


def details(ident, seasons, **more):
    return dict({'id': ident, 'name': 'Show %d' % ident, 'overview': 'A story.', 'original_language': 'ja', 'genres': [{'id': 16, 'name': 'Animation'}, {'id': 35, 'name': 'Comedy'}],
                 'first_air_date': '2026-10-03', 'poster_path': '/p%d.jpg' % ident, 'backdrop_path': '/b%d.jpg' % ident, 'popularity': 10.0,
                 'seasons': [{'season_number': n + 1, 'episode_count': size} for n, size in enumerate(seasons)],
                 'last_episode_to_air': {'air_date': '2027-01-01', 'season_number': len(seasons), 'episode_number': seasons[-1] if seasons else 0}}, **more)


class Net(object):
    """TMDb with a few made-up shows. `starts`: each season's first day; an episode a week."""

    def __init__(self, shows, starts, found):
        self.shows, self.starts, self.lists, self.asked, self.down = shows, starts, found, [], False

    def __call__(self, path, query):
        self.asked.append(path)
        if self.down:
            raise OSError('no net')
        if path == '/discover/tv':
            ids = self.lists('new' if query.get('air_date.lte') == str(TODAY) else 'season' if 'air_date.lte' in query else 'popular' if 'vote_count.gte' in query and ',' not in query['with_genres'] else 'kind')
            return {'results': [dict(id=i, name='Show %d' % i, genre_ids=[16, 35], overview='A story.', poster_path='/p.jpg', backdrop_path='/b.jpg', first_air_date='2026-10-03') for i in ids] if query['page'] == '1' else []}
        parts = path.strip('/').split('/')
        if len(parts) == 2:
            return self.shows[int(parts[1])]
        ident, number = int(parts[1]), int(parts[3])
        first = self.starts[ident][number - 1]
        size = self.shows[ident]['seasons'][number - 1]['episode_count']
        return {'episodes': [{'episode_number': n + 1, 'air_date': str(first + datetime.timedelta(days=7 * n))} for n in range(size)]}


class Lists(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.mkdtemp()
        day = datetime.date
        shows = {1: details(1, [13]), 2: details(2, [12, 12]), 3: details(3, [12, 12]), 4: details(4, [13], original_language='en'),
                 5: details(5, [5], last_episode_to_air={'air_date': '2026-12-20', 'season_number': 1, 'episode_number': 5})}
        starts = {1: [day(2026, 10, 3)], 2: [day(2025, 1, 4), day(2026, 10, 3)], 3: [day(2026, 7, 4), day(2026, 9, 26)], 5: [day(2026, 11, 22)]}       # 3: season 2 a week after season 1
        self.net = Net(shows, starts, lambda row: {'new': [5, 1, 2], 'popular': [2, 3, 4, 1], 'season': [1, 3], 'kind': [1, 2, 3]}[row])
        self.made = lists.Lists(self.net, self.folder, now=lambda: NOW, today=lambda: TODAY)

    def names(self, rows):
        return [show['id'] for show in rows]

    def test_only_sure_anime_is_listed(self):
        data = self.made.refresh()
        self.assertEqual(self.names(data['rows']['popular']), [2, 1])           # 3 cannot be told apart, 4 is not Japanese
        self.assertEqual(self.names(data['rows']['season']), [1])
        self.assertEqual(self.names(data['rows']['new']), [1, 2])               # 5 has nothing from the last seven days
        self.assertIn(data['hero']['id'], (1, 2))

    def test_the_page_opens_with_the_saved_lists(self):
        self.assertEqual(self.made.saved(), (None, False))
        self.made.refresh()
        again = lists.Lists(self.net, self.folder, now=lambda: NOW + 60, today=lambda: TODAY)
        data, fresh = again.saved()
        self.assertTrue(fresh)
        self.assertEqual(self.names(data['rows']['popular']), [2, 1])
        self.assertEqual(again.saved('de-DE'), (None, False))                   # another language: not these
        later = lists.Lists(self.net, self.folder, now=lambda: NOW + lists.FRESH + 1, today=lambda: TODAY)
        self.assertEqual(later.saved()[1], False)
        self.assertTrue(later.saved()[0])

    def test_no_net_keeps_what_was_saved(self):
        self.made.refresh()
        self.net.down = True
        self.assertRaises(lists.NoAnswer, self.made.refresh)
        self.assertTrue(self.made.saved()[0])

    def test_a_kept_answer_saves_the_questions_for_the_seasons(self):
        self.made.refresh()
        self.net.asked = []
        again = lists.Lists(self.net, self.folder, now=lambda: NOW + 60, today=lambda: TODAY)
        again.refresh()
        self.assertFalse([path for path in self.net.asked if '/season/' in path])
        self.net.shows[2] = details(2, [12, 12, 1])                             # a new season: looked at again
        self.net.starts[2].append(datetime.date(2027, 1, 1))
        again.refresh()
        self.assertEqual(len([path for path in self.net.asked if path.startswith('/tv/2/season/')]), 3)

    def test_what_people_watch_most_stands_in_the_third_row(self):
        shows, starts = {n: details(n, [12]) for n in range(1, 12)}, {n: [TODAY - datetime.timedelta(days=77)] for n in range(1, 12)}
        shows[9]['adult'] = True
        with tempfile.TemporaryDirectory() as folder:
            net = Net(shows, starts, {'new': [1], 'popular': [1, 2], 'season': [1]}.get)
            kept = lists.Lists(net, folder, now=lambda: NOW, today=lambda: TODAY)
            rows = kept.refresh(trending=['11', '9', '3', '4', '5', '6', '7'])['rows']
            self.assertEqual([show['id'] for show in rows['trending']], [11, 3, 4, 5, 6, 7])            # their order; the one for adults is out
            self.assertEqual(page.third_row(rows), (rows['trending'], True))
            self.assertEqual(page.third_row(kept.saved()[0]['rows'])[1], True)
            rows = kept.refresh(trending=['3', '4'])['rows']
            self.assertEqual(page.third_row(rows), (rows['popular'], False))                            # too few: TMDb's popular ones
            self.assertEqual(page.third_row(kept.refresh()['rows'])[1], False)

    def test_without_the_rows_worker_nothing_is_trending(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.dict(sys.modules, {'row_lists': None}):
            self.assertEqual(page.most_watched(folder), [])

    def test_the_most_watched_come_from_the_saved_row(self):
        asked, kept = [], {'items': [{'kind': ('tv', '11')}, {'kind': ('movie', '3')}, {'kind': None}, {'kind': ('tv', '4')}]}
        rows = types.SimpleNamespace(wish=lambda *a: asked.append(a), get=lambda *a: kept, key_of=lambda item: item['kind'])
        with mock.patch.dict(sys.modules, {'row_lists': rows}):
            self.assertEqual(page.most_watched('profile'), ['11', '4'])
        self.assertEqual(asked, [('profile', 'anime_trending', 'anime')])

    def test_a_kind(self):
        self.assertEqual(self.names(self.made.kind(35)), [1, 2])
        self.net.asked = []
        again = lists.Lists(self.net, self.folder, now=lambda: NOW + 60, today=lambda: TODAY)
        self.assertEqual(self.names(again.kind(35)), [1, 2])
        self.assertEqual(set(self.net.asked), {'/discover/tv'})

    def test_the_first_time_each_row_is_told_as_it_comes(self):
        told = []
        with mock.patch.object(lists, 'HEROES', 1):
            data = self.made.refresh('', (), told.append)
        self.assertEqual([list(part['rows']) for part in told], [[], ['new'], ['new', 'trending'], ['new', 'trending', 'popular'], ['new', 'trending', 'popular', 'season']])
        self.assertEqual(told[0]['hero'], data['hero'])                 # the big picture does not change once it is there
        self.assertEqual(told[-1]['rows'], data['rows'])
        self.assertEqual(page.third_row(told[1]['rows']), (None, False))      # not there yet: empty cards
        self.assertEqual(page.third_row(told[1]['rows'], True), (None, True))      # and under Simkl's name when its list is there
        self.assertEqual(page.third_row(told[2]['rows'], True), (None, False))     # too few of them are sure: TMDb's popular ones are coming
        quiet = lists.Lists(self.net, self.folder, now=lambda: NOW, today=lambda: TODAY).refresh()
        self.assertEqual(quiet['rows'], data['rows'])

    def soon(self, answers, **more):
        """kind_soon with pages that answer after so many seconds: {page: (seconds, ids or None)}."""
        def page(genre, number):
            wait, ids = answers[number]
            time.sleep(wait)
            return None if ids is None else [{'id': ident} for ident in ids]
        self.later = []
        with mock.patch.object(self.made, 'kind_page', page):
            began = time.monotonic()
            try:
                found = self.made.kind_soon(35, more.get('stop', lambda: False), self.later.append, patience=0.2)
            finally:
                self.took = time.monotonic() - began
            time.sleep(more.get('after', 0))
        return found and ([show['id'] for show in found[0]], found[1])

    def test_a_kind_shows_what_comes_first(self):
        self.assertEqual(self.soon({1: (0, [1, 2]), 2: (0, [2, 3]), 3: (0, [])}), ([1, 2, 3], True))
        self.assertEqual(self.soon({1: (0, [1, 2]), 2: (0.7, [3]), 3: (0, [4])}, after=0.7), ([1, 2, 4], False))      # the slow one is not waited for
        self.assertLess(self.took, 0.6)
        self.assertEqual([[show['id'] for show in shows] for shows in self.later], [[1, 2, 3, 4]])                       # and the whole kind is kept when it came
        self.assertEqual(self.soon({1: (0, None), 2: (0, [3]), 3: (0, [4])}), ([3, 4], False))
        self.assertEqual(self.later, [])
        with self.assertRaises(lists.NoAnswer):
            self.soon({1: (0, None), 2: (0, None), 3: (0, None)})

    def test_back_ends_the_wait_for_a_kind(self):
        began = time.monotonic()
        self.assertIsNone(self.soon({n: (1, [n]) for n in (1, 2, 3)}, stop=lambda: time.monotonic() - began > 0.2, after=1))
        self.assertLess(self.took, 0.6)
        self.assertEqual(self.later, [])                                # nothing is kept or opened afterwards

    def test_a_kind_no_show_on_the_page_has_gets_a_picture_too(self):
        rows = {'popular': [{'picture': '/p.jpg', 'kinds': [16] + [genre for genre, _ in lists.KINDS if genre != 10751]}]}
        self.assertEqual(self.made.faces(rows), {'10751': '/b1.jpg'})
        self.net.down = True
        self.assertEqual(lists.Lists(self.net, self.folder, now=lambda: NOW, today=lambda: TODAY).faces(rows), {})

    def test_continue_watching_lists_anime_only(self):
        self.net.shows[9] = {'id': 9, 'original_language': 'ja', 'genres': [{'id': 16}]}
        self.net.shows[10] = {'id': 10, 'original_language': 'en', 'genres': [{'id': 16}]}
        things = [('tv', '4'), ('tv', '1'), ('tv', '3'), ('movie', '9'), ('movie', '10')]
        self.assertEqual(self.made.watching(things), [('tv', '1'), ('movie', '9')])
        self.net.down = True                                                    # asked once, known without the net
        self.assertEqual(lists.Lists(self.net, self.folder, now=lambda: NOW + 60).watching(things), [('tv', '1'), ('movie', '9')])

    def test_seasons_of_the_year(self):
        day = datetime.date
        for given, first, last in ((day(2027, 1, 1), day(2027, 1, 1), day(2027, 3, 31)), (day(2026, 12, 31), day(2026, 10, 1), day(2026, 12, 31)),
                                   (day(2026, 5, 2), day(2026, 4, 1), day(2026, 6, 30)), (day(2026, 9, 30), day(2026, 7, 1), day(2026, 9, 30))):
            self.assertEqual(lists.season_days(given), (first, last))

    def test_a_name_in_letters_the_app_has(self):
        show = {'name': u'\u3070\u3051\u3082\u306e', 'alternative_titles': {'results': [{'iso_3166_1': 'JP', 'title': 'Bakemono'}, {'iso_3166_1': 'CN', 'title': u'\u602a\u7269'}]}}
        self.assertEqual(lists.name_of(show), 'Bakemono')
        self.assertEqual(lists.name_of({'name': u'\u3070'}), u'\u3070')

    def test_the_answers_that_come_with_the_app(self):
        kept = json.loads((shared_files.LIB / 'anime_known.json').read_text(encoding='utf-8'))
        self.assertEqual(kept['format'], lists.FORMAT)
        known = kept['known']
        self.assertGreater(len(known), 500)
        self.assertEqual(known['57041']['w'], 'off')                            # Gintama
        self.assertEqual(known['37854']['w'], 'on')                             # One Piece
        self.assertEqual(known['1429']['w'], 'table')                           # Attack on Titan


class Script(unittest.TestCase):
    def test_lines(self):
        show = lists.show_of(details(2, [12, 12], last_episode_to_air={'air_date': '2026-12-31', 'season_number': 2, 'episode_number': 9}))
        self.assertEqual(page.line_of(show), u'Animation  \u00b7  Comedy  \u00b7  2026  \u00b7  2 Seasons')
        self.assertEqual(page.came_out(show, TODAY), u'Episode 9 \u00b7 Yesterday')

    def test_play_goes_on_where_somebody_is(self):
        item = {'file': 'plugin://x/?episode=7', 'type': 'episode', 'customproperties': {'tvshow.tmdb_id': '2'}}
        cards = page.watched({'files': [item, {'file': 'y', 'type': 'movie', 'customproperties': {'tmdb_id': '3'}}, {'file': 'z', 'type': 'episode'}]})
        self.assertEqual([card[:2] for card in cards], [('tv', '2'), ('movie', '3')])
        self.assertEqual(page.first_play({'id': 2}, cards), item['file'])
        self.assertIn('tmdb_id=3&season=1&episode=1', page.first_play({'id': 3}, cards))         # the film with the same number is not the show

    def test_the_grid_reads_a_kinds_copy(self):
        cache = load('ios_cache', ROOT / 'migration/import-overlays/plugin.video.kodi.ios.watch/resources/lib/ios_cache.py')
        url = lists.KIND_LIST % 35
        self.assertEqual(page.key_of(url), cache.row_key(url))
        copy = lists.grid([lists.show_of(details(1, [13]))], url, page.key_of(url), NOW)
        kept = cache.parse(json.dumps(copy), page.key_of(url), NOW + 60)
        self.assertEqual(kept['items'][0]['path'], lists.SHOW_PAGE % 1)
        self.assertEqual(cache.content(kept['items']), 'tvshows')

    def test_it_can_be_opened(self):
        start = load('bootstrap_default', shared_files.BOOT / 'default.py')
        self.assertTrue(start.target(['x', 'anime', 'tv'])[0].endswith('anime.py'))


class Window(unittest.TestCase):
    def setUp(self):
        import anime
        self.ui = anime

    def test_both_windows(self):
        for inside in (False, True):
            root = ET.fromstring(self.ui.xml(inside).encode('utf-8'))
            idents = [node.get('id') for node in root.iter('control') if node.get('id')]
            self.assertEqual(len(idents), len(set(idents)))
            for name in ('COLUMN', 'PLAY', 'INFO', 'AGAIN', 'WATCHING', 'NEW', 'POPULAR', 'SEASON', 'KINDS'):
                self.assertIn(str(getattr(self.ui, name)), idents)
                self.assertEqual(getattr(self.ui, name), getattr(page, name))
            self.assertEqual(str(self.ui.SHOWS) in idents, inside)
            self.assertFalse([node for node in root.iter('content')])           # the script fills the lists

    def test_every_arrow_leads_to_something_there(self):
        for inside in (False, True):
            root = ET.fromstring(self.ui.xml(inside).encode('utf-8'))
            idents = {node.get('id') for node in root.iter('control')} | {'9207', '9206', '9205'}         # the bell, Settings and Power come from the phone's Home
            for node in root.iter('control'):
                for way in ('onup', 'ondown', 'onleft', 'onright'):
                    for step in node.findall(way):
                        if (step.text or '').isdigit():
                            self.assertIn(step.text, idents, '%s %s' % (node.get('id'), way))

    def test_the_rows_fit_where_the_mouse_reaches(self):
        rooms = [self.ui.home.LOOK[wide][5] for _, _, wide in self.ui.ROWS]
        self.assertLessEqual(max(rooms[n] + 20 + rooms[n + 1] for n in range(len(rooms) - 1)), 1080 - self.ui.TOP)


if __name__ == '__main__':
    unittest.main()
