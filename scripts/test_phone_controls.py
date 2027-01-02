"""Video Controls on the phones (board v1.7/custom-10, "Phones"): the player follows what was chosen, and the page shows it at once. Host checks, not proof on a phone."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import importlib.util
import json
import re
import sys
import types
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest import mock

import shared_files

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path[:0] = [str(shared_files.LIB), str(shared_files.BOOT)]
import phone_controls as v  # noqa: E402
import phone_controls_page as look  # noqa: E402
import player_osd  # noqa: E402
import portrait  # noqa: E402
import skip_intro_phone  # noqa: E402
from notifications_skin import text_width  # noqa: E402
from phone_drawn import State, drawn  # noqa: E402

SPEC = importlib.util.spec_from_file_location('pc_video_controls', str(ROOT / 'migration/windows/service.kodi.windows.bootstrap/video_controls.py'))
PC = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(PC)
OSD = player_osd.window()
NEXT, INTRO, SHOW = 'Next Episode  \u203a', 'Skip intro  \u203a', 'Example Show \u00b7 S1 E2'


class Facts(State):
    """phone_drawn's state with Kodi's skin settings."""
    def __init__(self, switched_off=(), skip='', hide='3', properties=None, more=()):
        State.__init__(self, dict(look.texts(), **(properties or {})))
        self.off, self.texts, self.more = set(switched_off), {v.SKIP: skip, v.HIDE: hide}, set(more)

    def true(self, condition):
        def known(match):
            kind, name, _, value = match.groups()
            if kind == 'HasSetting':
                return 'true' if name in self.off else 'false'
            return 'true' if self.texts.get(name, '') == value else 'false'
        condition = condition.replace('String.IsEmpty(Skin.String(%s))' % v.HIDE, 'true' if not self.texts[v.HIDE] else 'false')
        condition = re.sub(r'String\.IsEqual\(Skin\.String\(%s\),(\w+)\)' % v.HIDE, lambda m: 'true' if self.texts[v.HIDE] == m.group(1) else 'false', condition)
        return State.true(self, re.sub(r'Skin\.(HasSetting|String)\(([\w.]+)(,(\w*))?\)', known, condition))


def holds(node, root, facts):
    """Is this control there? Only our own settings count; everything else is as if it were so."""
    parents = {c: q for q in root.iter() for c in q}
    while node is not None:
        for one in node.findall('visible'):
            text = ' + '.join(part for part in one.text.split(' + ') if 'Kodi.Controls' in part or part == 'false')
            if text and not facts.true(text):
                return False
        node = parents.get(node)
    return True


class Names(unittest.TestCase):
    def test_the_written_out_conditions(self):
        self.assertEqual(v.OFF, {name: 'Skin.HasSetting(%s)' % name for _, name in v.SWITCHES})
        self.assertEqual(look.HIDE_NOW, 'Skin.String(%s)' % v.HIDE)

    def test_the_same_choices_as_on_the_computer(self):
        for name in ('SKIP', 'SKIPS', 'HIDE', 'HIDES', 'HIDE_FRESH', 'HIDE_KNOWN', 'TEXT_KNOWN', 'NO_NEXT', 'NO_SPEED', 'NO_PICTURE', 'NO_CONTINUE', 'NO_INTRO', 'NO_ART', 'NO_TEXT', 'SWITCHES', 'RESET'):
            self.assertEqual(getattr(v, name), getattr(PC, name), name)
        for seconds in v.SKIPS:
            self.assertEqual(v.skip_is(seconds), PC.skip_is(seconds))
        for seconds in ('', '3', '5', '10', '0'):
            for known in (set(), {'ios_osd_timeout_default'}, {'ios_osd_timeout_default', 'ios_osd_timeout_3', 'ios_osd_info_default'}):
                self.assertEqual(v.first(seconds, known.__contains__), PC.first(seconds, known.__contains__))


class Player(unittest.TestCase):
    def test_it_really_changes_the_player_the_phones_draw(self):
        self.assertNotEqual(v.player(OSD), OSD)
        drawn_by_phones = skip_intro_phone.controls(OSD)
        for name in (v.NO_NEXT, v.NO_SPEED, v.NO_PICTURE, v.NO_CONTINUE, v.SKIP):
            self.assertIn(name, drawn_by_phones)
        ET.fromstring(drawn_by_phones)

    def test_a_player_it_does_not_know_stays_as_it_is(self):
        other = OSD.replace('Seek(10)', 'Seek(20)')
        self.assertEqual(v.player(other), other)

    def test_what_is_switched_off_is_gone_with_its_picture_and_nothing_else(self):
        root = ET.fromstring(v.player(OSD))
        for ident, name in ((v.NEXT, v.NO_NEXT), (v.SPEED, v.NO_SPEED), (v.PICTURE, v.NO_PICTURE), (v.CONTINUE, v.NO_CONTINUE)):
            for off in ((), (name,)):
                facts = Facts(off)
                for node in root.iter('control'):
                    if node.get('id') in ('7101', '7102', '7103', '7111', '7112', '7113', '7121', '7122', '7123', '7124', '7141', '7142'):
                        self.assertEqual(holds(node, root, facts), not (off and node.get('id') == str(ident)), (node.get('id'), off))
            pictures = [n for n in root.iter('control') if n.get('type') == 'image' and ('gear.png' if ident == v.PICTURE else 'gauge-high.png') in (n.findtext('texture') or '')]
            self.assertEqual(len(pictures), 1)
            if ident in (v.SPEED, v.PICTURE):
                self.assertFalse(holds(pictures[0], root, Facts((name,))))
                self.assertTrue(holds(pictures[0], root, Facts()))

    def test_the_gear_takes_the_place_of_the_speed(self):
        root = ET.fromstring(v.player(OSD))
        left = lambda ident: int(next(c for c in root.iter('control') if c.get('id') == str(ident)).findtext('left'))
        self.assertEqual(left(v.SPEED) - left(v.PICTURE), v.ICON_GAP)
        gear = [c for c in root.iter('control') if c.get('id') == str(v.PICTURE) or 'gear.png' in (c.findtext('texture') or '')]
        for node in gear:
            slides = [a for a in node.findall('animation') if a.get('effect') == 'slide']
            self.assertEqual([(a.get('end'), a.get('condition')) for a in slides], [('180,0', 'Skin.HasSetting(Kodi.Controls.NoSpeed)')])
        self.assertEqual(len(gear), 2)

    def test_the_round_buttons_jump_and_say_what_was_chosen(self):
        root = ET.fromstring(v.player(OSD))
        for skip, seconds in (('', 10), ('15', 15), ('30', 30)):
            facts = Facts(skip=skip)
            for ident, way in ((v.EARLIER, -1), (v.LATER, 1)):
                node = next(c for c in root.iter('control') if c.get('id') == str(ident))
                self.assertEqual([c.text for c in node.findall('onclick') if c.text.startswith('Seek(') and facts.true(c.get('condition'))], ['Seek(%d)' % (way * seconds)])
                self.assertIn('TV.Starting', node.findtext('enable'))
            numbers = [c.findtext('label') for c in root.iter('control') if (c.findtext('label') or '').startswith('$NUMBER[') and facts.true(c.findtext('visible'))]
            self.assertEqual(numbers, ['$NUMBER[%d]' % seconds] * 2)


class ThePage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.xml = look.page(portrait)
        cls.root = ET.fromstring(cls.xml.encode('utf-8'))

    def seen(self, **facts):
        return drawn(self.xml, Facts(**facts))

    def words(self, **facts):
        return [s.text for s in self.seen(**facts) if s.text]

    def test_every_choice_of_the_board(self):
        words = self.words()
        for text in ['Video Controls', 'Skip by', '10 s', '15 s', '30 s', 'Hide buttons after', '3 s', '5 s', 'Never', 'Reset to defaults', 'default'] + [name for name, _ in v.SWITCHES]:
            self.assertIn(text, words)

    def test_the_example_shows_the_episode_as_on_the_board_and_follows(self):
        example = lambda **facts: [s for s in self.seen(**facts) if look.TOP <= s.y < look.TOP + look.HIGH]
        said = lambda **facts: [s.text for s in example(**facts) if s.text]
        for text in (NEXT, INTRO, SHOW, 'Info', 'Continue Watching', '-1:12:40'):
            self.assertIn(text, said())
        for name, text in ((v.NO_NEXT, NEXT), (v.NO_INTRO, INTRO), (v.NO_CONTINUE, 'Continue Watching')):
            self.assertNotIn(text, said(switched_off=(name,)))
        where = lambda picture, **facts: [s.x for s in example(**facts) if s.picture == picture]
        speed, gear = where('gauge-high.png'), where('gear.png')
        self.assertEqual((where('gauge-high.png', switched_off=(v.NO_SPEED,)), where('gear.png', switched_off=(v.NO_SPEED,))), ([], speed))
        self.assertEqual(where('gear.png', switched_off=(v.NO_PICTURE,)), [])
        self.assertLess(gear[0], speed[0])
        self.assertEqual(said(skip='30').count('$NUMBER[30]'), 2)

    def test_the_two_rows_about_a_paused_film_show_one(self):
        paused = {'vc.shows': 'paused'}
        self.assertEqual([v.SWITCHES[i - look.ROW][0] for i in look.PAUSED_ROWS], ['Artwork when paused', 'Description & rating when paused'])
        both = self.words(properties=paused)
        self.assertIn('Artwork', both)
        self.assertIn('A short description of the movie shows here.', both)
        self.assertNotIn(NEXT, both)
        self.assertNotIn('Artwork', self.words(properties=paused, switched_off=(v.NO_ART,)))
        self.assertNotIn('A short description of the movie shows here.', self.words(properties=paused, switched_off=(v.NO_TEXT,)))

    def test_one_choice_is_ticked(self):
        for skip in v.SKIPS:
            for hide in v.HIDES + ('',):
                self.assertEqual(len([s for s in self.seen(skip=skip, hide=hide) if s.picture == 'check.png']), 2, (skip, hide))

    def test_a_press_keeps_the_choice(self):
        clicks = lambda ident: [c.text for c in next(c for c in self.root.iter('control') if c.get('id') == str(ident)).findall('onclick')]
        self.assertEqual([clicks(look.SKIP + n) for n in range(3)], [['Skin.Reset(Kodi.Controls.Skip)'], ['Skin.SetString(Kodi.Controls.Skip,15)'], ['Skin.SetString(Kodi.Controls.Skip,30)']])
        self.assertEqual([clicks(look.HIDE + n) for n in range(4)], [['Skin.SetString(OSD_Timeout,%s)' % s] for s in ('3', '5', '10', '0')])
        for n, (_, setting) in enumerate(v.SWITCHES):
            self.assertEqual(clicks(look.ROW + n), ['Skin.ToggleSetting(%s)' % setting])
        self.assertEqual(clicks(look.RESET), list(v.RESET))

    def test_ids_are_there_once_and_every_arrow_leads_to_one(self):
        ids = [c.get('id') for c in self.root.iter('control') if c.get('id')]
        self.assertEqual(len(ids), len(set(ids)))
        for c in self.root.iter('control'):
            for way in ('onup', 'ondown', 'onleft', 'onright'):
                self.assertTrue(c.findtext(way) in ids + [None], (c.get('id'), way))

    def test_touch_areas_are_as_big_as_a_finger_and_never_lie_over_each_other(self):
        buttons = [s for s in self.seen() if s.kind == 'button' and s.id >= look.SKIP]
        self.assertEqual(len(buttons), 3 + 4 + 7 + 1)
        for a in buttons:
            self.assertGreaterEqual(min(a.w, a.h), 118, a)      # 44 points
            for b in buttons:
                self.assertTrue(a is b or a.x + a.w <= b.x or b.x + b.w <= a.x or a.y + a.h <= b.y or b.y + b.h <= a.y, (a.id, b.id))

    def test_the_example_lies_above_the_list_and_the_tv_sign_is_the_players(self):
        lists = next(c for c in self.root.iter('control') if c.get('id') == str(look.LIST))
        self.assertGreaterEqual(int(lists.findtext('top')), look.TOP + look.HIGH)
        self.assertEqual(look.tv_sign(), player_osd.MEDIA + 'airplay.png')
        with mock.patch.object(look.player_osd, 'window', lambda: OSD.replace('special://skin/extras/portrait/airplay.png', 'special://skin/extras/icons/tv.png')):      # android_payload.py
            self.assertEqual(look.tv_sign(), 'special://skin/extras/icons/tv.png')

    def test_the_words_fit_in_six_languages(self):
        rows = json.loads((ROOT / 'scripts/words-1.7-controls.json').read_text(encoding='utf-8'))
        words = {row[0]: row[:6] for row in rows}
        sizes = {name: size for name, _, size in portrait.FONTS}
        wide = lambda text, font: text_width(text, sizes[font])
        room = portrait.WIDTH - 2 * portrait.SIDE - 46 - 33 - 144 - 16
        for name, _ in v.SWITCHES:
            for text in words.get(name, [name]):
                self.assertLessEqual(wide(text, 'p_set1'), room, text)
        for name in ('Skip by', 'Hide buttons after'):
            for text in words[name]:
                self.assertLessEqual(wide(text, 'p_set1'), 880, text)
        for text in words['default']:
            self.assertLessEqual(wide(text, 'p_cap'), 219, text)

    def test_the_pages_files(self):
        made = look.files(portrait)
        self.assertEqual(sorted(made), ['extras/portrait/vc_phone_screen.png', 'portrait/IOSPhoneVideoControls.xml'])
        self.assertTrue(made['extras/portrait/vc_phone_screen.png'].startswith(b'\x89PNG'))


class Script(unittest.TestCase):
    def run_it(self, seconds, known, presses):
        done, shown = [], []

        class Dialog(object):
            def __init__(self):
                self.props, self.closed = {}, False

            def setProperty(self, key, value):
                self.props[key] = value

            def close(self):
                self.closed = True

        def show(cls, xml):
            page = cls()
            page.onInit()
            for control in presses:
                page.onClick(control)
                shown.append((page.props.get('vc.shows', ''), page.closed))
            shown.insert(0, (xml, page.props['vc.default']))
        import video_controls_page
        xbmc = types.SimpleNamespace(getCondVisibility=lambda c: c[len('Skin.HasSetting('):-1] in known, getInfoLabel=lambda c: seconds, executebuiltin=lambda a, wait=False: done.append(a))
        with mock.patch.dict(sys.modules, {'xbmc': xbmc, 'xbmcgui': types.SimpleNamespace(WindowXMLDialog=Dialog), 'tool_windows': types.SimpleNamespace(show=show)}):
            video_controls_page.main()
        return done, shown

    def test_the_first_time_and_what_a_press_shows(self):
        done, shown = self.run_it('', (), [look.SKIP + 1, look.ROW + 5, look.ROW + 6, look.ROW, look.BACK])
        self.assertIn('Skin.SetString(OSD_Timeout,3)', done)
        self.assertEqual(shown, [('IOSPhoneVideoControls.xml', 'default'), ('', False), ('paused', False), ('paused', False), ('', False), ('', True)])

    def test_later_nothing_is_changed_by_opening(self):
        self.assertEqual(self.run_it('0', ('ios_osd_timeout_default', 'ios_osd_timeout_3', 'ios_osd_info_default'), [])[0], [])


if __name__ == '__main__':
    unittest.main()
