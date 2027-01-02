#!/usr/bin/env python3
"""The anime whose names opened another episode in 1.5: what each name is now, and which are refused (TMDb's facts of 2027-01-01, nothing is asked)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json
import sys
import unittest
import urllib.parse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / 'scripts'))
import shared_files  # noqa: E402
sys.path.insert(0, str(shared_files.LIB))
import alldebrid  # noqa: E402
import anime_match  # noqa: E402
import source_match  # noqa: E402

FACTS = json.loads((ROOT / 'scripts/fixtures/anime_episode_facts.json').read_text(encoding='utf-8'))

# (TMDb id, season, episode on TMDb, names that are this episode, names that are another one: each of these was taken in 1.5 somewhere in its row)
SHOWS = [
    ('65930', 2, 1, ['Boku no Hero Academia S2 - 01', 'Boku no Hero Academia - 14'], ['Boku no Hero Academia S2 - 14']),
    ('65930', 2, 14, ['Boku no Hero Academia S2 - 14', 'Boku no Hero Academia - 27'], ['Boku no Hero Academia - 14', 'Boku no Hero Academia S2 - 01']),
    ('72517', 2, 1, ['Classroom of the Elite S02E01'], ['Classroom of the Elite S2 - 13', 'Classroom of the Elite - 01']),
    ('67075', 2, 1, ['Mob Psycho 100 II - 01', 'Mob Psycho 100 S2 - 01'], ['Mob Psycho 100 S2 - 13', 'Mob Psycho 100 - 01']),
    ('88046', 3, 13, ['Fire Force Season 3 Part 2 - 01', 'Fire Force S03E13'], ['Fire Force Season 3 Part 2 - 13', 'Fire Force S3 - 01']),
    ('60863', 4, 1, ['Haikyuu!! S4 - 01'], ['Haikyuu!! S4 Part 2 - 01']),
    ('37854', 23, 1161, ['One Piece - 1161'], ['One Piece S23 - 1160', 'One Piece - 1160']),
    ('46298', 2, 63, ['Hunter x Hunter - 063'], ['Hunter x Hunter - 125', 'Hunter x Hunter S02E63']),
    ('31910', 2, 33, ['Naruto Shippuden - 033'], ['Naruto Shippuden - 065', 'Naruto Shippuden S02E01']),
    ('85937', 3, 1, ['Kimetsu no Yaiba: Yuukaku-hen - 01', 'Demon Slayer: Kimetsu no Yaiba Entertainment District Arc - 01'],
     ['Kimetsu no Yaiba S3 - 01', 'Demon Slayer: Kimetsu no Yaiba S03E01', 'Kimetsu no Yaiba: Mugen Ressha-hen - 01']),
    ('85937', 1, 19, ['Kimetsu no Yaiba - 19', 'Demon Slayer: Kimetsu no Yaiba S01E19'], ['Kimetsu no Yaiba: Yuukaku-hen - 19']),
    ('45790', 1, 5, ["JoJo's Bizarre Adventure - 05", "JoJo's Bizarre Adventure S01E05"],
     ["JoJo's Bizarre Adventure: Golden Wind - 05", "JoJo's Bizarre Adventure: Diamond Is Unbreakable - 05"]),
    ('45790', 4, 5, ["JoJo's Bizarre Adventure: Golden Wind - 05"], ["JoJo's Bizarre Adventure - 05"]),
    ('61374', 1, 5, ['Tokyo Ghoul - 05'], ['Tokyo Ghoul:re - 05']),
    ('61374', 3, 5, ['Tokyo Ghoul:re - 05', 'Tokyo Ghoul S03E05'], ['Tokyo Ghoul - 05']),
    ('91768', 2, 1, ['Ascendance of a Bookworm S4 - 01'], ['Ascendance of a Bookworm S2 - 01']),
]


def answer(url, timeout=None):
    path = urllib.parse.urlsplit(url).path.split('/')
    return json.dumps(FACTS[path[3]] if path[2] == 'tv' and len(path) == 4 and path[3] in FACTS else {'results': []})


def asked(ident, season, episode):
    source_match._cache.clear()
    return source_match.enrich(source_match.expected('anime', [FACTS[ident]['name']], tmdb=ident, season=season, episode=episode), key='x', get=answer)


class Names(unittest.TestCase):
    def test_each_name_opens_its_own_episode(self):
        for ident, season, episode, right, wrong in SHOWS:
            exp = asked(ident, season, episode)
            for names, want in ((right, True), (wrong, False)):
                for name in names:
                    with self.subTest(episode='S%dE%d' % (season, episode), name=name):
                        self.assertEqual(source_match.check('[Group] %s [1080p].mkv' % name, exp)[0], want)

    def test_shows_that_are_no_japanese_animation_are_left_alone(self):
        details = {'id': 5, 'name': 'Harbor', 'original_language': 'en', 'genres': [{'id': 16}], 'seasons': [{'season_number': 1, 'episode_count': 10, 'name': 'Season 1'}]}
        self.assertIsNone(anime_match.numbering(details, 1, 2, {1: 10}))


class Packs(unittest.TestCase):
    """The file out of a whole-show pack whose files carry only the straight-through number."""
    def taken(self, ident, season, episode, offset, pack):
        files = [('Pack/%s - %03d.mkv' % (pack, n), 1000 + n) for n in range(1, 149)]
        found = alldebrid.pick(files, 'episode', season, episode, offset=offset, expected=asked(ident, season, episode), release='%s (001-148)' % pack)
        return [f[0].rsplit(' ', 1)[1] for f in found]

    def test_a_season_longer_than_all_before_it(self):
        self.assertEqual(self.taken('65930', 2, 14, 13, 'Boku no Hero Academia'), ['027.mkv'])      # was 014, S02E01

    def test_seasons_counted_on(self):
        self.assertEqual(self.taken('46298', 2, 63, 62, 'Hunter x Hunter'), ['063.mkv'])
        self.assertEqual(self.taken('31910', 2, 33, 32, 'Naruto Shippuden'), ['033.mkv'])

    def test_which_of_the_two_it_is(self):
        self.assertEqual((alldebrid.pack_number(13, 14, False), alldebrid.pack_number(62, 63, True)), (27, 63))
        self.assertEqual((alldebrid.pack_number(32, 33), alldebrid.pack_number(32, 1)), (33, 33))      # not known: as before

    def test_last_episode_tells(self):
        def on(season, number):
            return source_match.runs_on({'last_episode_to_air': {'season_number': season, 'episode_number': number}}, {1: 62, 2: 74})
        self.assertEqual((on(2, 136), on(2, 74), on(2, 75), on(1, 62)), (True, False, None, None))      # 75: TMDb's count may be a day behind
        self.assertIsNone(source_match.runs_on({}, {1: 62}))


if __name__ == '__main__':
    unittest.main()
