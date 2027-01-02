"""Kodi's missing locks (kodi-21.3-locks-for-r46.patch): a file of its own that both phones apply after the portrait patch. Text only; the compiler is the Mac's and Android's."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import re
import unittest
from pathlib import Path

IOS = Path(__file__).resolve().parents[1] / 'migration/ios-portrait'
PORTRAIT, LOCKS = ((IOS / name).read_text(encoding='utf-8') for name in ('kodi-21.3-portrait.patch', 'kodi-21.3-locks-for-r46.patch'))
files = lambda patch: set(re.findall(r'(?m)^\+\+\+ b/(\S+)', patch))


class Locks(unittest.TestCase):
    def test_the_build_applies_it_after_the_portrait_patch_and_before_the_ipad_s_edits(self):
        script = (IOS / 'build-kodi-ios.sh').read_text(encoding='utf-8')
        places = [script.index(part) for part in (' apply "$HERE/kodi-21.3-portrait.patch"', ' apply --check "$HERE/kodi-21.3-locks-for-r46.patch"', ' apply "$HERE/kodi-21.3-locks-for-r46.patch"', 'ipad_turn.py" "$SRC"')]
        self.assertEqual(places, sorted(places))

    def test_it_is_not_in_the_portrait_patch_as_well(self):
        for name in ('m_triggerSection', 'm_settingsSection', 'm_connectionsSection'):
            self.assertIn(name, LOCKS)
            self.assertNotIn(name, PORTRAIT)      # Android would apply it twice, and its build would stop

    def test_it_changes_these_files_only(self):
        self.assertEqual(files(LOCKS), {'xbmc/addons/Skin.cpp', 'xbmc/addons/Skin.h', 'xbmc/network/TCPServer.cpp', 'xbmc/network/TCPServer.h', 'xbmc/settings/SkinSettings.cpp', 'xbmc/settings/SkinSettings.h'})


if __name__ == '__main__':
    unittest.main()
