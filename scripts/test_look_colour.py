"""The colour a person chooses on Windows (board v1.7/look-02, Version 1.7): the last build step, the skip list and the page. With KODI_BUILT_SKIN set, over a whole finished skin."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import os
from pathlib import Path
import re
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'scripts'), str(ROOT / 'migration/windows/ui'), str(ROOT / 'migration/windows/service.kodi.windows.bootstrap')]
import shared_files
sys.path.insert(0, str(shared_files.LIB))
import colourpage
import home
import lookcolour as look
import portrait as p
import paper
import switch_pages
lc = colourpage.lc
STATES = ('FF30D158', 'FFFF9F0A', 'FFFF453A', 'FFFFD60A', 'FFBF5AF2', 'FF5E5CE6', 'FF30B0C7', 'FFFF375F')


class Kodi:
    """Skin strings as Kodi keeps them."""
    def __init__(self):
        self.said = {}

    def getInfoLabel(self, text):
        return self.said.get(text[len('Skin.String('):-1], '')

    def executebuiltin(self, text):
        what, rest = text.split('(', 1)
        name, _, value = rest[:-1].partition(',')
        self.said[name] = value if what == 'Skin.SetString' else ''


def seen(text, kodi):
    """The page's XML with each variable worked out as Kodi does."""
    def value(m):
        shade, code = m[1], m[2]
        now = kodi.said.get('Look.' + shade)
        return code[:2] + now if now else code
    return re.sub(r'\$VAR\[Look_([A-Za-z]+)_([0-9A-F]{8})\]', value, text)


def wrap(body):
    return '<window><controls>%s</controls></window>' % body


class Step(unittest.TestCase):
    PAGE = wrap(p.surface(0, 0, 200, 80, 'pill_80.png', 'FF0A84FF', 40) + p.label(0, 0, 200, 80, 'OK', 'wd_button', 'FFFFFFFF', 'center') + p.label(0, 100, 200, 40, 'See all', 'wd_button', 'FF4FA8FF') +
                p.icon(0, 200, 30, 'check.png', 'FF0A84FF') + p.label(0, 300, 200, 40, 'Plain', 'wd_button', 'FFFFFFFF') + p.surface(0, 400, 9, 9, 'pill_80.png', '2E0A84FF') + '<!-- colordiffuse="FF0A84FF" -->')

    def test_nothing_chosen_is_the_page_as_it_was(self):
        done, used = look.page(self.PAGE, 'IOSAny.xml')
        self.assertNotEqual(done, self.PAGE)
        self.assertEqual(seen(done, Kodi()), self.PAGE)
        self.assertEqual(look.plain(done), self.PAGE)

    def test_a_colour_is_a_pair_and_a_word(self):
        kodi = Kodi()
        lc.choose(kodi, 'yellow')
        root = ET.fromstring(seen(look.page(self.PAGE, 'IOSAny.xml')[0], kodi))
        self.assertEqual([t.get('colordiffuse') for t in root.iter('texture')], ['FFFFD60A', 'FFFFD60A', '2EFFD60A'])
        self.assertEqual([t.text for t in root.iter('textcolor')], ['FF000000', 'FFFFD60A', 'FFFFFFFF'])      # black on the yellow button, the plain word stays white
        lc.choose(kodi, 'red')
        root = ET.fromstring(seen(look.page(self.PAGE, 'IOSAny.xml')[0], kodi))
        self.assertEqual([t.get('colordiffuse') for t in root.iter('texture')], ['FFE5383B', 'FFFF6961', '2EE5383B'])      # a glyph is small: the lighter shade

    def test_a_word_that_also_stands_on_grey_keeps_its_white(self):
        text = wrap(p.surface(0, 0, 200, 80, 'pill_80.png', 'FF0A84FF', 40, '<visible>Control.HasFocus(5)</visible>') + p.label(0, 0, 200, 80, 'OK', 'wd_button', 'FFFFFFFF'))
        self.assertNotIn('Look_Word', look.page(text, 'IOSAny.xml')[0])

    def test_what_has_its_own_blue_stays(self):
        for page, body in (('Settings.xml', p.surface(0, 0, 56, 56, 'tile84.png', 'FF0A84FF')), ('IOSWinP2P.xml', p.icon(0, 0, 76, '$INFO[Window.Property(p.icon)]', 'FF64B5FF')),
                           ('IOSProvidersPage.xml', p.label(0, 0, 9, 9, '$INFO[ListItem.Property(word)]', 'wd_body', 'FF64B5FF'))):
            self.assertEqual(look.page(wrap(body), page), (wrap(body), set()), page)
            self.assertNotEqual(look.page(wrap(body), 'IOSAny.xml')[1], set())
        for where, what, why in look.STAYS:
            re.compile(where), re.compile(what)
            self.assertGreater(len(why), 20)

    def test_installed(self):
        with tempfile.TemporaryDirectory() as folder:
            pages = Path(folder) / '1080i'
            pages.mkdir()
            (pages / 'IOSAny.xml').write_text(self.PAGE, encoding='utf-8')
            (pages / 'Includes.xml').write_text('<includes>\n</includes>\n', encoding='utf-8')
            self.assertEqual(look.install(folder), ['IOSAny.xml'])
            names = {v.get('name') for v in ET.parse(pages / 'Includes.xml').getroot()}
            self.assertEqual(names, set(re.findall(r'\$VAR\[([^\]]+)\]', (pages / 'IOSAny.xml').read_text(encoding='utf-8'))))
            old = (pages / 'Includes.xml').read_text(encoding='utf-8')      # rules an older step wrote are written anew, each once
            (pages / 'Includes.xml').write_text(re.sub('(?s)<value.*?</variable>', '<value>old</value></variable>', old), encoding='utf-8')
            (pages / 'IOSAny.xml').write_text(self.PAGE, encoding='utf-8')
            look.install(folder)
            self.assertEqual(sorted((pages / 'Includes.xml').read_text(encoding='utf-8').split()), sorted(old.split()))
            before = (pages / 'Includes.xml').read_bytes()
            self.assertEqual(look.install(folder), [])
            self.assertEqual((pages / 'Includes.xml').read_bytes(), before)


