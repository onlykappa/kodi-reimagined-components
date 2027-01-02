#!/usr/bin/env python3
"""The anime page's numbering (docs/ANIME-NUMBERING.md): well-known anime, the episode each release name opens and the names that are refused.

TMDb's own facts of 2027-01-01 are in fixtures/anime_facts.json (names, seasons, dates); nothing is asked. The names follow the way releases are
written; no site was asked for them. `--table` prints the table for the note."""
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
import anime_sure  # noqa: E402
import source_match  # noqa: E402

FACTS = json.loads((ROOT / 'scripts/fixtures/anime_facts.json').read_text(encoding='utf-8'))

# (TMDb id, season, episode on TMDb, names that are this episode, names that are another one)
SHOWS = [
    ('209867', 1, 29, ['Sousou no Frieren S2 - 01', 'Sousou no Frieren - 29', "Frieren: Beyond Journey's End S02E01"], ['Sousou no Frieren - 01', 'Sousou no Frieren S2 - 02', "Frieren: Beyond Journey's End S01E01"]),
    ('95479', 1, 25, ['Jujutsu Kaisen S2 - 01', 'Jujutsu Kaisen - 25', 'Jujutsu Kaisen S02E01', 'Jujutsu Kaisen 2nd Season - 01'], ['Jujutsu Kaisen - 01', 'Jujutsu Kaisen S3 - 01', 'Jujutsu Kaisen S01E01']),
    ('95479', 1, 48, ['Jujutsu Kaisen S3 - 01', 'Jujutsu Kaisen - 48'], ['Jujutsu Kaisen S2 - 01', 'Jujutsu Kaisen - 01']),
    ('220542', 1, 25, ['Kusuriya no Hitorigoto S2 - 01', 'Kusuriya no Hitorigoto - 25', 'Kusuriya no Hitorigoto 2nd Season - 01'], ['Kusuriya no Hitorigoto - 01']),
    ('65942', 1, 51, ['Re:Zero kara Hajimeru Isekai Seikatsu S3 - 01', 'Re:Zero kara Hajimeru Isekai Seikatsu - 51'], ['Re:Zero kara Hajimeru Isekai Seikatsu - 01', 'Re:Zero kara Hajimeru Isekai Seikatsu S2 - 01']),
    ('65930', 2, 1, ['Boku no Hero Academia S2 - 01', 'Boku no Hero Academia - 14', 'My Hero Academia S02E01'], ['Boku no Hero Academia S2 - 14', 'Boku no Hero Academia - 01', 'My Hero Academia S02E14']),
    ('65930', 2, 14, ['Boku no Hero Academia S2 - 14', 'Boku no Hero Academia - 27'], ['Boku no Hero Academia - 14', 'Boku no Hero Academia S2 - 01']),
    ('37854', 23, 1161, ['One Piece - 1161', 'One Piece Episode 1161'], ['One Piece - 1160', 'One Piece S23 - 1160', 'One Piece S23E06']),
    ('31910', 2, 33, ['Naruto Shippuden - 033'], ['Naruto Shippuden - 065', 'Naruto Shippuden S02E01']),
    ('46298', 2, 63, ['Hunter x Hunter - 063'], ['Hunter x Hunter - 125', 'Hunter x Hunter S02E63', 'Hunter x Hunter S02E01']),
    ('85937', 3, 1, ['Kimetsu no Yaiba: Yuukaku-hen - 01', 'Demon Slayer: Kimetsu no Yaiba Entertainment District Arc - 01'],
     ['Kimetsu no Yaiba S3 - 01', 'Demon Slayer: Kimetsu no Yaiba S03E01', 'Kimetsu no Yaiba: Mugen Ressha-hen - 01', 'Kimetsu no Yaiba - 01']),
    ('85937', 1, 19, ['Kimetsu no Yaiba - 19', 'Demon Slayer: Kimetsu no Yaiba S01E19'], ['Kimetsu no Yaiba: Yuukaku-hen - 19']),
    ('45790', 4, 5, ["JoJo's Bizarre Adventure: Golden Wind - 05", "JoJo's Bizarre Adventure S04E05"], ["JoJo's Bizarre Adventure - 05", "JoJo's Bizarre Adventure: Stone Ocean - 05", "JoJo's Bizarre Adventure: Stardust Crusaders - 05"]),
    ('45790', 1, 5, ["JoJo's Bizarre Adventure - 05", "JoJo's Bizarre Adventure S01E05"], ["JoJo's Bizarre Adventure: Golden Wind - 05", "JoJo's Bizarre Adventure: Diamond Is Unbreakable - 05", "JoJo's Bizarre Adventure: Golden Wind (Batch)"]),
    ('1429', 4, 17, ['Shingeki no Kyojin The Final Season Part 2 - 01', 'Attack on Titan S04E17'], ['Shingeki no Kyojin The Final Season - 01', 'Shingeki no Kyojin - 01', 'Shingeki no Kyojin Season 3 Part 2 - 01']),
    ('1429', 4, 1, ['Shingeki no Kyojin The Final Season - 01', 'Attack on Titan S04E01'], ['Shingeki no Kyojin The Final Season Part 2 - 01', 'Attack on Titan - 01']),
    ('120089', 1, 13, ['Spy x Family Part 2 - 01', 'Spy x Family - 13', 'Spy x Family S01E13'], ['Spy x Family - 01', 'Spy x Family S2 - 01']),
    ('127532', 1, 13, ['Ore dake Level Up na Ken Season 2 -Arise from the Shadow- - 01', 'Solo Leveling S2 - 01', 'Solo Leveling - 13'], ['Solo Leveling - 01', 'Solo Leveling S2 - 13']),
    ('240411', 1, 13, ['Dandadan S2 - 01', 'Dandadan - 13'], ['Dandadan - 01']),
    ('203737', 1, 12, ['Oshi no Ko S2 - 01', 'Oshi no Ko - 12'], ['Oshi no Ko - 01', 'Oshi no Ko S3 - 01']),
    ('61374', 3, 5, ['Tokyo Ghoul:re - 05', 'Tokyo Ghoul S03E05'], ['Tokyo Ghoul - 05', 'Tokyo Ghoul Root A - 05']),
    ('61374', 1, 5, ['Tokyo Ghoul - 05'], ['Tokyo Ghoul:re - 05', 'Tokyo Ghoul S2 - 05']),
    ('45782', 3, 1, ['Sword Art Online: Alicization - 01', 'Sword Art Online S03E01'], ['Sword Art Online - 01', 'Sword Art Online II - 01', 'Sword Art Online: Alicization - War of Underworld - 01']),
    ('64196', 2, 3, ['Overlord II - 03', 'Overlord S2 - 03', 'Overlord - 16'], ['Overlord - 03', 'Overlord III - 03']),
    ('31724', 2, 5, ['Code Geass: Hangyaku no Lelouch R2 - 05', 'Code Geass R2 - 05'], ['Code Geass: Hangyaku no Lelouch - 05']),
    ('65844', 2, 1, ['Kono Subarashii Sekai ni Shukufuku wo! 2 - 01', 'Kono Subarashii Sekai ni Shukufuku wo! S2 - 01'], ['Kono Subarashii Sekai ni Shukufuku wo! - 01', 'Kono Subarashii Sekai ni Shukufuku wo! 3 - 01']),
    ('83121', 3, 5, ['Kaguya-sama: Love Is War -Ultra Romantic- - 05', 'Kaguya-sama: Love Is War S03E05'], ['Kaguya-sama: Love Is War - 05']),
    ('72517', 2, 1, ['Youkoso Jitsuryoku Shijou Shugi no Kyoushitsu e S2 - 01', 'Classroom of the Elite S02E01'], ['Classroom of the Elite S2 - 13', 'Classroom of the Elite - 01']),
    ('67075', 2, 1, ['Mob Psycho 100 II - 01', 'Mob Psycho 100 S2 - 01'], ['Mob Psycho 100 S2 - 13', 'Mob Psycho 100 - 01', 'Mob Psycho 100 III - 01']),
    ('131041', 1, 25, ['Blue Lock S2 - 01', 'Blue Lock - 25'], ['Blue Lock - 01']),
    ('105009', 1, 25, ['Tokyo Revengers S2 - 01', 'Tokyo Revengers - 25'], ['Tokyo Revengers - 01', 'Tokyo Revengers S3 - 01']),
    ('65931', 1, 13, ['Bungou Stray Dogs S2 - 01', 'Bungou Stray Dogs - 13'], ['Bungou Stray Dogs - 01']),
    ('207468', 1, 13, ['Kaiju No. 8 S2 - 01', 'Kaijuu 8-gou S2 - 01', 'Kaiju No. 8 - 13'], ['Kaiju No. 8 - 01']),
    ('88046', 3, 13, ['Fire Force Season 3 Part 2 - 01', 'Fire Force S03E13'], ['Fire Force S3 - 01', 'Fire Force Season 3 Part 2 - 13', 'Fire Force - 13']),
    ('30984', 2, 41, ['Bleach: Thousand-Year Blood War - The Calamity - 01', 'Bleach S17E41', 'Bleach - 407'], ['Bleach - 041', 'Bleach: Thousand-Year Blood War - 01']),
    ('82684', 4, 1, ['Tensei shitara Slime Datta Ken 4th Season - 01', 'Tensei Shitara Slime Datta Ken S4 - 01'], ['Tensei shitara Slime Datta Ken - 01', 'Tensei shitara Slime Datta Ken 2 - 01', 'Tensei shitara Slime Datta Ken 3rd Season - 01']),
    ('86031', 4, 25, ['Dr. Stone: Science Future Part 3 - 01', 'Dr. Stone S04E25'], ['Dr. Stone: Science Future - 01', 'Dr. Stone - 25', 'Dr. Stone: Science Future Part 2 - 01']),
    ('94664', 2, 13, ['Mushoku Tensei II: Isekai Ittara Honki Dasu Part 2 - 01', 'Mushoku Tensei: Isekai Ittara Honki Dasu S02E13'], ['Mushoku Tensei II: Isekai Ittara Honki Dasu - 01', 'Mushoku Tensei: Isekai Ittara Honki Dasu - 13']),
    ('60863', 4, 14, ['Haikyuu!! To the Top Part 2 - 01', 'Haikyuu!! S04E14'], ['Haikyuu!! To the Top - 01', 'Haikyuu!! - 14', 'Haikyuu!! S4 - 01']),
    ('114410', 1, 5, ['Chainsaw Man - 05', 'Chainsaw Man S01E05'], ['Chainsaw Man - 06', 'Chainsaw Man S2 - 05', 'Chainsaw Man Movie - 05']),
    ('13916', 1, 20, ['Death Note - 20', 'Death Note S01E20'], ['Death Note - 02', 'Death Note 2 - 20']),
    ('31911', 1, 40, ['Fullmetal Alchemist: Brotherhood - 40'], ['Fullmetal Alchemist: Brotherhood - 04', 'Fullmetal Alchemist: Brotherhood Special 04', 'Fullmetal Alchemist: Brotherhood OVA - 04']),
    ('30991', 1, 20, ['Cowboy Bebop - 20', 'Cowboy Bebop S01E20'], ['Cowboy Bebop - 02']),
    ('88803', 2, 3, ['Vinland Saga S2 - 03', 'Vinland Saga - 27'], ['Vinland Saga - 03']),
    ('24835', 2, 3, ['Clannad: After Story - 03', 'Clannad S02E03'], ['Clannad - 03']),
    ('70881', 1, 200, ['Boruto: Naruto Next Generations - 200'], ['Boruto: Naruto Next Generations - 020', 'Boruto: Naruto Next Generations S2 - 200']),
    ('12971', 2, 35, ['Dragon Ball Z - 074', 'Dragon Ball Z S02E35', 'Dragon Ball Z S01E74'], ['Dragon Ball Z - 035', 'Dragon Ball Z S01E35', 'Dragon Ball Z S03E01', 'Dragon Ball Z - 075', 'Dragon Ball Z Kai - 74']),
    ('46261', 8, 1, ['Fairy Tail - 278', 'Fairy Tail S08E01', 'Fairy Tail: Final Series - 01'], ['Fairy Tail - 01', 'Fairy Tail S02E01', 'Fairy Tail S01E01']),
    ('46261', 2, 5, ['Fairy Tail - 053'], ['Fairy Tail - 05', 'Fairy Tail S02E05', 'Fairy Tail S05E05']),                        # S02E05 is also episode 5 of the 2014 run
    ('30669', 2, 1, ['Yu Yu Hakusho - 26', 'Yu Yu Hakusho S02E01'], ['Yu Yu Hakusho - 01', 'Yu Yu Hakusho S01E01']),
    ('27845', 7, 13, ['The Prince of Tennis - 178', 'The Prince of Tennis S07E13'], ['The Prince of Tennis - 13', 'The Prince of Tennis S01E13']),
    ('27660', 3, 1, ['Legend of the Galactic Heroes - 055', 'Legend of the Galactic Heroes S03E01'], ['Legend of the Galactic Heroes - 01', 'Legend of the Galactic Heroes S01E01']),
    ('62883', 2, 24, ['GetBackers - 49', 'GetBackers S02E24'], ['GetBackers - 24', 'GetBackers S01E24']),
    ('38251', 3, 1, ['Toriko - 99', 'Toriko S03E01'], ['Toriko - 01', 'Toriko S01E01']),
    ('38464', 5, 1, ['Blue Exorcist S05E01', 'Blue Exorcist - 62'], ['Blue Exorcist - 01', 'Blue Exorcist S04E01']),
    ('76757', 4, 7, ['Golden Kamuy S4 - 07', 'Golden Kamuy S04E07', 'Golden Kamuy - 43'], ['Golden Kamuy - 07', 'Golden Kamuy S03E07']),
    ('46437', 3, 5, ['Kingdom S3 - 05', 'Kingdom S03E05', 'Kingdom - 82'], ['Kingdom - 05', 'Kingdom S02E05']),
    ('36046', 2, 1, ['City Hunter S02E01', 'City Hunter - 52'], ['City Hunter - 01', 'City Hunter S01E01']),
    ('34158', 2, 1, ['Magic Knight Rayearth S02E01', 'Magic Knight Rayearth - 21'], ['Magic Knight Rayearth - 01', 'Magic Knight Rayearth S01E01']),
    ('35610', 2, 5, ['InuYasha: The Final Act - 05', 'InuYasha - 172'], ['InuYasha S02E05', 'InuYasha S02', 'InuYasha - 05', 'InuYasha S01E05']),      # S02E05 is its 32nd in the other common count
    ('30984', 2, 5, ['Bleach S17E05', 'Bleach: Thousand-Year Blood War - 05', 'Bleach - 371'], ['Bleach S02E05', 'Bleach S02', 'Bleach S02E01-E21', 'Bleach - 05']),
    ('26867', 2, 5, ['Mushi-Shi S02E05', 'Mushi-Shi - 31'], ['Mushi-Shi - 05', 'Mushi-Shi S01E05']),
]
OFF = {'42511': 'two orders', '57041': 'without a break', '34163': 'half episodes', '9537': 'parts of episodes', '45950': 'episode 0', '11279': 'two episodes less',
       '106301': 'same name', '205493': 'between the first'}


