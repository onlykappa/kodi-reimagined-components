"""The Layout page (board v1.7/custom-03): what is chosen, what the pictures show, and the ways between the buttons."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
from pathlib import Path
import re
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import shared_files

sys.path.insert(0, str(shared_files.LIB))
sys.path.insert(0, str(ROOT / 'migration/windows/ui'))
sys.path.insert(0, str(ROOT / 'migration/windows/service.kodi.windows.bootstrap'))
import home
import layout_choice
import layout_page as lp
import layoutpage
import page_memory
import shifthome


class Kodi:
    """Answers with the lists of a made-up Home."""
    def __init__(self, lists):
        self.lists, self.ran = lists, []

    def getInfoLabel(self, text):
        found = re.match(r'Container\((\d+)\)\.ListItem(?:Absolute\((\d+)\))?\.(.+)$', text)
        items = self.lists.get(int(found[1]), [])
        n = int(found[2] or 0)
        return items[n].get(found[3], '') if n < len(items) else ''

    def getCondVisibility(self, text):
        return False

    def executebuiltin(self, text):
        self.ran.append(text)


def film(n, **more):
    return dict({'Label': 'Film %d' % n, 'Art(poster)': 'p%d' % n, 'Art(fanart)': 'f%d' % n, 'Genre': 'Drama', 'Year': '2020', 'Plot': 'Plot %d' % n}, **more)


class Page(unittest.TestCase):
    def setUp(self):
        self.root = ET.fromstring(layoutpage.page())
        self.buttons = {int(c.get('id')): c for c in self.root.iter('control') if c.get('type') == 'button'}

    def test_every_choice_has_its_button_and_every_way_an_end(self):
        self.assertEqual([i for i in list(lp.BUTTONS) + [lp.RESET, lp.BACK] if i not in self.buttons], [])
        for ident, c in self.buttons.items():
            for way in ('onup', 'ondown', 'onleft', 'onright'):
                for step in c.findall(way):
                    self.assertIn(int(step.text), self.buttons, (ident, way))

    def test_exactly_one_small_home_shows_in_each_tile(self):
        """For all twelve choices: the conditions of the variants are read as Kodi would."""
        groups = [g for g in self.root.iter('control') if g.get('type') == 'group' and g.findtext('width') == str(layoutpage.SHOT_W)]
        self.assertEqual(len(groups), 4)
        around = {child: c for c in self.root.iter('control') for child in c.findall('control')}      # posters went out past the card: only a list cuts off
        self.assertEqual([(around[g].get('type'), around[g].findtext('width'), around[g].findtext('height')) for g in groups], [('grouplist', str(layoutpage.SHOT_W), str(layoutpage.SHOT_H))] * 4)
        for kind in ('big', 'shift'):
            for menu in ('top', 'side'):
                for size in ('small', 'normal', 'large'):
                    now = {'lp.home': kind, 'lp.menu': menu, 'lp.size': size}
                    for g in groups:
                        seen = [v.findtext('visible') for v in g.findall('control') if v.get('type') == 'group']
                        true = [v for v in seen if all(now[n] == want for n, want in re.findall(r'String\.IsEqual\(Window\.Property\(([^)]+)\),(\w+)\)', v))]
                        self.assertEqual(len(true), 1, (now, seen))

    def test_it_asks_only_for_what_the_script_gives(self):
        text = layoutpage.page()
        given = set(lp.pictures({}, str)) | set(lp.marks({}))
        self.assertEqual(set(re.findall(r'Window\.Property\((lp\.[^)]+)\)', text)) - given, set())
        self.assertEqual(set(re.findall(r'<font>([^<]+)</font>', text)) - {f[0] for f in home.FONTS + shifthome.FONTS}, set())


class Pictures(unittest.TestCase):
    def test_continue_watching_stands_first_and_tells_what_is_left(self):
        kodi = Kodi({4000: [film(0)], 5001: [film(1, **{'Property(KodiIOS.Left)': 'S1 E1 · 50m left', 'Art(landscape)': 'w1'})], 5003: [film(2), film(3)]})
        seen = page_memory.look(kodi, 'home')
        out = lp.pictures(seen, lambda ident: 'Row %d' % ident)
        self.assertEqual((out['lp.pick.title'], out['lp.pick.facts'], out['lp.cards.0'], out['lp.wide.0.0']), ('Film 1', 'S1 E1 · 50m left', '1', 'w1'))
        self.assertEqual((out['lp.row.0'], out['lp.row.1'], out['lp.poster.1.1']), ('Row 5001', 'Row 5003', 'p3'))

    def test_without_it_the_first_row_is_first(self):
        out = lp.pictures(page_memory.look(Kodi({4000: [film(0)], 5002: [film(2)]}), 'home'), str)
        self.assertEqual((out['lp.pick.title'], out['lp.pick.facts'], out['lp.cards.0'], out['lp.row.1']), ('Film 2', 'Drama  ·  2020', '', ''))

    def test_what_is_not_known_stays_empty(self):
        self.assertEqual(set(lp.pictures({}, str).values()), {''})
        self.assertEqual(set(lp.pictures({'art': '', 'wide': [], 'posters': []}, str).values()), {''})      # what an older version kept

    def test_the_rows_titles_are_read_from_both_kinds_of_home(self):
        word = lambda addon, number: 'W%d' % number
        for kind in ('big', 'shift'):
            held = home.LAYOUT
            home.LAYOUT = dict(held, home=kind)
            try:
                text = home.home_xml()
            finally:
                home.LAYOUT = held
            titles = [lp.row_title(text, ident, word) for ident in (5001, 5002, 5003)]
            self.assertTrue(all(titles) and len(set(titles)) == 3, titles)
        self.assertEqual(lp.row_title('', 5001, word), '')


class Reset(unittest.TestCase):
    def test_only_a_changed_layout_draws_home_again(self):
        with tempfile.TemporaryDirectory() as profile:
            kodi = Kodi({})
            self.assertFalse(lp.reset(kodi, profile))
            layout_choice.save(profile, {'home': 'shift'})
            self.assertTrue(lp.reset(kodi, profile))
            self.assertEqual((layout_choice.load(profile), len(kodi.ran)), (layout_choice.DEFAULT, 1))


if __name__ == '__main__':
    unittest.main()
