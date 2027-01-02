"""Pages widened from the phone (migration/windows/ui/fullwidth.py): a box stays round its text, and a row can be pressed along its whole length."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'scripts'), str(ROOT / 'migration/windows/ui')]
import shared_files as theirs  # noqa: E402
sys.path.insert(0, str(theirs.LIB))
import column  # noqa: E402
import fullwidth  # noqa: E402

WIDE = 0.85      # of the group: a card, a whole row


def groups(xml):
    """[(boxes, texts)] with (kind, id, left, top, right, bottom, words) of every group that has a size, in the page's order. The wrappers inside it are laid flat."""
    root, out = ET.fromstring(xml.split('?>', 1)[1] if xml.lstrip().startswith('<?xml') else xml), []
    for group in root.iter('control'):
        if group.get('type') != 'group' or fullwidth._num(group, 'width') is None:
            continue
        boxes, texts = fullwidth._parts(group)
        form = lambda n: (n.get('type'), n.get('id') or '') + fullwidth._edges(n) + ((n.findtext('label') or '')[:60],)
        out.append((fullwidth._num(group, 'width'), [form(b) for b in boxes], [form(t) for t in texts]))
    return out


def apart(phone, wide):
    """What belongs together on the phone's page and no longer does on the wide one: [(what, id, words or numbers)]. A box is a button or a picture smaller than a row."""
    found, old, new = [], groups(phone), groups(wide)
    if [(len(b), len(t)) for _, b, t in old] != [(len(b), len(t)) for _, b, t in new]:
        raise ValueError('the two pages do not have the same parts')
    for (width, boxes, texts), (wider, boxes2, texts2) in zip(old, new):
        for b, b2 in zip(boxes, boxes2):
            if b[4] - b[2] >= WIDE * width:
                continue
            for t, t2 in zip(texts, texts2):
                if b[2] <= t[2] and t[4] <= b[4] and b[3] <= t[3] and t[5] <= b[5] and not (b2[2] - 2 <= t2[2] and t2[4] <= b2[4] + 2):
                    found.append(('text outside its ' + b[0], b[1], t[6]))
        for card, card2 in zip(boxes, boxes2):
            if card[0] != 'image' or card[4] - card[2] < WIDE * width or card[5] - card[3] < 40 or not any(b[0] == 'button' and b[4] - b[2] >= 0.6 * width for b in boxes):
                continue      # a row that one button fills; a bar with five filters may have empty ends
            share = []
            for c, all_ in ((card, boxes), (card2, boxes2)):
                spots = [c[2] + (c[4] - c[2]) * k / 200 for k in range(201)]
                share.append(sum(any(b[0] == 'button' and b[2] <= x <= b[4] and b[3] < c[5] and b[5] > c[3] for b in all_) for x in spots) / 201)
            if share[0] - share[1] > 0.1:
                found.append(('row not pressed everywhere', next((b[1] for b in boxes if b[0] == 'button'), ''), '%d %% of it, on the phone %d %%' % (100 * share[1], 100 * share[0])))
                break
    return found


