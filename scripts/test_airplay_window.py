"""The Play on TV window is there at once (2027-01-01): the TVs found before stand in it, new ones are added as they answer, and the AirPlay library is loaded once for some minutes, not at
every press. Made-up helper and TVs only: nothing is searched in the network."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json
import os
import queue
import sys
import tempfile
import threading
import time
import types
import unittest
from pathlib import Path
from unittest import mock

import shared_files

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'migration/windows/service.kodi.windows.bootstrap'))
sys.path.insert(0, str(shared_files.LIB))
import playontv_ui as pt  # noqa: E402

ONE, TWO = {'id': 'a', 'name': 'One', 'model': 'x'}, {'id': 'b', 'name': 'Two', 'model': 'x'}


class Helper(object):
    """Answers each search with the next list; the last one again and again."""
    def __init__(self, *answers):
        self.answers, self.asked, self.stopped, self.process = list(answers), [], 0, types.SimpleNamespace(poll=lambda: None)
        self.ready, self.log = {'ok': True}, None

    def call(self, request, wait=60):
        self.asked.append(request['cmd'])
        return {'ok': True, 'devices': [dict(d) for d in (self.answers.pop(0) if len(self.answers) > 1 else self.answers[0])]}

    def start(self, wait=30):
        return True

    def stop(self):
        self.stopped += 1
        self.process = None


def searched(helper, known=(), want=None, rounds=(0, 0, 0)):
    told = []
    search = pt.Search(lambda: helper, known, lambda kind, value=None: told.append((kind, value)), lambda text: None, rounds=rounds)
    if want:
        search.want(want)
    worker = threading.Thread(target=search.run, daemon=True)
    worker.start()
    return search, told, worker


class Searching(unittest.TestCase):
    def until(self, true):
        end = time.monotonic() + 5
        while not true() and time.monotonic() < end:
            time.sleep(0.01)
        self.assertTrue(true())

    def names(self, search):
        return [d['name'] for d in search.tvs]

    def test_a_known_tv_keeps_its_row_and_new_ones_come_below(self):
        helper = Helper([TWO], [TWO, ONE])
        search, told, worker = searched(helper, [ONE])
        self.assertEqual(self.names(search)[0], 'One')
        self.until(lambda: len(helper.asked) == 3)
        self.assertEqual(self.names(search), ['One', 'Two'])
        self.assertNotIn(('notv', None), told)
        search.over.set()
        worker.join(3)
        self.assertFalse(worker.is_alive())

    def test_a_tv_that_answered_once_stays(self):
        helper = Helper([ONE], [])
        search, _told, _worker = searched(helper)
        self.until(lambda: len(helper.asked) == 3)
        self.assertEqual(self.names(search), ['One'])
        search.over.set()

    def test_a_known_tv_picked_early_is_handed_over_once_it_answers(self):
        helper = Helper([], [dict(ONE, raw='fresh')])
        _search, told, worker = searched(helper, [ONE], want='a')
        worker.join(3)
        self.assertEqual([(k, v['raw']) for k, v in told if k == 'here'], [('here', 'fresh')])
        self.assertEqual(len(helper.asked), 2)      # and no search more than needed

    def test_a_known_tv_that_is_off_says_so_when_it_is_picked(self):
        _search, told, worker = searched(Helper([TWO]), [ONE], want='a')
        worker.join(3)
        self.assertEqual(told[-1], ('gone', None))

    def test_the_wait_for_a_tv_that_is_off_is_no_longer_than_one_search_was(self):
        helper, took = Helper([TWO]), []
        helper.call = lambda request, wait=60: took.append(request['timeout']) or {'ok': True, 'devices': [TWO]}
        told = []
        search = pt.Search(lambda: helper, [ONE], lambda kind, value=None: told.append(kind), lambda text: None)
        search.want('a')
        search.run()
        self.assertEqual((told[-1], sum(took)), ('gone', 6.5))      # it was 6 s

    def test_a_pick_after_the_searches_looks_again(self):
        helper = Helper([ONE], [], [], [], [ONE])      # the helper only knows the TVs of its last search
        search, told, worker = searched(helper)
        self.until(lambda: len(helper.asked) == 3)
        search.want('a')
        worker.join(5)
        self.assertEqual(told[-1][0], 'here')

    def test_no_tv_at_all_says_so(self):
        _search, told, worker = searched(Helper([]))
        worker.join(3)
        self.assertEqual(told[-1], ('notv', None))

    def test_a_helper_that_does_not_start_says_so(self):
        _search, told, worker = searched(None, [ONE])
        worker.join(3)
        self.assertEqual(told, [('nohelper', None)])


class Known(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.profile = folder.name

    def test_found_tvs_are_kept_newest_first_and_no_more_than_a_few(self):
        self.assertEqual(pt.known_tvs(self.profile), [])
        pt.remember_tvs(self.profile, [dict(ONE, raw='r', address='10.0.0.9')])
        pt.remember_tvs(self.profile, [TWO])
        self.assertEqual(pt.known_tvs(self.profile), [TWO, ONE])      # name, id and kind: no address
        pt.remember_tvs(self.profile, [{'id': str(n), 'name': 'TV', 'model': ''} for n in range(20)])
        self.assertEqual(len(pt.known_tvs(self.profile)), pt.KNOWN_MOST)

    def test_a_paired_tv_is_known_and_a_forgotten_one_is_not(self):
        pt.keep(_os.path.join(self.profile, 'airplay_keys.json'), {'a': 'key'})
        pt.remember_name(self.profile, 'a', 'One')
        self.assertEqual([d['name'] for d in pt.known_tvs(self.profile)], ['One'])
        pt.remember_tvs(self.profile, [ONE])
        pt.forget_tv(self.profile, 'a')
        self.assertEqual(pt.known_tvs(self.profile), [])

    def test_a_broken_file_is_no_reason_to_show_nothing(self):
        for text in ('{', '{"a": 1}', '[1, {"name": "x"}]'):
            Path(self.profile, pt.KNOWN_FILE).write_text(text)
            self.assertEqual(pt.known_tvs(self.profile), [])
        pt.remember_tvs(self.profile, [ONE])
        self.assertEqual(pt.known_tvs(self.profile), [ONE])


class Home(object):
    def __init__(self):
        self.props = {}

    def getProperty(self, key):
        return self.props.get(key, '')

    def setProperty(self, key, value):
        self.props[key] = value

    def clearProperty(self, key):
        self.props.pop(key, None)


class Kept(unittest.TestCase):
    """The helper outlives the window for some minutes; one script holds it, and a second press is handed to that one."""
    def setUp(self):
        self.home, self.quit, self.ran, self.made = Home(), threading.Event(), [], []
        monitor = types.SimpleNamespace(waitForAbort=lambda seconds: self.quit.wait(min(seconds, 0.02)), abortRequested=self.quit.is_set)
        kodi = types.SimpleNamespace(Player=lambda: types.SimpleNamespace(isPlayingVideo=lambda: False), log=lambda *a: None, LOGINFO=1, Monitor=lambda: monitor)
        for patcher in (mock.patch.dict(sys.modules, {'xbmc': kodi, 'xbmcgui': types.SimpleNamespace(Window=lambda ident: self.home)}), mock.patch.object(pt, 'test', self.window),
                        mock.patch.object(pt, 'PRESS_BEAT', 0.02)):
            patcher.start()
            self.addCleanup(patcher.stop)
        self.addCleanup(self.quit.set)
        self.addCleanup(pt.HELD.clear)
        pt.HELD.clear()

    def window(self):
        """Stands for the window: opened, a TV search, closed."""
        self.ran.append(threading.current_thread())
        pt.helper_now('', lambda text: None, self.home, make=self.make)

    def make(self, *args, **kwargs):
        self.made.append(Helper([ONE]))
        return self.made[-1]

    def press(self):
        script = threading.Thread(target=pt.start, daemon=True)
        script.start()
        return script

    until = Searching.until

    def test_a_second_press_uses_the_same_helper_in_the_same_script(self):
        first = self.press()
        self.until(lambda: self.home.getProperty(pt.PILL + 'kept'))
        second = self.press()
        second.join(3)
        self.assertFalse(second.is_alive())
        self.until(lambda: len(self.ran) == 2)
        self.assertEqual((self.ran, len(self.made), self.made[0].stopped), ([first, first], 1, 0))

    def test_it_ends_with_kodi(self):
        script = self.press()
        self.until(lambda: self.home.getProperty(pt.PILL + 'kept'))
        self.quit.set()
        script.join(3)
        self.assertEqual((script.is_alive(), self.made[0].stopped, self.home.props), (False, 1, {}))

    def test_it_ends_after_its_time(self):
        with mock.patch.object(pt, 'KEEP_HELPER', 0.3):
            script = self.press()
            script.join(4)
        self.assertEqual((script.is_alive(), self.made[0].stopped, self.home.props), (False, 1, {}))

    def test_a_script_that_no_longer_answers_does_not_block_the_icon(self):
        self.home.setProperty(pt.PILL + 'kept', '%d' % time.time())      # its script is gone
        with mock.patch.object(pt, 'HAND_OVER', 0.2):
            self.press()
            self.until(lambda: len(self.ran) == 1)

    def test_the_holder_leaves_when_another_press_took_over(self):
        script = self.press()
        self.until(lambda: self.home.getProperty(pt.PILL + 'kept'))
        self.home.clearProperty(pt.PILL + 'kept')
        script.join(3)
        self.assertEqual((script.is_alive(), self.made[0].stopped), (False, 1))

    def test_without_a_helper_the_script_ends_at_once(self):
        with mock.patch.object(pt, 'test', lambda: None):
            script = self.press()
            script.join(3)
        self.assertEqual((script.is_alive(), self.home.props), (False, {}))

    def test_a_dead_helper_is_made_anew_and_a_warm_up_is_waited_for(self):
        first = pt.helper_now('', print, self.home, make=self.make)
        self.assertIs(pt.helper_now('', print, self.home, make=self.make), first)
        first.process = None
        self.home.setProperty(pt.PILL + 'warm', '%d' % time.time())
        threading.Timer(0.4, self.home.clearProperty, [pt.PILL + 'warm']).start()
        began = time.monotonic()
        self.assertIsNot(pt.helper_now('', lambda text: None, self.home, make=self.make), first)
        self.assertGreater(time.monotonic() - began, 0.3)

    def test_the_warm_up_at_start_leaves_out_when_a_press_was_first(self):
        warmed = []
        pt.warm_up(self.home, lambda: warmed.append(self.home.getProperty(pt.PILL + 'warm')))
        self.assertEqual((len(warmed), bool(warmed[0]), self.home.props), (1, True, {}))
        for sign in ('press', 'kept', 'beat'):
            self.home.props = {pt.PILL + sign: '%d' % time.time()}
            pt.warm_up(self.home, lambda: warmed.append(1))
        self.assertEqual(len(warmed), 1)


class Card(object):
    """Kodi's dialog: show() is at once, doModal() holds until close()."""
    made = []

    def __init__(self, *args):
        self.props, self.shown, self.closed, self.focus, self.history = {}, None, threading.Event(), None, []
        Card.made.append(self)

    def setProperty(self, key, value):
        self.props[key] = value
        self.history.append((key, value))

    def getControl(self, ident):
        return types.SimpleNamespace(setPosition=lambda *a: None, setHeight=lambda *a: None)

    def setFocusId(self, ident):
        self.focus = ident

    def getFocusId(self):
        return self.focus

    def show(self):
        self.shown = time.monotonic()

    def doModal(self):
        self.closed.wait(10)

    def close(self):
        self.closed.set()