def answer(url, timeout=None):
    """TMDb's answer out of the fixture."""
    path = urllib.parse.urlsplit(url).path.split('/')
    if path[2] == 'tv' and len(path) == 4 and path[3] in FACTS:
        return json.dumps(FACTS[path[3]]['details'])
    return json.dumps({'results': []})


def asked(ident, season, episode):
    source_match._cache.clear()
    return source_match.enrich(source_match.expected('anime', [FACTS[ident]['details']['name']], tmdb=ident, season=season, episode=episode), key='x', get=answer)


def proof(ident):
    details = FACTS[ident]['details']
    seasons = dict((int(n), [(first + k, day) for k, day in enumerate(days)]) for n, (first, days) in FACTS[ident]['seasons'].items())
    return anime_sure.verdict(details, seasons, anime_match.load().get(ident), source_match.runs_on(details, dict(anime_sure.regular(details))))


def release(name):
    return '[Group] %s [1080p].mkv' % name


class WellKnown(unittest.TestCase):
    def test_each_name_opens_its_own_episode(self):
        for ident, season, episode, right, wrong in SHOWS:
            exp = asked(ident, season, episode)
            for names, want in ((right, True), (wrong, False)):
                for name in names:
                    with self.subTest(show=exp['titles'][0], episode='S%dE%d' % (season, episode), name=name):
                        self.assertEqual(source_match.check(release(name), exp)[0], want)

    def test_all_of_them_may_be_on_the_page(self):
        self.assertGreaterEqual(len(set(row[0] for row in SHOWS)), 30)
        for ident in set(row[0] for row in SHOWS):
            self.assertNotEqual(proof(ident)[0], 'off', (FACTS[ident]['details']['name'], proof(ident)))

    def test_a_show_nobody_can_number_stays_off(self):
        for ident, why in OFF.items():
            word, reason = proof(ident)
            self.assertEqual(word, 'off')
            self.assertIn(why, reason)