class Filled(unittest.TestCase):
    def test_play_and_the_page_you_are_on(self):
        kodi = Kodi()
        for xml, before, after in ((home.button(4001, 0, 0, 240, 'Play', 'noop', True, glyph='play.png'), {'FFFFFFFF', 'FF000000'}, {'FF8E44E0', 'FFFFFFFF'}),
                                   (home.here_mark(), {'FF2C2C2E'}, {'FF8E44E0'})):
            done = look.page(wrap(xml), 'Home.xml')[0]
            self.assertNotIn('look=', done)
            codes = lambda text: {c or d for c, d in re.findall(r'colordiffuse="([^"]+)"|<textcolor>([^<]+)<', text)}
            self.assertEqual(codes(seen(done, kodi)), before)
            lc.choose(kodi, 'purple')
            self.assertEqual(codes(seen(done, kodi)), after)
            lc.reset(kodi)
        bar = look.page(wrap(home.top_nav('library')), 'Custom_1103_Hub.xml')[0]
        self.assertEqual((bar.count('Look_Fill_FF2C2C2E'), bar.count('Look_Word_FF4FA8FF')), (1, 1))

    def test_info_stays_glass(self):
        self.assertNotIn('look=', home.button(4002, 0, 0, 240, 'Info', 'noop'))


