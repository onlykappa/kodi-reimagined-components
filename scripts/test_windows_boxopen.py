import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
"""Is a box open? Kodi dropped System.HasModalDialog in version 18 and answers "no" to it for good (GUIInfoManager.cpp, 21.3): what should wait for a box to close did not."""
import re
import sys
import types
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HERE = ROOT / 'migration/windows/service.kodi.windows.bootstrap'
sys.path.insert(0, str(HERE))
import safe_update_win  # noqa: E402
import sports_prefetch  # noqa: E402
import startup_loader  # noqa: E402

KNOWN = {'System.HasActiveModalDialog', 'System.HasVisibleModalDialog'}


def kodi(box, *true):
    """As Kodi 21: a name it does not know is never true. Conditions here only use + and !."""
    def holds(text):
        text = text.strip()
        return not holds(text[1:]) if text.startswith('!') else box() if text in KNOWN else text in true
    return types.SimpleNamespace(getCondVisibility=lambda text: all(holds(part) for part in text.split(' + ')))


class Monitor:
    def __init__(self, seconds):
        self.left = seconds

    def abortRequested(self):
        return False

    def waitForAbort(self, seconds):
        self.left -= 1
        return self.left < 0


class Waits(unittest.TestCase):
    def test_the_update_card_waits_for_the_box_to_close(self):
        self.assertFalse(safe_update_win._home(kodi(lambda: True, 'Window.IsVisible(home)'), Monitor(5)))
        monitor = Monitor(9)
        self.assertTrue(safe_update_win._home(kodi(lambda: monitor.left > 5, 'Window.IsVisible(home)'), monitor))
        self.assertEqual(monitor.left, 5)

    def test_the_look_at_home_waits_for_the_box_to_close(self):
        said = []
        startup_loader.watch_home(kodi(lambda: True, 'Window.IsActive(home)'), Monitor(50), said.append, wait=3)
        self.assertEqual(said, ['Kodi Windows home watch: Home never came to the front'])

    def test_a_box_over_home_holds_the_search_for_games_back_and_a_sports_page_does_not(self):
        """Our Sports pages are dialogs to Kodi themselves: while one is open the search must go on."""
        for box, sports, held in ((True, False, True), (True, True, False), (False, False, False), (False, True, False)):
            self.assertEqual(bool(sports_prefetch.box_in_the_way(kodi(lambda: box), sports)), held, (box, sports))

    def test_nothing_waits_on_the_name_kodi_does_not_know(self):
        """input_feel.py and touch_scroll.py keep it: there the true answer would turn a swipe on our long pages into a mouse drag, or stands beside the right name."""
        left = [path.name for path in sorted(HERE.glob('*.py')) if re.search(r'System\.HasModalDialog', path.read_text(encoding='utf-8'))]
        self.assertEqual(left, ['input_feel.py', 'touch_scroll.py'])


if __name__ == '__main__':
    unittest.main()