class Packs(unittest.TestCase):
    """The file out of a whole-show pack whose files carry only the straight-through number."""
    def taken(self, ident, season, episode, offset, pack):
        exp = asked(ident, season, episode)
        files = [('Pack/%s - %03d.mkv' % (pack, n), 1000 + n) for n in range(1, 149)]
        found = alldebrid.pick(files, 'episode', season, episode, offset=offset, expected=exp, release='%s (001-148)' % pack)
        return [f[0].rsplit(' ', 1)[1] for f in found]

    def test_a_season_longer_than_all_before_it(self):
        self.assertEqual(self.taken('65930', 2, 14, 13, 'Boku no Hero Academia'), ['027.mkv'])      # was 014, S02E01

    def test_seasons_counted_on(self):
        self.assertEqual(self.taken('46298', 2, 63, 62, 'Hunter x Hunter'), ['063.mkv'])
        self.assertEqual(self.taken('31910', 2, 33, 32, 'Naruto Shippuden'), ['033.mkv'])

    def test_which_of_the_two_it_is(self):
        self.assertEqual(alldebrid.pack_number(13, 14, False), 27)
        self.assertEqual(alldebrid.pack_number(62, 63, True), 63)
        self.assertEqual((alldebrid.pack_number(32, 33), alldebrid.pack_number(32, 1)), (33, 33))      # not known: as before

    def test_last_episode_tells(self):
        def on(season, number):
            return source_match.runs_on({'last_episode_to_air': {'season_number': season, 'episode_number': number}}, {1: 62, 2: 74})
        self.assertIs(on(2, 136), True)
        self.assertIs(on(2, 74), False)
        self.assertIsNone(on(2, 75))                                                                 # TMDb's count may be a day behind
        self.assertIsNone(on(1, 62))
        self.assertIsNone(source_match.runs_on({}, {1: 62}))


