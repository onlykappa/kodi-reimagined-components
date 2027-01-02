"""The phones' messages in the look of board v1.7/error-02-phones (approved by Sir, 2027-01-01): a whole page under the poster, small pop-ups from edge to edge, and the red buttons."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import unittest
from unittest.mock import patch

import shared_files

sys.path.insert(0, str(shared_files.LIB))

import pages
import portrait
from phone_drawn import State, drawn

WHITE, RED, BLACK = 'FFFFFFFF', 'FFFF453A', 'FF000000'
GREY = pages.GREY_BUTTON
SHORT = 1920      # the page's height on a phone with a home button


def setUpModule():
    phone = patch.object(portrait, 'ON_PC', False)      # placed from the screen's lower edge, as on a phone
    phone.start()
    unittest.addModuleCleanup(phone.stop)


def message(red='2', buttons=('Try another', 'Close'), logo='', **more):
    said = {'msg': 'text', 'msg.h': 'The heading', 'msg.b': 'The words', 'msg.n': len(buttons), 'msg.red': red, 'msg.line': 'A film \u00b7 2025', 'msg.logo': logo,
            'title': 'A film', 'sub': '2025', 'poster': 'poster.jpg', 'q.1.on': '1', 'q.1.label': '1080p'}
    said.update({'msg.b%d' % n: words for n, words in enumerate(buttons, 1)})
    return dict(said, **more)


def one(seen, **want):
    found = [s for s in seen if all(getattr(s, key) == value for key, value in want.items())]
    assert len(found) == 1, (want, found)
    return found[0]


def look(seen, words):
    """A button's colours: the filled picture under its words, and the words' own."""
    said = one(seen, text=words, kind='label')
    under = [s for s in seen if s.kind == 'image' and s.fill in (WHITE, RED, GREY) and s.h < 300 and s.x <= said.x and s.x + s.w >= said.x + said.w and s.y <= said.y and s.y + s.h >= said.y + said.h]
    assert len(under) == 1, (words, under)
    return under[0], said.ink


class Page(unittest.TestCase):
    """Reasons A to J."""
    def seen(self, lines=None, height=2090, **said):
        return drawn(pages.stream_quality_sheet(portrait), State(message(**said), lines=lines, aspect='9:16' if height == SHORT else ''), height)

    def test_the_title_moves_into_the_small_line(self):
        seen = self.seen()
        self.assertFalse([s for s in seen if s.text in ('A film', '2025')])
        one(seen, text='A film \u00b7 2025')
        quality = drawn(pages.stream_quality_sheet(portrait), State({'title': 'A film', 'sub': '2025', 'poster': 'poster.jpg'}))
        one(quality, text='A film'), one(quality, text='2025')

    def test_no_card_and_no_quality_lies_under_the_words(self):
        seen = self.seen()
        self.assertFalse([s for s in seen if s.picture in ('qc_card.png', 'card_top.png', 'card_foot.png')])
        self.assertFalse([s for s in seen if s.text == '1080p'])

    def test_the_buttons(self):
        seen = self.seen()
        white, ink = look(seen, 'Try another')
        self.assertEqual((white.fill, ink), (WHITE, BLACK))
        red, ink = look(seen, 'Close')
        self.assertEqual((red.fill, ink), (RED, portrait.WHITE))
        self.assertEqual((red.x, red.x + red.w), (60, 1020))
        self.assertEqual(red.y + red.h, 2090 - 75)
        self.assertEqual(red.y - white.y - white.h, 30)
        grey, ink = look(self.seen(red='', buttons=('Keep waiting', 'Try another')), 'Try another')
        self.assertEqual((grey.fill, ink), (GREY, portrait.WHITE))

    def test_what_is_pressed_lies_on_what_is_seen(self):
        seen = self.seen(red='4', buttons=('One', 'Two', 'Three', 'Close'))
        for n, words in enumerate(('One', 'Two', 'Three', 'Close')):
            button, (under, _) = one(seen, kind='button', id=9821 + n), look(seen, words)
            self.assertEqual((button.x, button.y, button.w, button.h), (under.x, under.y, under.w, under.h))

    def test_nothing_lies_on_something_else(self):
        for height, most in ((2090, 4), (SHORT, 2)):
            for buttons in range(1, most + 1):
                for head in (1, 2):
                    for body in range(1, 6 if buttons < 4 else 3):
                        for logo in ('', 'logo.png'):
                            names = tuple('B%d' % n for n in range(1, buttons + 1))
                            seen = self.seen(lines={9841: head, 9842: body}, height=height, logo=logo, red='', buttons=names)
                            words = [one([s for s in seen if not s.id], text=t) for t in ('A film \u00b7 2025', 'The heading', 'The words')]
                            poster = one(seen, picture='poster.jpg')
                            self.assertGreaterEqual(words[0].y, poster.y + poster.h * (1 if height == 2090 else .84))
                            self.assertGreaterEqual(words[1].y, words[0].y + 40)
                            self.assertGreaterEqual(words[2].y, words[1].y + pages.HEAD_LINE * head)
                            self.assertLessEqual(words[2].y + pages.TEXT_LINE * body, look(seen, 'B1')[0].y)
                            if logo:
                                mark = one(seen, picture='logo.png')
                                self.assertGreaterEqual(mark.y, words[0].y + 40)
                                self.assertLessEqual(mark.y + mark.h, words[1].y)

    def test_the_debrid_services(self):
        said = message(red='', buttons=('Cancel',), **{'msg': 'list', 'msg.r1': 'One', 'msg.r1.logo': 'one.png', 'msg.r1.sub': 'Signed in', 'msg.r2': 'Two', 'msg.r2.logo': 'two.png', 'msg.r2.sub': 'Signed in'})
        seen = drawn(pages.stream_quality_sheet(portrait), State(said))
        self.assertFalse([s for s in seen if s.picture in ('qc_card.png', 'card_top.png')])
        self.assertEqual((look(seen, 'Cancel')[0].fill, look(seen, 'Cancel')[1]), (RED, portrait.WHITE))
        for words, logo, ident in (('One', 'one.png', 9831), ('Two', 'two.png', 9832)):
            row, ink = look(seen, words)
            self.assertEqual((row.fill, ink), (GREY, portrait.WHITE))
            mark = one(seen, picture=logo)
            self.assertTrue(row.y <= mark.y and mark.y + mark.h <= row.y + row.h)
            self.assertEqual(one(seen, kind='button', id=ident).y, row.y)
        self.assertEqual([s.id for s in seen if s.kind == 'button' and 9831 <= s.id <= 9835], [9831, 9832, 9835])


class Popup(unittest.TestCase):
    """The small pop-ups: Kodi's own box 10 (No, Cancel), 11 (Yes, OK), 12 (a third)."""
    def seen(self, labels, lines=None, height=2090, bar=False):
        return drawn(pages.confirm_dialog(portrait, '<window><controls></controls></window>'), State({}, {1: 'Heading', 9: 'Words', **labels}, set(labels) | ({20} if bar else set()), lines), height)

    def fills(self, labels, **more):
        seen = self.seen(labels, **more)
        return {words: look(seen, words)[0].fill for words in labels.values()}

    def test_the_red_ones(self):
        self.assertEqual(self.fills({11: 'Debrid services', 10: 'Close'}), {'Debrid services': WHITE, 'Close': RED})
        self.assertEqual(self.fills({11: 'Continue', 12: 'Not again', 10: 'Cancel'}), {'Continue': WHITE, 'Not again': GREY, 'Cancel': RED})
        self.assertEqual(self.fills({11: 'Delete this film', 10: 'Cancel'}), {'Delete this film': RED, 'Cancel': GREY})
        self.assertEqual(self.fills({11: 'OK'}), {'OK': WHITE})
        self.assertEqual(self.fills({11: 'Yes', 10: 'No'}), {'Yes': WHITE, 'No': GREY})      # as on the computer
        self.assertEqual(self.fills({10: 'Cancel'}, bar=True), {'Cancel': RED})

    def test_words_on_red_are_white(self):
        self.assertEqual(look(self.seen({11: 'Delete', 10: 'Cancel'}), 'Delete')[1], portrait.WHITE)

    def test_it_goes_from_edge_to_edge_and_is_as_high_as_its_words(self):
        for height in (2090, SHORT):
            for labels in ({11: 'OK'}, {11: 'Go', 10: 'Cancel'}, {11: 'Go', 12: 'Third', 10: 'Cancel'}):
                for head in (1, 2):
                    for body in (1, 3, pages.CONFIRM_LINES):
                        seen = self.seen(labels, {9111: head, 9112: body}, height)
                        card = [s for s in seen if s.fill == pages.POPUP]
                        self.assertEqual({(s.x, s.w) for s in card}, {(0, 1080)})
                        self.assertGreaterEqual(max(s.y + s.h for s in card), height)
                        heading = one([s for s in seen if not s.id], text='Heading')
                        words = one(seen, id=9)
                        self.assertEqual(heading.y - min(s.y for s in card), 82)
                        self.assertGreaterEqual(words.y, heading.y + pages.HEAD_LINE * head)
                        self.assertLessEqual(words.y + pages.TEXT_LINE * body, look(seen, labels[11])[0].y)
                        last = look(seen, labels.get(10, labels[11]))[0]
                        self.assertEqual((last.x, last.w, last.y + last.h), (60, 960, height - 75))


