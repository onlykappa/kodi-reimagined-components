"""The subtitle menu over a film, in Apple's simulator (the Advisor, 2027-01-01). Runs on a Mac with an Apple chip, never on a PC.

    python3 scripts/ios_subtitle_look.py <the .ipa> <iphone|ipad> <folder for the pictures>

No look had shown that menu: the one over the film waited until the controls were closed, Kodi runs no script meanwhile, and the menu's picture was the controls once more (run 53180929380).
Here our own test film plays with an English subtitle beside it. The controls open, their own button for subtitles is pressed with Kodi's "select" (no finger), and the menu must be on the screen and stay.
Off is chosen, then the same way English again. What counts is what Kodi says of the subtitle afterwards; the pictures are for the eye.

Wrong is: no menu, a menu that looks like the controls, a menu whose script was over within a second, a choice that Kodi did not take.

Like ios_simulator.py, whose start and end it uses, it always ends with 0. What happened stands in result.json under `menu`."""
import json
from pathlib import Path
import re
import sys
import time

import ios_simulator as look

CONTROLS, BUTTON = 'videoosd', 7123             # player_osd.py: the button with the speech bubble
MENU, ROWS = 'IOSTrackMenu.xml', 9312           # tracks.py: SUBS_LIST
OFF, ENGLISH = 0, 1                             # track_menu.subtitle_rows: Off first, then one row for each language
CLOSED = re.compile(r'"elapsed_s":([\d.]+),"event":"close".*"page":"tracks"')      # default.py's note when that script is over
SHORT = 1.0                                     # seconds; the script that found no film was over after 0.17 to 0.31
ALIKE = .02                                     # a menu changes far more of the picture


def true(condition):
    return look.rpc('XBMC.GetInfoBooleans', {'booleans': [condition]})[condition]


def differs(one, other):
    """How much of two pictures is different."""
    one, other = look.points(one), look.points(other)
    return sum(a != b for a, b in zip(one, other)) / len(one) if len(one) == len(other) else 1.0


def english(app):
    """The test film's subtitle says its language in its name, in this copy of the app only."""
    plain = next(app.rglob('%s/%s.srt' % (look.COMMANDS, look.FILM.stem)))
    plain.rename(plain.with_name(look.FILM.stem + '.en.srt'))


class Menu:
    def __init__(self, words, picture, small, found, wrong):
        """small(name): the picture of that name as a small BMP."""
        self.words, self.picture, self.small, self.found, self.wrong = words, picture, small, found, wrong

    def must(self, true_now, seconds, what):
        self.found[what] = look.within(seconds, true_now)
        if not self.found[what]:
            self.wrong.append('not so: ' + what)
            raise LookupError(what)

    def subtitle(self):
        said = look.rpc('Player.GetProperties', {'playerid': look.video(), 'properties': ['subtitleenabled', 'currentsubtitle', 'subtitles']})
        return bool(said['subtitleenabled']), (said.get('currentsubtitle') or {}).get('language', ''), len(said.get('subtitles') or [])

    def pause(self, still):
        look.rpc('Player.PlayPause', {'playerid': look.video(), 'play': not still})

    def film(self, name):
        """The film without anything over it. It runs for a moment first: a paused one does not draw a new choice."""
        look.builtins('Dialog.Close(%s,true)' % CONTROLS)
        self.pause(False)
        time.sleep(3)
        self.pause(True)
        time.sleep(2)
        self.picture(name)

    def choose(self, name, row, right):
        """The controls, their button, the menu, that row. right(subtitle): whether Kodi took it."""
        look.builtins('ActivateWindow(%s)' % CONTROLS)
        self.must(lambda: true('Window.IsActive(%s)' % CONTROLS) and true('Control.IsVisible(%d)' % BUTTON), 15, name + ': the controls are there with the button for subtitles')
        time.sleep(2)
        self.picture(name + '-controls')
        look.builtins('SetFocus(%d)' % BUTTON)
        time.sleep(1)
        look.builtins('Action(Select)')
        opened = lambda: true('Window.IsActive(%s)' % MENU)
        try:
            self.must(opened, 20, name + ': the menu opens')
            time.sleep(5)
            self.must(opened, 0, name + ': the menu stays')
        finally:
            self.picture(name + '-menu')      # also of what is there instead
            share = self.found[name + ': the menu is so much unlike the controls'] = round(differs(self.small(name + '-controls'), self.small(name + '-menu')), 3)
            if share < ALIKE:
                self.wrong.append(name + ': the picture of the menu is the picture of the controls')
        labels = ['Container(%d).ListItemAbsolute(%d).Label' % (ROWS, n) for n in range(4)]
        said = look.rpc('XBMC.GetInfoLabels', {'labels': labels})
        self.found[name + ': the rows'] = [said[one] for one in labels if said.get(one)]      # told, not judged
        look.builtins('SetFocus(%d,%d,absolute)' % (ROWS, row))
        time.sleep(1)
        look.builtins('Action(Select)')
        self.must(lambda: right(self.subtitle()), 15, name + ': Kodi took the choice')
        self.must(lambda: not opened(), 15, name + ': the menu closes after the choice')
        time.sleep(3)      # the note "Subtitles off"
        self.film(name + '-film')
        self.must(lambda: right(self.subtitle()), 0, name + ': the choice stays')

    def scripts(self):
        """How long the menu's script ran each time."""
        return [float(seconds) for seconds in CLOSED.findall(self.words())]


