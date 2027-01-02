"""The PC's menu (boards v1.7/anime-02, anime-03, anime-03b): always six buttons, one pick, any order; the drawn bar follows what is stored."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import importlib.util
import re
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BOOT = ROOT / 'migration/windows/service.kodi.windows.bootstrap'
sys.path[:0] = [str(ROOT / 'scripts'), str(ROOT / 'migration/windows/ui'), str(BOOT)]
import shared_files
sys.path.insert(0, str(shared_files.LIB))


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


import menuorder
home = load('home_for_menu', ROOT / 'migration/windows/ui/home.py')
menupage = load('menupage_for_menu', ROOT / 'migration/windows/ui/menupage.py')
mo = menuorder.mo


class Kodi:
    """The skin's settings, and the conditions the menu is drawn with."""
    def __init__(self, on=()):
        self.bools, self.texts, self.ran = set(on), {}, []

    def getInfoLabel(self, name):
        return self.texts.get(re.fullmatch(r'Skin\.String\((.+)\)', name)[1], '')

    def _one(self, text):
        text = text.strip()
        if text.startswith('!'):
            return not self._one(text[1:])
        for pattern, answer in ((r'Skin\.HasSetting\((.+)\)', lambda m: m[1] in self.bools), (r'String\.IsEmpty\(Skin\.String\((.+)\)\)', lambda m: not self.texts.get(m[1])),
                                (r'String\.IsEqual\(Skin\.String\((.+)\),(.+)\)', lambda m: self.texts.get(m[1], '') == m[2])):
            found = re.fullmatch(pattern, text)
            if found:
                return answer(found)
        raise AssertionError(text)

    def getCondVisibility(self, text):
        parts = re.findall(r'\[[^\]]*\]|[^+\[\]]+', text)
        return all(any(self._one(one) for one in part[1:-1].split(' | ')) if part.startswith('[') else self._one(part) for part in parts if part.strip())

    def executebuiltin(self, text):
        self.ran.append(text)
        name, rest = re.fullmatch(r'(\S+?)\((.*)\)', text).groups()
        if name == 'Skin.SetString':
            key, self.texts[key] = rest.split(',')[0], rest.split(',')[1]
        elif name == 'Skin.SetBool':
            self.bools.add(rest)
        elif name == 'Skin.Reset':
            self.bools.discard(rest), self.texts.pop(rest, None)


class Bar:
    """The bar as Kodi would draw it with these settings."""
    def __init__(self, kodi, xml, base):
        self.kodi, self.base, self.key = kodi, base, {base + n: key for key, n in menuorder.IDS.items()}
        self.groups = {}
        for group in ET.fromstring('<g>%s</g>' % xml).findall('control'):
            button = next((c for c in group.iter('control') if c.get('type') == 'button'), None)
            if button is not None:
                self.groups[int(button.get('id'))] = (group, button)

    def shown(self):
        out = []
        for ident, (group, _) in self.groups.items():
            if group.find('visible') is not None and not self.kodi.getCondVisibility(group.findtext('visible')):
                continue
            slide = [int(a.get('end').split(',')[0]) for a in group.findall('animation') if self.kodi.getCondVisibility(a.get('condition'))]
            assert len(slide) <= 1
            out.append((int(group.findtext('left')) + sum(slide), self.key[ident], ident))
        return sorted(out)

    def step(self, ident, tag):
        return next((int(n.text) for n in self.groups[ident][1].findall(tag) if self.kodi.getCondVisibility(n.get('condition'))), None)


class Six(unittest.TestCase):
    def bar(self, kodi):
        return Bar(kodi, home.top_nav('library', 5000), home.NAV_BASE)

    def check(self, kodi, names):
        bar = self.bar(kodi)
        shown = bar.shown()
        self.assertEqual([key for _, key, _ in shown], names)
        self.assertEqual([x for x, _, _ in shown], [500 + 154 * n for n in range(6)])
        ids = [ident for _, _, ident in shown]
        self.assertEqual([bar.step(i, 'onright') for i in ids], ids[1:] + [9207])
        self.assertEqual([bar.step(i, 'onleft') for i in ids], [None] + ids[:-1])
        self.assertEqual([i for c, i in menuorder.at_end(home.NAV_BASE) if kodi.getCondVisibility(c)], ids[-1:])      # the bell's Left
        self.assertEqual([i for c, i in menuorder.at_end(home.NAV_BASE, False) if kodi.getCondVisibility(c)], ids[:1])

    def test_a_new_app(self):
        self.check(Kodi(), ['home', 'movies', 'sports', 'tv', 'library', 'search'])

    def test_live_takes_the_spot(self):
        kodi = Kodi()
        mo.set_pick(kodi, 'live')
        self.check(kodi, ['home', 'movies', 'live', 'tv', 'library', 'search'])
        self.assertEqual(kodi.ran[-1], mo.SYNC)
        self.assertFalse(mo.set_pick(kodi, 'live'))

    def test_every_order(self):
        import itertools
        for order in list(itertools.permutations(mo.THINGS))[::17]:
            kodi = Kodi(['Portrait.TabOff.sports'])
            mo.write(kodi, list(order))
            self.assertEqual(mo.read(kodi), list(order))
            self.check(kodi, ['live' if thing == 'pick' else thing for thing in order])

    def test_the_usual_order_stores_nothing(self):
        kodi = Kodi()
        mo.write(kodi, mo.moved(mo.THINGS, 'library', 1))
        self.assertEqual(mo.read(kodi), ['home', 'library', 'movies', 'pick', 'tv', 'search'])
        mo.write(kodi, list(mo.THINGS))
        self.assertEqual(kodi.texts, {})

    def test_half_an_order_is_the_usual_one(self):
        kodi = Kodi()
        kodi.texts[mo.PLACE % 'tv'] = '1'
        self.assertEqual(mo.read(kodi), list(mo.THINGS))

    def test_a_person_who_had_seven(self):
        for off, third in (((), 'sports'), (('live',), 'sports'), (('sports',), 'live'), (('live', 'sports', 'movies', 'tv'), 'sports')):
            kodi = Kodi('Portrait.TabOff.' + key for key in off)
            mo.settle(kodi)
            self.check(kodi, ['home', 'movies', third, 'tv', 'library', 'search'])
            self.assertEqual(kodi.bools, {'Portrait.TabOff.live' if third == 'sports' else 'Portrait.TabOff.sports'})
            kodi.ran.clear()
            mo.settle(kodi)
            self.assertEqual(kodi.ran, [])

    def test_reset(self):
        kodi = Kodi(['Portrait.TabOff.sports'])
        mo.write(kodi, mo.moved(mo.THINGS, 'search', 0))
        mo.reset(kodi)
        self.check(kodi, ['home', 'movies', 'sports', 'tv', 'library', 'search'])


