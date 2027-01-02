"""Shift, the second kind of Home (board v1.7/custom-03, ui/shifthome.py): the same rows and lists as the Big picture, one place for the chosen row, and nothing of it in the package's Home."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
from pathlib import Path
import re
import sys
import unittest
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import shared_files

sys.path.insert(0, str(shared_files.LIB))
sys.path.insert(0, str(ROOT / 'migration/windows/ui'))
import home
import shifthome

LISTS = [base + 1001 + n for base in home.HEROES.values() for n in range(2)]


class Shift(unittest.TestCase):
    def drawn(self, **layout):
        held = home.LAYOUT
        home.LAYOUT = dict(held, **layout)
        try:
            return home.home_xml()
        finally:
            home.LAYOUT = held

    def controls(self, text):
        return {int(c.get('id')): c for c in ET.fromstring(text).iter('control') if c.get('id')}

    def test_a_film_without_a_picture_is_a_grey_card(self):
        for size in shifthome.SIZES.values():
            for big in (False, True):
                first, second = re.findall(r'<texture[^>]*>([^<]*)</texture>', shifthome._poster(size, home, 5002, big))[:2]
                self.assertTrue(first.endswith('white.png'))
                self.assertEqual(second, '$INFO[ListItem.Art(poster)]')

    def test_nothing_of_it_in_the_usual_home(self):
        self.assertNotIn('Portrait.Shift', self.drawn())
        self.assertEqual(self.drawn(), self.drawn(size='large'))      # the size is Shift's alone

    def test_the_same_rows_with_the_same_contents(self):
        big, shift = self.controls(self.drawn()), self.controls(self.drawn(home='shift'))
        lists = lambda found: {i: c.findtext('content') for i, c in found.items() if c.get('type') == 'list'}
        self.assertEqual(lists(big), lists(shift))

    def test_every_id_other_files_ask_for_is_there(self):
        """startup_loader, page_memory, tab_rows, tab_art, tab_preview, openon, wheel and header look for these."""
        ids = self.controls(self.drawn(home='shift'))
        wanted = [9000, 9010, 9020] + list(range(101, 108)) + [base + n for base in home.HEROES.values() for n in (0, 1, 2)] + LISTS
        self.assertEqual([i for i in wanted if i not in ids], [])

    def test_every_way_leads_to_something(self):
        text = self.drawn(home='shift')
        ids = self.controls(text)
        for c in ids.values():
            for way in ('onup', 'ondown', 'onleft', 'onright', 'onback', 'onfocus', 'onclick'):
                for step in c.findall(way):
                    goes = re.match(r'^(?:SetFocus\()?(\d+)\)?$', step.text or '')
                    if goes and int(goes[1]) not in (9206, 9207, 9208, 9209):      # header.py brings those
                        self.assertIn(int(goes[1]), ids, (c.get('id'), way))

    def test_the_chosen_row_has_one_place_in_every_size(self):
        for size, look in shifthome.SIZES.items():
            ids = self.controls(self.drawn(home='shift', size=size))
            for column in (9000, 9010, 9020):
                top, high, gap = (int(ids[column].findtext(k)) for k in ('top', 'height', 'itemgap'))
                self.assertEqual(top + high, 1080)
                for group in ids[column].findall('control'):
                    self.assertEqual(int(group.findtext('height')), high)      # as high as the column: it lies wholly inside in one place only
                    row = next(c for c in group.iter('control') if c.get('type') == 'list')
                    self.assertEqual(top + int(row.findtext('top')) + shifthome.PAD + look['big'][1], shifthome.BOTTOM)
                self.assertEqual(top + high + gap + shifthome.ABOVE, shifthome.NEXT)      # the next row's title

    def test_exactly_one_layout_fits_the_picked_poster(self):
        ids = self.controls(self.drawn(home='shift'))
        for ident in LISTS:
            here, other = (c.get('condition') for c in ids[ident].findall('focusedlayout'))
            self.assertEqual(other, '!' + here)

    def test_it_only_uses_fonts_the_package_has(self):
        have = {name for name, _, _ in home.FONTS + shifthome.FONTS}
        for size in shifthome.SIZES:
            self.assertEqual(set(re.findall(r'<font>(wd_[^<]+)</font>', self.drawn(home='shift', size=size))) - have, set())


if __name__ == '__main__':
    unittest.main()
