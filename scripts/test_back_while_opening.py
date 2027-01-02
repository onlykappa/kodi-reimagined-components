"""Back while a show is still opening on a line that does not answer: Kodi is answered by our own file and never has to cancel TMDb Helper's script (it crashed on that)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import socket
import sys
import threading
import time
import types
import unittest
from pathlib import Path
from unittest import mock

WINDOWS = Path(__file__).resolve().parents[1] / 'migration' / 'windows'
import shared_files
sys.path[:0] = [str(WINDOWS), str(WINDOWS / 'service.kodi.windows.bootstrap')]
sys.path.append(str(shared_files.LIB))
import held_back
import showcache

ROOT = 'plugin://plugin.video.themoviedb.helper/'
SHOW = '?info=seasons&tmdb_type=tv&tmdb_id=7'


class Kodi:
    """What both sides see of Kodi: Home's properties, the answers to lists, and whether Kodi is ending the script."""
    def __init__(self):
        kodi = self
        self.props, self.answers, self.ending = {}, [], False

        class Window:
            def __init__(self, ident=10000): pass
            def getProperty(self, name): return kodi.props.get(name, '')
            def setProperty(self, name, value): kodi.props[name] = value
            def clearProperty(self, name): kodi.props.pop(name, None)
        monitor = types.SimpleNamespace(abortRequested=lambda: self.ending)
        self.gui = types.SimpleNamespace(Window=Window)
        self.modules = {'xbmc': types.SimpleNamespace(log=lambda *a: None, LOGINFO=1, Monitor=lambda: monitor), 'xbmcgui': self.gui,
                        'xbmcplugin': types.SimpleNamespace(endOfDirectory=lambda handle, **how: self.answers.append((handle, how.get('succeeded', True))))}


class TheList(unittest.TestCase):
    def setUp(self):
        self.kodi = Kodi()
        patch = mock.patch.dict(sys.modules, self.kodi.modules)
        patch.start()
        self.addCleanup(patch.stop)

    def wait(self, true, seconds=3):
        end = time.monotonic() + seconds
        while not true() and time.monotonic() < end:
            time.sleep(.02)
        return true()

    def test_back_is_answered_at_once_and_only_by_the_list_it_was_for(self):
        with showcache.Back([ROOT, '5', SHOW]) as show, showcache.Back([ROOT, '6', '?info=popular&tmdb_type=tv']):
            time.sleep(.3)
            self.assertEqual(self.kodi.answers, [])
            self.kodi.props[showcache.GIVE_UP] = ROOT + '?tmdb_id=7&info=seasons&tmdb_type=tv'      # the same question, written in another order
            self.assertTrue(self.wait(lambda: self.kodi.answers))
            time.sleep(.3)
            self.assertEqual((self.kodi.answers, show.gone), ([(5, False)], True))

    def test_a_list_nobody_waits_for_is_not_built_the_long_way(self):
        with mock.patch.object(showcache, 'direct', side_effect=lambda asked: self.wait(showcache.given_up) and None), \
                mock.patch.object(showcache, '_read', side_effect=OSError), mock.patch.object(showcache, '_path', return_value='none'), \
                mock.patch.object(showcache, 'opening_first'), showcache.Back([ROOT, '5', SHOW]):
            self.kodi.props[showcache.GIVE_UP] = ROOT + SHOW
            self.assertTrue(showcache.serve([ROOT, '5', SHOW]))      # True: TMDb Helper is not started
        self.assertEqual(self.kodi.answers, [(5, False)])

    def test_the_watch_has_ended_when_the_list_has(self):
        """Not a moment later: Kodi sleeps 0.1 s at the end of a script that still has a thread, and every list of TMDb Helper comes through here."""
        for handle in ('5', '-1') * 10:
            with showcache.Back([ROOT, handle, SHOW]):
                pass
            self.assertEqual([t for t in threading.enumerate() if t.name == 'showcache-back'], [])
        self.assertIsNone(showcache.Back.now)

    def test_a_script_kodi_ends_is_free_at_once_on_a_silent_line(self):
        """Input.Back of a remote-control app goes past the keyboard. Kodi waits 5 s for the script, then it crashed."""
        silent = socket.create_server(('127.0.0.1', 0))
        self.addCleanup(silent.close)
        other = socket.create_connection(silent.getsockname(), 20)
        with mock.patch.object(socket.socket, '__init__', socket.socket.__init__), mock.patch.object(socket.socket, 'noted', False, create=True):
            showcache.note_lines()
            line = socket.create_connection(silent.getsockname(), 20)
            began = time.monotonic()
            with showcache.Back([ROOT, '5', SHOW]):
                threading.Timer(.2, lambda: setattr(self.kodi, 'ending', True)).start()
                with self.assertRaises(OSError):
                    line.recv(1)
            self.assertLess(time.monotonic() - began, 3)
        self.assertEqual(self.kodi.answers, [])
        self.assertNotEqual(other.fileno(), -1)      # made before: not this script's
        other.close()


class TheHeldBack(unittest.TestCase):
    def play(self, path, turns, busy=lambda turn: True):
        """held_back.run with Back pressed in the second look -> the list it named, look by look, and what it ran."""
        kodi, named, ran = Kodi(), [], []

        class Monitor:
            turn = 0
            def waitForAbort(self, seconds):
                Monitor.turn += 1
                named.append(kodi.props.get(held_back.GIVE_UP, ''))
                if Monitor.turn == 2:
                    kodi.props[held_back.PROPERTY] = '1'
                return Monitor.turn > turns
        clock = lambda: Monitor.turn * .1
        xbmc = types.SimpleNamespace(
            getCondVisibility=lambda text: busy(Monitor.turn) if text == held_back.BUSY else text in (held_back.MEDIA, 'ListItem.IsFolder'),
            getInfoLabel=lambda text: path(Monitor.turn) if text == 'Container.FolderPath' else '', executebuiltin=ran.append, getLocalizedString=lambda number: '')
        with mock.patch.object(held_back.give_way, 'scrolling', return_value=False):
            held_back.run(xbmc, kodi.gui, Monitor(), lambda text: None, clock=clock)
        return named, ran

    def test_the_loading_list_is_named_until_it_has_ended(self):
        named, ran = self.play(lambda turn: ROOT + SHOW if turn < 6 else '', 20, busy=lambda turn: turn < 6)
        self.assertEqual(named[:7], ['', '', ROOT + SHOW, ROOT + SHOW, ROOT + SHOW, ROOT + SHOW, ''])
        self.assertEqual(ran, [])      # Kodi's own Back, the crash, was not used
        self.assertEqual(held_back.GIVE_UP, showcache.GIVE_UP)

    def test_without_back_nothing_is_named(self):
        with mock.patch.object(held_back, 'PROPERTY', 'never'):
            named, _ = self.play(lambda turn: ROOT + SHOW, 1)
        self.assertEqual(set(named), {''})


if __name__ == '__main__':
    unittest.main()
