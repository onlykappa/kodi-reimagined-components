"""The Rows page of Version 1.7 (boards custom-04, 04b, 04c): what a tab starts with, how a person's own rows get the new ones, the page's presses, and that its window holds every button it needs."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import shared_files

sys.path.insert(0, str(shared_files.LIB))
sys.path.insert(0, str(ROOT / 'migration/windows/ui'))
sys.path.insert(0, str(ROOT / 'migration/windows/service.kodi.windows.bootstrap'))
import row_lists
import rows_board as rb
import rows_editor as re_
import rows_new
import rowspage as rp

SEED = ROOT / 'migration/ios/userdata' / Path(re_.NODES).parent
NAMES = lambda rows: [r['label'] for r in rows if not re_.why_not_shown(r)]
# board custom-04b, word for word (Continue Watching stands before each)
BOARD = {'movies': ['Recommended For You', 'Trending Movies', 'My Movie Library', 'Popular', 'Netflix Original Movies', 'Action', 'Comedy', 'Drama', 'Thriller', 'Horror', 'Sci-Fi', 'Family', 'Anime Movies'],
         'tv': ['New Episodes', 'Recommended For You', 'Trending Shows', 'My TV Library', 'Popular TV Shows', 'Top Rated', 'Comedy', 'Action and Adventure', 'Anime', 'Drama', 'Crime and Thriller',
                'Sci-Fi and Fantasy', 'Family Shows', 'Recently Downloaded Episodes'],
         'home': ['New Episodes', 'Recommended For You', 'Trending This Week', 'Recently Downloaded Movies', 'Recently Downloaded TV', 'Netflix Originals', 'Netflix Original Movies', 'Disney+ Originals',
                  'Prime Video Originals', 'Apple TV+ Originals', 'HBO Originals', 'Max Originals', 'Local library']}


class UI(object):
    def __init__(self, yes=True, name='', folder='', pick=-1):
        self.yes, self.name, self.folder, self.pick, self.said = yes, name, folder, pick, []

    def confirm(self, heading, text):
        self.said.append((heading, text))
        return self.yes

    def notify(self, text):
        self.said.append(text)

    def text(self, heading, default):
        return self.name

    def menu(self, names):
        self.said.append(names)
        return self.pick

    def browse(self, heading):
        return self.folder

    def sign_in(self, source):
        self.said.append('sign in ' + source)


class Rows(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.profile = Path(self.folder.name)
        self.nodes = self.profile / Path(re_.NODES).parent
        shutil.copytree(SEED, self.nodes)

    def load(self, key):
        return re_.load(self.profile, re_.tab(key)[2])

    def board(self, signed=True, **ui):
        rows_new.upgrade(self.profile)
        return rb.Board(self.profile, UI(**ui), lambda source: signed)

    def test_a_new_app_starts_with_the_rows_of_the_board(self):
        rows_new.packaged(self.nodes)
        for key, names in BOARD.items():
            self.assertEqual(NAMES(self.load(key)), names, key)

    def test_an_untouched_older_app_gets_the_same_lists_as_a_new_one(self):
        other = self.profile / 'new'
        shutil.copytree(SEED, other)
        rows_new.packaged(other)
        rows_new.upgrade(self.profile)
        for _, _, lst in re_.TABS:
            self.assertEqual(json.loads((other / Path(re_.NODES % lst).name).read_text(encoding='utf-8')), re_.load(self.profile, lst))
        self.assertEqual(rows_new.upgrade(self.profile), [])

    def test_rows_a_person_changed_keep_their_order_and_get_the_new_ones_on_top(self):
        rows = self.load('home')
        at = lambda name: next(n for n, r in enumerate(rows) if r['label'] == name)
        rows = re_.rename(rows, at('Disney+ Originals'), 'Mine')
        rows = [re_.set_on(r, False) if r['label'] == 'HBO Originals' else r for r in rows]
        re_.save(self.profile, 'homewidgets', rows)
        rows_new.upgrade(self.profile)
        now = self.load('home')
        self.assertEqual(NAMES(now)[:5], ['New Episodes', 'Recommended For You', 'Trending This Week', 'Recommended Movies For You', 'Recommended Shows For You'])      # their Trakt rows were on: they stay
        self.assertIn('Mine', NAMES(now))
        self.assertFalse(re_.is_on(next(r for r in now if r['label'] == 'HBO Originals')))
        re_.restore(self.profile, 'homewidgets')
        self.assertEqual(NAMES(self.load('home')), BOARD['home'])

    def test_a_new_row_that_was_switched_off_or_taken_away_does_not_come_back(self):
        board = self.board()
        board.toggle('home', board.shown('home')[0])
        rows_new.upgrade(self.profile)
        self.assertFalse(re_.is_on(next(r for r in self.load('home') if r['label'] == 'New Episodes')))

    def test_ok_switches_a_row_and_the_arrows_keep_the_focus_on_it(self):
        board = self.board()
        board.click(rb.ROW + 2)
        self.assertEqual(board.props()['rw.2.on'], '')
        self.assertEqual(board.click(rb.UP + 2), rb.DOWN + 1)      # first now: its ▲ is gone, the focus goes to ▼
        self.assertEqual(board.props()['rw.1.title'], 'Recommended For You')
        self.assertEqual(board.click(rb.DOWN + 1), rb.DOWN + 2)
        last = len(board.shown('home'))
        self.assertEqual(board.click(rb.DOWN + last - 1), rb.UP + last)
        self.assertIsNone(board.click(rb.DOWN + last))
        self.assertEqual((board.props()['rw.1.up'], board.props()['rw.%d.down' % last], board.props()['rw.0.lock']), ('', '', '1'))

    def test_continue_watching_has_no_press(self):
        board = self.board()
        before = self.load('home')
        for ident in (rb.ROW, rb.UP, rb.DOWN, rb.CELL):
            board.click(ident)
        self.assertEqual((self.load('home'), board.changed), (before, False))

    def test_add_rows_puts_the_row_at_the_bottom_of_the_tab_one_came_from_and_takes_it_away_again(self):
        board = self.board()
        board.click(rb.TAB + 1)
        self.assertEqual(board.click(rb.ADD), rb.SOURCE)
        self.assertEqual(board.props()['rw.add.0.title'], 'Recommended Movies')
        self.assertEqual({v for k, v in board.props().items() if k.startswith('rw.add.') and k.endswith('.on')}, {''})      # all off
        board.click(rb.ADD_ROW)
        self.assertEqual((NAMES(self.load('movies'))[-1], board.props()['rw.add.0.on']), ('Recommended Movies', '1'))
        board.click(rb.ADD_ROW)
        self.assertEqual(NAMES(self.load('movies')), BOARD['movies'])
        self.assertFalse(board.back())
        self.assertTrue(board.back())

    def test_a_trakt_row_that_is_off_goes_on_at_the_bottom(self):
        board = self.board()
        board.click(rb.ADD)
        board.click(rb.ADD_ROW)
        board.toggle('home', board.shown('home')[-1])
        board.toggle('home', board.shown('home')[0])
        board.click(rb.ADD_ROW)
        self.assertEqual(NAMES(self.load('home')), BOARD['home'] + ['Recommended Movies'])

    def test_sign_in_shows_only_where_one_is_missing(self):
        board = self.board(signed=False)
        board.click(rb.ADD)
        self.assertEqual(board.props()['rw.sign'], 'Sign in to Trakt')
        board.click(rb.SIGN)
        board.click(rb.SOURCE + 1)
        self.assertEqual(board.props()['rw.sign'], 'Sign in to Simkl')
        self.assertTrue(all('Simkl' in name for name, _ in board.offers()))      # their rule
        board.click(rb.SOURCE + 2)
        self.assertEqual((board.props()['rw.sign'], board.ui.said), ('', ['sign in trakt']))
        self.assertEqual(self.board().props()['rw.sign'], '')

    def test_each_row_of_ours_has_its_own_mark_and_the_week_is_one_row(self):
        for key, rows in rows_new.COMES.items():
            for name, path in rows:
                row = path.split('row&row=')[1].split('&')[0]
                self.assertTrue(path.endswith('&page=%s&stamp=$INFO[Window(Home).Property(KodiIOS.RowStamp.%s)]' % (key, row)), name)      # as row_lists.path says it
        old = re_.TMDB % ('trending_week', 'movie')      # a list that took TMDb Helper's own week before keeps it and gets no second one
        rows = rows_new.with_new('movies', [{'label': 'Trending Movies', 'path': old}], False)
        self.assertEqual([r['label'] for r in rows], ['Recommended For You', 'Trending Movies'])
        self.assertNotIn(old, [path for _, path in rows_new.offers('movies', 'more')])
        self.assertIn(old, [path for _, path in rows_new.offers('home', 'more')])      # on Home the week is one mixed row, this one only films

    def test_every_list_of_trakt_fits_its_tab(self):
        every = [name for name, _, _ in rows_new.TRAKT]
        self.assertEqual(every, ['Recommended Movies', 'Recommended Shows', 'Because You Watched', 'Watchlist', 'Coming Up', 'Most Watched This Week', 'Trending Now', 'Most Anticipated', 'Box Office'])
        self.assertEqual([n for n, _ in rows_new.offers('home', 'trakt')], every)
        self.assertEqual([n for n in every if n not in dict(rows_new.offers('movies', 'trakt'))], ['Recommended Shows', 'Coming Up'])
        self.assertEqual([n for n in every if n not in dict(rows_new.offers('tv', 'trakt'))], ['Recommended Movies', 'Box Office'])
        for key in ('home', 'movies', 'tv'):
            for source in rb.SOURCES:
                paths = [rows_new._same(path) for _, path in rows_new.offers(key, source)]
                self.assertEqual(len(paths), len(set(paths)), (key, source))
                self.assertLessEqual(len(paths), rb.ADDS)

    def test_a_new_row_loads_again_when_its_own_titles_are_ready(self):
        """Every row of ours carries its own mark, the one row_worker.py turns. One mark for all was never turned: an empty row stayed empty."""
        every = [pair for key in ('home', 'movies', 'tv') for pair in rows_new.COMES[key] + tuple(p for source in rb.SOURCES for p in rows_new.offers(key, source))]
        ours = {path for _, path in every if row_lists.row_of(path) or 'action=row' in path}
        self.assertEqual({row_lists.row_of(path) for path in ours}, set(row_lists.ROWS) - {'anime_trending'})      # the anime page asks for that one itself
        for path in ours:
            page = path.split('&page=')[1].split('&')[0]
            self.assertIn(page, ('home', 'movies', 'tv'))
            self.assertEqual(path, row_lists.path(row_lists.row_of(path), page))

    def test_a_folder_of_ones_own(self):
        board = self.board(folder='plugin://plugin.video.example/?list=1', name='Mine')
        board.click(rb.ADD)
        board.click(rb.SOURCE + 2)
        board.click(rb.ADD_ROW + len(board.offers()) - 1)
        self.assertEqual((NAMES(self.load('home'))[-1], self.load('home')[-2]['label'] == 'Mine' or 'Mine' in NAMES(self.load('home'))), ('Mine', True))

    def test_the_small_menu_keeps_name_style_and_delete(self):
        board = self.board(pick=0, name='New name')
        board.menu(1)
        self.assertEqual(NAMES(self.load('home'))[0], 'New name')
        board.ui.pick = 1
        board.menu(1)
        self.assertEqual(re_.style_name(board.rows['home'][board.shown('home')[0]]), 'Landscape')
        board.ui.pick = 2
        board.menu(1)
        self.assertEqual(NAMES(self.load('home'))[0], 'Recommended For You')
        board.menu(0)

    def test_reset_takes_one_tab_or_all(self):
        board = self.board()
        for key in ('home', 'movies'):
            board.toggle(key, board.shown(key)[0])
        board.click(rb.RESET)
        self.assertTrue(re_.is_on(board.rows['home'][board.shown('home')[0]]))
        self.assertFalse(re_.is_on(board.rows['movies'][board.shown('movies')[0]]))
        self.assertEqual(board.click(rb.TAB + rb.ALL), rb.TAB + rb.ALL + rb.NARROW)
        board.click(rb.RESET + rb.NARROW)
        self.assertEqual((NAMES(self.load('movies')), board.ui.said[-1][0]), (BOARD['movies'], 'Reset all tabs'))
        self.assertTrue(re_.is_on(board.rows['movies'][board.shown('movies')[0]]))

    def test_all_shows_every_tab_and_each_cell_switches_its_own_row(self):
        board = self.board()
        board.click(rb.TAB + rb.ALL)
        props = board.props()
        self.assertEqual([props['rw.head.%d' % c] for c in range(3)], ['Home', 'Movies', 'TV'])
        board.click(rb.CELL + rb.NARROW + 2)
        self.assertEqual((board.props()['rw.all.1.2.title'], board.props()['rw.all.1.2.on']), ('Trending Movies', ''))

    def test_what_is_gone_is_cleared(self):
        board = self.board()
        many = board.props()
        board.click(rb.TAB + rb.ALL)
        self.assertEqual(board.props()['rw.3.title'], '')
        self.assertTrue(many['rw.3.title'])


class Window(unittest.TestCase):
    def setUp(self):
        self.root = ET.fromstring(rp.page())
        self.ids = [int(c.get('id')) for c in self.root.iter('control') if c.get('id')]

    def test_every_button_is_there_once(self):
        self.assertEqual(len(self.ids), len(set(self.ids)))
        wanted = [rb.BACK, rb.ADD, rb.RESET, rb.ADD + rb.NARROW, rb.RESET + rb.NARROW, rb.SIGN] + [rb.SOURCE + n for n in range(len(rb.SOURCES))]
        wanted += [rb.TAB + n + more for n in range(rb.ALL + 1) for more in (0, rb.NARROW)]
        wanted += [first + n for n in range(rb.SLOTS) for first in (rb.ROW, rb.UP, rb.DOWN)] + [rb.ADD_ROW + n for n in range(rb.ADDS)]
        wanted += [rb.CELL + rb.NARROW * c + n for c in range(rb.ALL) for n in range(rb.SLOTS)]
        self.assertEqual([i for i in wanted if i not in self.ids], [])

    def test_the_ring_can_follow_a_row_that_moved_and_right_finds_a_row(self):
        """Seen in Kodi, 2027-01-01: the arrows of a row one is not on were hidden, and Kodi gives nothing hidden the focus; Right from a tab led to the locked first row and stopped."""
        root = ET.fromstring(rp.page())
        parent = {c: q for q in root.iter() for c in q}
        ids = {int(c.get('id')): c for c in root.iter('control') if c.get('type') == 'button'}
        for ident in (rp.UP + 3, rp.DOWN + 3):
            node = ids[ident]
            while node in parent:
                self.assertNotIn('HasFocus', node.findtext('visible') or '', ident)
                node = parent[node]
        self.assertEqual({ids[rp.TAB + n].findtext('onright') for n in range(4)}, {str(rp.ROW + 1)})
        self.assertEqual(ids[rp.SOURCE].find('onright').text, str(rp.SIGN))

    def test_the_tabs_are_those_of_the_page(self):
        self.assertEqual([key for key, _ in rp.TABS], [key for key, _ in rb.TABS] + ['all'])
        self.assertEqual(tuple(key for key, _, _ in rp.SOURCES), rb.SOURCES)

    def test_every_way_out_of_a_button_leads_to_something(self):
        for c in self.root.iter('control'):
            for way in ('onup', 'ondown', 'onleft', 'onright'):
                for step in c.findall(way):
                    if (step.text or '').isdigit():
                        self.assertIn(int(step.text), self.ids, (c.get('id'), way))


if __name__ == '__main__':
    unittest.main()
