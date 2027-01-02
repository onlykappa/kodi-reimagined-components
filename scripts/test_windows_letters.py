"""1.6: our pages can show Japanese and Chinese in Kodi's Unicode font set (migration/windows/ui/letters.py)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
from pathlib import Path
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'migration/windows/ui'))
import letters  # noqa: E402
import windows_leave_out  # noqa: E402

STYLES = ''.join('<font><name>%s</name><filename>%s</filename><size>30</size></font>' % two for two in (('a', 'Inter-Bold.ttf'), ('b', 'Inter-Regular.ttf'), ('c', 'BarlowCondensed-ExtraBold.ttf')))
FONTS = '<fonts><fontset id="Default" unicode="false">%s</fontset><fontset id="Default (Unicode)" unicode="true">%s</fontset></fonts>' % (STYLES, STYLES)


class Letters(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.skin = Path(temp.name)
        (self.skin / '1080i').mkdir()
        self.fonts = self.skin / '1080i/Font.xml'

    def files(self):
        return [[f.findtext('filename') for f in s.iter('font')] for s in ET.parse(self.fonts).getroot()]

    def test_only_the_unicode_set_takes_the_large_files_and_a_second_run_changes_nothing(self):
        self.fonts.write_text(FONTS, encoding='utf-8')
        self.assertEqual(letters.install(self.skin), 2)
        normal, large = self.files()
        self.assertEqual(normal, ['Inter-Bold.ttf', 'Inter-Regular.ttf', 'BarlowCondensed-ExtraBold.ttf'])
        self.assertEqual(large, [letters.FOLDER + 'Inter-Unicode-Bold.ttf', letters.FOLDER + 'Inter-Unicode-Regular.ttf', 'BarlowCondensed-ExtraBold.ttf'])
        self.assertEqual(letters.install(self.skin), 0)

    def test_the_large_files_are_the_two_the_package_keeps(self):
        self.assertEqual(set(letters.LARGE.values()), set(windows_leave_out.CJK))
        self.assertEqual(letters.FOLDER, 'resource://%s/' % windows_leave_out.FONT)

    def test_a_skin_without_that_set_stops_the_build(self):
        self.fonts.write_text('<fonts><fontset id="Default" unicode="false"/></fonts>', encoding='utf-8')
        with self.assertRaises(ValueError):
            letters.install(self.skin)

    def test_the_build_does_it_after_every_step_that_adds_a_font(self):
        text = (ROOT / 'scripts/windows_apply_ui.py').read_text(encoding='utf-8')
        self.assertLess(text.rindex('.install(skin)', 0, text.index('letters.install(skin)')), text.index('letters.install(skin)'))
        self.assertNotIn('.install(', text[text.index('letters.install(skin)') + 30:].split('def ')[0])


if __name__ == '__main__':
    unittest.main()
