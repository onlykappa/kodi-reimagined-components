"""Settings, Customisation, Video controls (Version 1.7, board custom-10): every choice can be reached and pressed, and the example shows what the player then does."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json
import re
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'migration/windows/ui'))
import controlspage as page
import video_controls as v
from test_player_keys import true      # Kodi's conditions, worked out

WINDOW = ET.fromstring(page.xml().split('?>', 1)[1])
PARENT = {c: q for q in WINDOW.iter() for c in q}
BY_ID = {int(c.get('id')): c for c in WINDOW.iter('control') if c.get('id')}


class Skin:
    """The skin settings as Kodi keeps them, and where the keys are."""
    def __init__(self, focus=page.SKIP):
        self.on, self.text, self.focus = {v.NO_TEXT}, {v.HIDE: '3'}, focus

    def facts(self):
        known = {'Skin.HasSetting(%s)' % n: True for n in self.on}
        known['Control.HasFocus(%d)' % self.focus] = True
        for name in (v.SKIP, v.HIDE):
            kept = self.text.get(name, '')
            known.update({'Skin.String(%s,%s)' % (name, kept): True, 'String.IsEqual(Skin.String(%s),%s)' % (name, kept): True, 'String.IsEmpty(Skin.String(%s))' % name: not kept})
        return known

    def so(self, condition):
        return true(condition, self.facts(), False)

    def press(self, ident):
        self.focus = ident
        for click in BY_ID[ident].findall('onclick'):
            what, name, value = re.fullmatch(r'Skin\.(\w+)\(([\w.]+)(?:,(\w+))?\)', click.text).groups()
            if what == 'ToggleSetting':
                self.on ^= {name}
            elif what == 'SetBool':
                self.on.add(name)
            elif what == 'SetString':
                self.text[name] = value
            else:
                self.on.discard(name)
                self.text.pop(name, None)

    def go(self, way):
        for move in BY_ID[self.focus].findall('on' + way):
            if self.so(move.get('condition')):
                self.focus = int(move.text)
                return

    def seen(self, node):
        while node is not None:
            if not all(self.so(c.text) for c in node.findall('visible')):
                return False
            node = PARENT.get(node)
        return True

    def example(self):
        """What the picture on the right shows: the words, and the last part of each picture's name."""
        right = next(c for c in WINDOW.find('controls') if c.findtext('left') == str(page.EX_X))
        out = []
        for c in right.iter('control'):
            what = c.findtext('label') or (c.findtext('texture') or '').rsplit('/', 1)[-1]
            if what and self.seen(c):
                out.append(what)
        return out


def say(text):
    return page.maybe(text)