class Heading(unittest.TestCase):
    def test_a_long_one_is_set_smaller_and_stays_above_the_words(self):
        for name, xml, state, ids in (('page', pages.stream_quality_sheet(portrait), State(message(), lines={9841: 3}), (9841, 'The heading', 'The words')),
                                      ('pop-up', pages.confirm_dialog(portrait, '<window><controls></controls></window>'), State({}, {1: 'The heading', 9: '', 11: 'OK'}, {11}, {9111: 3}), (9111, 'The heading', ''))):
            seen = drawn(xml, state)
            heading = one([s for s in seen if not s.id], text='The heading')
            words = one([s for s in seen if not s.id], text='The words') if ids[2] else one(seen, id=9)
            self.assertIn('<font>p_h3</font>', xml)
            self.assertLessEqual(heading.y + 3 * 56, words.y + 14, name)


class Tools(unittest.TestCase):
    """The cards of the tool pages and of Saved links."""
    def seen(self, key, first, count, **said):
        return drawn('<controls>%s</controls>' % portrait.bottom_anchored(pages.foot_card(portrait, key, first, count, (9341, 9342))), State({'%s.%s' % (key, name): value for name, value in said.items()}))

    def test_the_same_shape_and_the_same_red(self):
        seen = self.seen('sheet', 9301, 6, h='Heading', b='Words', n=3, b1='Open', b2='Delete', b3='Cancel', red='2')
        self.assertEqual([look(seen, words)[0].fill for words in ('Open', 'Delete', 'Cancel')], [WHITE, RED, GREY])
        seen = self.seen('card', 9301, 2, h='Heading', b='Words', n=2, b1='Open', b2='Cancel')
        self.assertEqual([look(seen, words)[0].fill for words in ('Open', 'Cancel')], [WHITE, RED])      # Cancel and Close by themselves, when nothing is deleted
        self.assertEqual({(s.x, s.w) for s in seen if s.fill == pages.POPUP}, {(0, 1080)})
        self.assertEqual([s.id for s in seen if s.kind == 'button'], [9301, 9302])


if __name__ == '__main__':
    unittest.main()
