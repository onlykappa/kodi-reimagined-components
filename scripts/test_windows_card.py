"""The card that rises from the foot (IOSChoiceSheet.xml) on a PC: no row lies under its Cancel, however many it has (HOME PC, 2027-01-01)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import re
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'scripts'), str(ROOT / 'migration/windows/ui')]
import shared_files as theirs  # noqa: E402
sys.path.insert(0, str(theirs.LIB))
import choice_sheet  # noqa: E402
import column  # noqa: E402
import portrait  # noqa: E402
import sheets  # noqa: E402

HIGH = 1080
num = lambda node, tag: float(node.findtext(tag) or 0)


def shown(node, props):
    """Is the control shown with these window properties? Only the conditions the card uses."""
    text = node.findtext('visible')
    if not text:
        return True
    text = re.sub(r'String\.IsEmpty\(Window\(\)\.Property\(([\w.]+)\)\)', lambda m: str(not props.get(m.group(1))), text)
    text = re.sub(r'String\.IsEqual\(Window\(\)\.Property\(([\w.]+)\),(\w+)\)', lambda m: str(props.get(m.group(1)) == m.group(2)), text)
    return bool(eval(text.replace('!', ' not ').replace('+', ' and ').replace('|', ' or '), {'__builtins__': {}}))


def card(xml, spec, end=False):
    """({what is drawn: (top, bottom)} on the screen, {a row: (top, bottom) of what is seen of it}, Cancel), the list at its start or scrolled to its end."""
    props, root = choice_sheet.properties(spec), ET.fromstring(xml.split('?>', 1)[1])
    box = next(c for c in root.iter('control') if c.get('id') == '9800')
    low, size = HIGH - num(box, 'bottom'), HIGH - num(box, 'bottom') - num(box, 'top')
    parts = [c for c in box.findall('control') if shown(c, props)]
    total = sum(num(c, 'height') for c in parts)
    at = low - total if total <= size else low - size - (total - size if end else 0)
    drawn, rows = [], {}
    for c in parts:
        top, foot = max(at, low - size), min(at + num(c, 'height'), low)
        row = re.search(r'row\.(\d)\.label', c.findtext('visible') or '')
        if foot > top:
            drawn.append((top, foot))
            if row:
                rows[int(row.group(1))] = (top, foot)
        at += num(c, 'height')
    for c in root.iter('control'):      # what stands still under the list
        if c.get('type') == 'group' and c.find('bottom') is not None and c.find('height') is not None and shown(c, props):
            top = HIGH - num(c, 'bottom') - num(c, 'height')
            drawn += [(top + num(p, 'top'), top + num(p, 'top') + num(p, 'height')) for p in c.findall('control') if p.get('type') == 'image']
    cancel = next(c for c in root.iter('control') if c.get('id') == '9840')
    return drawn, rows, (HIGH - num(cancel, 'bottom') - num(cancel, 'height'), HIGH - num(cancel, 'bottom')) if shown(cancel, props) else None


def spec(rows, **more):
    return dict({'heading': 'A film', 'sub': 'why', 'rows': [{'label': 'Row %d' % n, 'detail': 'x'} for n in range(rows)]}, **more)


class Card(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.old = '<?xml version="1.0" encoding="UTF-8"?>\n' + column.wrap(choice_sheet.window(portrait))
        cls.new = sheets.steady_foot(cls.old)

    def under(self, xml, what, end):
        drawn, rows, cancel = card(xml, what, end)
        return [n for n, (top, foot) in rows.items() if cancel and top < cancel[1] and foot > cancel[0]]

    def test_no_row_lies_under_cancel(self):
        for count in range(1, choice_sheet.MAX_ROWS + 1):
            for more in ({}, {'foot': 'a note'}, {'link': 'more'}, {'art': 'x.png'}, {'sub': ''}):
                for end in (False, True):
                    self.assertEqual(self.under(self.new, spec(count, **more), end), [], (count, more, end))
        self.assertEqual([self.under(self.old, spec(n), False) for n in (3, 4, 5, 6)], [[], [4], [4, 5], [4, 5]])      # package 242
        self.assertEqual(self.under(self.old, spec(3, foot='a note'), False), [])

    def test_every_row_can_be_seen_whole_and_the_card_ends_above_the_screens_edge(self):
        for count in range(1, choice_sheet.MAX_ROWS + 1):
            for more in ({}, {'foot': 'a note'}, {'sub': ''}):
                whole = set()
                for end in (False, True):
                    drawn, rows, _ = card(self.new, spec(count, **more), end)
                    whole |= {n for n, (top, foot) in rows.items() if foot - top == choice_sheet.ROW_H}
                    self.assertEqual((min(t for t, _ in drawn) >= 0, max(f for _, f in drawn)), (True, HIGH - 36), (count, more))
                self.assertTrue({1, count} <= whole, (count, more))

    def test_a_card_that_fits_is_drawn_as_before(self):
        for what in (spec(1), spec(2), spec(3), spec(1, art='x.png', sub=''), spec(2, foot='a note'), spec(1, link='more', capsule=True)):
            self.assertEqual(sorted(card(self.new, what)[0]), sorted(card(self.old, what)[0]), what)
            self.assertEqual(card(self.new, what)[1:], card(self.old, what)[1:])

    def test_a_click_on_the_cut_row_brings_the_last_row_up(self):
        """Kodi gives a row that is partly hidden no click; it went through to the dimmed page and closed the card."""
        root = ET.fromstring(self.new.split('?>', 1)[1])
        kids = next(g for g in root.iter('control') if g.find("control[@id='9800']") is not None).findall('control')
        order = [c.get('id') for c in kids]
        strip = kids[order.index('9800') - 1]
        self.assertEqual((strip.get('type'), strip.get('id'), order[0]), ('button', None, '9099'))
        end = HIGH - num(strip, 'bottom')
        self.assertEqual(end, HIGH - num(kids[order.index('9800')], 'bottom'))
        self.assertEqual([strip.findtext(t) or '' for t in ('texturefocus', 'texturenofocus', 'label')], [''] * 3)
        wide = [{'label': 'A title that is far too long to stand on one line of the card'}, {'label': 'Main', 'primary': True}]
        for count in range(1, choice_sheet.MAX_ROWS + 1):
            for last in [{}] + wide:
                what = spec(count)
                what['rows'][-1].update(last)
                props = choice_sheet.properties(what)
                goes = [c.text for c in strip.findall('onclick') if shown(ET.fromstring('<c><visible>%s</visible></c>' % c.get('condition')), props)]
                self.assertEqual(len(goes), 1, (count, last))
                self.assertEqual(choice_sheet.result(int(goes[0][9:-1]), count, False), count - 1)
            cut = [(top, foot) for top, foot in card(self.new, spec(count))[1].values() if foot - top < choice_sheet.ROW_H]
            self.assertTrue(all(top >= end - num(strip, 'height') and foot <= end for top, foot in cut), count)

    def test_words_ids_and_order_stay_and_a_second_run_changes_nothing(self):
        bare = lambda xml: [(c.get('id'), c.findtext('label')) for c in ET.fromstring(xml.split('?>', 1)[1]).iter('control') if c.get('id')]
        self.assertEqual(bare(self.new), bare(self.old))
        self.assertEqual(sheets.steady_foot(self.new), self.new)


class Ticks(unittest.TestCase):
    """A list of choices has ticks and no Cancel: the same card with a lower end, in a file the build makes from the same page."""
    @classmethod
    def setUpClass(cls):
        cls.old = '<?xml version="1.0" encoding="UTF-8"?>\n' + column.wrap(choice_sheet.window(portrait))
        cls.new = sheets.steady_foot(cls.old, ticks=True)

    def ticks(self, count, **more):
        return spec(count, **dict({'check': True, 'sub': ''}, **more))

    def test_every_choice_can_be_seen_whole_and_the_card_ends_above_the_screens_edge(self):
        for count in range(1, choice_sheet.MAX_ROWS + 1):
            for more in ({}, {'foot': 'a note'}, {'sub': 'a line'}):
                whole = set()
                for end in (False, True):
                    drawn, rows, cancel = card(self.new, self.ticks(count, **more), end)
                    whole |= {n for n, (top, foot) in rows.items() if foot - top == choice_sheet.ROW_H}
                    self.assertEqual((min(t for t, _ in drawn) >= 0, max(f for _, f in drawn), cancel), (True, HIGH - 36, None), (count, more))
                self.assertTrue({1, count} <= whole, (count, more))
        seen = lambda xml, end: card(xml, self.ticks(8), end)[1]
        self.assertEqual(seen(self.old, False)[5], (880.0, 1044.0))      # package 242: cut by the end of the card, which was not drawn
        self.assertEqual(seen(self.new, False)[5], (880.0, 972.0))       # a piece of the fifth choice says that there are more
        self.assertEqual(seen(self.new, True)[8], (796.0, 972.0))

    def test_a_list_that_fits_is_drawn_as_before(self):
        for what in (self.ticks(1), self.ticks(4), self.ticks(2, foot='a note'), self.ticks(3, sub='a line')):
            self.assertEqual(sorted(card(self.new, what)[0]), sorted(card(self.old, what)[0]), what)
            self.assertEqual(card(self.new, what)[1:], card(self.old, what)[1:])

    def test_a_click_on_the_cut_choice_brings_the_last_one_up(self):
        for xml in (self.new, sheets.steady_foot(self.old)):
            kids = next(g for g in ET.fromstring(xml.split('?>', 1)[1]).iter('control') if g.find("control[@id='9800']") is not None).findall('control')
            at = [c.get('id') for c in kids].index('9800')
            self.assertEqual(num(kids[at - 1], 'bottom'), num(kids[at], 'bottom'))
            self.assertEqual(len(kids[at - 1].findall('onclick')), choice_sheet.MAX_ROWS * (2 + len(choice_sheet.FORMS)))

    def test_the_build_makes_both_cards_from_one_page(self):
        import tempfile
        with tempfile.TemporaryDirectory() as folder:
            skin = Path(folder)
            for name in ('portrait', '1080i'):
                (skin / name).mkdir()
            (skin / '1080i' / choice_sheet.WINDOW).write_text(self.old, encoding='utf-8')
            for _ in range(2):
                sheets.install(skin, pages=())
                ticks, card_ = ((skin / '1080i' / n).read_text(encoding='utf-8') for n in (choice_sheet.TICKS, choice_sheet.WINDOW))
                self.assertEqual([x.replace('pill_96.png', 'pill_128.png') for x in (ticks, card_)], [x.replace('pill_96.png', 'pill_128.png') for x in (self.new, sheets.steady_foot(self.old))])
        self.assertEqual(sheets.TICKS, choice_sheet.TICKS)

    def test_which_card_opens(self):
        import os
        import types
        from unittest import mock
        asked = []

        class Dialog:
            def __init__(self, name, *_):
                asked.append(name)

            def doModal(self):
                pass
        gui = types.SimpleNamespace(WindowXMLDialog=Dialog)
        for system in ('nt', 'posix'):
            with mock.patch.object(os, 'name', system):
                for ticks in (False, True):
                    choice_sheet.choose(spec(2, check=ticks), xbmcgui=gui, xbmc=gui, path='x')
        self.assertEqual(asked, [choice_sheet.WINDOW, choice_sheet.TICKS, choice_sheet.WINDOW, choice_sheet.WINDOW])


if __name__ == '__main__':
    unittest.main()
