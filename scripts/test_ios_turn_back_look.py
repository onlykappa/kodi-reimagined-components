"""The look at Home after a film (ios_turn_back_look.py), with a stand-in for the Mac and for Kodi: red for the fault, and red whenever it cannot know."""
import contextlib, tempfile, types, unittest
from pathlib import Path
from unittest import mock

import ios_turn_back_look as turn
look, play = turn.look, turn.play


class Kodi:
    """Reads Home's file again as Kodi does: at the next opening after the lock has changed (`careful`: the cure, it never does)."""
    def __init__(self, careful=False, quick=0, **odd):
        self.careful, self.quick, self.odd = careful, quick, odd
        self.now, self.log, self.window, self.playing, self.wide, self.lock, self.layout, self.read_with, self.starts, self.done, self.waits = 0.0, '', 10000, False, False, '', None, None, 0, 0.0, []
    def sleep(self, seconds):
        self.now += seconds
        for at, do in [one for one in self.waits if one[0] <= self.now]: self.waits.remove((at, do)); do()
    def say(self, text): self.log += '2027-01-01 15:00:00.000 T:1 info <general>: %s\n' % text
    def home(self):
        self.window = 10000
        if self.layout is None or not self.careful and self.read_with != self.lock:
            self.say('Loading skin file: Home.xml, load type: KEEP_IN_MEMORY'); self.layout = (2340, 1080) if self.wide else (1080, 2090)
        self.read_with = self.lock
    def over(self, name): self.log, self.layout, self.lock = '', None, ''
    def start(self, *_):
        self.starts += 1; self.home(); self.lock = 'true'; begun = self.now
        def end(): self.lock = ''; self.say('Kodi iOS startup timeline: 4.1 s set-up')
        self.waits.append((begun + (.04 if self.starts <= self.quick else 4), end))
    def turned(self, wide): self.wide = wide; self.say('Screen rotated: %s' % ('2622 x 1206' if wide else '1206 x 2622'))
    def builtins(self, *commands):
        for one in commands:
            if one.startswith('PlayMedia'):
                self.playing, self.window = True, 12005
                if not self.odd.get('upright film'): self.turned(True)
            if one == 'Action(Select)' and not self.odd.get('no button'): self.playing = False; self.home(); self.turned(False)
    def rpc(self, method, params=None):
        self.sleep(.01)
        if method == 'XBMC.GetInfoLabels': return {name: self.lock if name == turn.LOCK else str((2622, 1206)[(name == 'System.ScreenHeight') == self.wide]) for name in params['labels']}
        if method == 'GUI.GetProperties': return {'currentwindow': {'id': self.window}}
        if method == 'GUI.ActivateWindow':
            if params['window'] == 'home': self.home()
            else: self.window = 10004
        if method == 'Player.GetActivePlayers': return [{'playerid': 1, 'type': 'video'}] if self.playing else []
        if method == 'Player.GetProperties': return {'time': {'hours': 0, 'minutes': 0, 'seconds': 3, 'milliseconds': 0}}
    def tap(self, *_):
        if not self.odd.get('tap misses'): self.say('Click at 300 x 150 in /a b/portrait/Home.xml (%d x %d layout): control 0 (not handled)' % self.layout)


class Look(unittest.TestCase):
    def go(self, kodi, older=False):
        pictures, result = [], {'wrong': [], 'made': 'x'}
        clock = types.SimpleNamespace(monotonic=lambda: kodi.now, sleep=kodi.sleep)
        straight = types.SimpleNamespace(Thread=lambda target, daemon: types.SimpleNamespace(start=target, join=lambda seconds: None))
        with tempfile.TemporaryDirectory() as out, contextlib.ExitStack() as stack:
            for one in (mock.patch.multiple(look, rpc=kodi.rpc, builtins=kodi.builtins, start=kodi.start, time=clock), mock.patch.object(turn, 'time', clock), mock.patch.object(turn, 'threading', straight),
                        mock.patch.object(turn.keyboard, 'script', kodi.tap), mock.patch.object(play.Taps, 'spot', lambda *a: (1, 2)), mock.patch.object(turn.again.Update, 'over', lambda one, name: kodi.over(name))):
                stack.enter_context(one)
            one = turn.TurnBack('x', out, out, lambda: kodi.log, pictures.append, lambda text: None, result, older)
            try: one.start(); one.film(); result['wrong'] += turn.judged(one.found, older)
            except Exception as error: result['wrong'].append('not judged: %s' % error)
        return result['wrong'], one.found, pictures

    def test_the_cure_is_green_and_the_fault_is_red(self):
        wrong, found, pictures = self.go(Kodi(careful=True)); self.assertEqual(wrong, [], found); self.assertEqual(found['a tap on Home found the layout'], [1080, 2090]); self.assertIn('home-after-the-film', pictures)
        wrong, found, _ = self.go(Kodi()); self.assertEqual(len(wrong), 2, found); self.assertEqual(found["Home's file was read"], ['sideways'])

    def test_the_older_package_must_show_the_fault(self):
        self.assertEqual(self.go(Kodi(), older=True)[0], []); self.assertRegex(self.go(Kodi(careful=True), older=True)[0][0], 'proves nothing')

    def test_a_set_up_that_was_too_quick_is_tried_again_and_then_not_judged(self):
        wrong, found, _ = self.go(Kodi(careful=True, quick=2)); self.assertEqual((wrong, found['starts until Home was opened again during the set-up']), ([], 3))
        self.assertRegex(self.go(Kodi(careful=True, quick=9))[0][0], 'not judged: the set-up was over')

    def test_what_it_cannot_know_is_never_green(self):
        for odd, word in (('upright film', 'does not play sideways'), ('no button', 'does not close'), ('tap misses', 'no tap on Home')):
            self.assertRegex(' '.join(self.go(Kodi(careful=True, **{odd: True}))[0]), 'not judged.*' + word, odd)

    def test_the_log_s_own_lines(self):
        text = '\n'.join(('a <general>: Screen rotated: 2622 x 1206', 'a <general>: Loading skin file: Home.xml, load type: KEEP_IN_MEMORY', 'a <general>: Loading skin file: /x/IOSHome.xml, load type: A', 'a <general>: Screen rotated: 1206 x 2622',
                          'a <general>: Click at 516 x 838 in Home.xml (2340 x 1080 layout): control 312 (handled)'))      # log 32bb906a
        self.assertEqual(turn.story(text), {'turns': ['sideways', 'upright'], "Home's file was read": ['sideways'], 'a tap on Home found the layout': [2340, 1080]})

    def test_the_button_is_the_one_in_the_film_s_controls(self):
        text = next(Path(turn.__file__).resolve().parents[1].joinpath('migration').rglob('player/player_osd.py')).read_text(encoding='utf-8')
        self.assertRegex(text, r"tap\(%d,[^\n]*PlayerControl\(Stop\)" % turn.BACK)


if __name__ == '__main__': unittest.main()
