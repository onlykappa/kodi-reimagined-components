"""View types (board v1.7/custom-05): the page, and today's posters beside Big posters and List on the two pages that show films."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import re
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'migration/windows/ui'), str(ROOT / 'migration/windows/service.kodi.windows.bootstrap'), str(ROOT / 'scripts')]
import shared_files
sys.path.insert(0, str(shared_files.LIB))
import portrait as p
import grid
import hubs
import view_types as vt
import viewtypes

SHARED = '<window><controls><control type="group"><left>420</left><top>0</top><width>1080</width>%s</control></controls></window>' % p.grid()


class Kodi:
    def __init__(self, now=''):
        self.now, self.did = now, []

    def getInfoLabel(self, name):
        return self.now if name == 'Skin.String(Portrait.Grid)' else ''

    def executebuiltin(self, text):
        self.did.append(text)


def films(text, ident='53'):
    return next(c for c in ET.fromstring(text).iter('control') if c.get('id') == ident)


class Looks(unittest.TestCase):
    def setUp(self):
        self.before = grid.place(SHARED)
        self.after = viewtypes.looks(self.before, '53', 190, 540, 420)
        self.panel = films(self.after)

    def test_todays_posters_are_untouched(self):
        old, new = films(self.before), self.panel
        for name in ('itemlayout', 'focusedlayout'):
            was, now = old.find(name), new.find(name)
            self.assertEqual(now.attrib.pop('condition'), viewtypes.TODAY)
            self.assertEqual(ET.tostring(was).strip(), ET.tostring(now).strip())
        for tag in ('left', 'top', 'width', 'bottom', 'onup', 'visible'):
            self.assertEqual(old.findtext(tag), new.findtext(tag), tag)

    def test_each_choice_has_one_pair_of_layouts(self):
        for name in ('itemlayout', 'focusedlayout'):
            self.assertEqual([c.get('condition') for c in self.panel.findall(name)], [viewtypes.TODAY, viewtypes.BIG, viewtypes.LIST])

    def test_five_big_ones_and_one_name_fit_across(self):
        wide = int(self.panel.findtext('width'))
        across = {c.get('condition'): wide // int(c.get('width')) for c in self.panel.findall('itemlayout')}
        self.assertEqual(across, {viewtypes.TODAY: 7, viewtypes.BIG: 5, viewtypes.LIST: 1})

    def test_big_keeps_every_mark_and_writes_the_title_once(self):
        today, large = self.panel.findall('focusedlayout')[:2]
        marks = lambda layout: sorted(v.text for v in layout.iter('visible') if 'Indicator.' in (v.text or ''))
        self.assertEqual(marks(today), marks(large))
        under = [c for c in large.iter('control') if int(c.findtext('top') or 0) >= viewtypes.BIG_H and c.findtext('label')]
        self.assertEqual([(c.get('type'), c.findtext('label')) for c in under], [('label', '$INFO[ListItem.Label]')])

    def test_the_story_is_of_the_film_one_is_on(self):
        beside = next(c for c in ET.fromstring(self.after).iter('control') if c.findtext('description') == viewtypes.MARK)
        text = ET.tostring(beside, encoding='unicode')
        self.assertFalse(re.findall(r'(?<![\w).])ListItem\.', text))
        for what in ('Art(poster)', 'Label', 'Genre', 'Year', 'MPAA', 'Plot', 'IsPlayed'):
            self.assertIn('Container(53).ListItem.' + what, text)
        self.assertTrue(beside.findtext('visible').startswith(viewtypes.LIST))
        self.assertGreaterEqual(420 + int(beside.find('control').findtext('left')), 72 + viewtypes.ROW_W)      # beside the names, not over them

    def test_a_second_run_changes_nothing(self):
        self.assertEqual(viewtypes.looks(self.after, '53', 190, 540, 420), self.after)
        again = viewtypes.looks(grid.place(self.after, lambda: SHARED), '53', 190, 540, 420)
        self.assertEqual(len(films(again).findall('itemlayout')), 3)

    def test_search_has_them_too(self):
        cell = hubs._poster_container('panel', 5201, 68, 308, 1784, 768, 'x', '5210', '5201', 'true')
        text = '<window><controls>%s</controls></window>' % ET.tostring(cell, encoding='unicode')
        panel = films(viewtypes.looks(text, '5201', 312, 440, 0), '5201')
        self.assertEqual([1784 // int(c.get('width')) for c in panel.findall('itemlayout')], [9, 5, 1])
        self.assertEqual([c.text for c in panel.findall('onup')], ['5210'])


class Page(unittest.TestCase):
    def setUp(self):
        self.root = ET.fromstring(viewtypes.page().split('\n', 1)[1])

    def test_every_button_is_reached_and_ids_are_not_double(self):
        buttons = {c.get('id'): c for c in self.root.iter('control') if c.get('type') == 'button'}
        seen, todo = set(), [str(vt.FIRST)]
        while todo:
            one = todo.pop()
            if one in buttons and one not in seen:
                seen.add(one)
                todo += [buttons[one].findtext(way) for way in ('onup', 'ondown', 'onleft', 'onright')]
        self.assertEqual(seen, set(buttons))
        ids = [c.get('id') for c in self.root.iter('control') if c.get('id')]
        self.assertEqual(len(ids), len(set(ids)))

    def test_it_all_stands_on_the_screen(self):
        for c in self.root.iter('control'):
            if c.get('type') == 'button':
                self.assertLessEqual(int(c.findtext('top')) + int(c.findtext('height')), 1080)

    def test_pictures_are_the_persons_own_and_nothing_is_made_up(self):
        card = lambda name: {'name': name, 'art': name + '.jpg'}
        seen = {'movies': {'posters': [card('A'), card('B')]}, 'tv': {'posters': [card('B'), card('C')]}}
        self.assertEqual([c['name'] for c in vt.films(seen)[1]], ['A', 'B', 'C'])
        nothing = vt.pictures({})
        self.assertFalse(any(nothing.values()))
        asked = set(re.findall(r'Window\.Property\((vt\.[\w.]+)\)', viewtypes.page())) - {'vt.now'}
        self.assertLessEqual(asked, set(nothing))


class Choice(unittest.TestCase):
    def test_nothing_chosen_or_unknown_is_posters(self):
        self.assertEqual([vt.chosen(Kodi(x)) for x in ('', 'large', 'list', 'odd')], ['', 'large', 'list', ''])

    def test_choosing(self):
        kodi = Kodi()
        for want in ('list', ''):
            vt.choose(kodi, want)
        self.assertEqual(kodi.did, ['Skin.SetString(Portrait.Grid,list)', 'Skin.Reset(Portrait.Grid)'])


class Story(unittest.TestCase):
    def test_the_story_of_the_list_ends_on_a_whole_line(self):
        source = (ROOT / 'migration/windows/ui/viewtypes.py').read_text(encoding='utf-8')
        self.assertIn("(1080 - 24 - (y + 100)) // LINE * LINE, says('Plot')", source)


if __name__ == '__main__':
    unittest.main()
