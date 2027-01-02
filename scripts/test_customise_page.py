"""The Customisation page, its resets and the Start page on Windows (boards v1.7/custom-01, custom-02 and custom-08, Version 1.7). No Kodi: a small stand-in answers."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json
from pathlib import Path
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'scripts'), str(ROOT / 'migration/windows/ui'), str(ROOT / 'migration/windows/service.kodi.windows.bootstrap')]
import shared_files
sys.path.insert(0, str(shared_files.LIB))
import customise
import openon
import page_memory
import set_extra
import start_page
import startpage
import switch_pages


class Kodi:
    def __init__(self, strings=(), on=(), labels=()):
        self.strings, self.on, self.labels, self.ran = dict(strings), set(on), dict(labels), []

    def getInfoLabel(self, name):
        return self.strings.get(name[12:-1], '') if name.startswith('Skin.String(') else self.labels.get(name, '')

    def getCondVisibility(self, name):
        return name in self.on

    def executebuiltin(self, command, wait=False):
        self.ran.append(command)
        if command.startswith('Skin.SetString('):
            key, value = command[15:-1].split(',')
            self.strings[key] = value
        elif command.startswith('Skin.Reset('):
            self.strings.pop(command[11:-1], None)

    def sleep(self, ms):
        pass


HOME = 'Window.IsActive(home) + !System.HasActiveModalDialog'


class Page(unittest.TestCase):
    def test_no_row_opens_nothing(self):
        for row in switch_pages.flat('custom'):
            self.assertTrue(row['target'] in switch_pages.PAGES or row['target'] in ('start', 'colour', 'layout') or '(' in row['target'], row)
        self.assertEqual([r['text'] for r in switch_pages.flat('custom')][:4], ['Colour', 'Layout', 'View types', 'Poster badges'])      # the board's order

    def test_everything_of_the_old_page_is_still_reached(self):
        texts = {r['text'] for kind in switch_pages.PAGES if kind != 'menu' for r in switch_pages.flat(kind)}      # Menu: test_menu_page.py
        for name in ('Home Rows', 'Movies Rows', 'TV Shows Rows', 'Watched', 'Starring', 'Hide Controls After', 'Skin settings', 'TMDb Helper'):
            self.assertIn(name, texts)

    def test_every_page_under_customisation_has_the_reset_and_it_is_reached_with_the_arrows(self):
        for kind in switch_pages.PAGES:
            if kind in ('streaming', 'menu'):      # Reimagined settings, not Customisation; Menu: test_menu_page.py
                continue
            root = ET.fromstring(customise.window(kind).split('\n', 1)[1])
            buttons = {c.get('id'): c for c in root.iter('control') if c.get('type') == 'button'}
            self.assertIn(str(switch_pages.RESET), buttons, kind)
            self.assertTrue(any(c.findtext('ondown') == str(switch_pages.RESET) for c in buttons.values()), kind)


class Resets(unittest.TestCase):
    def test_a_page_goes_back_to_how_a_new_app_is(self):
        self.assertEqual(switch_pages.resets('views'), ['Skin.Reset(Portrait.Grid)'])
        controls = switch_pages.resets('controls')
        self.assertIn('Skin.SetString(OSD_Timeout,3)', controls)
        self.assertIn('Skin.SetBool(OSD.InfoOverlay.DisablePlotRatingsOnInfo)', controls)

    def test_all_covers_every_page_and_no_sign_in(self):
        under = {r['target'] for r in switch_pages.flat('custom') if '(' not in r['target']}
        self.assertEqual(under, set(switch_pages.RESETS))
        every = ' '.join(a for kind in switch_pages.RESETS if kind not in ('colour', 'layout', 'rows', 'start', 'menu') for a in switch_pages.resets(kind))
        for word in ('Account', 'Token', 'Stream.', 'Favour'):
            self.assertNotIn(word, every.replace('Indicator.TraktFavourites', ''))

    def test_rows_come_back_from_the_copy(self):
        import rows_editor
        with tempfile.TemporaryDirectory() as profile:
            lst = rows_editor.TABS[0][2]
            first = [{'label': 'One', 'path': 'a'}]
            rows_editor._write(rows_editor.path_of(profile, lst), first)
            rows_editor.save(profile, lst, [])
            self.assertEqual(rows_editor.load(profile, lst), [])
            kodi = Kodi()
            self.assertTrue(switch_pages.reset_rows(kodi, profile, 'skin'))
            self.assertEqual(rows_editor.load(profile, lst), first)
            self.assertEqual([c for c in kodi.ran if 'home_rows' in c], ['RunScript(service.kodi.windows.bootstrap,home_rows)'])      # page and lists together


class Start(unittest.TestCase):
    LIVE = 'Skin.HasSetting(Portrait.HasLive)'

    def names(self, kodi):
        return [r['name'] for r in start_page.rows(kodi)]

    def test_the_boards_list_and_live_only_when_it_is_on(self):
        self.assertEqual(self.names(Kodi()), ['Home', 'Movies', 'TV', 'Sports', 'Library', 'Where you left off'])
        self.assertIn('Live TV', self.names(Kodi(on=[self.LIVE])))
        self.assertLessEqual(len(self.names(Kodi(on=[self.LIVE]))), 7)      # the room startpage.py has
        self.assertNotIn('Sports', self.names(Kodi(on=['Skin.HasSetting(Portrait.TabOff.sports)'])))

    def test_home_is_the_default_and_a_choice_is_kept(self):
        kodi = Kodi()
        self.assertEqual([r['key'] for r in start_page.rows(kodi) if r['chosen']], [''])
        set_extra.set_page_key(kodi, 'movies')
        self.assertEqual([r['key'] for r in start_page.rows(kodi) if r['chosen']], ['movies'])
        set_extra.set_page_key(kodi, '')
        self.assertEqual(kodi.ran[-1], 'Skin.Reset(Reimagined.OpenOn)')

    def test_the_picture_is_of_the_page_with_the_tick_and_the_list_is_not_asked_for_before_it_is_filled(self):
        xml = startpage.page()
        self.assertNotIn('Container(9300)', xml)
        self.assertIn('$INFO[Window.Property(st.opens)]', xml)
        self.assertIn('<defaultcontrol always="true">9001<', xml)

    def test_where_you_left_off_opens_that_page(self):
        kodi = Kodi({'Reimagined.OpenOn': 'last', 'Reimagined.LastPage': 'sports'})
        self.assertEqual(set_extra.opening(kodi), 'sports')
        self.assertEqual([r['shows'] for r in start_page.rows(kodi) if r['key'] == 'last'], ['sports'])
        self.assertEqual(set_extra.opening(Kodi({'Reimagined.OpenOn': 'last'})), '')
        self.assertEqual(set_extra.opening(Kodi({'Reimagined.OpenOn': 'last', 'Reimagined.LastPage': 'live'})), '')      # Live has nothing now

    def test_the_start_reads_both(self):
        text = openon.before_home() + openon.after_home()
        for word in ('Reimagined.LastPage),movies', 'Reimagined.LastPage),tv', 'Reimagined.LastPage),sports', 'Reimagined.OpenOn),sports'):
            self.assertIn(word, text)
        ET.fromstring('<r>%s</r>' % text)

    def test_the_page_is_valid_and_fits(self):
        root = ET.fromstring(startpage.page().split('\n', 1)[1])
        ids = {c.get('id') for c in root.iter('control') if c.get('id')}
        for tag in ('onup', 'ondown', 'onleft', 'onright'):
            for node in root.iter(tag):
                self.assertIn(node.text, ids)
        self.assertLessEqual(startpage.LIST_Y + 7 * startpage.ITEM + 6 + 62, 1080)
        self.assertEqual((start_page.RESET_X, start_page.RESET_Y, start_page.ITEM), (startpage.X0, startpage.LIST_Y + 6, startpage.ITEM))


class Memory(unittest.TestCase):
    def home(self, **more):
        labels = {'Container(4000).ListItem.Label': 'Made up', 'Container(4000).ListItem.Art(fanart)': 'image://f/'}
        for n in range(6):
            labels['Container(5002).ListItemAbsolute(%d).Label' % n] = 'Film %d' % n
            labels['Container(5002).ListItemAbsolute(%d).Art(poster)' % n] = 'image://p%d/' % n
        return Kodi(on=[HOME], labels=labels, **more)

    def test_a_page_counts_only_once_it_stands(self):
        kodi, state = self.home(strings={'Reimagined.OpenOn': 'last', 'Reimagined.LastPage': 'library'}), {}
        with tempfile.TemporaryDirectory() as folder:
            page_memory.step(kodi, folder, state)
            page_memory.step(kodi, folder, state)
            self.assertEqual(kodi.strings['Reimagined.LastPage'], 'library')
            page_memory.step(kodi, folder, state)
            self.assertEqual(kodi.strings['Reimagined.LastPage'], 'home')

    def test_nothing_is_written_down_unless_it_was_chosen(self):
        kodi, state = self.home(), {}
        with tempfile.TemporaryDirectory() as folder:
            for _ in range(5):
                page_memory.step(kodi, folder, state)
        self.assertEqual(kodi.ran, [])

    def test_the_picture_is_what_home_showed(self):
        kodi, state = self.home(), {}
        with tempfile.TemporaryDirectory() as folder:
            for _ in range(3):
                page_memory.step(kodi, folder, state)
            seen = page_memory.load(folder)
            self.assertEqual(len(seen['home']['posters']), 6)
            props = start_page.pictures(seen)
            self.assertEqual((props['st.home.title'], props['st.home.p5'], props['st.home.p6'], props['st.tv.art']), ('Made up', 'image://p5/', '', ''))
            Path(folder, page_memory.NAME).write_text('broken', encoding='utf-8')
            self.assertEqual(page_memory.load(folder), {})

    def test_a_video_or_another_page_is_no_main_page(self):
        self.assertIsNone(page_memory.page_now(Kodi(on=['Player.HasVideo', HOME])))
        self.assertIsNone(page_memory.page_now(Kodi()))
        self.assertEqual(page_memory.page_now(Kodi(on=['Window.IsVisible(IOSSports.xml)'])), 'sports')


if __name__ == '__main__':
    unittest.main()
