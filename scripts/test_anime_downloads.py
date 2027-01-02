"""One episode out of a pack, for a download to Google Drive (debrid_drive.choose_files): the same episode streaming would take, or none.
The packs are made up, named the way releases are; TMDb's facts are those of the fixture. No site, no debrid service, no TMDb is asked."""
import json
import sys
import unittest
import urllib.parse
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / 'scripts'))
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import shared_files  # noqa: E402
sys.path.insert(0, str(shared_files.LIB))
import alldebrid  # noqa: E402
import debrid_drive  # noqa: E402
import source_match  # noqa: E402

SAVED = next(path for path in (ROOT / 'scripts/fixtures/anime_facts.json', ROOT / 'scripts/fixtures/anime_episode_facts.json') if path.is_file())      # 1.7 has the first, 1.6 the second
FACTS = {ident: fact.get('details', fact) for ident, fact in json.loads(SAVED.read_text(encoding='utf-8')).items()}
BLEACH, INUYASHA, HERO, JOJO, ONE_PIECE = '30984', '35610', '65930', '45790', '37854'


def answer(url, timeout=None):
    path = urllib.parse.urlsplit(url).path.split('/')
    return json.dumps(FACTS[path[3]] if path[2] == 'tv' and len(path) == 4 and path[3] in FACTS else {'results': []})


def dead(url, timeout=None):
    raise OSError('no internet')


def run(pattern, numbers):
    return [pattern % n for n in numbers]


def seasons(pattern, sizes, first=1):
    """Names that start at 1 in every season."""
    return [pattern % (first + k, n) for k, size in enumerate(sizes) for n in range(1, size + 1)]


def job(show, season, episode, name='', kind='episode', **more):
    return dict({'kind': kind, 'show_tmdb': show, 'season': str(season), 'episode': str(episode), 'title': FACTS[show]['name'], 'name': name, 'offset': None}, **more)


# what releases of these shows look like: (the torrent's name, its files)
OLD_BLEACH = ('[Group] Bleach (2004-2012) Complete', ['Season %02d/Bleach S%02dE%02d.mkv' % (s, s, e) for s, size in enumerate((20, 21, 22, 28), 1) for e in range(1, size + 1)])
BLEACH_RUN = ('[Group] Bleach 001-406', run('[Group] Bleach - %03d [1080p].mkv', range(1, 407)))
WAR = ('[Group] Bleach Thousand-Year Blood War', run('[Group] Bleach - Thousand-Year Blood War - %02d [1080p].mkv', range(1, 27)))
BLEACH_17 = ('Bleach S17 1080p', run('Bleach S17E%02d 1080p.mkv', range(1, 27)))
OLD_INUYASHA = ('[Group] InuYasha Complete', ['InuYasha S%02dE%02d.mkv' % (s, e) for s, size in enumerate((27, 27, 28), 1) for e in range(1, size + 1)])
FINAL = ('[Group] InuYasha The Final Act', run('[Group] InuYasha - The Final Act - %02d.mkv', range(1, 27)))
INUYASHA_RUN = ('[Group] InuYasha 001-193', run('[Group] InuYasha - %03d.mkv', range(1, 194)))
HERO_RUN = ('[Group] Boku no Hero Academia 001-170', run('[Group] Boku no Hero Academia - %03d.mkv', range(1, 171)))
HERO_2 = ('My Hero Academia S02 1080p', run('My Hero Academia S02E%02d 1080p.mkv', range(1, 26)))
GOLDEN = ("[Group] JoJo's Bizarre Adventure Golden Wind", run("[Group] JoJo's Bizarre Adventure - Golden Wind - %02d.mkv", range(1, 40)))
PHANTOM = ("[Group] JoJo's Bizarre Adventure (2012)", run("[Group] JoJo's Bizarre Adventure (2012) - %02d.mkv", range(1, 27)))
PIECE = ('[Group] One Piece 1086-1180', run('[Group] One Piece - %04d.mkv', range(1086, 1181)))

