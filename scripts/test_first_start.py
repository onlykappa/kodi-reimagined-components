"""The first start goes on, whatever happens to its pages (migration/bundled-bootstrap/base/first_start.py). Host tests against a small Kodi; they say nothing about a real device.

The real early_welcome of the Windows service, the real onboarding.run, the real cover (getting_ready.Screen) and the real closing of a sign-in run here. Kodi is made up as it is: a window
taken away by Dialog.Close(all) never comes back from doModal()."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import importlib.util
from pathlib import Path
import sys
import tempfile
import textwrap
import threading
import time
import types
import unittest
from unittest.mock import patch

import shared_files

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(shared_files.BOOT))
sys.path.insert(0, str(shared_files.LIB))
import first_start
import firstrun
import getting_ready
import onboarding
import onboarding_state
import signin_sheet

WIDE = ROOT / 'migration/windows/service.kodi.windows.bootstrap'
FAST = 200.0      # Kodi's seconds in one of ours


def service():
    spec = importlib.util.spec_from_file_location('first_start_service', WIDE / 'service.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Kodi:
    """Home, and the dialogs over it."""
    def __init__(self, folder):
        self.stack, self.props, self.said, self.ran, self.closing, self.lock = [], {}, [], [], threading.Event(), threading.RLock()
        kodi = self

        class Monitor:
            def waitForAbort(self, seconds=0):
                return kodi.closing.wait(seconds / FAST)

            def abortRequested(self):
                return kodi.closing.is_set()

        class Dialog:
            def __init__(self, xml='', *_):
                self.xml, self.over, self.open, self.own = xml, threading.Event(), threading.Event(), {}

            def onInit(self):
                pass

            def setProperty(self, key, value):
                self.own[key] = value

            def setFocusId(self, _):
                pass

            def show(self):
                with kodi.lock:
                    kodi.stack.append(self)

            def doModal(self):
                self.show()
                self.onInit()
                self.open.set()
                while not self.over.wait(.01):      # only close() ends it, or Kodi's own end
                    if kodi.closing.is_set():
                        return

            def close(self):
                with kodi.lock:
                    if self in kodi.stack:
                        kodi.stack.remove(self)
                self.over.set()
        self.Dialog = Dialog
        home = types.SimpleNamespace(getProperty=lambda key: self.props.get(key, ''), setProperty=self.props.__setitem__, clearProperty=lambda key: self.props.pop(key, None))
        self.home = home
        self.xbmc = types.SimpleNamespace(Monitor=Monitor, log=lambda text, level=0: self.said.append(text), LOGINFO=1, LOGWARNING=2, getCondVisibility=self.true, getInfoLabel=self.label, executebuiltin=self.run,
                                          getSkinDir=lambda: 'skin')
        self.gui = types.SimpleNamespace(WindowXMLDialog=Dialog, Window=lambda _: home)
        self.vfs = types.SimpleNamespace(translatePath=lambda path: str(folder / 'addon_data/service.kodi.ios.bootstrap') if 'addon_data' in path else str(folder), listdir=lambda _: ([], []))

    def top(self):
        with self.lock:
            return self.stack[-1].xml if self.stack else ''

    def true(self, condition):
        with self.lock:
            if condition == 'System.HasActiveModalDialog':
                return bool(self.stack)
            if condition.startswith('Window.IsActive('):
                name = condition[len('Window.IsActive('):-1]
                return name == 'home' or any(one.xml == name for one in self.stack)
        return False

    def label(self, name):
        return 'C:\\Kodi\\1080i\\' + self.top() if name == 'Window.Property(xmlfile)' and self.top() else 'Home' if name == 'System.CurrentWindow' else ''

    def run(self, command, *_):
        self.ran.append(command)
        if command.replace(' ', '') == 'Dialog.Close(all,true)':
            with self.lock:
                self.stack.clear()      # and nobody is told


class FirstStart(unittest.TestCase):
    def setUp(self):
        box = tempfile.TemporaryDirectory()
        self.addCleanup(box.cleanup)
        folder = Path(box.name)
        self.kodi = kodi = Kodi(folder)
        import setup_state
        import tool_windows
        mods = {'xbmc': kodi.xbmc, 'xbmcgui': kodi.gui, 'xbmcvfs': kodi.vfs, 'xbmcaddon': types.SimpleNamespace()}
        for one in (patch.dict(sys.modules, mods), patch.object(onboarding, 'on_windows', return_value=False), patch.object(setup_state, 'gather', side_effect=lambda *_: {}),
                    patch.object(setup_state, 'own_signed', return_value=False), patch.object(setup_state, 'trakt_state', return_value=(False, False)),
                    patch.object(tool_windows, '_here', return_value=''), patch.object(sys, 'argv', ['service'])):
            one.start()
            self.addCleanup(one.stop)
        self.assertTrue(onboarding_state.pending(folder / 'addon_data/service.kodi.ios.bootstrap'))
        loader = types.ModuleType('startup_loader')
        loader.load_rows = lambda *_: None
        loader.finish = lambda screen, log: screen.finish()
        step = patch.dict(sys.modules, {'startup_loader': loader})
        step.start()
        self.addCleanup(step.stop)

        def cover(name):
            one = kodi.Dialog(name)
            one.show()
            return one
        self.cover = getting_ready.Screen(kodi.xbmc, kodi.gui, cover, lambda: True)
        self.cover.start()
        self.until(lambda: kodi.top() == first_start.COVER)
        self.work = threading.Thread(target=service().early_welcome, args=(kodi.xbmc, kodi.gui, folder, folder, kodi.xbmc.Monitor(), None, self.cover), daemon=True)
        self.addCleanup(lambda: [one.join(5) for one in threading.enumerate() if one.name == 'kodi-first-start'])      # a script left waiting wakes when Kodi closes, and writes once more
        self.addCleanup(self.work.join, 5)
        self.addCleanup(kodi.closing.set)
        self.work.start()
        self.until(lambda: kodi.top() == firstrun.WELCOME)

    def until(self, true, seconds=8):
        end = time.monotonic() + seconds
        while not true():
            self.assertLess(time.monotonic(), end, 'on top: %r; %s' % (self.kodi.top(), self.kodi.said))
            time.sleep(.01)

    def press(self, number):
        with self.kodi.lock:
            page = self.kodi.stack[-1]
        self.assertTrue(page.open.wait(5))      # Kodi hands a page one thing after the other
        page.onClick(number)

    def stays_free(self):
        """The start is over, and the cover does not come back."""
        self.until(lambda: not self.work.is_alive())
        time.sleep(20 / FAST)
        self.assertEqual('', self.kodi.top())
        self.assertEqual('', self.kodi.home.getProperty(first_start.OPEN))

    def taken_away(self):
        return [text for text in self.kodi.said if 'was taken away' in text]

    def test_get_started_and_skip(self):
        self.press(9200)
        self.until(lambda: self.kodi.top() == firstrun.SETUP)
        self.press(9200)
        self.stays_free()
        self.assertEqual([], self.taken_away())
        self.assertEqual('', self.kodi.home.getProperty(first_start.PAGE))

    def test_the_last_resort_of_a_sign_in(self):
        """A plain card instead of the code sheet: the sign-in closes everything there is, the list too."""
        self.press(9200)
        self.until(lambda: self.kodi.top() == firstrun.SETUP)
        card = self.kodi.Dialog('IOSChoiceSheet.xml')
        card.show()
        time.sleep(60 / FAST)
        self.assertFalse(signin_sheet.close_open_sheet(lambda: self.kodi.run('Dialog.Close(all,true)')))
        self.stays_free()
        self.assertEqual(1, len(self.taken_away()), self.kodi.said)
        again = threading.Thread(target=onboarding.run, daemon=True)      # Settings, Finish setting up
        again.start()
        self.until(lambda: self.kodi.top() == firstrun.SETUP)
        self.press(9200)
        again.join(5)
        self.assertFalse(again.is_alive())

    def test_the_welcome_page_taken_away(self):
        self.kodi.run('Dialog.Close(all,true)')
        self.stays_free()
        self.assertEqual(1, len(self.taken_away()))

    def test_a_sign_in_may_take_minutes(self):
        """The browser is in front. In Kodi the list stands there, with the sign-in's card over it or, for a while, without one."""
        self.press(9200)
        self.until(lambda: self.kodi.top() == firstrun.SETUP)
        for card in ('IOSSignInAllDebrid.xml', 'IOSSignInDrive.xml', ''):
            if card:
                sheet = self.kodi.Dialog(card)
                sheet.show()
            time.sleep(120 / FAST)
            self.assertTrue(self.work.is_alive(), card)
            if card:
                sheet.close()
        self.assertEqual([], self.taken_away())
        self.press(9200)
        self.stays_free()


