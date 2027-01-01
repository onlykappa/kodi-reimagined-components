"""Back at the moment a window of ours opens (back_shield): Kodi's main thread must never wait for Python while a window of ours waits for it."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import importlib.util
import sys
import threading
import time
import types
import unittest
from unittest import mock
from pathlib import Path
import shared_files

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(shared_files.LIB))
import back_shield as b
import watch_get

BUSY, CIRCLE = b.BUSY, b.CIRCLE


class Kodi:
    """The main thread, one pass each time the script lets go of Python. `back` = the pass in which Back lands on Kodi's own circle, before what was handed over in that pass."""
    def __init__(self, back=None, answers=True, up=(BUSY,)):
        self.back, self.answers, self.up = back, answers, set(up)
        self.queue, self.props, self.said, self.passes, self.now = [], {}, [], 0, 0.0
        self.cancelled = self.waits_for_python = self.aborted = False
        self.LOGINFO = 1
        kodi = self

        class Dialog:      # Kodi's own class: opening it while the main thread waits for Python is the hang
            def __init__(self, *args):
                self.closed = False
                self.values = {}

            def _open(self):
                if kodi.waits_for_python or kodi.cancelled:
                    raise AssertionError('hang')
                kodi.said.append('open')

            def show(self):
                self._open()

            def doModal(self):
                self._open()
                kodi.turn()
                self.onInit()

            def onInit(self):
                kodi.said.append('init')

            def setProperty(self, key, value):
                self.values[key] = value

            def close(self):
                kodi.said.append('close')
        home = types.SimpleNamespace(getProperty=lambda key: self.props.get(key, ''), clearProperty=lambda key: self.props.pop(key, None), setProperty=self.props.__setitem__)
        self.gui = types.SimpleNamespace(WindowXMLDialog=Dialog, Window=lambda number: home)

    def log(self, text, level=None):
        self.said.append(text)

    def executebuiltin(self, line):
        self.queue.append(line)

    def getCondVisibility(self, text):
        return any(text == 'Window.IsActive(%s)' % name for name in self.up)

    def do(self):
        while self.queue:
            word, _, rest = self.queue.pop(0).partition('(')
            first = rest.rstrip(')').split(',')[0]
            if word == 'ActivateWindow':
                self.up.add(first)
            elif word == 'Dialog.Close':
                self.up.discard(first)
            elif word == 'SetProperty':
                self.props[first] = '1'

    def turn(self):
        self.now += .02
        self.passes += 1
        if not self.answers or self.waits_for_python:
            if self.waits_for_python and self.passes > self.back + 6:
                self.aborted = True      # it got Python: the script is told, and Kodi takes messages again
                self.do()
            return
        if self.cancelled:               # the pass after: its circle is gone, one more pass, then it waits
            self.up.discard(BUSY)
            self.do()
            self.waits_for_python = True
            return
        if self.passes == self.back:
            if CIRCLE in self.up:
                self.up.discard(CIRCLE)
            else:
                self.cancelled = True
        self.do()

    def Monitor(self):
        def wait(seconds):
            self.turn()
            return self.aborted
        return types.SimpleNamespace(waitForAbort=wait, abortRequested=lambda: self.aborted)


def page(kodi, limit=None):
    b.install(kodi, kodi.gui)
    if limit:
        make = b._now['make']

        def short():
            shield = make()
            shield.limit, shield.clock = limit, lambda: kodi.now
            return shield
        b._now['make'] = short

    class Page(kodi.gui.WindowXMLDialog):
        def onInit(self):
            kodi.said.append('page')
    return Page()