def weeks(year, month, count):
    return [((year, month, 1), k) for k in range(count)]


class Verdicts(unittest.TestCase):
    """anime_sure.verdict on made-up shows."""
    def show(self, *seasons, **more):
        import datetime
        details = {'id': 1, 'seasons': [{'season_number': n + 1, 'episode_count': sum(len(run) for run in runs)} for n, runs in enumerate(seasons)]}
        dates = {}
        for n, runs in enumerate(seasons):
            days = [str(datetime.date(*start) + datetime.timedelta(7 * k)) for run in runs for start, k in run]
            dates[n + 1] = list(enumerate(days, 1))
        return anime_sure.verdict(details, dates, more.get('rows'))


    def test_words(self):
        self.assertEqual(self.show([weeks(2020, 1, 12)]), ('one', ''))
        self.assertEqual(self.show([weeks(2020, 1, 12)], [weeks(2021, 1, 12)]), ('seasons', ''))
        self.assertEqual(self.show([weeks(2020, 1, 12), weeks(2021, 1, 12)])[0], 'one')               # the last season: what starts again there is refused by name
        self.assertEqual(self.show([weeks(2020, 1, 12), weeks(2020, 7, 12)], [weeks(2021, 7, 12)])[0], 'seasons')    # a second half

    def test_off(self):
        self.assertEqual(self.show([weeks(2020, 1, 12)], [weeks(2020, 4, 12)]), ('off', 'season 2 starts without a break'))
        self.assertEqual(self.show([weeks(2020, 1, 12), weeks(2021, 1, 12)], [weeks(2022, 1, 12)]), ('off', 'season 1 has a long break'))

    def test_the_table_settles_it_and_an_old_table_does_not(self):
        def row(season, first, last, **more):
            return dict({'tmdb_season': season, 'first': first, 'last': last, 'start': 1, 'season': 1, 'part': None, 'titles': []}, **more)
        long = ([weeks(2020, 1, 12), weeks(2021, 1, 12)], [weeks(2022, 1, 12)])
        self.assertEqual(self.show(*long, rows=[row(1, 1, 12), row(1, 13, 24), row(2, 1, 12)])[0], 'table')
        self.assertEqual(self.show(*long, rows=[row(1, 1, 24, whole=True), row(2, 1, 12)])[0], 'table')
        self.assertEqual(self.show(*long, rows=[row(1, 1, 24), row(2, 1, 12)])[0], 'off')             # the break is not in the table
        self.assertEqual(self.show(*long, rows=[row(1, 1, 12), row(1, 13, 24), row(2, 1, 10)])[0], 'off')
        self.assertEqual(self.show(*long, rows=[row(1, 1, 12), row(1, 13, 24), row(2, 1, 10, open=True)])[0], 'table')


