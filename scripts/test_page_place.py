"""The show page keeps its place while a film plays (pages/page_place.py). Android rig, run 53272381487: after an episode and Stop the page jumped up to the season buttons."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import re
import sys
import unittest

import shared_files

sys.path.insert(0, str(shared_files.LIB))
import page_place as pp  # noqa: E402

SHOW = 'plugin://x/?info=seasons&tmdb_id=9'


class Home(dict):
    def getProperty(self, name): return self.get(name, '')
    def setProperty(self, name, value): self[name] = value
    def clearProperty(self, name): self.pop(name, None)


class Kodi:
    """A show page as Kodi keeps it: a film empties its lists, and the ring cannot go to an empty one."""

    def __init__(self, season='2', row=5, ring=60, rows=10):
        self.window, self.card, self.path, self.ring, self.calls = 'videos', False, SHOW, ring, []
        self.seasons, self.at, self.count, self.row, self.ready = ['1', '2', '3'], ['1', '2', '3'].index(season), rows, row, True

    def film(self):
        self.window, self.ready, self.ring = 'fullscreenvideo', False, 0

    def stop(self, season='2'):
        self.window, self.ring = 'videos', 50      # the seasons come first, the episodes later
        self.at, self.row = self.seasons.index(season), 1

    def getCondVisibility(self, text):
        if '|' in text:
            return any(self.getCondVisibility(part) for part in text.split(' | '))
        if ' + ' in text:
            return all(self.getCondVisibility(part) for part in text.split(' + '))
        if text.startswith('!'):
            return not self.getCondVisibility(text[1:])
        if text.startswith('Window.IsActive'):
            return self.window in text
        if text == pp.CARD:
            return self.card
        if text == 'Control.IsVisible(60)' or text == 'Container.Content(seasons)':
            return self.window == 'videos'
        return text.startswith('Control.IsVisible')

    def getInfoLabel(self, text):
        if self.window != 'videos':
            return ''
        if text == 'System.CurrentControlID':
            return str(self.ring or '')
        if text == 'Container.FolderPath':
            return self.path
        number, what = re.match(r'Container\((\d+)\)\.(.*)', text).groups()
        one = re.match(r'ListItemAbsolute\((\d+)\)\.(\w+)', what)
        if number == '50':
            return str(len(self.seasons)) if what == 'NumItems' else self.seasons[int(one.group(1))] if one else self.seasons[self.at]
        if number != '60' or not self.ready:
            return ''
        if one:
            return str(int(one.group(1)) + 1) if int(one.group(1)) < self.count else ''
        return str({'NumItems': self.count, 'CurrentItem': self.row, 'ListItem.Episode': self.row}[what])

    def executebuiltin(self, text):
        self.calls.append(text)
        ident, row = re.match(r'SetFocus\((\d+)(?:,(\d+),absolute)?\)', text).groups()
        if ident == '60' and not self.ready:
            raise AssertionError('asked to focus, but it can\'t')
        if ident == '50' and row is not None:
            self.at, self.row, self.ready = int(row), 1, False      # the other season is fetched
        if ident == '60' and row is not None:
            self.row = int(row) + 1
        self.ring = int(ident)


class Place(unittest.TestCase):
    def start(self, kodi):
        self.home, self.lines, self.now = Home(), [], 0.0
        self.place = pp.Place(kodi, self.home, self.lines.append)
        self.pass_time(1)

    def pass_time(self, seconds):
        for _ in range(int(seconds * 10)):
            self.now += .1
            self.place.look(self.now)

    def after_stop(self, kodi, season='2', slow=8):
        self.start(kodi)
        kodi.film()
        self.pass_time(30)
        self.assertEqual(self.home, {pp.AWAY: '1'})
        kodi.stop(season)
        self.pass_time(slow)
        if kodi.ready is False and season == '2':
            self.assertEqual(kodi.calls, [])      # nothing is asked of a list without rows
        kodi.ready = True

    def test_after_stop_the_episode_and_the_ring_are_back_also_with_a_slow_answer(self):
        for slow in (0, 8, 40):
            kodi = Kodi()
            self.after_stop(kodi, slow=slow)
            self.pass_time(2)
            self.assertEqual((kodi.at, kodi.row, kodi.ring, kodi.calls, self.home), (1, 5, 60, ['SetFocus(60,4,absolute)'], {}), slow)
            self.assertEqual(len(self.lines), 1)

    def test_kodi_began_at_the_first_season(self):
        kodi = Kodi()
        self.after_stop(kodi, season='1')
        self.assertEqual(kodi.calls, ['SetFocus(50,1,absolute)'])
        self.pass_time(3)
        self.assertEqual((kodi.at, kodi.row, kodi.ring, self.home), (1, 5, 60, {}))

    def test_a_film_begun_with_play_puts_the_ring_on_play_again(self):
        kodi = Kodi(ring=9002)
        self.after_stop(kodi)
        self.pass_time(3)
        self.assertEqual((kodi.row, kodi.ring), (5, 9002))

    def test_the_lists_loaded_a_second_time_right_after(self):
        kodi = Kodi()
        self.after_stop(kodi)
        self.pass_time(.4)
        kodi.ready, kodi.row, kodi.ring = False, 1, 50
        self.pass_time(2)
        kodi.ready = True
        self.pass_time(3)
        self.assertEqual((kodi.row, kodi.ring, self.home), (5, 60, {}))

    def test_a_person_who_goes_on_is_never_pulled_back(self):
        kodi = Kodi()
        self.after_stop(kodi)
        kodi.ready, kodi.ring = False, 9003      # while the episodes are on their way
        self.pass_time(1)
        kodi.ready = True
        self.pass_time(3)
        self.assertEqual((kodi.ring, kodi.calls, self.home), (9003, [], {}))
        kodi = Kodi()
        self.after_stop(kodi)
        self.pass_time(.4)
        kodi.row = 6      # one Down right after the place was given back
        self.pass_time(3)
        self.assertEqual((kodi.row, self.home), (6, {}))

    def test_another_season_chosen_while_waiting(self):
        kodi = Kodi()
        self.after_stop(kodi)
        kodi.ready = False
        self.pass_time(1)
        kodi.at, kodi.ready = 2, True
        self.pass_time(3)
        self.assertEqual((kodi.at, kodi.calls, self.home), (2, [], {}))

    def test_back_from_a_card_touches_nothing(self):
        kodi = Kodi()
        self.start(kodi)
        kodi.card = True
        self.pass_time(5)
        kodi.card, kodi.ring = False, 9003
        self.pass_time(3)
        self.assertEqual((kodi.calls, self.home), ([], {}))

    def test_another_page_or_home_forgets_the_place(self):
        kodi = Kodi()
        self.start(kodi)
        kodi.film()
        self.pass_time(1)
        kodi.window = 'home'
        self.pass_time(1)
        self.assertEqual((self.home, self.place.kept), ({}, None))
        kodi = Kodi()
        self.after_stop(kodi)
        kodi.path = 'plugin://x/?info=seasons&tmdb_id=10'
        self.pass_time(2)
        self.assertEqual((kodi.calls, self.home), ([], {}))

    def test_the_same_page_asked_for_again_is_the_same_page(self):
        kodi = Kodi()
        self.after_stop(kodi)
        kodi.path = SHOW + '&reload=123'
        self.pass_time(2)
        self.assertEqual((kodi.row, kodi.ring), (5, 60))

    def test_an_answer_that_never_comes_ends_it(self):
        kodi = Kodi()
        self.after_stop(kodi)
        kodi.ready = False
        self.pass_time(pp.WAIT + 1)
        self.assertEqual((kodi.calls, self.home), ([], {}))

    def test_an_episode_that_moved_is_found_by_its_number(self):
        kodi = Kodi(row=5)
        self.after_stop(kodi)
        self.place.kept.update(row=3, episode='5')
        self.pass_time(2)
        self.assertEqual(kodi.row, 5)


if __name__ == '__main__':
    unittest.main()
