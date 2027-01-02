"""Small round buttons and the Search chips are hit in a wider area than they are drawn: it covers the whole button and never meets another thing that can be clicked."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
from pathlib import Path
import re
import sys
import unittest
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'scripts'), str(ROOT / 'migration/windows/ui')]
import test_windows_ui as pages      # its way of loading the page builders, and its small Search page

CLICKED = ('button', 'togglebutton', 'radiobutton', 'list', 'panel', 'edit', 'slider', 'scrollbar')


def read(text):
    return ET.fromstring(re.sub(r'^\s*<\?xml[^>]*\?>', '', text))


def number(node, tag):
    try:
        return float(node.findtext(tag) or 0)
    except ValueError:
        return 0.0


def places(node, x=0.0, y=0.0, shown=()):
    """(id, drawn box, hit box, conditions it is shown under) of everything that can be clicked, by Kodi's rule: a hitrect counts from the parent, as left and top do."""
    for child in node.findall('control'):
        left, top, wide, high = (number(child, t) for t in ('left', 'top', 'width', 'height'))
        when = shown + tuple(v.text for v in child.findall('visible'))
        if child.get('type') in CLICKED and wide and high:
            drawn = (x + left, y + top, x + left + wide, y + top + high)
            hit = child.find('hitrect')
            area = drawn if hit is None else tuple(a + b for a, b in zip((x, y, x, y), (
                float(hit.get('x')), float(hit.get('y')), float(hit.get('x')) + float(hit.get('w')), float(hit.get('y')) + float(hit.get('h')))))
            yield child.get('id'), drawn, area, when
        yield from places(child, x + left, y + top, when)


def meet(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


class TapArea(unittest.TestCase):
    def check(self, root, wanted, size, never_together=()):
        found = list(places(root.find('controls') if root.find('controls') is not None else root))
        grown = [f for f in found if f[1] != f[2]]
        self.assertEqual(sorted(f[0] for f in grown), sorted(wanted))
        for ident, drawn, area, when in grown:
            self.assertTrue(area[0] <= drawn[0] and area[1] <= drawn[1] and area[2] >= drawn[2] and area[3] >= drawn[3], ident)      # what is seen can always be hit
            self.assertGreaterEqual(min(area[2] - area[0], area[3] - area[1]), size, ident)
            self.assertTrue(area[0] >= 0 and area[1] >= 0, ident)
            for other, _, its, its_when in found:
                if other != ident and not any({a, b} <= set(when + its_when) for a, b in never_together):
                    self.assertFalse(meet(area, its), (ident, area, other, its))

    def test_the_x_and_back_of_the_sheets(self):
        import tracksheets as sheets
        import videosettings as settings
        import customise
        apart = ((sheets.MAIN, sheets.SUB),)      # the sheet and its list of streams are never there together
        self.check(read(sheets.subtitle_window()), [str(sheets.CLOSE), str(sheets.BACK)], 80, apart)
        self.check(read(sheets.audio_window()), [str(sheets.CLOSE), str(sheets.BACK)], 80, apart)
        self.check(read(settings.window()), [str(settings.CLOSE)], 80)
        cards = 0
        for kind in customise.sp.PAGES:
            if kind == 'menu':          # a page with its own Back (menupage.py)
                continue
            root = read(customise.window(kind))
            if root.find('.//hitrect') is not None:
                cards += 1
                self.check(root, [str(customise.CLOSE)], 80)
        self.assertGreaterEqual(cards, 2)

    def test_the_back_of_the_file_page(self):
        import filepicker
        self.check(read(filepicker.page()), [str(filepicker.BACK)], 80)

    def test_the_tv_window_and_its_page(self):
        import playontv as tv
        for text, wanted in ((tv.card_window(), (tv.SEARCH_CANCEL,) + (tv.CHOOSE_CANCEL,) * 3 + (tv.PIN_CANCEL, tv.STOP, tv.PRIMARY, tv.SECONDARY)), (tv.now_window(), (tv.SUBS,))):
            root = read(text)
            cards = [c for c in root.find('controls').findall('control') if c.get('type') == 'group']
            grown = []
            for card in cards:      # one card at a time is there
                lift = lambda ident, box: (box[0], box[1] - 16, box[2], box[3] - 16) if ident == str(tv.PAUSE) else box      # with the Subtitles button there Pause stands 16 higher (_slide(-16))
                found = [(ident, lift(ident, drawn), lift(ident, area), when) for ident, drawn, area, when in places(card)]
                for ident, drawn, area, when in found:
                    self.assertGreaterEqual(area[3] - area[1], 80 if ident not in (str(tv.SUB_LIST), str(tv.SUB_BAR)) else 0, ident)
                    self.assertTrue(area[1] <= drawn[1] and area[3] >= drawn[3], ident)
                    grown += [ident] if area != drawn else []
                    for other, _, its, _ in found:
                        if other != ident and str(tv.SUB_LIST) not in (ident, other) and str(tv.SUB_BAR) not in (ident, other):
                            self.assertFalse(meet(area, its), (ident, other))
            self.assertEqual(sorted(grown), sorted(str(w) for w in wanted))

    def test_the_chips_on_search(self):
        import hubs
        holder = next(c for c in vars(pages).values() if isinstance(c, type) and hasattr(c, 'PAGE') and hasattr(c, 'HOME'))
        root = read(hubs.search_xml(holder.PAGE, holder.HOME))
        group = next(g for g in root.iter('control') if g.get('type') == 'group' and '5210' in [c.get('id') for c in g.findall('control')])      # the small page nests it elsewhere: count from the group
        chips = [(ident, drawn, area) for ident, drawn, area, _ in places(group)]
        self.assertEqual([c[0] for c in chips], ['5210', '5211', '5212'])
        self.assertEqual(float(group.findtext('top')), hubs.CHIP_TOP)
        for (_, _, one), (_, _, two) in zip(chips, chips[1:]):
            self.assertEqual(one[2], two[0])                                                            # half way: no gap and no overlap
        for ident, drawn, area in chips:
            self.assertTrue(area[0] < drawn[0] and area[1] < drawn[1] and area[2] > drawn[2] and area[3] > drawn[3], ident)
            self.assertGreaterEqual(area[3] - area[1], 68)
            self.assertGreaterEqual(hubs.CHIP_TOP + area[1], hubs.FIELD_TOP + hubs.FIELD_H)              # not into the field above
            self.assertLessEqual(hubs.CHIP_TOP + area[3], 308)                                           # nor into the results, 308 on the finished page


if __name__ == '__main__':
    unittest.main()
