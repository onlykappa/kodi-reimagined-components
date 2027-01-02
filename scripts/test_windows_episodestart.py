import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import unittest

import shared_files

sys.path.insert(0, str(shared_files.LIB))
import episode_start as es  # noqa: E402


def row(episode, seen='', part='', airs='', season='1'):
    return season, str(episode), seen, part, airs


class Where(unittest.TestCase):
    """Board detail-01: the white row is where you are, and Play names it."""

    def test_the_first_not_watched(self):
        self.assertEqual(es.where([row(1, '1'), row(2, '2'), row(3, '0'), row(4)]), (2, False))

    def test_one_that_was_begun_comes_before_it(self):
        self.assertEqual(es.where([row(1), row(2), row(3, '', '41')]), (2, True))

    def test_a_watched_one_with_a_rest_of_progress_does_not(self):
        self.assertEqual(es.where([row(1, '1', '97'), row(2)]), (1, False))

    def test_what_another_device_says_wins(self):
        self.assertEqual(es.where([row(1), row(2), row(3)], ('1', '3')), (2, True))
        self.assertEqual(es.where([row(1), row(2)], ('4', '2')), (0, False))      # another season

    def test_all_watched_nothing_out_or_empty_begins_at_the_first(self):
        self.assertEqual(es.where([row(1, '1'), row(2, '1')]), (0, False))
        self.assertEqual(es.where([row(1, '1'), row(2, '', '', 'Fri 8 Jan')]), (0, False))
        self.assertEqual(es.where([]), (0, False))

    def test_the_next_line_is_cut_at_its_date(self):
        self.assertEqual(es.next_line('Next: Season 7 \u00b7 Episode 1 \u00b7 Fri 15 Jan'), ('Next: Season 7 \u00b7 Episode 1', 'Fri 15 Jan'))
        self.assertEqual(es.next_line(''), ('', ''))


class Kodi:
    def __init__(self, rows, folder='plugin://x/?tmdb_id=9', downloaded=False, current='1'):
        self.rows, self.folder, self.downloaded, self.current = rows, folder, downloaded, current

    def getCondVisibility(self, name):
        if 'DownloadedShow' in name:
            return self.downloaded
        return name in ('Window.IsActive(videos)', 'Container.Content(seasons)')

    def getInfoLabel(self, name):
        if name.endswith('NumItems'):
            return str(len(self.rows))
        if name.endswith('FolderPath'):
            return self.folder
        if name.endswith('CurrentItem'):
            return self.current
        at, what = int(name.split('ListItemAbsolute(')[1].split(')')[0]), name.split('ListItemAbsolute(')[1].split(').', 1)[1]
        values = dict(zip(('Season', 'Episode', 'PlayCount', 'PercentPlayed', 'Property(KodiWin.Airs)'), self.rows[at]))
        return 'plugin://play/%d' % at if what == 'FileNameAndPath' else values.get(what, '')


class Home(dict):
    def getProperty(self, name): return self.get(name, '')
    def setProperty(self, name, value): self[name] = value
    def clearProperty(self, name): self.pop(name, None)


class Monitor:
    turns = 0

    def waitForAbort(self, _):
        self.turns += 1
        return self.turns > 4


class Run(unittest.TestCase):
    def go(self, kodi, **more):
        home, lines, chosen = Home(), [], []
        es.run(kodi, Monitor(), lines.append, select=lambda *a: chosen.append(a), home=lambda: home, **more)
        return home, lines, chosen

    def test_the_row_is_chosen_once_and_named_for_the_page(self):
        home, lines, chosen = self.go(Kodi([row(1, '1'), row(2, '', '30'), row(3)]))
        self.assertEqual(chosen, [(60, 1)])
        self.assertEqual([home['KodiWin.At.' + k] for k in ('For', 'Row', 'Season', 'Episode', 'Path', 'Resume')], ['plugin://x/?tmdb_id=9', '2', '1', '2', 'plugin://play/1', '1'])
        self.assertEqual(lines, ['Kodi Windows episodes: 3 rows, opened on row 2 (begun)'])      # numbers only

    def test_a_row_kodi_remembered_is_put_right_and_a_right_one_left_alone(self):
        self.assertEqual(self.go(Kodi([row(1), row(2)], current='2'))[2], [(60, 0)])
        self.assertEqual(self.go(Kodi([row(1), row(2)]))[2], [])

    def test_after_a_film_play_names_the_right_episode_and_the_row_is_left_alone(self):
        kodi, home, lines, chosen, turn = Kodi([row(1, '1'), row(2), row(3)]), Home(), [], [], [0]
        kodi.where = 'page'
        kodi.getCondVisibility = lambda name: kodi.where == 'film' if 'fullscreenvideo' in name else kodi.where == 'page' and name in ('Window.IsActive(videos)', 'Container.Content(seasons)')

        class Steps(Monitor):
            def waitForAbort(self, _):
                turn[0] += 1
                if turn[0] == 3:
                    kodi.where, home[es.BACK_SOON] = 'film', '1'
                if turn[0] == 5:      # back, the keeper still at work
                    kodi.where, kodi.rows, kodi.current = 'page', [row(1, '1'), row(2, '1'), row(3)], '1'
                if turn[0] == 7:
                    self.before = home['KodiWin.At.Episode']
                    home.pop(es.BACK_SOON)
                if turn[0] == 12:      # the mark of the third comes late
                    self.after = home['KodiWin.At.Episode']
                    kodi.rows = [row(1, '1'), row(2, '1'), row(3, '', '20')]
                return turn[0] > 12 + es.MARKS_LATE
        steps = Steps()
        es.run(kodi, steps, lines.append, select=lambda *a: chosen.append(a), home=lambda: home)
        self.assertEqual((steps.before, steps.after, home['KodiWin.At.Resume'], home['KodiWin.At.Row']), ('2', '3', '1', ''))
        self.assertEqual((chosen, len(lines)), ([(60, 1)], 1))

    def test_a_phone_gets_the_names_and_never_a_chosen_row(self):
        home, _, chosen = self.go(Kodi([row(1, '1'), row(2, '', '30'), row(3)]), stay=True)
        self.assertEqual([home['KodiWin.At.' + k] for k in ('For', 'Row', 'Season', 'Episode', 'Path', 'Resume')], ['plugin://x/?tmdb_id=9', '', '1', '2', 'plugin://play/1', '1'])
        self.assertEqual(chosen, [])

    def test_a_downloaded_show_says_itself_what_comes_next(self):
        home, _, chosen = self.go(Kodi([row(1, '1'), row(2)], downloaded=True))
        self.assertEqual((home.get('KodiWin.At.For'), chosen), (None, []))


if __name__ == '__main__':
    unittest.main()