class Page(unittest.TestCase):
    def test_every_choice_is_reached_by_the_arrows_and_up_goes_the_same_way_back(self):
        skin = Skin(page.BACK)
        met = []
        for _ in range(12):
            skin.go('down')
            met.append(skin.focus)
        rows = [page.ROW + n for n in range(7)]
        self.assertEqual(met[:10], [page.SKIP, page.HIDE] + rows + [page.RESET])
        for back in reversed([page.BACK] + met[:9]):
            skin.go('up')
            self.assertEqual(skin.focus, back)
        for base, count in ((page.SKIP, 3), (page.HIDE, 4)):
            skin.focus = base
            for n in range(1, count):
                skin.go('right')
                self.assertEqual(skin.focus, base + n)
            skin.go('right')
            self.assertEqual(skin.focus, base + count - 1)

    def test_up_and_down_land_on_the_choice_that_is_ticked(self):
        skin = Skin()
        skin.press(page.SKIP + 2)
        skin.press(page.HIDE + 3)
        for start, way, lands in ((page.BACK, 'down', page.SKIP + 2), (page.ROW, 'up', page.HIDE + 3), (page.HIDE, 'up', page.SKIP + 2), (page.SKIP, 'down', page.HIDE + 3)):
            skin.focus = start
            skin.go(way)
            self.assertEqual(skin.focus, lands)

    def test_one_tick_in_each_row_at_every_choice(self):
        for base, choices in ((page.SKIP, page.SKIP_CHOICES), (page.HIDE, page.HIDE_CHOICES)):
            for n in range(len(choices)):
                skin = Skin()
                skin.press(base + n)
                self.assertEqual([skin.so(state) for _, state, _, _ in choices], [m == n for m in range(len(choices))])
        skin = Skin()
        skin.text.pop(v.HIDE)                                     # emptied on the old page: never
        self.assertEqual([skin.so(state) for _, state, _, _ in page.HIDE_CHOICES], [False, False, False, True])

    def test_the_example_follows_every_press(self):
        skin = Skin()
        now = skin.example()
        for shown in ('gear.png', 'gauge-high.png', 'airplay.png', '$NUMBER[10]', say('Continue Watching'), say('Example Film'), say('While watching a movie')):
            self.assertIn(shown, now)
        self.assertNotIn(say('Skip intro') + '  \u203a', now)
        skin.press(page.SKIP + 2)
        self.assertEqual([w for w in skin.example() if w.startswith('$NUMBER')], ['$NUMBER[30]'] * 2)
        self.assertIn(say('Only what you use'), skin.example())
        for n, gone, caption in ((0, say('Next Episode') + '  \u203a', 'While watching an episode'), (1, say('Skip intro') + '  \u203a', 'While watching an episode'), (2, 'gauge-high.png', None),
                                 (3, 'gear.png', None), (4, say('Continue Watching'), None), (5, say('Artwork'), 'Paused')):
            skin = Skin(page.ROW + n)
            self.assertIn(gone, skin.example())
            self.assertIn(say(caption or 'While watching a movie'), skin.example())
            skin.press(page.ROW + n)
            self.assertNotIn(gone, skin.example())
            self.assertIn(say(caption or 'Only what you use'), skin.example())
        skin = Skin(page.ROW + 6)                                 # the description is off when the app is new
        story = say('A short description of the movie shows here.')
        self.assertFalse(any(story in w for w in skin.example()))
        skin.press(page.ROW + 6)
        self.assertTrue(any(story in w for w in skin.example()))

    def test_reset_is_as_new(self):
        new = Skin()
        skin = Skin()
        for ident in [page.SKIP + 1, page.HIDE + 2] + [page.ROW + n for n in range(7)]:
            skin.press(ident)
        skin.press(page.RESET)
        self.assertEqual((skin.on - set(v.HIDE_KNOWN) - {v.TEXT_KNOWN}, skin.text), (new.on, new.text))

    def test_the_first_look_shows_what_the_player_will_do(self):
        ran = v.first('', lambda name: False)
        self.assertIn('Skin.SetString(OSD_Timeout,3)', ran)
        self.assertIn('Skin.SetBool(%s)' % v.NO_TEXT, ran)
        self.assertEqual(v.first('5', lambda name: True), [])                    # a 5 somebody chose stays
        self.assertEqual(v.first('', lambda name: True), [])                     # emptied = never, stays
        self.assertIn('Skin.SetString(OSD_Timeout,3)', v.first('5', lambda name: name == v.HIDE_KNOWN[0]))

    def test_every_word_has_its_five_languages(self):
        rows = json.loads((ROOT / 'scripts/words-1.7-controls.json').read_text(encoding='utf-8'))
        self.assertTrue(all(len(r) in (6, 7) and all(r) for r in rows))
        ours = {r[0] for r in rows}
        for text in re.findall(r"maybe\('([^']+)'", (ROOT / 'migration/windows/ui/controlspage.py').read_text(encoding='utf-8')) + [n for n, _ in v.SWITCHES]:
            self.assertTrue(text in ours or page.maybe(text).startswith('$ADDON'), text)

    def test_the_pictures_are_there(self):
        made = set(page.pictures())
        named = {m for m in re.findall(r'extras/portrait/(vc_\w+\.png)', page.xml())}
        self.assertEqual(named, made)


if __name__ == '__main__':
    unittest.main()