class Page(unittest.TestCase):
    def test_codes_of_the_board(self):
        self.assertEqual(len(lc.COLOURS), 9)
        self.assertEqual(lc.find('blue')['text'], '4FA8FF')         # today's own
        light = lambda code: sum(w * (c / 12.92 if c <= .03928 else ((c + .055) / 1.055) ** 2.4) for w, c in zip((.2126, .7152, .0722), (int(code[i:i + 2], 16) / 255 for i in (0, 2, 4))))
        for key, _, fill, word, text in lc.COLOURS:
            a, b = sorted((light(fill), light(word)))
            self.assertGreaterEqual((b + .05) / (a + .05), 3, key)
            self.assertGreaterEqual((light(text) + .05) / (light('1C1C1E') + .05), 4.5, key)

    def test_choose_and_reset(self):
        kodi = Kodi()
        self.assertIsNone(lc.chosen(kodi))
        lc.choose(kodi, 'teal')
        self.assertEqual((lc.chosen(kodi)['name'], kodi.said['Look.Fill'], kodi.said['Look.Text'], kodi.said['Look.Word']), ('Teal', '00809A', '40C8E0', 'FFFFFF'))
        lc.reset(kodi)
        self.assertEqual(set(kodi.said.values()), {''})
        lc.choose(kodi, 'nothing like it')
        self.assertIsNone(lc.chosen(kodi))

    def test_the_picture_is_the_app_as_it_is(self):
        usual = lc.preview(None)
        self.assertEqual((usual['co.fill'], usual['co.word'], usual['co.pill']), ('ffffffff', 'ff000000', 'ff2c2c2e'))      # white Play, grey page button: nobody takes it for Blue
        self.assertEqual(lc.preview(lc.find('blue'))['co.fill'], 'ff0a84ff')
        self.assertEqual((lc.preview(None, True)['co.fill'], lc.preview(lc.find('blue'), True)['co.text'], lc.preview(lc.find('yellow'), True)['co.fill']), ('ff000000', 'ff0063cc', 'ffffd60a'))
        for _, _, _, _, text in lc.COLOURS:
            self.assertEqual(paper.light('FF' + text)[2:] if text != 'C7C7CC' else '48484A', lc.TEXT_LIGHT[text])

    def test_a_focus_before_the_page_is_ready_is_no_fault(self):
        text = (ROOT / 'migration/windows/service.kodi.windows.bootstrap/look_colour.py').read_text(encoding='utf-8')
        page = text[text.index('class Page('):]
        self.assertLess(page.index('start = None'), page.index('def onInit'))
        self.assertIn('if self.start is None:\n                return', page[page.index('def onFocus'):page.index('def onClick')])

    def test_every_button_is_reached(self):
        root = ET.fromstring(colourpage.page())
        ways = {c.get('id'): {w: c.findtext(w) for w in ('onup', 'ondown', 'onleft', 'onright')} for c in root.iter('control') if c.get('type') == 'button'}
        self.assertEqual(len(ways), 14)      # nine colours, three of Light or dark, Reset and Back
        todo, been = ['9405'], set()
        while todo:
            at = todo.pop()
            if at not in been:
                been.add(at)
                self.assertTrue(all(w in ways for w in ways[at].values() if w), (at, ways[at]))
                todo += [w for w in ways[at].values() if w]
        self.assertEqual(been, set(ways))
        bottom = max(float(c.findtext('top')) + float(c.findtext('height')) for c in root.iter('control') if c.get('type') == 'button')
        self.assertLess(bottom, 1060)

    def test_the_blue_dot_stays_blue(self):
        kodi = Kodi()
        lc.choose(kodi, 'red')
        text = seen(look.page(colourpage.page(), colourpage.NAME)[0], kodi)
        for _, _, fill, _, _ in lc.COLOURS:
            self.assertIn('colordiffuse="ff%s">%sco_dot.png' % (fill.lower(), p.MEDIA), text)      # small letters: the same in light

    def test_its_row_and_its_reset(self):
        self.assertEqual(switch_pages.HUB[0][1][0][4], 'colour')
        self.assertIn('colour', switch_pages.RESETS)


@unittest.skipUnless(os.environ.get('KODI_BUILT_SKIN'), 'KODI_BUILT_SKIN not set')
class Built(unittest.TestCase):
    maxDiff = None
    """Run before the step has been over the skin, or after: a finished page is the page with its variables worked out."""
    def test_every_page_is_the_same_with_nothing_chosen_and_state_colours_stay(self):
        loose = []
        for path in sorted((Path(os.environ['KODI_BUILT_SKIN']) / '1080i').glob('*.xml')):
            text = path.read_bytes().decode('utf-8')
            if path.name.startswith('Includes') or not re.search('(?i)' + '|'.join(look.BLUES), text):
                continue
            before = look.plain(text)
            done, _ = look.page(before, path.name)
            self.assertEqual(seen(done, Kodi()).upper(), look.LOOK.sub('', before).upper(), path.name)
            if path.name.startswith('IOSPhone'):
                continue
            # A blue among two or more colours that say something, at the same place with the same picture or words, says something too.
            root = ET.fromstring(before.encode('utf-8'))
            marks = [s for _, s in look.choices(root, path.name)]
            places, at = {}, 0
            for node in root.iter():
                for code in ([node.get('colordiffuse')] if node.get('colordiffuse') is not None else []) + ([node.text or ''] if node.tag in look.TEXTS else []):
                    places[(node, node.tag)] = (code.upper(), marks[at])
                    at += 1
            for holder in root.iter():
                group = {}
                for c in holder.findall('control'):
                    for node in (c.find('texture'), c.find('textcolor')):
                        if node is not None and (node, node.tag) in places:
                            drawn = node.text if node.tag == 'texture' else c.findtext('label')
                            group.setdefault((c.get('type'), c.findtext('left'), c.findtext('top'), c.findtext('width'), drawn), []).append(places[(node, node.tag)])
                for where, said in group.items():
                    if len({c for c, _ in said} & set(STATES)) > 1 and any(s for c, s in said if c[2:] in look.BLUES):
                        loose.append((path.name, where))
        self.assertEqual(sorted(set(loose), key=str), [], 'a blue that means something: add it to STAYS in lookcolour.py')


if __name__ == '__main__':
    unittest.main()