class BackShieldTest(unittest.TestCase):
    def test_a_window_opens_and_the_circle_goes_when_it_is_there(self):
        kodi = Kodi()
        page(kodi).doModal()
        self.assertEqual(kodi.said, ['open', 'page'])
        kodi.do()
        self.assertEqual(kodi.up, {BUSY})
        self.assertEqual(kodi.props, {})

    def test_back_at_every_moment_never_opens_a_window_while_kodi_cancels(self):
        for back in range(1, 12):
            for way in ('doModal', 'show'):
                kodi = Kodi(back=back)
                try:
                    getattr(page(kodi), way)()
                    self.assertIn('open', kodi.said)
                except SystemExit:
                    self.assertNotIn('open', kodi.said)
                kodi.waits_for_python = False
                kodi.do()
                self.assertNotIn(CIRCLE, kodi.up, (back, way))

    def test_back_in_the_same_pass_as_the_circle_ends_the_script(self):      # one answer is not enough: the small Kodi hung there
        kodi = Kodi(back=1)
        with self.assertRaises(SystemExit):
            page(kodi).doModal()

    def test_a_script_that_is_cancelled_already_asks_kodi_nothing(self):
        kodi = Kodi()
        window = page(kodi)
        kodi.aborted = True
        kodi.getCondVisibility = lambda text: self.fail('asked')
        with self.assertRaises(SystemExit):
            window.doModal()
        self.assertEqual(kodi.queue, [])
        self.assertTrue(kodi.props['kr.cancelled'])

    def test_after_back_no_question_that_needs_the_drawing_lock(self):      # Kodi holds it while it cancels a script: such a question stood still for 5 s, and Kodi with it
        kodi, asked = Kodi(), []
        kodi.getCondVisibility = ask = lambda text: bool(asked.append(text)) or True
        helper = types.ModuleType('helper_of_the_test')
        helper.get_condvisibility = ask      # TMDb Helper's own name for it, taken before the play step runs
        with mock.patch.dict(sys.modules, {'helper_of_the_test': helper}):
            b.install(kodi, kodi.gui)
            b.install(kodi, kodi.gui)
        for question in (kodi.getCondVisibility, helper.get_condvisibility):
            self.assertTrue(question('Window.IsActive(x)'))
        self.assertEqual(len(asked), 2)

        def addon(name):
            if name != 'there':
                raise RuntimeError('Unknown addon id')
        with mock.patch.dict(sys.modules, {'xbmcaddon': types.SimpleNamespace(Addon=addon)}):      # answered without the lock
            self.assertIs(kodi.getCondVisibility('System.AddonIsEnabled(there)'), True)
            self.assertIs(kodi.getCondVisibility('System.AddonIsEnabled(gone)'), False)
            self.assertEqual(len(asked), 2)
            kodi.getCondVisibility('System.AddonIsEnabled(there) + Window.IsActive(x)')
        self.assertEqual(len(asked), 3)
        kodi.aborted = True
        for question in (kodi.getCondVisibility, helper.get_condvisibility):
            self.assertRaises(SystemExit, question, 'System.AddonIsEnabled(x)')
        self.assertEqual(len(asked), 3)
        self.assertTrue(kodi.props['kr.cancelled'])      # "Playback failed" is closed when it follows

    def test_a_back_before_anything_listened_ends_the_run_and_not_the_next_one(self):      # tester, 2026-12-31: Kodi tells a script once, while Python still loads: 5 s again
        now = time.time()
        for mark, ends in ((now + 1, True), (now - 1, False), (None, False), ('x', False)):
            kodi = Kodi()
            if mark:
                kodi.props[b.ENDED] = str(mark)
            with mock.patch.object(b, 'ended_before', lambda home, ask=b.ended_before: ask(home, lambda: now)):
                if ends:
                    self.assertRaises(SystemExit, b.install, kodi, kodi.gui)
                    self.assertTrue(kodi.props['kr.cancelled'])
                else:
                    b.install(kodi, kodi.gui)
        kodi.props[b.ENDED] = str(now + 1)
        self.assertFalse(b.ended_before(kodi.gui.Window(10000), lambda: 0))      # not known when it began

    def test_a_play_that_was_given_up_opens_nothing_later_and_leaves_the_next_one_alone(self):
        """let_go.py: Kodi has its answer and tells the script nothing; what is left of it wakes up late."""
        import let_go
        for when in (0, 1, 2, 5):
            kodi = Kodi()
            kodi.gui.WindowXMLDialog.shielded = False
            with mock.patch.object(let_go, 'ended', lambda: lambda: kodi.passes >= when):
                kodi.Monitor = lambda: types.SimpleNamespace(abortRequested=lambda: False, waitForAbort=lambda seconds: kodi.turn())
                b.install(kodi, kodi.gui)
                window = kodi.gui.WindowXMLDialog('x', '')
                kodi.passes = max(kodi.passes, when)
                with self.assertRaises(SystemExit):
                    window.doModal()
            self.assertNotIn('open', kodi.said)
            self.assertNotIn(b.CANCELLED, kodi.props)

    def test_when_a_run_began_is_when_its_thread_began(self):
        said = []

        def run():
            time.sleep(.2)
            said.append(b.began())
        thread, before = threading.Thread(target=run), time.time()
        thread.start()
        thread.join()
        if b.os.name == 'nt':
            self.assertAlmostEqual(said[0], before, delta=.1)
        else:
            self.assertEqual(said[0], 0)

    def test_the_rows_of_the_menu_need_no_drawing_lock(self):
        text = (ROOT / 'migration/import-overlays/plugin.video.kodi.ios.watch/resources/lib/ios_watch_dialog.py').read_text(encoding='utf-8')
        row = next(line for line in text.splitlines() if 'li=xbmcgui.ListItem(label=_w(label)' in line)
        self.assertIn('offscreen=True', row)

    def test_a_circle_of_somebody_else_stays(self):
        kodi = Kodi(up=(BUSY, CIRCLE))
        page(kodi).doModal()
        kodi.do()
        self.assertEqual(kodi.up, {BUSY, CIRCLE})

    def test_back_on_our_circle_closes_what_opens(self):
        kodi = Kodi(back=4)      # the pass in which the window is put on the screen
        page(kodi).doModal()
        self.assertEqual(kodi.said, ['open', 'page', 'close'])

    def quality_card(self, kodi, meanwhile):
        """The real quality card behind the real shield; `meanwhile()` runs after Kodi has the window and before the card hears of it. -> the card, once its window is through."""
        import stream_quality
        b.install(kodi, kodi.gui)
        plain = kodi.turn

        def turn():
            if 'open' in kodi.said:
                kodi.turn = plain
                meanwhile()
            plain()
        kodi.turn = turn
        base = kodi.gui.WindowXMLDialog.__mro__[1]
        base.__init__ = lambda self, *args: setattr(self, 'values', {})
        base.setFocusId = base.getFocusId = lambda self, *number: 0
        sheet = stream_quality.Sheet([], 'T', '', xbmcgui=kodi.gui, xbmc=kodi)
        with unittest.mock.patch.object(stream_quality.Sheet, 'look_at_vpn', lambda self: None), \
                unittest.mock.patch('threading.Thread', lambda target, daemon: types.SimpleNamespace(start=target)):
            sheet.open()
        return sheet

    def test_our_own_code_may_lower_the_circle_and_the_card_stays(self):
        """The blink of the quality card (HOME PC and laptop, 2027-01-01): saved search and kept quality, so opening() came before the card's first word."""
        import busy_hold
        kodi = Kodi()
        home = kodi.gui.Window(10000)
        sheet = self.quality_card(kodi, lambda: busy_hold.sheet_holds(home, lambda name: busy_hold.close_circle(kodi, home, name)))
        self.assertNotIn(CIRCLE, kodi.up)
        self.assertNotIn('close', kodi.said)
        self.assertFalse(sheet.state['closed'])

    def test_so_may_linger_the_watchdog_and_the_next_episode(self):
        import own_play
        root = shared_files.BOOT
        service = (root / 'service.py').read_text(encoding='utf-8')
        self.assertIn("lambda name:__import__('busy_hold').close_circle(xbmc,xbmcgui.Window(10000),name),monitor.waitForAbort", service)      # the watchdog of the phones, after 2.5 s
        self.assertIn("lambda:__import__('busy_hold').close_circle(xbmc,home,'busydialognocancel'),lambda text", service)                     # the Continue circle
        spec = importlib.util.spec_from_file_location('next_episode_of_this_test', root / 'next_episode.py')
        episode = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(episode)

        def linger(kodi):
            looks = []
            kodi.getCondVisibility, asked = (lambda text: bool(kodi.up) if 'IsVisible(busydialognocancel) |' in text else asked(text)), kodi.getCondVisibility
            own_play.linger({'sheet': types.SimpleNamespace(cancelled=lambda: False)}, lambda: None, sleep=lambda ms: looks.append(ms),
                            visible=lambda text: 'fullscreenvideo' in text and bool(looks))

        def watchdog(kodi):
            import busy_hold
            import busy_watchdog
            now = [0.0]
            dog = busy_watchdog.Watchdog(lambda name: name in kodi.up, lambda: False, lambda name: busy_hold.close_circle(kodi, kodi.gui.Window(10000), name), clock=lambda: now[0])
            dog.tick()
            now[0] = busy_watchdog.GRACE
            self.assertEqual(dog.tick(), [CIRCLE, BUSY])
        for ours in (linger, watchdog, lambda kodi: episode.spinner(kodi, False)):
            kodi = Kodi()
            with mock.patch.dict(sys.modules, {'xbmc': kodi, 'xbmcgui': kodi.gui}):
                sheet = self.quality_card(kodi, lambda: ours(kodi))
            self.assertNotIn(CIRCLE, kodi.up)
            self.assertNotIn('close', kodi.said)
            self.assertFalse(sheet.state['closed'])

    def test_the_watchdog_may_close_kodis_own_circle_while_play_starts(self):
        """iPhone 1403, run 53156561611: the watchdog closed busydialog after 2.5 s in the middle of up(), and Play on a film's page started nothing."""
        import busy_hold
        import busy_watchdog
        for moment in range(1, b.ROUNDS + 1):
            for noted in (True, False):
                kodi = Kodi()
                home, plain, now = kodi.gui.Window(10000), kodi.turn, [0.0]
                kodi.props[b.LOWERED_BUSY] = '1'      # from an older film: must not count
                close = (lambda name: busy_hold.close_circle(kodi, home, name)) if noted else (lambda name: kodi.up.discard(name))
                dog = busy_watchdog.Watchdog(lambda name: name == BUSY and name in kodi.up, lambda: False, close, clock=lambda: now[0])
                dog.tick()

                def turn():
                    if kodi.passes + 1 == moment:
                        now[0] = busy_watchdog.GRACE
                        self.assertEqual(dog.tick(), [BUSY])
                    plain()
                kodi.turn = turn
                with self.subTest(moment=moment, noted=noted):
                    if noted:
                        page(kodi).doModal()
                        self.assertEqual(kodi.said, ['open', 'page'])
                    else:      # gone without our note: a person's Back
                        with self.assertRaises(SystemExit):
                            page(kodi).doModal()
                        self.assertNotIn('open', kodi.said)

    def test_both_files_mean_the_same_notes(self):
        import busy_hold
        self.assertEqual((b.LOWERED, b.LOWERED_BUSY), (busy_hold.LOWERED, busy_hold.LOWERED_BUSY))

    def test_back_right_after_ours_reaches_the_card_itself(self):
        import busy_hold
        kodi = Kodi()
        home = kodi.gui.Window(10000)
        sheet = self.quality_card(kodi, lambda: busy_hold.sheet_holds(home, lambda name: busy_hold.close_circle(kodi, home, name)))
        sheet.window.onAction(types.SimpleNamespace(getId=lambda: 92))      # the circle is gone, so Kodi gives the key to the card
        self.assertTrue(sheet.state['closed'])

    def test_a_person_who_presses_back_there_ends_the_card_for_good(self):
        import busy_hold
        kodi = Kodi()
        home = kodi.gui.Window(10000)

        def back_then_ours():
            kodi.up.discard(CIRCLE)
            busy_hold.sheet_holds(home, lambda name: busy_hold.close_circle(kodi, home, name))      # ours comes after it and takes nothing away
        sheet = self.quality_card(kodi, back_then_ours)
        self.assertIn('close', kodi.said)
        self.assertTrue(sheet.state['closed'])      # = Cancel; stay_up leaves it alone

    def test_an_older_note_does_not_hide_a_back(self):
        import busy_hold
        kodi = Kodi(up=(BUSY, CIRCLE))
        home = kodi.gui.Window(10000)
        busy_hold.close_circle(kodi, home, CIRCLE)
        kodi.do()
        self.assertTrue(home.getProperty(b.LOWERED))
        sheet = self.quality_card(kodi, lambda: kodi.up.discard(CIRCLE))
        self.assertTrue(sheet.state['closed'])

    def test_kodi_that_does_not_answer_is_not_waited_for_with_python_locked(self):
        kodi = Kodi(answers=False)
        with self.assertRaises(SystemExit):
            page(kodi, limit=2.0).doModal()
        self.assertNotIn('open', kodi.said)
        self.assertLess(kodi.now, 2.1)

    def test_installed_again_in_a_kept_interpreter(self):
        kodi = Kodi()
        b.install(kodi, kodi.gui)
        once = kodi.gui.WindowXMLDialog
        b.install(kodi, kodi.gui)
        self.assertIs(kodi.gui.WindowXMLDialog, once)

    def test_the_stream_or_download_sheet_goes_through_it(self):
        for back, answer in ((None, 'open'), (1, None)):
            kodi = Kodi(back=back)
            b.install(kodi, kodi.gui)
            try:
                watch_get.choose({'title': 't', 'labels': ['Download', 'Stream']}, kodi.gui, path='x')
            except SystemExit:
                self.assertIsNone(answer)
            self.assertEqual('open' in kodi.said, answer == 'open')

    def tapped(self, after, control, touch=True, action=None):
        """The real Stream or Download card of a run that began `after` seconds ago, with one tap (or a key of Back). -> what it answered, None while it is still open."""
        kodi, answers = Kodi(), []
        with mock.patch.object(b, 'TOUCH', touch):
            b.install(kodi, kodi.gui)
            b._now['since'] = time.monotonic() - after
            base = kodi.gui.WindowXMLDialog.__mro__[1]
            plain = base.doModal

            def modal(window):
                plain(window)
                if action:
                    window.onAction(types.SimpleNamespace(getId=lambda: action))
                else:
                    window.onClick(control)
                answers.append(window.answer if 'close' in kodi.said else None)
            base.doModal = modal
            watch_get.choose({'title': 't', 'labels': ['Download', 'Stream']}, kodi.gui, path='x')
        return answers[0]

    def test_the_second_of_two_taps_on_play_does_nothing_to_the_card(self):      # Android run 53163454669: 1.24 s after the first it hit the button around the card
        for control in (watch_get.OUTSIDE, watch_get.CANCEL, watch_get.DOWNLOAD):
            self.assertIsNone(self.tapped(.9, control), control)
            self.assertIsNone(self.tapped(b.TWICE - .2, control), control)
        self.assertEqual(self.tapped(b.TWICE + .1, watch_get.OUTSIDE), -1)
        self.assertEqual(self.tapped(b.TWICE + .1, watch_get.DOWNLOAD), 0)
        for key in watch_get.BACK_KEYS:      # Back is no tap
            self.assertEqual(self.tapped(.1, None, action=key), -1)
        self.assertEqual(self.tapped(.1, watch_get.OUTSIDE, touch=False), -1)      # a PC as before

    def test_each_run_counts_from_its_own_start(self):
        kodi = Kodi()
        with mock.patch.object(b, 'TOUCH', True):
            b._now.pop('since', None)
            self.assertFalse(b.second_tap())
            b.install(kodi, kodi.gui)
            self.assertTrue(b.second_tap())
            b._now['since'] -= b.TWICE
            self.assertFalse(b.second_tap())
            b.install(kodi, kodi.gui)
            self.assertTrue(b.second_tap())

    def test_a_young_circle_on_a_phone_hears_no_tap(self):
        import xml.etree.ElementTree as ET
        import busy_hold
        import pages
        self.assertEqual(busy_hold.TWICE, b.TWICE)
        plain = pages.busy_dialog('x', 'p_pill')
        root, before = ET.fromstring(pages.young_circle(plain)), ET.fromstring(plain)
        old = '!String.IsEmpty(Window(home).Property(%s))' % busy_hold.NEW
        tap = [one for one in root.iter('control') if one.get('id') == '9851'][0].findall('onclick')
        self.assertEqual([(one.get('condition'), one.text) for one in tap], [(old[1:], 'Dialog.Close(%s,true)' % name) for name in busy_hold.NAMES])
        self.assertEqual([one.text for one in root.findall('onload')], ['CancelAlarm(KodiIOS.CircleNew,true)', 'SetProperty(KodiIOS.CircleNew,1,home)',
                                                                       'AlarmClock(KodiIOS.CircleNew,ClearProperty(KodiIOS.CircleNew,home),00:02,silent)'])
        self.assertFalse([one for one in root.iter('onload') if one.get('condition')])      # every circle starts its own two seconds
        for one in root.findall('onload'):
            root.remove(one)
        for one in tap:
            del one.attrib['condition']
        self.assertEqual(ET.tostring(root), ET.tostring(before))      # nothing else, Cancel and Back included
        self.assertRaisesRegex(ValueError, 'in another way', pages.young_circle, plain.replace('<onclick>Dialog.Close(busydialog,true)</onclick>', ''))
        text = (ROOT / 'migration/bundled-bootstrap/pages/pages.py').read_text(encoding='utf-8')
        self.assertEqual(text.count("young_circle(trailer_back(busy_dialog(p.MARKER,'p_pill'),p))"), 1)
        self.assertIn("'1080i/'+BUSY:busy_dialog('Kodi-iOS player controls: busy pill','font_main_bold')", text)      # Windows' page

    def test_every_play_step_kodi_waits_for_has_it_before_its_first_card(self):
        watch = ROOT / 'migration/import-overlays/plugin.video.kodi.ios.watch'
        dialog, entry = (watch / 'resources/lib/ios_watch_dialog.py').read_text(encoding='utf-8'), (watch / 'default.py').read_text(encoding='utf-8')
        line = 'back_shield.install(xbmc,xbmcgui)'
        door = dialog[dialog.index('def fast_copy('):dialog.index('def episode_tap(')]
        self.assertLess(door.index(line), door.index('_fast_local('))
        self.assertEqual(dialog.count(line), 1)      # a second Monitor in the run would not know of a Back before it
        for start, call, first in (("if params.get('action')=='own_play'", line, 'own_play.main(argv)'), ("if params.get('action')=='library_play'", '_shield()', 'play_downloaded(handle,params)'),
                                   ("if params.get('action')=='engine_status'", '_shield()', 'card_dialog'), ('except (ValueError,RuntimeError):', '_shield()', 'card_dialog')):
            part = entry[entry.index(start):]
            self.assertLess(part.index(call), part.index(first), start)
        self.assertIn(line, entry[entry.index('def _shield('):entry.index('def run(')])


if __name__ == '__main__':
    unittest.main()
