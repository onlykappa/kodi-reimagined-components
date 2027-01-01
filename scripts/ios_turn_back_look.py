"""Does Home stand upright after a film? (the Advisor, 2027-01-01), in Apple's simulator, with a package that is already built.

    python3 scripts/ios_turn_back_look.py <the .ipa> iphone <folder for the pictures> [older]

Sir's iPhone, 1409 (log 32bb906a): Home had been opened again while the set-up of a start still ran (Settings and back). When a film was closed after that, Kodi read Home's file once more, half a second
before the phone stood upright, took the sideways one and kept it: a squashed page.

Here the app is set up, ended and started again. While that start's set-up runs (our own property says so) Settings is opened and left. Then the packed film plays sideways, and the film's own button
with the arrow closes it. Kodi's log tells the rest: whether Home's file was read while the screen was sideways, and with a tap on Home which layout it has.

With `older` the package is one that has the fault, and the look is wrong when it does NOT show: a look that cannot see the fault proves nothing.
Like ios_simulator.py it always ends with 0. What happened stands in result.json under `turn back`."""
import json
from pathlib import Path
import re
import sys
import threading
import time

import ios_keyboard_look as keyboard
import ios_play_look as play
import ios_public_update_look as again
import ios_simulator as look

LOCK = 'Window(Home).Property(KodiIOS.Activating)'
OVER = 'startup timeline: '
SETTINGS, HOME = 10004, 10000
BACK = 7101                                     # player_osd.py: the button with the arrow
QUIET = (.35, .09)                              # a place at the top of Home where nothing opens
TRIES = 3
ROTATED = re.compile(r'Screen rotated: (\d+) x (\d+)')
READ = re.compile(r'Loading skin file: (?:.*[/\\])?Home\.xml,')
TAPPED = re.compile(r'Click at .* in (?:.*[/\\])?Home\.xml \((\d+) x (\d+) layout\)')


def label(name):
    return look.rpc('XBMC.GetInfoLabels', {'labels': [name]})[name]


def soon(seconds, true):
    """look.within looks every two seconds; a set-up can be over in four."""
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        try:
            if true():
                return True
        except (OSError, RuntimeError):
            pass
        time.sleep(.1)
    return False


def story(text):
    """What Kodi's log says from the film's start on: how the screen stood at each reading of Home's file, and how it stands at the end."""
    wide, read, turns = False, [], []
    for line in text.splitlines():
        turn = ROTATED.search(line)
        if turn:
            wide = int(turn[1]) > int(turn[2])
            turns.append('sideways' if wide else 'upright')
        elif READ.search(line):
            read.append('sideways' if wide else 'upright')
    tapped = TAPPED.findall(text)
    return {'turns': turns, "Home's file was read": read, 'a tap on Home found the layout': [int(one) for one in tapped[-1]] if tapped else None}


def judged(found, older):
    """What is wrong. Without a film that was sideways and a screen that is upright again nothing is known."""
    turns, size = found['turns'], found['a tap on Home found the layout']
    if 'sideways' not in turns or turns[-1] != 'upright':
        return ['not judged, the screen did not go sideways and back: %s' % turns]
    if size is None:
        return ['not judged, no tap on Home is in the log']
    late, squashed = 'sideways' in found["Home's file was read"], size[0] > size[1]
    if older:
        return [] if late and squashed else ['the older package does not show the fault here, so this look proves nothing: %s' % json.dumps(found)]
    return (["Home's file was read while the screen was sideways"] if late else []) + (['Home is the sideways page on an upright screen: %d x %d' % tuple(size)] if squashed else [])