class Sheet(unittest.TestCase):
    """What counts as gone."""
    def look(self, page, active, top, rounds):
        said, props, stay, left = [], {first_start.PAGE: page} if page else {}, threading.Event(), [rounds]
        self.addCleanup(stay.set)

        def wait(_):
            left[0] -= 1
            return left[0] < 0
        xbmc = types.SimpleNamespace(getCondVisibility=lambda asked: active(left[0]) if 'IsActive' in asked else bool(top), getInfoLabel=lambda _: '/x/' + top)
        home = types.SimpleNamespace(getProperty=lambda key: props.get(key, ''), clearProperty=lambda key: props.pop(key, None))
        self.assertFalse(first_start.sheet(stay.wait, xbmc, home, types.SimpleNamespace(waitForAbort=wait), said.append))
        return rounds - left[0] if said else None

    def test_gone_after_ten_seconds(self):
        for top in ('', first_start.COVER):
            self.assertEqual(10 + 20, self.look('a.xml', lambda left: left >= 990, top, 1000), top)      # ten looks with it, ten seconds without

    def test_one_that_never_came_gets_a_minute(self):
        self.assertEqual(120, self.look('a.xml', lambda _: False, first_start.COVER, 1000))

    def test_not_gone(self):
        self.assertIsNone(self.look('a.xml', lambda _: True, 'IOSSignInDrive.xml', 5000))      # 40 minutes on a sign-in
        self.assertIsNone(self.look('a.xml', lambda left: left > 4990, 'IOSSignInDrive.xml', 5000))      # the page is gone, the person is on a card
        self.assertIsNone(self.look('', lambda _: False, first_start.COVER, 5000))      # between two pages: a language is fetched