class Names(unittest.TestCase):
    def test_an_open_row_grows_with_tmdb(self):
        table = {'1': [{'tmdb_season': 1, 'first': 1, 'last': 12, 'start': 1, 'season': 1, 'part': None, 'titles': []},
                       {'tmdb_season': 1, 'first': 13, 'last': 14, 'start': 1, 'season': 2, 'part': None, 'titles': [], 'open': True}]}
        self.assertEqual(anime_match.alternatives('1', 1, 20, {1: 24}, table)['episode'], 8)
        del table['1'][1]['open']
        self.assertIsNone(anime_match.alternatives('1', 1, 20, {1: 24}, table))

    def test_shows_that_are_no_japanese_animation_are_left_alone(self):
        details = {'id': 5, 'name': 'Harbor', 'original_language': 'en', 'genres': [{'id': 16}], 'seasons': [{'season_number': 1, 'episode_count': 10, 'name': 'Season 1'}]}
        self.assertIsNone(anime_match.numbering(details, 1, 2, {1: 10}))

    def test_no_further_question_without_a_name_of_its_own(self):
        self.assertEqual(anime_match.search_queries(asked('65930', 2, 14)), [])
        self.assertEqual(anime_match.search_queries(asked('95479', 1, 25)), ['JUJUTSU KAISEN S2 01'])


def table():
    print('| Anime | TMDb | Opens for | Refused |\n|---|---|---|---|')
    for ident, season, episode, right, wrong in SHOWS:
        print('| %s | S%d E%d | %s | %s |' % (FACTS[ident]['details']['name'], season, episode, '<br>'.join(right), '<br>'.join(wrong)))


if __name__ == '__main__':
    table() if '--table' in sys.argv else unittest.main()
