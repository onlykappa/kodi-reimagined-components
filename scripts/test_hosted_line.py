"""Free hosted files and the line (2027-01-01): the same rule as for a debrid file. Within a quality what fits goes biggest first, then the too heavy ones lightest first; a file of unknown size
stays where it is, a download knows no line. Made-up rows and a made-up server only."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json
import sys
import time
import unittest
from unittest import mock
import shared_files

sys.path.insert(0, str(shared_files.LIB))
import hosted_sources as hs  # noqa: E402
import own_pipeline as p  # noqa: E402
import stremio_source as ss  # noqa: E402

FILM = {'media_type': 'movie', 'title': 'Made Up Film', 'year': 2024, 'imdb': 'tt9999100', 'length': 96 * 60}
SIZES = [('1080p', 15), ('1080p', 8), ('1080p', 5), ('1080p', 3)]


def row(quality, gb, name=''):
    return {'name': name or 'Made.Up.Film.2024.%s.WEB-DL.x264-N%s' % (quality, str(gb).replace('.', '')), 'quality': quality, 'size': gb}


def order(rows, **request):
    return [(r['quality'], r['size']) for r in hs.by_speed([row(*r) for r in rows], dict(FILM, **request), 'name', 'size')]


class Order(unittest.TestCase):
    def test_what_fits_biggest_first_then_the_heavy_ones_lightest_first(self):
        self.assertEqual([gb for _q, gb in order(SIZES, line=8.7)], [5, 3, 8, 15])
        self.assertEqual([gb for _q, gb in order(SIZES, line=10.0)], [5, 3, 8, 15])
        self.assertEqual([gb for _q, gb in order(SIZES, line=2.1)], [3, 5, 8, 15])
        self.assertEqual([gb for _q, gb in order(SIZES, line=20.0)], [8, 5, 3, 15])      # 15 GB in 96 minutes is 22 Mbit/s

    def test_it_says_the_same_as_the_ranking_of_the_card(self):
        for line in (2.1, 8.7, 10.0, 20.0):
            rows = [row(*r) for r in SIZES + [('720p', 2.4), ('720p', 1.5), ('4k', 12), ('1080p', 0.06)]]
            ranked = p.rank([dict(r, cache=p.CACHED, torrent_hash=str(n)) for n, r in enumerate(rows)], fit=p.make_fit(FILM, line, runtime=FILM['length']))
            best = sorted(rows, key=lambda r: {'4k': 0, '1080p': 1}.get(r['quality'], 2))      # as order_rows hands them over: the best picture first
            self.assertEqual([(r['quality'], r['size']) for r in hs.by_speed(best, dict(FILM, line=line), 'name', 'size')], [(r['quality'], r['size']) for r in ranked], line)

    def test_an_unknown_size_keeps_its_place(self):
        self.assertEqual([gb for _q, gb in order([('1080p', 3), ('1080p', 0), ('1080p', 5), ('1080p', 15)], line=8.7)], [5, 0, 3, 15])
        self.assertEqual(order([('1080p', 0), ('720p', 0)], line=2.1), [('1080p', 0), ('720p', 0)])

    def test_without_a_line_or_for_a_download_nothing_moves(self):
        rows = [('1080p', 3), ('1080p', 15), ('720p', 1.5), ('1080p', 0.06)]
        self.assertEqual(order(rows), rows); self.assertEqual(order(rows, line=0), rows); self.assertEqual(order(rows, line=2.1, to_save=True), rows)

    def test_the_quality_kept_for_a_season_stays_in_front(self):
        self.assertEqual(order(SIZES + [('720p', 1.4)], line=2.1, prefer='1080p'), [('1080p', 3), ('1080p', 5), ('1080p', 8), ('1080p', 15), ('720p', 1.4)])
        self.assertEqual(order(SIZES + [('720p', 1.4)], line=2.1)[0], ('720p', 1.4))

    def test_two_pictures_in_one_stay_last(self):
        rows = [row('1080p', 15), row('1080p', 4, 'Made.Up.Film.2024.1080p.3D.HSBS.x264'), row('1080p', 3)]
        self.assertEqual([r['size'] for r in hs.by_speed(rows, dict(FILM, line=8.7), 'name', 'size')], [3, 15, 4])

    def test_the_length_is_asked_when_the_rows_are_there_and_a_guess_does_without(self):
        box = {}
        request = dict(FILM, line=8.7, length=lambda: box.get('seconds', 0))
        rows = [row('1080p', 8), row('1080p', 5)]
        self.assertEqual([r['size'] for r in hs.by_speed(rows, request, 'name', 'size')], [5, 8])      # a guess of 110 minutes: 8 GB is too heavy
        box['seconds'] = 180 * 60
        self.assertEqual([r['size'] for r in hs.by_speed(rows, request, 'name', 'size')], [8, 5])      # three hours: it fits

    def test_a_fault_leaves_the_order_as_it_was(self):
        rows = [row(*r) for r in SIZES]
        self.assertEqual(hs.by_speed(rows, dict(FILM, line='x'), 'name', 'size'), rows); self.assertEqual(hs.by_speed(rows, None, 'name', 'size'), rows)


class Searches(unittest.TestCase):
    def setUp(self):
        ss._rest.clear(); ss._budgets.clear()

    def listed(self, site, **more):
        """What the search says it will look at, for a made-up server that lists the biggest first."""
        lines = []
        streams = [{'url': 'https://files.example/%d.mkv' % n, 'name': 'Made-up %s' % q, 'title': 'Made.Up.Film.2024.%s.WEB-DL.x264.mkv\n\U0001F4BE %.2f GB' % (q, gb)} for n, (q, gb) in enumerate(SIZES)]
        fetch = lambda url, headers=None, byte_range=None, timeout=None: {'status': 200, 'headers': {}, 'body': json.dumps({'streams': streams}), 'final': url, 'error': ''}
        probe = lambda url, headers=None, byte_range=None, timeout=None, read=1: {'status': 404, 'headers': {}, 'location': '', 'body': '', 'error': ''}
        with mock.patch.dict(sys.modules, {'p2p_switch': None}):
            ss.scan(dict(FILM, **more), endpoints=[('https://agg.example', {}, {'site': site})], fetch=fetch, probe=probe, log=lines.append, has_debrid=False, min_bytes=0)
        said = next(line for line in lines if 'listed: ' in line)
        return [float(part.split()[1]) for part in said.split('listed: ')[1].split(', ')]

    def test_the_outside_servers_files(self):
        for site in ('111477', 'made'):
            self.assertEqual(self.listed(site, line=2.1), [3, 5, 8, 15], site); self.assertEqual(self.listed(site, line=8.7), [5, 3, 8, 15], site)
            self.assertEqual(self.listed(site), [15, 8, 5, 3], site); self.assertEqual(self.listed(site, line=2.1, to_save=True), [15, 8, 5, 3], site)

    def test_the_rows_of_the_title_page(self):
        seen = []
        rows = [{'label': 'Made.Up.Film.2024.%s.WEB-DL' % q, 'quality': q, 'gb': gb, 'gate': 'https://gate.example/%s' % gb} for q, gb in SIZES]
        card = {'href': '/film', 'title': 'x'}
        for line, wanted in ((0, [15, 8, 5, 3]), (2.1, [3, 5, 8, 15]), (8.7, [5, 3, 8, 15])):
            with mock.patch.object(hs, 'parse_cards', lambda page: [card]), mock.patch.object(hs, 'pick_card', lambda *a: card), mock.patch.object(hs, 'parse_rows', lambda *a: rows), \
                    mock.patch.object(hs, '_open_rows', lambda found, *a, **k: seen.append([r['gb'] for r in found])):
                hs._read_site('https://site.example', {'series': False, 'titles': ['x'], 'year': 1, 'season': 0, 'episode': 0, 'film': dict(FILM, line=line)},
                              lambda url, *a, **k: {'status': 200, 'body': '', 'headers': {}, 'error': '', 'final': url}, None, time.monotonic() + 99, time.monotonic, lambda text: None)
            self.assertEqual(seen.pop(), wanted, line)


class Start(unittest.TestCase):
    def begun(self, request, limit=6.3):
        """-> what the search was started with."""
        import connection_speed
        import free_http
        import hosted_providers
        with mock.patch.object(hs, 'Scan', lambda asked, **k: asked), mock.patch.object(hosted_providers, 'all_off', lambda profile: False), mock.patch.object(free_http, 'eligible', lambda *a, **k: True), \
                mock.patch.object(connection_speed, 'limit_now', limit if callable(limit) else lambda: limit):
            return hs.start(request, has_debrid=False, log=lambda text: None)

    def test_every_search_to_play_knows_the_line_from_its_first_moment(self):
        self.assertEqual(self.begun(FILM)['line'], 6.3); self.assertNotIn('line', FILM)      # the caller's own request is left alone
        self.assertEqual(self.begun(dict(FILM, line=2.1))['line'], 2.1)

    def test_a_search_to_save_does_not(self):
        self.assertNotIn('line', self.begun(dict(FILM, to_save=True)))

    def test_a_line_that_cannot_be_read_stops_no_search(self):
        def broken():
            raise OSError('x')
        self.assertEqual(self.begun(FILM, broken), FILM)

    def test_the_line_of_now_is_what_debrid_uses(self):
        import connection_speed as cs
        speeds = mock.Mock(); speeds.estimate = lambda key: {'k#stream': 14.3, 'k': 82.0}.get(key)
        with mock.patch.object(cs, 'open_speeds', lambda: speeds), mock.patch.object(cs, 'current_key', lambda: 'k'):
            self.assertEqual(cs.limit_now(), 10.0)


if __name__ == '__main__':
    unittest.main()
