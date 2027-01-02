"""Light mode: the build step (migration/windows/ui/paper.py) and the choice (look_paper.py). Dark must stay the page it was, and read no list of colours."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json
import re
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for part in ('migration/windows/ui', 'migration/windows/service.kodi.windows.bootstrap'):
    sys.path.insert(0, str(ROOT / part))
import look_paper
import paper

M = 'special://skin/extras/portrait/'
WHITES = {'white.png', 'round_s.png', 'pill_64.png', 'tile84.png', 'r21.png', 'focus_20.png'}
FADE = M + 'fade_up.png'


def image(x, y, w, h, texture, code='', more=''):
    return '<control type="image"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><texture%s>%s</texture>%s</control>' % (x, y, w, h, ' colordiffuse="%s"' % code if code else '', texture, more)


def label(x, y, w, h, code, text='Word'):
    return '<control type="label"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label>%s</label><textcolor>%s</textcolor></control>' % (x, y, w, h, text, code)


def wrap(*body):
    return '<window><controls>%s%s</controls></window>' % (image(0, 0, 1920, 1080, M + 'white.png', 'FF000000'), ''.join(body))


class Kodi:
    def __init__(self, choice='', drawn='SKINDEFAULT', free=True):
        self.choice, self.drawn, self.free, self.asked = choice, drawn, free, []

    def getInfoLabel(self, text):
        return self.choice

    def getCondVisibility(self, text):
        return self.free

    def executebuiltin(self, text):
        self.asked.append(text)

    def executeJSONRPC(self, text):
        said = json.loads(text)
        self.asked.append(said['method'])
        if said['method'].endswith('SetSettingValue'):
            self.drawn = said['params']['value']
            return '{"result": true}'
        return json.dumps({'result': {'value': self.drawn}})


class Page(unittest.TestCase):
    def inks(self, xml, name='IOSSomething.xml'):
        new = paper.page(xml, name, WHITES, {FADE})[0]
        self.assertTrue(paper.same_in_dark(xml, new, {FADE}))
        return [e.text for e in ET.fromstring(new).iter('textcolor')], new

    def test_codes_of_the_board(self):
        for dark, light in (('FF1C1C1E', 'FFFFFFFF'), ('FFFFFFFF', 'FF000000'), ('FF000000', 'FFF2F2F7'), ('FF2C2C2E', 'FFE5E5EA'), ('FF4FA8FF', 'FF0063CC'), ('FF0A84FF', 'FF0A84FF'),
                            ('FFFF453A', 'FFFF453A'), ('B3000000', 'B3000000'), ('99EBEBF5', '993C3C43')):
            self.assertEqual(paper.light(dark), light)

    def test_words_on_a_card_turn_and_words_on_a_colour_stay(self):
        xml = wrap(image(0, 0, 400, 100, M + 'round_s.png', 'FF1C1C1E'), label(0, 0, 400, 100, 'FFFFFFFF'), image(500, 0, 400, 64, M + 'pill_64.png', 'FF0A84FF'), label(500, 0, 400, 64, 'FFFFFFFF'),
                   image(0, 200, 300, 400, '$INFO[ListItem.Art(poster)]'), label(20, 220, 200, 40, 'FFFFFFFF'), image(500, 200, 100, 60, M + 'r21.png', 'B3000000'), label(500, 200, 100, 60, 'FFFFFFFF'))
        self.assertEqual(self.inks(xml)[0], ['FFFFFFFF', 'ffffffff', 'ffffffff', 'ffffffff'])

    def test_a_word_on_a_fade_over_a_picture_turns_with_the_fade(self):
        inks, new = self.inks(wrap(image(0, 0, 300, 400, '$INFO[ListItem.Art(poster)]'), image(0, 200, 300, 200, FADE), label(0, 300, 300, 40, 'FFFFFFFF')))
        self.assertEqual(inks, ['FFFFFFFF'])
        self.assertIn('$VAR[Paper_fade_up]', new)

    def test_dark_glass_has_a_light_twin_under_it(self):
        glass = M + 'glass_72.png'
        xml = wrap('<control type="group"><visible>shown</visible><control type="button" id="9001"><width>72</width><height>72</height><label>Close</label><textcolor>FFFFFFFF</textcolor>'
                   '<texturefocus border="36" colordiffuse="FFFFFFFF">%s</texturefocus><texturenofocus border="36" colordiffuse="FFFFFFFF">%s</texturenofocus><visible>here</visible></control>%s</control>'
                   % (glass, glass, image(13, 13, 46, 46, 'special://skin/extras/icons/xmark.png', 'FFFFFFFF')))
        new = paper.page(xml, 'IOSSomething.xml', WHITES, {FADE, glass})[0]
        self.assertTrue(paper.same_in_dark(xml, new, {FADE, glass}))
        under, button, cross = ET.fromstring(new).find('.//control[@type="group"]').findall('control')
        self.assertEqual((under.find('texture').text, under.find('texture').attrib), (M + 'glass_72_light.png', {'border': '36', 'colordiffuse': 'Paper_Lid'}))
        self.assertEqual([under.findtext(k) for k in ('width', 'height', 'visible')], ['72', '72', 'here'])
        self.assertEqual([button.find(k).get('colordiffuse') for k in ('texturefocus', 'texturenofocus')], ['Paper_Glass'] * 2)
        self.assertEqual((button.findtext('textcolor'), cross.find('texture').get('colordiffuse')), ('FFFFFFFF', 'FFFFFFFF'))      # black on it in light
        self.assertEqual((paper.NAMES['Paper_Glass'], paper.NAMES['Paper_Lid']), (('FFFFFFFF', '00FFFFFF'), ('00FFFFFF', 'FFFFFFFF')))

    def test_a_small_tile_and_its_sign_keep_their_colours(self):
        for code, said in (('FF0A84FF', 'ff0a84ff'), ('FF636366', 'ff636366'), ('FFFFFFFF', 'ffffffff'), ('$INFO[Window.Property(tint)]', '$INFO[Window.Property(tint)]')):
            _, new = self.inks(wrap(image(28, 10, 56, 56, M + 'tile84.png', code, '<visible>!a</visible>'), image(39, 21, 34, 34, 'special://skin/extras/icons/gear.png', 'FFFFFFFF', '<visible>!a + !b</visible>')))
            self.assertEqual(re.findall('colordiffuse="([^"]*)"', new)[1:], [said, 'ffffffff'])
        _, new = self.inks(wrap(image(28, 10, 56, 56, M + 'tile84.png', 'FF2C2C2E'), image(39, 21, 34, 34, 'special://skin/extras/icons/gear.png', 'FFFFFFFF')))
        self.assertEqual(re.findall('colordiffuse="([^"]*)"', new)[1:], ['FF2C2C2E', 'FFFFFFFF'])

    def test_a_makers_mark_the_app_names_keeps_its_colours(self):
        mark = 'special://skin/extras/portrait/$INFO[Window(Home).Property(KodiIOS.Setup.1.icon)]'      # Google Drive in Settings was a black square
        self.assertIn('ffffffff', self.inks(wrap(image(28, 80, 48, 48, mark, 'FFFFFFFF')))[1])

    def test_a_switch_that_is_off_keeps_its_white_knob(self):
        dark = paper.write_png(4, 1, [(57, 57, 61, 255), (255, 255, 255, 255), (156, 156, 158, 255), (57, 57, 61, 0)])
        self.assertEqual(paper.read_png(paper.twin(dark, True))[2], [(199, 199, 204, 255), (255, 255, 255, 255), (217, 217, 220, 255), (199, 199, 204, 0)])

    def test_grey_words_on_a_white_button_are_seen_on_the_black_one(self):
        self.assertEqual(self.inks(wrap(image(0, 0, 400, 100, M + 'round_s.png', 'FFFFFFFF'), label(0, 0, 400, 100, '80000000')))[0], ['Paper_Ink'])

    def test_the_colour_page_shows_light_as_light_and_dark_as_dark(self):
        _, new = self.inks(wrap(image(0, 0, 118, 70, M + 'co_screen.png', 'FFF2F2F7'), image(0, 0, 118, 70, M + 'co_half.png', 'FF000000')))
        self.assertEqual(re.findall('colordiffuse="([^"]*)"', new)[1:], ['fff2f2f7', 'ff000000'])

    def test_the_ring_round_a_picture_is_black_in_light(self):
        _, new = self.inks(wrap(image(0, 0, 300, 400, '$INFO[ListItem.Art(poster)]'), image(0, 0, 300, 400, M + 'focus_20.png', 'FFFFFFFF')))
        self.assertIn('colordiffuse="FFFFFFFF">%sfocus_20' % M, new)

    def test_home_is_white_and_a_settings_page_light_grey(self):
        self.assertIn('"Paper_Page"', self.inks(wrap(), 'Home.xml')[1])
        self.assertNotIn('Paper_Page', self.inks(wrap())[1])
        self.assertEqual(paper.NAMES['Paper_Page'], ('FF000000', 'FFFFFFFF'))

    def test_over_a_film_it_stays_dark(self):
        new = self.inks(wrap(label(0, 0, 100, 40, 'FFFFFFFF')), 'VideoOSD.xml')[1]
        self.assertIsNone(re.search(r'[">](?=[0-9A-F]{8}[<"])\w*[A-F]', new))

    def test_pictures_without_a_library(self):
        dark = paper.write_png(2, 2, [(0, 0, 0, 255), (0, 0, 0, 90), (255, 255, 255, 255), (48, 209, 88, 255)])
        self.assertEqual(paper.read_png(dark)[2][1], (0, 0, 0, 90))
        self.assertEqual(paper.read_png(paper.twin(dark))[2], [(255, 255, 255, 255), (255, 255, 255, 90), (0, 0, 0, 255), (48, 209, 88, 255)])
        self.assertFalse(paper.is_white(dark))


class Installed(unittest.TestCase):
    def test_dark_keeps_its_page_and_has_no_list_of_its_own(self):
        with tempfile.TemporaryDirectory() as folder:
            skin = Path(folder)
            for part in ('1080i', 'colors', 'extras/portrait'):
                (skin / part).mkdir(parents=True)
            (skin / 'colors/defaults.xml').write_text('<colors><color name="main_fg_70">b3ededed</color></colors>', encoding='utf-8')
            (skin / '1080i/Includes.xml').write_text('<includes></includes>', encoding='utf-8')
            (skin / 'extras/portrait/white.png').write_bytes(paper.write_png(1, 1, [(255,) * 4]))
            (skin / 'extras/portrait/fade_up.png').write_bytes(paper.write_png(1, 2, [(0, 0, 0, 0), (0, 0, 0, 255)]))
            page = wrap(image(0, 0, 300, 400, FADE), label(0, 0, 90, 40, 'FFFFFFFF'))
            (skin / '1080i/Home.xml').write_text(page, encoding='utf-8')
            self.assertEqual(paper.install(skin), ['Home.xml'])
            named = paper.named((skin / 'colors/defaults.xml').read_text(encoding='utf-8'))
            self.assertEqual(named, {'main_fg_70': 'b3ededed', 'Paper_Page': 'FF000000', 'Paper_Bar': 'FF1C1C1E', 'Paper_Ink': '80000000', 'Paper_Glass': 'FFFFFFFF', 'Paper_Lid': '00FFFFFF'})      # dark learns five names and not one code
            self.assertEqual([c for c in named if paper.CODE.match(c)], [])
            light = paper.named((skin / 'colors/light.xml').read_text(encoding='utf-8'))
            self.assertEqual((light['FF1C1C1E'], light['FFFFFFFF'], light['main_fg_70'], light['Paper_Page']), ('FFFFFFFF', 'FF000000', 'b31c1c1e', 'FFFFFFFF'))
            self.assertNotIn('ffffffff', light)
            self.assertTrue((skin / 'extras/portrait/fade_up_light.png').is_file())
            # The app draws Home again: the same page comes out, and nothing else is written.
            first, lists = (skin / '1080i/Home.xml').read_bytes(), (skin / '1080i/Includes.xml').read_bytes()
            (skin / '1080i/Home.xml').write_text(page, encoding='utf-8')
            paper.install(skin)
            self.assertEqual(((skin / '1080i/Home.xml').read_bytes(), (skin / '1080i/Includes.xml').read_bytes()), (first, lists))
            self.assertEqual(paper.install(skin), [])


class Choice(unittest.TestCase):
    def test_nothing_chosen_is_dark_and_loads_nothing(self):
        kodi = Kodi()
        self.assertFalse(look_paper.apply(kodi, lambda: True))      # a computer set to light changes nothing by itself
        self.assertEqual((kodi.drawn, kodi.asked), ('SKINDEFAULT', ['Settings.GetSettingValue']))

    def test_light_automatic_and_back(self):
        self.assertTrue(look_paper.apply(Kodi('light')))
        self.assertTrue(look_paper.apply(Kodi('auto'), lambda: True))
        self.assertFalse(look_paper.apply(Kodi('auto'), lambda: False))
        self.assertFalse(look_paper.apply(Kodi('dark'), lambda: True))
        kodi = Kodi('', 'light')
        self.assertTrue(look_paper.apply(kodi))
        self.assertEqual(kodi.drawn, 'SKINDEFAULT')

    def test_never_with_a_window_or_a_film_open_and_never_over_a_theme_of_the_skin_itself(self):
        self.assertFalse(look_paper.apply(Kodi('light', free=False)))
        self.assertFalse(look_paper.apply(Kodi('light', 'Skin default - Light dialogs')))

    def test_the_watcher_asks_for_more_only_after_a_change(self):
        kodi, turns = Kodi(), iter([False] * 6 + [True])
        look_paper.watch(kodi, type('M', (), {'waitForAbort': lambda self, s: next(turns)})(), lambda text: None)
        self.assertLessEqual(len(kodi.asked), 2)


if __name__ == '__main__':
    unittest.main()
