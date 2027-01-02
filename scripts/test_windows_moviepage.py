"""Version 1.7: the movie page, the show page's new parts and the Info page settings (boards detail-01 and custom-09), as far as they can be told without Kodi."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import datetime
import json
import re
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest.mock import Mock

ROOT = Path(__file__).resolve().parents[1]
for part in ('migration/windows', 'migration/windows/service.kodi.windows.bootstrap', 'migration/windows/ui'):
    sys.path.insert(0, str(ROOT / part))
import info_page  # noqa: E402
import infopage  # noqa: E402
import moviepage  # noqa: E402
import page_scroll  # noqa: E402
import page_wash  # noqa: E402
import reimagined_wordsui as wordsui  # noqa: E402
import showpage  # noqa: E402,F401
import shared_files  # noqa: E402
sys.path.insert(0, str(shared_files.LIB))
import upcoming  # noqa: E402


class Settings(unittest.TestCase):
    def test_the_settings_page_the_movie_page_and_the_show_page_read_the_same_things(self):
        self.assertEqual(info_page.KEYS, moviepage.KEYS)
        self.assertEqual(page_scroll.KEYS, moviepage.KEYS)
        self.assertEqual(info_page.OFF, moviepage.OFF)
        self.assertEqual(info_page.PLACE, moviepage.PLACE)
        self.assertEqual(info_page.WINDOW, infopage.NAME)
        self.assertEqual([getattr(info_page, n) for n in ('BACK', 'ROW', 'UP', 'DOWN', 'RESET', 'MOVIE', 'SHOW')], [getattr(infopage, n) for n in ('BACK', 'ROW', 'UP', 'DOWN', 'RESET', 'MOVIE', 'SHOW')])

    def test_nothing_set_or_nonsense_is_the_boards_order(self):
        self.assertEqual(info_page.order(lambda _: ''), list(info_page.KEYS))
        self.assertEqual(info_page.order(lambda _: 'cast'), list(info_page.KEYS))

    def test_a_part_moves_one_place_and_stops_at_the_ends(self):
        self.assertEqual(info_page.moved(info_page.KEYS, 0, 1), (['crew', 'cast', 'similar', 'videos'], 1))
        self.assertEqual(info_page.moved(info_page.KEYS, 0, -1), (list(info_page.KEYS), 0))
        self.assertEqual(info_page.moved(info_page.KEYS, 3, 1), (list(info_page.KEYS), 3))

    def test_what_is_kept_is_read_back_and_the_first_order_leaves_nothing_behind(self):
        parts, kept = ['videos', 'crew', 'cast', 'similar'], {}
        for line in info_page.keep(parts):
            name, value = re.match(r'Skin\.SetString\((.+),(.+)\)$', line).groups()
            kept[name] = value
        self.assertEqual(info_page.order(lambda name: kept.get(name, '')), parts)
        self.assertTrue(all(line.startswith('Skin.Reset(') for line in info_page.keep(info_page.KEYS)))

    def test_reset_clears_everything_the_page_keeps(self):
        self.assertEqual(len(set(info_page.SETTINGS)), 8)


class Drawn(unittest.TestCase):
    def setUp(self):
        self.root = ET.fromstring(infopage.xml())
        self.ids = {int(c.get('id')) for c in self.root.iter('control') if c.get('id')}

    def test_every_way_leads_to_something_and_nothing_is_twice(self):
        every = [c.get('id') for c in self.root.iter('control') if c.get('id')]
        self.assertEqual(len(every), len(set(every)))
        for control in self.root.iter('control'):
            for tag in ('onup', 'ondown', 'onleft', 'onright'):
                for way in control.findall(tag):
                    self.assertIn(int(way.text), self.ids, (control.get('id'), tag))

    def test_every_key_control_can_be_reached_from_the_first_row(self):
        ways = {int(c.get('id')): [int(w.text) for t in ('onup', 'ondown', 'onleft', 'onright') for w in c.findall(t)] for c in self.root.iter('control') if c.get('type') == 'button' and c.get('id')}
        seen, todo = set(), [infopage.ROW]
        while todo:
            at = todo.pop()
            if at not in seen:
                seen.add(at)
                todo += ways.get(at, [])
        self.assertEqual(seen, set(ways))

    def test_the_example_shows_a_part_once_at_its_place_and_only_when_it_is_on(self):
        shown = [v.text for v in self.root.iter('visible') if v.text and '.key)' in v.text]
        self.assertEqual(len(shown), 2 * 16)
        self.assertTrue(all('.on))' in v for v in shown))


class Rows(unittest.TestCase):
    def test_each_place_shows_one_part_and_an_unset_place_the_boards(self):
        for place in range(4):
            unset = [key for key in moviepage.KEYS if 'IsEmpty' in moviepage.at_place(place, key)]
            self.assertEqual(unset, [moviepage.KEYS[place]])
        ids = [i for place in moviepage.row_ids() for i in place] + [moviepage.COLLECTION]
        self.assertEqual(len(ids), len(set(ids)))


class Wash(unittest.TestCase):
    def test_a_picture_becomes_a_dark_soft_one_darkest_at_the_left(self):
        import io
        from PIL import Image
        raw = io.BytesIO()
        Image.new('RGB', (1280, 720), (200, 120, 40)).save(raw, 'JPEG')
        out = Image.open(io.BytesIO(page_wash.paint(raw.getvalue()))).convert('L')
        self.assertEqual(out.size, page_wash.DRAWN)
        left, right = out.getpixel((2, 108)), out.getpixel((360, 108))
        self.assertLess(left, 40)
        self.assertTrue(left < right < 130)

    def test_only_tmdbs_own_pictures_are_asked_for_small(self):
        self.assertEqual(page_wash.small('https://image.tmdb.org/t/p/original/a.jpg'), 'https://image.tmdb.org/t/p/w300/a.jpg')
        self.assertEqual(page_wash.small('C:/film/fanart.jpg'), 'C:/film/fanart.jpg')

    def test_with_no_such_page_open_it_asks_one_thing_and_does_nothing(self):
        kodi, monitor = Mock(), Mock()
        kodi.getCondVisibility.return_value = False
        monitor.waitForAbort.side_effect = [False] * 5 + [True]      # the wait at the start, four looks, the end
        page_wash.run(kodi, Mock(), Mock(), monitor, 'nowhere', Mock())
        self.assertEqual(kodi.getCondVisibility.call_count, 4)
        kodi.getInfoLabel.assert_not_called()

    def test_long_titles_are_told_from_short_ones(self):
        self.assertLess(page_wash.width('Inception'), page_wash.LONG_FROM)
        self.assertGreater(page_wash.width('Night of the Living Dead: The Whole Story'), page_wash.LONG_FROM)


class Upcoming(unittest.TestCase):
    def test_at_most_four_rows_with_a_capital_and_old_ones_are_wiped(self):
        bell, window = Mock(), Mock()
        bell.sheet_rows.return_value = [{'day': str(n), 'month': 'JAN', 'title': 'Episode %d' % n, 'sub': '', 'chip': 'in %d days' % n} for n in range(1, 7)]
        self.assertEqual([r['chip'] for r in upcoming.rows(bell, [])], ['In 1 days', 'In 2 days', 'In 3 days', 'In 4 days'])
        bell.sheet_rows.return_value = bell.sheet_rows.return_value[:1]
        upcoming.write(window, bell, {'season': 1}, [1], None, {'alert': True, 'auto': False})
        said = dict(c.args for c in window.setProperty.call_args_list)
        self.assertEqual((said['KodiWin.Up.1.title'], said['KodiWin.Up.2.title'], said['KodiWin.Up.Alert'], said['KodiWin.Up.Auto']), ('Episode 1', '', '1', ''))

    def test_no_network_says_so_and_does_not_raise(self):
        lookup = Mock()
        lookup.upcoming.side_effect = OSError
        self.assertEqual(upcoming.facts(Mock(), lookup, '1'), (None, [], None))

    def opened(self, focus='9112', path='show', second=False, begun='9112', **more):
        """Runs Upcoming against a small made-up Kodi. `focus` and `path`: where the person is when TMDb has answered."""
        props, calls, now = {}, [], {'focus': begun, 'path': 'show'}

        class Window:
            def __init__(self, ident): self.ident = ident
            def getProperty(self, key): return props.get((self.ident, key), '')
            def setProperty(self, key, value): props[self.ident, key] = value
            def clearProperty(self, key): props.pop((self.ident, key), None)
        xbmc, gui, vfs, bell, lookup = Mock(), Mock(), Mock(), Mock(), Mock()
        gui.Window = Window
        xbmc.getInfoLabel = lambda label: now['path'] if 'FolderPath' in label else now['focus']
        xbmc.executebuiltin = calls.append
        bell.switches.return_value = {'alert': False, 'auto': False, 'on': False}
        bell.sheet_rows.return_value = [{'day': '8', 'month': 'JAN', 'title': 'E', 'sub': '', 'chip': 'in 7 days'}]
        lookup.released.return_value, lookup.episodes.return_value = [], []
        words = ['open', 'tmdb=7', 'title=T']
        during = []

        def asked(tmdb):
            during.append((props.get((10025, upcoming.VIEW)), props.get((10000, upcoming.BUSY))))
            if second:
                self.assertIsNone(upcoming.run(words, xbmc, gui, vfs, bell, lookup))
            now.update(focus=focus, path=path)
            return {'season': 1, 'episode': 2}
        lookup.upcoming.side_effect = asked
        upcoming.run(words, xbmc, gui, vfs, bell, lookup, **more)
        self.assertEqual(during, [('1', '7')])      # the page had opened with its circle before TMDb was asked, and only once
        self.assertNotIn((10000, upcoming.BUSY), props)
        return calls, props

    def test_the_page_answers_at_once_and_the_ring_follows_only_somebody_who_waited(self):
        self.assertEqual(self.opened()[0], ['SetFocus(9131)'])
        self.assertEqual(self.opened(focus='9002')[0], [])
        self.assertEqual(self.opened(path='another show')[0], [])

    def test_on_a_phone_the_ring_is_never_moved(self):
        self.assertEqual(self.opened(begun='9121')[0], ['SetFocus(9112)', 'SetFocus(9131)'])
        calls, props = self.opened(begun='9121', ring=False)
        self.assertEqual((calls, props[10025, upcoming.VIEW], props[10000, 'KodiWin.Up.1.title']), ([], '1', 'E'))

    def test_a_second_press_while_it_looks_does_nothing(self):
        calls, props = self.opened(second=True)
        self.assertEqual((calls, props[10025, upcoming.VIEW]), (['SetFocus(9131)'], '1'))

    def test_the_second_half_of_a_double_press_changes_nothing(self):
        window = Mock()
        window.getProperty.return_value = '100.00'
        self.assertEqual([upcoming.doubled(window, now) for now in (100.3, 100.8, 99)], [True, False, False])
        window.getProperty.return_value = ''
        self.assertFalse(upcoming.doubled(window))

    def test_moved_aside_means_wholly_off_the_screen(self):
        """The phone's season list is parked far to the left of the page: a slide of 4000 brought it back in over Upcoming (seen 2027-01-01)."""
        import re
        import showpage
        import portrait
        aside = int(re.search(r'end="(\d+),0"', showpage.ASIDE)[1])
        parked = [int(x) for x in re.findall(r'<left>(-\d{4})</left>', portrait.video_nav('<window><defaultcontrol>50</defaultcontrol><controls/></window>'))] + [-3840]
        self.assertTrue(all(x + aside > 1920 + 420 for x in parked), (aside, parked))


