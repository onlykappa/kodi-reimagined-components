"""The menu at the side on Library, Search, Live, Sports and the Menu page (migration/windows/ui/sidepages.py), and Live and Sports together in it (menu_order.py)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import re
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for part in ('scripts', 'migration/windows/ui', 'migration/windows/service.kodi.windows.bootstrap'):
    sys.path.insert(0, str(ROOT / part))
import shared_files
sys.path.insert(0, str(shared_files.LIB))
import layout_page
import menu_order as mo
import menu_page
import menupage
import sidepages as side
import sports


def built():
    return {'IOSWinTabs.xml': menupage.page(), 'IOSSports.xml': sports.xml()}      # the other three need the phone's pages, which only the package has


class Kodi:
    """A skin that keeps what it is told."""
    def __init__(self, *on):
        self.on, self.text = set(on), {}

    def getCondVisibility(self, asked):
        return re.fullmatch(r'Skin\.HasSetting\((.+)\)', asked)[1] in self.on

    def getInfoLabel(self, asked):
        return self.text.get(re.fullmatch(r'Skin\.String\((.+)\)', asked)[1], '')

    def executebuiltin(self, said):
        what = re.fullmatch(r'Skin\.(\w+)\(([^,)]+)(?:,(.*))?\)', said)
        if what:
            word, name, text = what.groups()
            if word == 'SetBool':
                self.on.add(name)
            elif word == 'SetString':
                self.text[name] = text
            else:
                self.on.discard(name)
                self.text.pop(name, None)


class SidePages(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.before = {name: re.sub(r'^<\?xml[^>]*>', '', text) for name, text in built().items()}
        cls.after = {name: side.place(text, name) for name, text in cls.before.items()}

    def test_no_number_twice(self):
        for name, text in self.after.items():
            new = [c.get('id') for c in ET.fromstring(text).iter('control') if c.get('id')]
            old = [c.get('id') for c in ET.fromstring(self.before[name]).iter('control') if c.get('id')]
            self.assertEqual({i for i in new if new.count(i) > max(1, old.count(i))}, set(), name)

    def test_nothing_of_it_without_the_switch(self):
        for name, text in self.after.items():
            root = ET.fromstring(text)
            rail = [c for c in root.find('controls') if c.find(".//control[@id='%d']" % side.BASE) is not None]
            self.assertEqual([[v.text for v in c.findall('visible')] for c in rail], [[side.SIDE]], name)
            for move in root.iter('animation'):
                if move.get('effect') == 'zoom' and move.get('center', '').startswith(str(side.RIGHT)):
                    self.assertEqual(move.get('condition'), side.SIDE)
            for way in root.iter('onleft'):
                if (way.text or '').isdigit() and side.BASE <= int(way.text) < side.BASE + 7 and way.get('condition'):
                    self.assertIn(side.SIDE, way.get('condition'))

    def test_left_opens_the_menu_also_from_a_search_field_a_row_and_a_page_that_cannot_load(self):
        bar = '<control type="image"><left>%d</left><texture>a/glass_96.png</texture></control>' % (side.menuorder.LEFT0 - 18)
        page = ET.fromstring('<window><controls><control type="edit" id="1"/><control type="button" id="2"><onleft>noop</onleft></control><control type="grouplist" id="3"><orientation>horizontal</orientation>'
                             '<onleft>noop</onleft></control><control type="grouplist" id="4"><orientation>vertical</orientation></control><control type="button" id="5"><onleft>2</onleft></control></controls></window>')
        side._ways_out(page, ET.fromstring('<a>%s</a>' % bar), 9346)
        opens = [c.get('id') for c in page.iter('control') if [(w.text, w.get('condition')) for w in c.findall('onleft')][:1] == [('9346', side.SIDE)]]
        self.assertEqual(opens, ['1', '2', '3'])
        again = next(c for c in ET.fromstring(self.after['IOSSports.xml']).iter('control') if c.get('id') == '9105')
        self.assertEqual(again.find('onleft').get('condition'), side.SIDE)

    def test_left_to_the_button_for_lost_focus_opens_the_menu_first(self):
        page = sports.xml().replace('<control type="button" id="9132">', '<control type="button" id="9132"><onleft>%d</onleft>' % side.wheel.ANCHOR)
        button = next(c for c in ET.fromstring(side.place(page, 'IOSSports.xml')).iter('control') if c.get('id') == '9132')
        self.assertEqual([(line.text, line.get('condition')) for line in button.findall('onleft')], [('9347', side.SIDE), (str(side.wheel.ANCHOR), None)])

    def test_the_bar_on_top_goes_with_the_switch(self):
        for name, text in self.after.items():
            root = ET.fromstring(text)
            parent = {c: q for q in root.iter() for c in q}
            for number in range(9301, 9308):
                node, said = root.find(".//control[@id='%d']" % number), []
                while node in parent:
                    said += [v.text for v in node.findall('visible')]
                    node = parent[node]
                self.assertIn('!' + side.SIDE, said, '%s %d' % (name, number))

    def test_the_page_ends_where_it_ended(self):
        left = side.RIGHT - (side.RIGHT - side.M) * side.ZOOM / 100
        self.assertAlmostEqual(left, side.LEFT, delta=1)

    def test_a_page_that_holds_the_screen_closes_first(self):
        button = ET.fromstring(self.after['IOSSports.xml']).find(".//control[@id='%d']" % (side.BASE + 4))      # Library
        self.assertEqual([c.text for c in button.findall('onclick') if c.text != 'noop'][0], 'Dialog.Close(all,true)')


class LiveAndSports(unittest.TestCase):
    def test_on_top_one_goes_as_the_other_comes(self):
        kodi = Kodi('Portrait.TabOff.live')
        self.assertEqual(mo.press_pick(kodi, 'live', ['sports']), ['live'])
        self.assertEqual(mo.picks(kodi), ['live'])

    def test_at_the_side_both_and_never_none(self):
        kodi = Kodi('Portrait.TabOff.live', mo.SIDE)
        self.assertEqual(mo.press_pick(kodi, 'live', ['sports']), ['live', 'sports'])
        self.assertEqual(mo.picks(kodi), ['live', 'sports'])
        self.assertEqual(mo.press_pick(kodi, 'sports', ['live', 'sports']), ['live'])
        self.assertEqual(mo.picks(kodi), ['live'])
        self.assertEqual(mo.press_pick(kodi, 'live', ['live']), ['live'])
        mo.press_pick(kodi, 'sports', ['live'])
        kodi.on.discard(mo.SIDE)
        self.assertEqual(len(mo.picks(kodi)), 1)      # back on top there is room for one

    def test_each_menu_has_its_own_usual_order_and_the_persons_wins(self):
        kodi = Kodi(mo.SIDE)
        self.assertEqual(mo.read(kodi), list(mo.SIDE_FIRST))
        mo.write(kodi, list(mo.THINGS))      # at the side the order of the bar on top is one a person made
        self.assertEqual(mo.read(kodi), list(mo.THINGS))
        kodi.on.discard(mo.SIDE)
        self.assertEqual(mo.read(kodi), list(mo.THINGS))
        mo.reset(kodi)
        self.assertEqual(kodi.text, {})
        kodi.on.add(mo.SIDE)
        self.assertEqual(mo.read(kodi), list(mo.SIDE_FIRST))

    def test_the_names_written_out_are_the_names(self):
        kodi = Kodi(mo.SIDE, mo.BOTH)
        self.assertEqual((mo.at_side(kodi), len(mo.picks(kodi))), (True, 2))

    def test_the_skin_is_told(self):
        kodi = Kodi()
        layout_page.tell_skin(kodi, {'menu': 'side'})
        self.assertTrue(mo.at_side(kodi))
        layout_page.tell_skin(kodi, {'menu': 'top'})
        self.assertFalse(mo.at_side(kodi))

    def test_the_row_names_both(self):
        self.assertIn('Live, Sports', [row['label'] for row in menu_page.rows(mo.SIDE_FIRST, ['live', 'sports'])])


if __name__ == '__main__':
    unittest.main()
