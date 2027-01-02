"""The menu at the side of Home, Movies and TV (migration/windows/ui/sidemenu.py, board v1.7/custom-03)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import re
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for part in ('scripts', 'migration/windows/ui', 'migration/windows/service.kodi.windows.bootstrap'):
    sys.path.insert(0, str(ROOT / part))
import home
import sidemenu as side


def drawn(**choice):
    before, home.LAYOUT = home.LAYOUT, dict(home.LAYOUT, **choice)
    try:
        return home.home_xml()
    finally:
        home.LAYOUT = before


class SideMenu(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plain = drawn()
        cls.pages = {kind: ET.fromstring(drawn(menu='side', home=kind)) for kind in ('big', 'shift')}

    def buttons(self, kind='big'):
        return {int(c.get('id')): c for c in self.pages[kind].iter('control') if c.get('id') and c.get('type') == 'button'}

    def test_today_knows_nothing_of_it(self):
        for word in ('MenuShut', 'SideBoth', 'Portrait.Last'):
            self.assertNotIn(word, self.plain)

    def test_every_button_keeps_its_number_and_none_is_there_twice(self):
        for kind, root in self.pages.items():
            ids = [c.get('id') for c in root.iter('control') if c.get('id')]
            self.assertEqual(sorted(i for i in set(ids) if ids.count(i) > 1), [], kind)
            for ident in list(range(101, 108)) + [9206, 9207, 9209]:
                self.assertIn(str(ident), ids, kind)
                self.assertIn(str(side.twin(ident)), ids, kind)

    def walk(self, start, way, arranged=None, pick='sports', both=False):
        """The buttons an arrow passes, as Kodi reads the links: the first line whose condition holds; a button that is not there hands the arrow on."""
        mo, buttons, seen = side.menuorder.mo, self.buttons(), []
        strings = mo.strings(arranged) if arranged else {}
        gone = set() if both else {107 if pick == 'live' else 103}

        def holds(condition):
            if not condition:
                return True
            empty = re.fullmatch(r'(!?)!String\.IsEmpty\(Skin\.String\((.+?)\)\)', condition)
            if empty:
                return bool(strings.get(empty[2])) != bool(empty[1])
            name, value = re.fullmatch(r'\[?String\.IsEqual\(Skin\.String\((.+?)\),(\w+)\)\]?', condition).groups()
            return strings.get(name, '') == value
        at = start
        for _ in range(20):
            to = next(int(line.text) for line in buttons[at].findall(way) if holds(line.get('condition')))
            if to == at:
                break
            at = to
            if at not in gone:
                seen.append(at)
        return seen

    def test_down_and_up_pass_every_button_in_the_boards_order(self):
        self.assertEqual(self.walk(106, 'ondown'), [101, 102, 107, 104, 105, 9207, 9206, 9209])
        self.assertEqual(self.walk(9209, 'onup'), [9206, 9207, 105, 104, 107, 102, 101, 106])
        self.assertEqual(self.walk(106, 'ondown', pick='live'), [101, 102, 103, 104, 105, 9207, 9206, 9209])
        self.assertEqual(self.walk(106, 'ondown', both=True), [101, 102, 103, 107, 104, 105, 9207, 9206, 9209])
        self.assertEqual(self.walk(9209, 'onup', both=True), [9206, 9207, 105, 104, 107, 103, 102, 101, 106])

    def test_the_persons_own_order_wins(self):
        order = ['home', 'tv', 'search', 'library', 'movies', 'pick']
        self.assertEqual(self.walk(101, 'ondown', order), [104, 106, 105, 102, 107, 9207, 9206, 9209])
        self.assertEqual(self.walk(9207, 'onup', order), [107, 102, 105, 106, 104, 101])

    def test_the_last_button_stands_over_the_foot(self):
        foot = 1080 - side.FOOT_END - 3 * side.FOOT_ROW
        self.assertLessEqual(side.TOP + len(side.FIRST) * side.STEP, foot)
        self.assertLessEqual(side.TOP - side.RAISE + (len(side.FIRST) + 1) * side.STEP, foot)

    def test_left_from_a_row_opens_it_and_right_goes_back_there(self):
        for kind, root in self.pages.items():
            rows = {int(c.get('id')): c for c in root.iter('control') if c.get('type') == 'list' and c.get('id')}
            for ident, tab in ((5001, 101), (15001, 102), (25001, 104)):
                self.assertEqual([line.text for line in rows[ident].findall('onleft')], [str(tab)], kind)
                self.assertNotIn(str(tab), [line.text for line in rows[ident].findall('onup')], kind)      # the menu is not above the page
            right = [line.text for line in self.buttons(kind)[105].findall('onright')]
            self.assertIn('SetFocus($INFO[Window(Home).Property(Portrait.Last.home)])', right)
            self.assertFalse([line for line in self.buttons(kind)[105].findall('onright') if not line.get('condition')])

    def test_the_hold_menu_knows_every_row(self):
        import contextmenu
        import shifthome
        self.assertEqual(contextmenu.SHIFT, tuple((size, shifthome.SIZES[size]['small'][0], shifthome.SIZES[size]['big'][0]) for size in shifthome.KINDS))
        kinds = contextmenu.kinds()
        self.assertEqual({kinds[10][0], kinds[30][0]}, {home.ROW_LEFT + home.SIDE_OVER})
        self.assertEqual(kinds[20][0], shifthome.LEFT)
        for page in [drawn(menu=menu, home=kind, size=size) for menu in ('top', 'side') for kind in ('big', 'shift') for size in shifthome.KINDS]:
            said = {int(n) for n in re.findall(r'SetProperty\(Portrait\.MenuWide,(\d+),home\)', page)}
            self.assertTrue(said and said <= set(kinds), said)

    def test_whole_pictures_up_to_the_edge(self):
        before, home.LAYOUT = home.LAYOUT, dict(home.LAYOUT, menu='side')
        try:
            for wide in (False, True):
                self.assertLessEqual(home.ROW_LEFT + home.SIDE_OVER + home.fits(wide) * home.LOOK[wide][2], home.ROW_RIGHT + 24)
        finally:
            home.LAYOUT = before


if __name__ == '__main__':
    unittest.main()
