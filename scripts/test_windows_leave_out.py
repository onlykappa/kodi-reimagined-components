"""1.6: what no page shows stays out of the Windows package, and nothing asks for it (windows_leave_out.py)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json
from pathlib import Path
import re
import tempfile
import unittest
import xml.etree.ElementTree as ET

import windows_installer
import windows_leave_out as out

ROOT = Path(__file__).resolve().parent.parent
SET = '<fontset id="Default (Unicode)"><param name="font_bold">resource://resource.font.robotocjksc/%s</param></fontset>'


def package(folder, page=SET % out.CJK[0]):
    addons = Path(folder)
    fonts = addons / out.FONT / 'resources'
    fonts.mkdir(parents=True)
    for name in out.FONTS + out.CJK:
        (fonts / name).write_bytes(b'font')
    (addons / 'skin.x/1080i').mkdir(parents=True)
    (addons / 'skin.x/1080i/Font.xml').write_text(page, encoding='utf-8')
    skin(addons / out.SKIN)
    engine = addons / out.ENGINE / 'resources'
    for name, data in {'bin/windows_x64/elementum.exe': 'program', 'bin/windows_x64/elementum.dll': 'library', 'settings.xml': '<settings><setting id="local_force_library" type="bool" default="false" /></settings>',
                       'site-packages/elementum/daemon.py': 'force_library = ADDON.getSetting("local_force_library")\n'}.items():
        (engine / name).parent.mkdir(parents=True, exist_ok=True)
        (engine / name).write_text(data)
    return addons


def piece(name, inside='<control type="image" />', kind='include'):
    return '    <%s name="%s">\n        <include content="Inner">\n            %s\n        </include>\n    </%s>\n' % (kind, name, inside, kind)


def skin(folder):
    """The old skin in small: every place the real one has (checked against the real one on 2026-12-31)."""
    pages = folder / '1080i'
    for side in out.SIDES:
        (folder / side).mkdir(parents=True)
    for name in ('MyWeather.xml', 'Custom_1161_Dialog_Weather.xml', 'Custom_1196_WeatherCards.xml', 'Custom_1191_Test.xml'):
        for side in out.SIDES:
            (folder / side / name).write_text('<window><include>Background_StartUp_Layered</include></window>')
    parts = {'Dialog_DialogWeather.xml': piece('DialogWeather'), 'Includes_Weather.xml': piece('Weather_Details_HighLow_Items', '<include>Background_StartUp_LightningBurst</include>'),
             'Includes_Weather_Test.xml': piece('Weather_Card_Test_Preview'), 'Includes_StartUp_Test.xml': piece('Object_StartUp_Test_Selector_Items'),
             'Includes_StartUp_Foliage.xml': piece('Background_StartUp_Foliage'), 'Includes_StartUp_Weather.xml': piece('Background_StartUp_LightningBurst'),
             'Includes_StartUp.xml': '    <expression name="%s">mine</expression>\n' % out.OWN_PICTURE + piece('Background_StartUp_Layered', '<texture>resource.images.arctic.splash/a.jpg</texture>')
             + '    <variable name="Image_StartUp_Layer_Sky">\n        <value>resource.images.arctic.splash/b.jpg</value>\n    </variable>\n',
             'Includes_ButtonMenu.xml': piece('ButtonMenu_Weather') + piece('ButtonMenu_Stay', 'x\n        </include>\n        <include content="ButtonMenu_Weather" condition="a">\n            <param/>'),
             'Includes_Hubs.xml': piece('Hub_Weather_Widget', '<include content="Weather_Details_HighLow_Items" />') + piece('Hub_Settings_Items', '<item>\n<label>$LOCALIZE[400]</label>\n<property name="guid">weather'
                                  '</property>\n<onclick>ActivateWindow(1161)</onclick>\n</item>\n<item>\n<label>stays</label>\n</item>'),
             'Includes_Background.xml': piece('Background_StartUp', '<include>Ground</include>\n                <include condition="!$EXP[Exp_StartUp_CustomImage]">Background_StartUp_Layered</include>\n'),
             'Includes_Images.xml': '    <variable name="Image_StartUp">\n        <value condition="$EXP[Exp_StartUp_CustomImage]">mine</value>\n        <!-- The built-in splash is composited by Background_StartUp_Layered. -->\n'
                                    '        <value>$VAR[Image_StartUp_Layer_Sky]</value>\n    </variable>\n',
             'Includes_Actions.xml': '        <onload condition="String.IsEmpty(Skin.String(OptionsTiles.03.Include))">Skin.SetString(OptionsTiles.03.Include,Weather)</onload>\n',
             'Dialog_DialogShortcuts.xml': ''.join('            <onclick condition="Skin.String(OptionsTiles.0$PARAM[item].Include,%s)">Skin.SetString(OptionsTiles.0$PARAM[item].Include,%s)</onclick>\n' % two
                                                   for two in (('Profile', 'NowPlaying'), ('NowPlaying', 'Weather'), ('Weather', 'SystemInfo'), ('SystemInfo', 'Custom')))}
    for name, text in parts.items():
        (pages / name).write_text('<includes>\n' + text + '</includes>\n', encoding='utf-8')
    (pages / 'Includes.xml').write_bytes(('<includes>\r\n' + ''.join('    <include file="%s" />\r\n' % name for name in parts) + '</includes>\r\n').encode())
    (pages / 'Timers.xml').write_text('<timers>\n    <timer>\n        <name>splashtest_autotime</name>\n    </timer>\n<timer><name>ours</name></timer></timers>')
    (folder / 'shortcuts/generator/data/setup').mkdir(parents=True)
    (folder / 'shortcuts/skinvariables-splash-test.json').write_text('{}')
    entry = '        {\n            "name": "%s",\n            "path": "ActivateWindow(%s)",\n            "link": "true"\n        }'
    (folder / 'shortcuts/skinvariables-shortcut-config.json').write_text('[\n' + ',\n'.join(entry % two for two in (('System', 'systeminfo'), ('Weather', 'weather'), ('Weather', '1161'), ('Favourites', '1160'))) + '\n]\n')
    rule = '        <rule>\n            <condition>{item_path}==%s</condition>\n            <value>%s</value>\n        </rule>\n'
    (folder / 'shortcuts/generator/data/setup/widgets_row.xml').write_text('<a>' + rule % ('Weather', '-') + rule % ('Submenu', 'stays') + rule % ('Weather', 'Weather_Details_HighLow_Items') + '</a>')
    (folder / 'addon.xml').write_bytes(('<addon>\r\n' + ''.join('  <import addon="%s" version="1.0.4" />\r\n' % name for name in out.WHOLE + (out.FONT,)) + '</addon>\r\n').encode())


class Fonts(unittest.TestCase):
    def test_the_six_go_and_the_two_with_japanese_and_chinese_stay(self):
        with tempfile.TemporaryDirectory() as folder:
            addons = package(folder)
            out.run(addons)
            out.check(addons)
            self.assertEqual(sorted(p.name for p in (addons / out.FONT / 'resources').iterdir()), sorted(out.CJK))

    def test_a_page_that_still_names_one_stops_the_build(self):
        with tempfile.TemporaryDirectory() as folder:
            addons = package(folder, SET % 'robotocjksc-bold.TTF')
            out.run(addons)
            with self.assertRaisesRegex(ValueError, 'RobotoCJKSC-Bold.ttf in skin.x/1080i/Font.xml'):
                out.check(addons)

    def test_a_font_add_on_without_its_japanese_and_chinese_stops_the_build(self):
        with tempfile.TemporaryDirectory() as folder:
            addons = package(folder)
            (addons / out.FONT / 'resources' / out.CJK[1]).unlink()
            with self.assertRaises(ValueError):
                out.run(addons)
            self.assertTrue((addons / out.FILES[0]).is_file())      # nothing half done

    def test_our_own_code_names_none_of_them(self):
        self.assertEqual(out.asked(ROOT / 'migration', out.FONTS), {})

    def test_an_update_takes_the_old_copies_away(self):
        for name in out.FILES:
            self.assertIn('addons\\' + name.replace('/', '\\'), windows_installer.REMOVED)
        self.assertFalse([p for p in windows_installer.REMOVED if 'Inter-Unicode' in p])

    def test_the_build_does_it(self):
        text = (ROOT / 'scripts/windows_payload.py').read_text(encoding='utf-8')
        self.assertIn('windows_leave_out.run(addons);windows_leave_out.check(addons)', text)
        self.assertLess(text.index('windows_apply_ui.apply(skin)'), text.index('windows_leave_out.run(addons)'))      # after the last page is written


class OldPictures(unittest.TestCase):
    def package(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        return package(temp.name)

    def test_weather_and_start_pictures_go_with_every_page_and_menu_entry_that_showed_them(self):
        addons = self.package()
        out.run(addons)
        out.check(addons)
        old, pages = addons / out.SKIN, addons / out.SKIN / '1080i'
        for page in out.WEATHER_PAGES + out.SPLASH_PAGES:
            self.assertFalse((pages / page).exists() or (old / 'portrait' / page).exists(), page)
        for path in old.rglob('*'):
            if path.suffix == '.xml':
                ET.parse(path)
        brought = [n.get('file') for n in ET.parse(pages / 'Includes.xml').getroot()]
        self.assertTrue(brought and all((pages / name).is_file() for name in brought))
        menu = json.loads((old / 'shortcuts/skinvariables-shortcut-config.json').read_text())
        self.assertEqual([entry['name'] for entry in menu], ['System', 'Favourites'])
        self.assertIn('stays', (pages / 'Includes_Hubs.xml').read_text())
        self.assertEqual([n.get('addon') for n in ET.parse(old / 'addon.xml').getroot()], [out.FONT])
        self.assertIn('ours', (pages / 'Timers.xml').read_text())

    def test_the_menu_tile_of_the_weather_becomes_the_profile_also_where_a_person_has_it_already(self):
        addons = self.package()
        out.run(addons)
        text = (addons / out.SKIN / '1080i/Includes_Actions.xml').read_text()
        self.assertIn('| Skin.String(OptionsTiles.03.Include,Weather)">Skin.SetString(OptionsTiles.03.Include,Profile)', text)
        turns = re.findall(r'Include,(\w+)\)">Skin\.SetString\(OptionsTiles\.0\$PARAM\[item\]\.Include,(\w+)', (addons / out.SKIN / '1080i/Dialog_DialogShortcuts.xml').read_text())
        self.assertEqual(turns, [('Profile', 'NowPlaying'), ('NowPlaying', 'SystemInfo'), ('SystemInfo', 'Custom')])      # no dead end

    def test_a_persons_own_start_picture_stays(self):
        addons = self.package()
        out.run(addons)
        pages = addons / out.SKIN / '1080i'
        self.assertIn(out.OWN_PICTURE, (pages / 'Includes_StartUp.xml').read_text())
        self.assertIn('mine', (pages / 'Includes_Images.xml').read_text())

    def test_a_page_that_still_asks_for_a_piece_stops_the_build(self):
        for page in ('<include>Weather_Details_HighLow_Items</include>', '<onclick>ActivateWindow(1161)</onclick>', '<include>Background_StartUp_Layered</include>', '<onclick>ActivateWindow(1191)</onclick>'):
            addons = self.package()
            (addons / out.SKIN / '1080i/Other.xml').write_text('<window>%s</window>' % page)
            with self.assertRaisesRegex(ValueError, 'Other.xml'):
                out.run(addons)

    def test_an_old_skin_that_changed_stops_the_build(self):
        addons = self.package()
        (addons / out.SKIN / '1080i/Includes_Actions.xml').write_text('<includes/>')
        with self.assertRaisesRegex(ValueError, 'Includes_Actions.xml changed'):
            out.run(addons)

    def test_the_build_does_not_fetch_them_and_an_update_takes_the_old_ones_away(self):
        skip = [line for line in (ROOT / 'scripts/windows_payload.py').read_text(encoding='utf-8').splitlines() if line.startswith('    skip={')]
        self.assertIn('set(windows_leave_out.WHOLE)', skip[0])
        self.assertTrue(set(out.WHOLE) <= set(windows_installer.RETIRED))


class Helpers(unittest.TestCase):
    def test_they_go_and_the_build_stops_when_an_add_on_needs_one(self):
        with tempfile.TemporaryDirectory() as folder:
            addons = package(folder)
            (addons / 'script.module.pytz/lib/pytz').mkdir(parents=True)
            (addons / 'script.module.pytz/lib/pytz/__init__.py').write_text('import pytz\n')
            out.run(addons)
            self.assertFalse((addons / 'script.module.pytz').exists())
            out.check(addons)
            other = addons / 'plugin.video.other'
            other.mkdir()
            for name, text in (('addon.xml', '<addon><requires><import addon="script.module.arrow" version="1" /></requires></addon>'), ('main.py', 'try:\n    from tzlocal import get_localzone\nexcept ImportError:\n    pass\n')):
                (other / name).write_text(text)
                with self.assertRaisesRegex(ValueError, 'plugin.video.other/' + name):
                    out.check(addons)
                (other / name).unlink()
            (other / 'main.py').write_text('import arrows\nfrom simplejson import loads\n')
            out.check(addons)

    def test_a_person_s_own_add_on_keeps_what_it_needs(self):
        import windows_installer
        self.assertIn("NobodyNeeds('script.module.tzlocal')", windows_installer.keeps('script.module.tzdata'))
        self.assertIn("NobodyNeeds('script.skinshortcuts')", windows_installer.keeps('script.module.unidecode'))
        skip = [line for line in (ROOT / 'scripts/windows_payload.py').read_text(encoding='utf-8').splitlines() if line.startswith('    skip={')]
        self.assertIn('set(windows_leave_out.HELPERS)', skip[0])


class OneEngine(unittest.TestCase):
    def test_the_program_stays_and_nothing_can_ask_for_the_library(self):
        with tempfile.TemporaryDirectory() as folder:
            addons = package(folder)
            out.run(addons)
            engine = addons / out.ENGINE / 'resources'
            self.assertEqual([p.name for p in (engine / 'bin/windows_x64').iterdir()], ['elementum.exe'])
            space = {}
            exec((engine / 'site-packages/elementum/daemon.py').read_text(), space)
            self.assertEqual(space['force_library'], 'false')
            self.assertEqual(ET.parse(engine / 'settings.xml').getroot()[0].get('visible'), 'false')
        self.assertIn('addons\\' + out.SECOND.replace('/', '\\'), windows_installer.REMOVED)

    def test_without_the_program_the_library_is_not_taken(self):
        with tempfile.TemporaryDirectory() as folder:
            addons = package(folder)
            (addons / out.SECOND).with_suffix('.exe').unlink()
            with self.assertRaises(ValueError):
                out.no_second_engine(addons)
            self.assertTrue((addons / out.SECOND).is_file())


if __name__ == '__main__':
    unittest.main()