class TurnBack:
    def __init__(self, made, out, work, words, picture, step, result, older):
        self.words, self.picture, self.step, self.older, self.wrong = words, picture, step, older, result['wrong']
        self.found = result.setdefault('turn back', {})
        self.app = again.Update(made, out, work, None, words, picture, step, result, None)
        self.taps = play.Taps('iphone', words, picture, out, work, step)

    def launch(self):
        look.start(self.app.made, self.app.out, None, self.step)

    def during_the_set_up(self):
        """A start, and Settings opened and left while its set-up runs. True when Home was there again before the set-up was over."""
        starting = threading.Thread(target=self.launch, daemon=True)      # on a busy Mac the command comes back late, the app is there before
        starting.start()
        try:
            if not soon(420, lambda: label(LOCK) == 'true' and play.window() == HOME):
                return False
            look.rpc('GUI.ActivateWindow', {'window': 'settings'})
            if not soon(20, lambda: play.window() == SETTINGS):
                return False
            look.rpc('GUI.ActivateWindow', {'window': 'home'})
            return soon(20, lambda: play.window() == HOME) and label(LOCK) == 'true'
        finally:
            starting.join(600)

    def start(self):
        for number in range(1, TRIES + 1):
            self.app.over('before-%d' % number)
            there = self.during_the_set_up()
            if not look.within(300, lambda: OVER in self.words() and label(LOCK) == ''):
                raise RuntimeError('start %d: its set-up was not over after 5 minutes' % number)
            self.found['starts until Home was opened again during the set-up'] = number if there else None
            self.step('start %d: Home opened again while the set-up ran: %s' % (number, 'yes' if there else 'no'))
            if there:
                return
        raise RuntimeError('the set-up was over before Home was opened again, %d times' % TRIES)

    def film(self):
        """Nothing may open Home from here on but the film's end: that would read its file again, upright."""
        time.sleep(10)
        before = len(self.words())
        try:
            look.builtins('PlayMedia(%s)' % look.FILM_IN_KODI)
            if not soon(60, lambda: look.video() is not None and look.film_at() > 0 and look.is_wide()):
                raise RuntimeError('the film does not play sideways')
            look.rpc('Player.PlayPause', {'playerid': look.video(), 'play': False})      # it is short, and the controls stay
            time.sleep(3)
            self.picture('film')
            look.builtins('ActivateWindow(videoosd)')
            time.sleep(3)
            look.builtins('SetFocus(%d)' % BACK, 'Action(Select)')
            if not soon(20, lambda: look.video() is None):
                raise RuntimeError('the button with the arrow does not close the film')
            if not soon(20, lambda: play.window() == HOME and not look.is_wide()):
                raise RuntimeError('after the film it is not Home on an upright screen')
            time.sleep(4)
            self.picture('home-after-the-film')
            keyboard.script(keyboard.MOUSE, *self.taps.spot(*QUIET))
            soon(10, lambda: TAPPED.search(self.words()[before:]))
        finally:
            self.found.update(story(self.words()[before:]))
        self.picture('home-after-the-tap')


def tour(device, out, work, older, data, picture, step, result, *_):
    words = lambda: ''.join(path.read_text(encoding='utf-8', errors='replace') for path in again.home(result['made']).rglob('kodi.log'))
    if not look.within(600, lambda: any(data.rglob('%s/startup-ready.json' % look.BOOT))):
        raise RuntimeError('the first set-up was not over after 10 minutes')
    play.leave_welcome(words)
    look.within(300, lambda: 'copies made or refreshed' in words())
    again.no_saver()
    again.save()
    look.say('open', '-a', Path(look.say('xcode-select', '-p')) / 'Applications/Simulator.app', '--args', '-CurrentDeviceUDID', result['made'])      # the mouse needs its window
    time.sleep(20)
    one = TurnBack(result['made'], out, work, words, picture, step, result, older)
    try:
        one.start()
        one.film()
        result['wrong'] += judged(one.found, older)
    except Exception as error:
        result['wrong'].append('not judged: %s: %s' % (type(error).__name__, error))
        picture('stopped')
    step(json.dumps(one.found, ensure_ascii=False))
    for path in sorted(Path(out).glob('kodi-*.log')):      # ios_simulator.keep reads only the last one
        asked = look.ASKED.search(path.read_text(encoding='utf-8', errors='replace'))
        if asked:
            result['wrong'].append('a real site was asked (%s): %s' % (path.name, asked[0]))


def main(ipa, device, out, which=''):
    out = Path(out).resolve()
    look.LOOKS = (30,)
    look.tour = lambda data, picture, step, result, *more: tour(device, out, out.parent / ('work-' + device), which == 'older', data, picture, step, result, *more)
    return look.main(ipa, device, out, 'pages')


if __name__ == '__main__':
    main(*sys.argv[1:5])