def tour(words, picture, small, result, step):
    found, wrong = result.setdefault('menu', {}), result['wrong']
    menu = Menu(words, picture, small, found, wrong)
    try:
        look.builtins(*look.TOP, 'PlayMedia(%s)' % look.FILM_IN_KODI)
        menu.must(lambda: look.video() is not None and look.film_at() > 0, 60, 'the film plays')
        time.sleep(3)
        look.rpc('Player.SetSubtitle', {'playerid': look.video(), 'subtitle': 'on', 'enable': True})
        menu.must(lambda: menu.subtitle()[0] and menu.subtitle()[2] > 0, 15, 'the film has its subtitle')
        menu.film('before')
        menu.choose('off', OFF, lambda now: not now[0])
        step('Off was chosen')
        menu.choose('english', ENGLISH, lambda now: now[0] and now[1].startswith('en'))
        step('English was chosen')
    except LookupError:
        pass
    except Exception as error:
        wrong.append('%s: %s' % (type(error).__name__, error))
        picture('stopped')
    try:
        if look.video() is not None:
            look.rpc('Player.Stop', {'playerid': look.video()})
        found['over after Stop'] = look.within(15, lambda: look.video() is None)
        if not found['over after Stop']:
            wrong.append('the film is not over after Stop')
        look.within(20, lambda: len(menu.scripts()) >= 2)
        found["seconds the menu's script ran"] = menu.scripts()
        wrong += ["the menu's script was over after %.2f s" % one for one in menu.scripts() if one < SHORT]
        if len(menu.scripts()) < 2:
            wrong.append("the menu's script ran to its end %d times, 2 are expected" % len(menu.scripts()))
        look.builtins(*look.TOP)
        time.sleep(4)
        picture('home-after')
    except Exception as error:
        wrong.append('the end: %s: %s' % (type(error).__name__, error))
    step(json.dumps(found, ensure_ascii=False))


def begin(data, picture, small, step, result):
    """Past the first set-up and the welcome page to Home."""
    words = lambda: ''.join(path.read_text(encoding='utf-8', errors='replace') for path in data.rglob('kodi.log'))
    if not look.within(600, lambda: any(data.rglob('%s/startup-ready.json' % look.BOOT))):
        raise RuntimeError('the first set-up was not over after 10 minutes')
    if look.within(90, lambda: not look.on_home()):
        time.sleep(3)
        look.rpc('Input.Back')
        look.within(20, look.on_home)
    look.within(300, lambda: 'copies made or refreshed' in words())
    look.rpc('Settings.SetSettingValue', {'setting': 'screensaver.mode', 'value': ''})
    tour(words, picture, small, result, step)


def main(ipa, device, out):
    out = Path(out).resolve()
    look.LOOKS = (30,)
    def small(name):
        made = out.parent / ('work-' + device) / 'menu.bmp'
        look.say('sips', '-s', 'format', 'bmp', '-Z', '590', out / ('%s-%s.png' % (device, name)), '--out', made)
        return made.read_bytes()
    helper = look.add_helper
    look.add_helper = lambda app: (helper(app), english(app))
    look.tour = lambda data, picture, step, result, *_: begin(data, picture, small, step, result)
    return look.main(ipa, device, out, 'pages')


if __name__ == '__main__':
    main(*sys.argv[1:4])