class Window(unittest.TestCase):
    until = Searching.until

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.profile, Card.made[:] = folder.name, []
        self.home, self.helper = Home(), Helper([TWO])
        xbmc = types.SimpleNamespace(log=lambda *a: None, LOGINFO=1, sleep=lambda ms: time.sleep(ms / 1000.0))
        gui = types.SimpleNamespace(WindowXMLDialog=Card, Window=lambda ident: self.home)
        addon = types.SimpleNamespace(Addon=lambda ident: types.SimpleNamespace(getAddonInfo=lambda what: self.profile))
        vfs = types.SimpleNamespace(translatePath=lambda path: self.profile)
        for patcher in (mock.patch.dict(sys.modules, {'xbmc': xbmc, 'xbmcgui': gui, 'xbmcaddon': addon, 'xbmcvfs': vfs}), mock.patch.object(pt, 'helper_now', lambda *a, **k: self.helper),
                        mock.patch.object(pt, 'ROUNDS', (0, 0))):
            patcher.start()
            self.addCleanup(patcher.stop)

    def front(self):
        front = pt.Front(lambda text: None)
        front.open()
        return front, Card.made[-1]

    def test_the_known_tvs_stand_there_when_the_window_opens(self):
        pt.remember_tvs(self.profile, [ONE])
        with mock.patch.object(pt, 'helper_now', lambda *a, **k: time.sleep(5)):
            front, card = self.front()
            self.assertEqual((card.props['pt.state'], card.props['pt.n1'], bool(card.shown)), ('choose', 'One', True))
            front.close()

    def test_the_tv_used_last_is_on_top_and_the_rest_by_name_whatever_answers_first(self):
        tvs = [dict(ONE, id=ident, name=name) for ident, name in (('d', 'den'), ('b', 'Bedroom'), ('k', 'Kitchen'), ('a', 'Attic'))]
        pt.keep(os.path.join(self.profile, pt.LAST_FILE), 'k')
        for order in (tvs, tvs[::-1]):
            pt.remember_tvs(self.profile, order)
            with mock.patch.object(pt, 'helper_now', lambda *a, **k: time.sleep(5)):
                front, card = self.front()
                self.assertEqual([card.props['pt.n%d' % n] for n in range(1, 5)], ['Kitchen', 'Attic', 'Bedroom', 'den'])
                self.assertEqual(card.focus, pt.ROWS[0])
                front.search.merged(order[::-1] + [dict(ONE, id='z', name='Zoo'), dict(ONE, id='y', name='Aaa')])      # while it is open nothing moves: new ones come below
                self.assertEqual([tv['name'] for tv in front.search.tvs], ['Kitchen', 'Attic', 'Bedroom', 'den', 'Aaa', 'Zoo'])
                front.close()

    def test_without_a_known_tv_it_searches_as_before(self):
        with mock.patch.object(pt, 'helper_now', lambda *a, **k: time.sleep(5)):
            front, card = self.front()
            self.assertEqual(card.props['pt.state'], 'search')
            front.close()

    def test_the_window_opens_before_the_films_host_is_asked_and_cancel_ends_the_wait(self):
        front, card = self.front()
        threading.Timer(0.3, card.onClick, [pt.CHOOSE_CANCEL]).start()
        began = time.monotonic()
        self.assertIsNone(front.busy(lambda: time.sleep(4) or 5, leave=True))
        self.assertLess(time.monotonic() - began, 2)
        self.assertTrue(front.left and card.closed.is_set())
        front, card = self.front()
        self.assertEqual(front.busy(lambda: 7, leave=True), 7)
        self.assertRaises(ValueError, front.busy, lambda: int('x'))
        front.close()

    def choose(self, front):
        got = queue.Queue()
        threading.Thread(target=lambda: got.put(front.choose()), daemon=True).start()
        return got

    def test_a_tv_picked_while_the_film_is_looked_at_is_not_lost(self):
        pt.remember_tvs(self.profile, [ONE, TWO])
        front, card = self.front()
        card.onClick(pt.ROWS[1])
        self.assertEqual(card.props['pt.state'], 'connect')      # the press is answered at once
        self.assertEqual(self.choose(front).get(timeout=5)[1]['name'], 'Two')
        front.close()

    def test_a_row_keeps_its_tv_when_a_new_one_comes(self):
        pt.remember_tvs(self.profile, [ONE])
        front, card = self.front()
        got = self.choose(front)
        self.until(lambda: card.props.get('pt.n2') == 'Two')
        card.setFocusId(pt.ROWS[1])
        card.onClick(pt.ROWS[1])
        self.assertEqual(got.get(timeout=5)[1]['id'], 'b')
        self.assertEqual([d['id'] for d in pt.known_tvs(self.profile)], ['b', 'a'])      # the one that answered stands first next time
        front.close()

    def test_a_known_tv_that_is_off(self):
        pt.remember_tvs(self.profile, [ONE])
        front, card = self.front()
        card.onClick(pt.ROWS[0])
        self.assertEqual(self.choose(front).get(timeout=5), ('gone', None))
        again = self.choose(front)      # Search again: the list is there again and works
        self.until(lambda: card.props['pt.state'] == 'choose')
        card.onClick(pt.ROWS[1])
        self.assertEqual(again.get(timeout=5)[1]['id'], 'b')
        front.close()

    def test_the_ring_stays_where_the_person_put_it_when_kodi_begins_the_dialog_anew(self):
        """doModal() on the window that is shown already puts the ring on the skin's first button (seen 2027-01-01: an arrow pressed in that moment was lost)."""
        pt.remember_tvs(self.profile, [ONE, TWO])
        front, card = self.front()
        card.setFocusId(pt.ROWS[1])
        front.begin()
        card.setFocusId(pt.SEARCH_CANCEL)      # Kodi
        front.settle()
        self.assertEqual(card.focus, pt.ROWS[1])
        card.setFocusId(pt.CHOOSE_CANCEL)
        front.settle()      # only what Kodi did is put right
        self.assertEqual(card.focus, pt.CHOOSE_CANCEL)
        front.close()

    def key(self, front, card, down):
        """An arrow as Kodi does it: the page moves the ring first (ui/playontv.py), the script hears of it afterwards."""
        rows, at = pt.ROWS, card.focus
        ends = (rows[-1], 'pt.below', rows[0]) if down else (rows[0], 'pt.above', rows[-1])
        if at == ends[0]:
            card.focus = at if card.props.get(ends[1]) else pt.CHOOSE_CANCEL
        else:
            card.focus = ends[2] if at == pt.CHOOSE_CANCEL else rows[rows.index(at) + (1 if down else -1)]
        card.onAction(types.SimpleNamespace(getId=lambda: pt.MOVE_DOWN if down else pt.MOVE_UP))
        self.until(front.events.empty)
        time.sleep(0.05)
        return 'Cancel' if card.focus == pt.CHOOSE_CANCEL else card.props['pt.n%d' % (rows.index(card.focus) + 1)]

    def test_the_arrows_reach_every_tv_and_then_cancel(self):
        """With eight TVs the list moved one on as the ring came to the fifth row, and the next Down went to Cancel: the last two could not be reached (test Kodi, 2027-01-01)."""
        pt.remember_tvs(self.profile, [dict(ONE, id='t%d' % n, name='TV %d' % n) for n in range(1, 9)])
        names = [tv['name'] for tv in pt.known_tvs(self.profile)]
        self.assertEqual(len(names), 8)
        with mock.patch.object(pt, 'helper_now', lambda *a, **k: time.sleep(20)):
            front, card = self.front()
            got = self.choose(front)
            self.until(lambda: card.focus == pt.ROWS[0])
            time.sleep(0.2)
            self.assertEqual([self.key(front, card, True) for _ in range(8)], names[1:] + ['Cancel'])
            self.assertEqual([self.key(front, card, False) for _ in range(8)], names[::-1])
            card.onAction(types.SimpleNamespace(getId=lambda: 92))
            self.assertIsNone(got.get(timeout=5))
            front.close()

    def test_an_arrow_while_a_new_tv_joins_the_list_is_not_undone(self):
        pt.remember_tvs(self.profile, [ONE, TWO])
        with mock.patch.object(pt, 'helper_now', lambda *a, **k: time.sleep(20)):
            front, card = self.front()
            for before, pressed, after in ((pt.ROWS[0], pt.ROWS[1], pt.ROWS[1]), (pt.ROWS[1], None, pt.ROWS[1])):      # an arrow in that moment; a ring Kodi lost in it
                card.focus = before
                front.sleep = lambda ms: setattr(card, 'focus', pressed)
                front.draw()
                self.assertEqual(card.focus, after)
            front.close()

    def test_back_ends_the_choice(self):
        front, card = self.front()
        got = self.choose(front)
        card.onAction(types.SimpleNamespace(getId=lambda: 92))
        self.assertEqual(got.get(timeout=5), None)
        front.close()


if __name__ == '__main__':
    unittest.main()