class DownloadProblems(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import copy_problems_page
        import portrait
        cls.page = copy_problems_page
        cls.phone = column.wrap(copy_problems_page.page(portrait), **(column.PAGES.get(copy_problems_page.WINDOW) or {}))
        cls.old, cls.new = (fullwidth.place(cls.phone, keep=keep) for keep in (False, True))

    def pressed(self, xml, row, x):
        """The button a click at x in the middle of a row's height reaches (the last one drawn is on top)."""
        for _, boxes, _ in groups(xml):
            if any(b[:2] == ('button', str(row)) for b in boxes):
                card = next(b for b in boxes if b[0] == 'image')
                y = (card[3] + card[5]) / 2
                return ([b[1] for b in boxes if b[0] == 'button' and b[2] <= x(card) < b[4] and b[3] <= y < b[5]] or [''])[-1]

    def test_every_box_holds_its_text_and_every_row_is_pressed_everywhere(self):
        self.assertIn(self.page.WINDOW, fullwidth.TOGETHER)
        self.assertEqual(apart(self.phone, self.new), [])
        was = apart(self.phone, self.old)      # package 242
        self.assertIn(('text outside its button', '9101', 'All'), was)
        self.assertIn(('row not pressed everywhere', '9200', '54 % of it, on the phone 96 %'), was)

    def test_a_click_opens_the_row_up_to_its_button(self):
        for base in (self.page.ROW, self.page.ROW2, self.page.ROW2 + 50):
            act = str(base + 200 if base == self.page.ROW else base + 100)
            for n in (0, self.page.SLOTS - 1):
                row, find = str(base + n), str(int(act) + n)
                middle, before, on = (lambda c: (c[2] + c[4]) / 2), (lambda c: c[4] - 231), (lambda c: c[4] - 130)
                self.assertEqual([self.pressed(self.new, row, x) for x in (middle, before, on)], [row, row, find])
                self.assertEqual([self.pressed(self.old, row, x) for x in (middle, before)], ['', ''])

    def test_no_text_moves_and_nothing_but_places_changes(self):
        texts = lambda xml: [t for _, _, all_ in groups(xml) for t in all_]
        self.assertEqual(texts(self.new), texts(self.old))

        def bare(xml):
            root = ET.fromstring(xml.split('?>', 1)[1])
            for node in root.iter('control'):
                for tag in ('left', 'width'):
                    for found in node.findall(tag):
                        found.text = ''
            return ET.tostring(root)
        self.assertEqual(bare(self.new), bare(self.old))

    def test_the_other_pages_are_widened_as_before(self):
        self.assertEqual(fullwidth.place(self.phone), self.old)


class Queue(unittest.TestCase):
    """Library status > View queue (HOME PC, 2027-01-01): most of a title could not be pressed, and the bar stood beside it."""
    @classmethod
    def setUpClass(cls):
        import portrait
        import queue_page
        cls.page = queue_page
        cls.phone = column.wrap(queue_page.page(portrait), **(column.PAGES.get(queue_page.WINDOW) or {}))
        cls.old, cls.new = (fullwidth.place(cls.phone, page=True, keep=keep) for keep in (False, True))

    def at(self, xml, ident):
        node = next(c for c in ET.fromstring(xml.split('?>', 1)[1]).iter('control') if c.get('id') == str(ident))
        left, width = fullwidth._num(node, 'left'), fullwidth._num(node, 'width')
        return left, left + width

    def test_a_row_is_pressed_from_its_title_to_its_end(self):
        self.assertIn(self.page.WINDOW, fullwidth.TOGETHER)
        self.assertEqual(apart(self.phone, self.new), [])
        self.assertTrue(apart(self.phone, self.old))      # package 242
        p = self.page
        for row in (p.DRIVE_ROW, p.DRIVE_ROW + p.DRIVE_SLOTS - 1, p.PREP_ROW, p.PREP_ROW + p.PREP_SLOTS - 1):
            self.assertEqual((self.at(self.old, row), self.at(self.new, row)), ((558, 1280), (174, 1664)))

    def test_the_bar_starts_under_the_title_and_ends_under_the_percentage(self):
        for bar in (self.page.DRIVE_BARS, self.page.PREP_BARS + self.page.PREP_SLOTS - 1):
            self.assertEqual((self.at(self.old, bar), self.at(self.new, bar)), ((568, 1372), (184, 1756)))

    def test_no_text_moves_and_the_side_buttons_stay(self):
        texts = lambda xml: [t for _, _, all_ in groups(xml) for t in all_]
        self.assertEqual(texts(self.new), texts(self.old))
        for ident in (self.page.DRIVE_MINUS, self.page.PREP_MINUS, self.page.PREP_MOVE, self.page.CANCEL_ALL, self.page.EDIT):
            self.assertEqual(self.at(self.new, ident), self.at(self.old, ident))


class HowItWorks(unittest.TestCase):
    """Settings > How it works, the numbered steps (HOME PC, 2027-01-01): the number stood in the step's text, 384 to the right of its circle."""
    @classmethod
    def setUpClass(cls):
        import portrait
        import settings_page
        cls.phone = column.wrap(settings_page.how_steps_page(portrait), **(column.PAGES.get('IOSHowSteps.xml') or {}))
        cls.old, cls.new = (fullwidth.place(cls.phone, keep=keep) for keep in (False, True))

    def steps(self, xml):
        """{number: (its circle's edges, its own, the left of the step's words)}"""
        found = {}
        for _, boxes, texts in groups(xml):
            for t in texts:
                if t[6][:3] == '[B]' and t[6][3:-4].isdigit():
                    found[int(t[6][3:-4])] = ([b[2:6] for b in boxes if b[4] - b[2] == 64][0], t[2:6], {x[2] for x in texts if x is not t})
        return found

    def test_a_number_stands_in_its_circle(self):
        self.assertIn('IOSHowSteps.xml', fullwidth.TOGETHER)
        phone, old, new = (self.steps(x) for x in (self.phone, self.old, self.new))
        self.assertGreaterEqual(len(phone), 5)
        self.assertEqual(new, phone)
        self.assertEqual({n: t[0] - c[0] for n, (c, t, _) in old.items()}, {n: 384 for n in phone})      # package 242

    def test_only_the_numbers_move(self):
        flat = lambda xml: [x for _, boxes, texts in groups(xml) for x in boxes + texts]
        moved = [a for a, b in zip(flat(self.old), flat(self.new)) if a != b]
        self.assertEqual(sorted(m[6] for m in moved), sorted('[B]%d[/B]' % n for n in self.steps(self.phone)))


if __name__ == '__main__':
    unittest.main()