class Phone(unittest.TestCase):
    """The phone's own step (welcome() in base/start/service.py), taken out of the file as it stands there."""
    def start(self, run):
        text = (shared_files.BOOT / 'service.py').read_text(encoding='utf-8')
        at = text.index('   def welcome():\n')
        part = textwrap.dedent(text[at:text.index('   threading.Thread(target=welcome,', at)])
        props, said, stay = {'LOCK': 'true'}, [], threading.Event()
        self.addCleanup(stay.set)
        window = types.SimpleNamespace(getProperty=lambda key: props.get(key, ''), setProperty=props.__setitem__, clearProperty=lambda key: props.pop(key, None))
        xbmc = types.SimpleNamespace(getCondVisibility=lambda asked: False, getInfoLabel=lambda _: '', log=lambda text, _=0: said.append(text), LOGINFO=1)
        names = {'window': window, 'xbmc': xbmc, 'LOCK': 'LOCK', 'home_ready': lambda: True, 'welcome_folder': '', 'onboarding_state': types.SimpleNamespace(pending=lambda _: True), 'ready_screen': None,
                 'monitor': types.SimpleNamespace(waitForAbort=lambda seconds=0: stay.wait(seconds / FAST)), 'uncover': lambda: said.append('uncovered'), 'threading': threading,
                 'diagnostics': types.SimpleNamespace(log_exception=lambda _, where, error: said.append('%s: %s' % (where, type(error).__name__)))}
        exec(part, names)
        with patch.object(onboarding, 'run', lambda: run(window, stay)):
            step = threading.Thread(target=names['welcome'], daemon=True)
            step.start()
            step.join(8)
        self.assertFalse(step.is_alive(), 'the start still waits for the page')
        self.assertIn('uncovered', said)
        return props, said

    def test_a_page_that_was_taken_away_frees_the_phone_too(self):
        def run(window, stay):
            with first_start.shown(window, 'IOSWelcome.xml'):
                stay.wait()
        props, said = self.start(run)
        self.assertEqual({}, props)      # the lock is gone: an iPad turns again, and the waiting work begins
        self.assertEqual(1, len([text for text in said if 'was taken away' in text]))

    def test_an_end_of_its_own_and_an_error(self):
        props, said = self.start(lambda *_: None)
        self.assertEqual(({}, False), (props, any('taken away' in text for text in said)))
        props, said = self.start(lambda *_: {}['x'])
        self.assertEqual({}, props)
        self.assertIn('welcome: KeyError', said)


if __name__ == '__main__':
    unittest.main()