class Airs(unittest.TestCase):
    def test_only_a_day_still_to_come_is_named(self):
        import showcache
        today = datetime.date(2027, 1, 1)
        self.assertEqual(showcache.airs_on('2027-01-01', today), '')
        self.assertEqual(showcache.airs_on('2019-04-04', today), '')
        self.assertEqual(showcache.airs_on('', today), '')
        self.assertIn('8', showcache.airs_on('2027-01-08', today))

    def test_an_episode_of_the_last_week_is_new(self):
        import showcache
        today = datetime.date(2027, 1, 8)
        self.assertEqual([showcache.is_new(d, today) for d in ('2027-01-08', '2027-01-02', '2027-01-01', '2027-01-09', '', None)], [True, True, False, False, False, False])


class Words(unittest.TestCase):
    def test_every_new_word_is_in_the_app_or_in_this_branchs_list(self):
        ours = {row[0]: row for row in json.loads((ROOT / 'scripts/words-1.7-movie.json').read_text(encoding='utf-8'))}
        self.assertTrue(all(len(row) == 6 and all(row) for row in ours.values()))
        for name in ('moviepage', 'showpage', 'infopage', 'show', 'title'):
            for text in re.findall(r"maybe\('([^']+)'\)", (ROOT / 'migration/windows/ui' / (name + '.py')).read_text(encoding='utf-8')):
                text = text.replace('\\u00b7', '\u00b7')
                if text not in ours:
                    wordsui.X(text)


if __name__ == '__main__':
    unittest.main()