CASES = [      # show, season and episode on TMDb, pack, the file or None
    (BLEACH, 2, 5, OLD_BLEACH, None), (BLEACH, 2, 5, BLEACH_RUN, '[Group] Bleach - 371 [1080p].mkv'), (BLEACH, 2, 5, WAR, '[Group] Bleach - Thousand-Year Blood War - 05 [1080p].mkv'),
    (BLEACH, 2, 5, BLEACH_17, 'Bleach S17E05 1080p.mkv'), (BLEACH, 1, 5, WAR, None), (BLEACH, 1, 25, BLEACH_RUN, '[Group] Bleach - 025 [1080p].mkv'), (BLEACH, 1, 5, BLEACH_17, None),
    (INUYASHA, 2, 5, OLD_INUYASHA, None), (INUYASHA, 2, 5, FINAL, '[Group] InuYasha - The Final Act - 05.mkv'), (INUYASHA, 2, 5, INUYASHA_RUN, '[Group] InuYasha - 172.mkv'),
    (INUYASHA, 1, 5, FINAL, None), (INUYASHA, 1, 32, INUYASHA_RUN, '[Group] InuYasha - 032.mkv'),
    (HERO, 2, 14, HERO_RUN, '[Group] Boku no Hero Academia - 027.mkv'), (HERO, 2, 1, HERO_RUN, '[Group] Boku no Hero Academia - 014.mkv'), (HERO, 2, 14, HERO_2, 'My Hero Academia S02E14 1080p.mkv'),
    (HERO, 1, 5, HERO_2, None), (HERO, 3, 1, HERO_2, None),
    (JOJO, 1, 5, GOLDEN, None), (JOJO, 1, 5, PHANTOM, "[Group] JoJo's Bizarre Adventure (2012) - 05.mkv"), (ONE_PIECE, 23, 1161, PIECE, '[Group] One Piece - 1161.mkv')]


