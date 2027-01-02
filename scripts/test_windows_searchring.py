"""The Search page: back from a film or a title page the ring is on the row it was opened from; a fresh visit starts in the box (tester, 2027-01-01: after Stop it was in the box)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import importlib.util
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
for folder in ('ui', 'service.kodi.windows.bootstrap'):
    sys.path.insert(0, str(ROOT / 'migration/windows' / folder))
SPEC = importlib.util.spec_from_file_location('startup_loader_ring', ROOT / 'migration/windows/service.kodi.windows.bootstrap/startup_loader.py')
loader = importlib.util.module_from_spec(SPEC); SPEC.loader.exec_module(loader)
import hubs


def visit(steps):
    """steps: (page, control with the ring, rows loaded), 0.3 s each; page search, card (a dialog over it), film or home. Returns [(step, SetFocus target)] and the property."""
    asked, props, at = [], {}, {'n': -1}
    now = lambda: steps[min(at['n'], len(steps) - 1)]

    class Monitor:
        def waitForAbort(self, seconds):
            at['n'] += 1; return at['n'] >= len(steps)

    class Xbmc:
        @staticmethod
        def getCondVisibility(c):
            page, ring, loaded = now()
            return {loader.SEARCH_PAGE: page in ('search', 'card'), loader.TAB_PAGES: page == 'home', loader.TITLE_OR_PLAYER: page in ('film', 'card'), loader.OVER_SEARCH: page == 'card'}.get(
                c, c == 'Control.HasFocus(%s)' % ring and page == 'search' or loaded and 'NumItems' in c)

        @staticmethod
        def getInfoLabel(c):
            return now()[1] if c == 'System.CurrentControlId' else ''

        @staticmethod
        def executebuiltin(c, wait=False):
            if c.startswith('SetFocus'):
                asked.append((at['n'], c[9:-1]))

    class Window:
        def setProperty(self, k, v): props[k] = v
        def getProperty(self, k): return props.get(k, '')
        def getControl(self, ident): return type('C', (), {'setText': staticmethod(lambda t: None)})

    fakes = {'searchbar': type('S', (), {'results_path': staticmethod(lambda t, k: 'p:' + t)}), 'portrait': type('P', (), {'GENRE_PHOTOS': 'g.json', 'pick_photo': None})}
    lines = []
    with patch.dict('sys.modules', fakes), patch.object(loader, 'fast_genre_photos', lambda *a, **k: None), \
            patch.object(loader, 'extra_genre_photos', lambda *a, **k: None), tempfile.TemporaryDirectory() as folder:
        loader.watch_search(Xbmc, type('G', (), {'Window': staticmethod(lambda _: Window())}), Monitor(), folder, folder, lines.append, clock=lambda: at['n'] * .3)
    assert not [l for l in lines if 'stopped' in l], lines
    return asked, props.get(loader.SEARCH_RING, '')


FIRST = [('search', '5101', True)] * 12        # the first 3 s of a visit are over


class SearchRing(unittest.TestCase):
    def test_a_first_visit_has_the_ring_in_the_box(self):
        asked, ring = visit([('search', '', False)] * 4 + [('search', '5101', False)] * 8)
        self.assertEqual({target for _, target in asked}, {'5101'})
        self.assertEqual(ring, '')

    def test_after_a_film_the_ring_is_on_its_row_and_nothing_takes_it_away(self):
        for row in ('5200', '5201', '5202'):
            steps = FIRST + [('search', row, True)] * 2 + [('card', '9900', True)] * 2 + [('film', '', False)] * 5
            back = len(steps)
            asked, ring = visit(steps + [('search', '5101', False)] * 2 + [('search', '5101', True)] + [('search', row, True)] * 12)
            self.assertEqual(asked, [(back + 2, row)])        # not before the row has its films; never the box
            self.assertEqual(ring, row)

    def test_moving_on_within_the_first_seconds_is_left_alone(self):
        steps = FIRST + [('search', '5200', True)] * 2 + [('film', '', False)] * 5
        asked, ring = visit(steps + [('search', '5101', True), ('search', '5200', True), ('search', '5210', True), ('search', '5210', True)])
        self.assertEqual(asked, [(len(steps), '5200')])
        self.assertEqual(ring, '')                            # a chip has the ring now: the next film's row counts

    def test_a_visit_to_home_in_between_starts_in_the_box_again(self):
        steps = FIRST + [('search', '5200', True)] * 2 + [('home', '300', True)] * 4
        asked, ring = visit(steps + [('search', '', True)] * 3)
        self.assertEqual({target for _, target in asked}, {'5101'})
        self.assertEqual(ring, '')

    def test_the_pages_own_second_waits_for_an_empty_mark(self):
        sys.path.insert(0, str(ROOT / 'scripts'))
        from test_windows_ui import LibraryAndSearchHubs as old
        loads = [n for n in ET.fromstring(hubs.search_xml(old.PAGE, old.HOME)).findall('onload') if 'KodiSearchFocus' in (n.text or '')]
        self.assertEqual([n.get('condition') for n in loads], ['String.IsEmpty(Window(home).Property(%s))' % loader.SEARCH_RING])
        library = [n for n in ET.fromstring(hubs.library_xml(old.PAGE, old.HOME)).findall('onload') if 'SetFocus' in (n.text or '')]
        self.assertEqual([n.get('condition') for n in library], [None])


if __name__ == '__main__':
    unittest.main()