class LiveAndSports(unittest.TestCase):
    def test_the_switch_is_there_while_sports_is_not_in_the_menu(self):
        import liveswitch
        for page, other in (('live', 'sports'), ('sports', 'live')):
            root = liveswitch.control(page, 130, 7)
            self.assertIn('Skin.HasSetting(Portrait.TabOff.sports)', root.findtext('visible'))
            home.close_first([root])
            clicks = {c.get('id'): [o.text for o in c.findall('onclick')] for c in root.iter('control') if c.get('id')}
            self.assertEqual(clicks[str(liveswitch.own(page))], ['noop'])
            self.assertEqual(clicks[str(liveswitch.own(other))], ['Dialog.Close(all,true)', 'RunScript(service.kodi.ios.bootstrap,%s)' % other])
            self.assertEqual(liveswitch.downs(page, 7)[-1], ('', 7))


class Moving(unittest.TestCase):
    def setUp(self):
        import menu_page
        self.page, self.wrote = menu_page, []
        self.mover = menu_page.Mover(mo.THINGS, lambda order, before: self.wrote.append((order, before)))

    def test_arrows_move_it_and_the_menu_follows(self):
        self.mover.follow(3)
        self.assertEqual(self.wrote, [])                # nothing is lifted: the arrows only choose
        self.mover.press(4)
        for at in (3, 2, 1):
            self.assertTrue(self.mover.follow(at))
        self.assertEqual(self.mover.order, ['home', 'library', 'movies', 'pick', 'tv', 'search'])
        self.assertEqual(len(self.wrote), 3)
        self.assertEqual(self.wrote[1][1], self.wrote[0][0])
        self.mover.press(1)
        self.assertIsNone(self.mover.lifted)
        self.assertFalse(self.mover.follow(5))

    def test_back_puts_it_where_it_was(self):
        self.mover.press(4)
        self.mover.follow(0)
        self.assertTrue(self.mover.give_up())
        self.assertEqual(self.mover.order, list(mo.THINGS))
        self.assertFalse(self.mover.give_up())          # the next Back closes the page

    def test_a_click_on_another_row_drops_it_there(self):
        self.mover.press(0)
        self.mover.press(5)
        self.assertEqual(self.mover.order[-1], 'home')
        self.assertIsNone(self.mover.lifted)

    def test_the_words_of_the_rows(self):
        said = self.page.rows(mo.THINGS, ['live'], 'tv')
        self.assertEqual([r['label'] for r in said], ['Home', 'Movies', 'Live', 'TV', 'Library', 'Search'])
        self.assertEqual([r['state'] for r in said], ['Always on', 'Always on', 'Your pick', 'Moving', 'Always on', 'Always on'])


class Drawn(unittest.TestCase):
    def test_the_page(self):
        xml = menupage.page()
        root = ET.fromstring(xml.encode('utf-8'))
        ids = [c.get('id') for c in root.iter('control') if c.get('id')]
        self.assertEqual(len(ids), len(set(ids)))
        for words in ('PICK ONE', 'YOUR MENU, IN ORDER', 'Reset to defaults', 'Select a button to move it.', 'Channels and the TV guide', 'Games, scores and replays'):
            self.assertIn(words, xml)
        self.assertNotIn('Anime', xml)                  # no switch for a page that is not there
        self.assertLess(menupage.RESET_Y + menupage.RESET_H + menupage.PICK_H, 1080)      # a third switch still fits
        self.assertEqual({key for key, _, _ in mo.PICKS}, set(menuorder.ON))


if __name__ == '__main__':
    unittest.main()