class Downloads(unittest.TestCase):
    def setUp(self):
        source_match._cache.clear()
        self.before = debrid_drive.EXPECTED[0], debrid_drive.OFFSET[0]
        self.addCleanup(lambda: (debrid_drive.EXPECTED.__setitem__(0, self.before[0]), debrid_drive.OFFSET.__setitem__(0, self.before[1]), source_match._cache.clear()))
        patch = mock.patch.object(source_match, '_save_cache', lambda *a, **k: None, create=True)
        patch.start()
        self.addCleanup(patch.stop)
        debrid_drive.EXPECTED[0] = debrid_drive.expected_lookup(answer, 'x')
        debrid_drive.OFFSET[0] = lambda job: sum(s['episode_count'] for s in FACTS[job['show_tmdb']]['seasons'] if 0 < s['season_number'] < int(job['season']))

    def take(self, work, names):
        return [f[0] for f in debrid_drive.choose_files([(name, 1000 + n, 'link%d' % n) for n, name in enumerate(names)], work)]

    def test_the_episode_or_none(self):
        for show, season, episode, (name, names), right in CASES:
            with self.subTest('%s S%02dE%02d out of %s' % (FACTS[show]['name'], season, episode, name)):
                self.assertEqual(self.take(job(show, season, episode, name), names), [right] if right else [])

    def test_golden_wind_is_found_in_its_own_season(self):
        number = [s['season_number'] for s in FACTS[JOJO]['seasons'] if s['episode_count'] == 39][1]      # the first of 39 is Diamond Is Unbreakable
        self.assertEqual(self.take(job(JOJO, number - 1, 5, GOLDEN[0]), GOLDEN[1]), [])
        self.assertEqual(self.take(job(JOJO, number, 5, GOLDEN[0]), GOLDEN[1]), [GOLDEN[1][4]])

    def test_a_name_the_app_made_says_nothing_about_the_files(self):
        self.assertEqual(self.take(job(BLEACH, 2, 5, 'Bleach S02E05'), BLEACH_17[1]), ['Bleach S17E05 1080p.mkv'])
        self.assertEqual(self.take(job(BLEACH, 2, 5, 'a' * 40), BLEACH_17[1]), ['Bleach S17E05 1080p.mkv'])

    def test_a_whole_season(self):
        self.assertEqual(self.take(job(BLEACH, 2, '', WAR[0], 'season'), WAR[1]), WAR[1])
        self.assertEqual(self.take(job(BLEACH, 2, '', OLD_BLEACH[0], 'season'), OLD_BLEACH[1]), [])
        self.assertEqual(self.take(job(BLEACH, 2, '', BLEACH_17[0], 'season', episodes=[3, 4]), BLEACH_17[1]), BLEACH_17[1][2:4])
        self.assertEqual(self.take(job(HERO, 2, '', HERO_2[0], 'season'), HERO_2[1]), HERO_2[1])

    def test_without_tmdb_such_a_show_waits_and_others_go_on(self):
        debrid_drive.EXPECTED[0] = debrid_drive.expected_lookup(dead, 'x')
        with self.assertRaises(RuntimeError):
            self.take(job(BLEACH, 2, 5, OLD_BLEACH[0]), OLD_BLEACH[1])
        plain = {'kind': 'episode', 'show_tmdb': '1396', 'season': '1', 'episode': '2', 'title': 'Made Up', 'name': 'Made Up S01'}
        self.assertEqual(self.take(plain, ['Made Up S01E01.mkv', 'Made Up S01E02.mkv']), ['Made Up S01E02.mkv'])

    def test_folders_that_count_from_one_again(self):
        again = ['Made Up/Season %02d/Episode %02d.mkv' % (s, e) for s, size in enumerate((13, 25, 25), 1) for e in range(1, size + 1)]
        on = ['Made Up/Season %02d/Episode %03d.mkv' % (s, before + e) for s, size, before in ((1, 13, 0), (2, 25, 13), (3, 25, 38)) for e in range(1, size + 1)]
        pick = lambda names, season, episode, before, facts=None, episodes=None: [f[0] for f in alldebrid.pick(
            [(name, 1000 + n, '') for n, name in enumerate(names)], 'season' if episodes else 'episode', season, episode, episodes, offset=before, expected=facts)]
        for facts in (None, {'runs_on': False}):
            for season, episode, before in ((1, 5, 0), (2, 1, 13), (2, 5, 13), (2, 14, 13), (3, 5, 38)):
                with self.subTest('S%dE%d %s' % (season, episode, facts)):
                    self.assertEqual(pick(again, season, episode, before, facts), ['Made Up/Season %02d/Episode %02d.mkv' % (season, episode)])
        self.assertEqual(pick(again, 2, 18, 13, {'runs_on': True}), ['Made Up/Season 02/Episode 05.mkv'])
        self.assertEqual(pick(again, 2, None, 13, None, [5, 14]), ['Made Up/Season 02/Episode 05.mkv', 'Made Up/Season 02/Episode 14.mkv'])
        self.assertEqual(pick(on, 2, 14, 13, {'runs_on': False}), ['Made Up/Season 02/Episode 027.mkv'])
        self.assertEqual(pick(on, 2, 5, 13), ['Made Up/Season 02/Episode 018.mkv'])
        self.assertEqual(pick(on + ['Made Up/Season 02/OVA Episode 01.mkv'], 2, 5, 13), ['Made Up/Season 02/Episode 018.mkv'])      # one stray extra

    def test_films_and_jobs_without_a_number_are_as_before(self):
        self.assertEqual(self.take({'kind': 'movie', 'title': 'Made Up', 'name': 'Made Up 2020'}, ['a.mkv', 'b.mkv']), ['b.mkv'])
        self.assertEqual(self.take({'kind': 'episode', 'season': '1', 'episode': '2', 'title': 'Made Up', 'name': 'Made Up S01'}, ['Made Up S01E01.mkv', 'Made Up S01E02.mkv']), ['Made Up S01E02.mkv'])


if __name__ == '__main__':
    unittest.main()
