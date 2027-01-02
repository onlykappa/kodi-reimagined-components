"""No subtitle shows through the player's buttons: the black part behind them, on the phones and on Windows (HOME PC tester, 1.6). Seen in Kodi 21.3 on Windows with a made-up film."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

import shared_files

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(shared_files.LIB))
sys.path.insert(0, str(ROOT / 'migration/windows/ui'))
import player  # noqa: E402
import player_osd  # noqa: E402
import skip_intro_phone  # noqa: E402
import subtitle_shade as shade  # noqa: E402

PAGES = {'phones': skip_intro_phone.controls(player_osd.window()), 'Windows': player.place()}


class Shade(unittest.TestCase):
    def test_both_players_have_it_once_and_only_while_subtitles_are_on(self):
        for name, xml in PAGES.items():
            groups = [c for c in ET.fromstring(xml.split('?>', 1)[-1]).iter('control') if c.get('id') == '7190']
            self.assertEqual(len(groups), 1, name)
            self.assertEqual(groups[0].findtext('visible'), 'VideoPlayer.HasSubtitles + VideoPlayer.SubtitlesEnabled')
            fade, black = groups[0].findall('control')
            self.assertEqual(int(fade.findtext('top')) + int(fade.findtext('height')), int(black.findtext('top')), 'no gap between the two')
            self.assertEqual((black.findtext('bottom'), black.find('texture').get('colordiffuse')), ('0', 'FF000000'))

    def test_it_lies_under_every_word_and_button_and_takes_no_press(self):
        for name, xml in PAGES.items():
            top = list(ET.fromstring(xml.split('?>', 1)[-1]).find('controls'))
            at = next(n for n, c in enumerate(top) if c.get('id') == '7190')
            under = [c for c in top[:at] if c.get('id') != '7100']      # 7100: the clear button behind everything
            self.assertEqual({c.get('type') for c in under}, {'image'}, name)
            self.assertEqual({c.get('type') for c in top[at].findall('control')}, {'image'})

    def test_twice_is_once_and_another_page_stays(self):
        once = shade.add(player_osd.window())
        self.assertNotEqual(once, player_osd.window())
        self.assertEqual(shade.add(once), once)
        for other in ('', None, '<window />'):
            self.assertEqual(shade.add(other), other)


if __name__ == '__main__':
    unittest.main()
