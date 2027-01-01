"""The look at the subtitle menu (ios_subtitle_look.py), with a stand-in for the Mac and for Kodi."""
import contextlib, io, sys, tempfile, types, unittest
from pathlib import Path
from unittest import mock

import ios_subtitle_look as menu
import shared_files
from test_ios_keyboard_look import bmp
look = menu.look
OVER = 'x info <general>: Kodi iOS diagnostic {"build":"1408","component":"ui","elapsed_s":%s,"event":"close","frameworks":{"airplay":{"sha256":"8e"}},"page":"tracks","schema":1}\n'


class Subtitles(unittest.TestCase):
    def go(self, opens=True, drawn=True, takes=True, short=False, keeps=True):
        """opens: the button brings the menu; drawn: it is seen; takes: Kodi does what was chosen; short: the script ends at once; keeps: the choice is still there when the film ran on."""
        clock, state, pictures = [0.0], {'film': None, 'on': False, 'controls': False, 'menu': None, 'focus': None, 'log': ''}, {}
        def builtins(*commands):
            for command in commands:
                if command.startswith('PlayMedia('):
                    state['film'] = clock[0]
                elif command == 'ActivateWindow(videoosd)':
                    state['controls'] = True
                elif command == 'Dialog.Close(videoosd,true)':
                    state['controls'] = False
                elif command.startswith('SetFocus('):
                    state['focus'] = command
                elif command == 'Action(Select)' and state['menu'] is not None:
                    if takes:
                        state['on'] = state['focus'] == 'SetFocus(9312,1,absolute)'
                    state['log'] += OVER % (.17 if short else round(clock[0] - state['menu'], 3))
                    state['menu'] = None
                elif command == 'Action(Select)' and state['controls'] and state['focus'] == 'SetFocus(7123)' and opens:
                    state['menu'] = clock[0]
        def rpc(method, params=None):
            if method == 'XBMC.GetInfoBooleans':
                facts = {'Window.IsActive(videoosd)': state['controls'], 'Control.IsVisible(7123)': state['controls'], 'Window.IsActive(IOSTrackMenu.xml)': state['menu'] is not None}
                return {one: facts[one] for one in params['booleans']}
            if method == 'XBMC.GetInfoLabels':
                return dict(zip(params['labels'], ('Off', 'English', '', '')))
            if method == 'Player.GetActivePlayers':
                return [] if state['film'] is None else [{'playerid': 1, 'type': 'video'}]
            if method == 'Player.GetProperties' and params['properties'] == ['time']:
                return {'time': {'hours': 0, 'minutes': 0, 'seconds': 3, 'milliseconds': 0}}
            if method == 'Player.GetProperties':
                return {'subtitleenabled': state['on'], 'currentsubtitle': {'index': 0, 'language': 'eng'} if state['on'] else {}, 'subtitles': [{'index': 0, 'language': 'eng'}]}
            if method == 'Player.SetSubtitle':
                state['on'] = True
            if method == 'Player.PlayPause' and params['play'] and not keeps:
                state['on'] = True
            if method == 'Player.Stop':
                state['film'] = None
        def picture(name):
            pictures[name] = bmp(20, 40, {(x, y) for x in range(20) for y in range(20, 40)} if state['menu'] is not None and drawn else ())
            return 99
        time = types.SimpleNamespace(monotonic=lambda: clock[0], sleep=lambda seconds: clock.__setitem__(0, clock[0] + seconds))
        result, steps = {'wrong': []}, []
        with mock.patch.object(look, 'rpc', rpc), mock.patch.object(look, 'builtins', builtins), mock.patch.object(look, 'time', time), mock.patch.object(menu, 'time', time):
            menu.tour(lambda: state['log'], picture, pictures.get, result, steps.append)
        self.assertIsNone(state['film'])      # stopped, whatever happened
        return result, list(pictures)

    def test_off_and_english_again_over_the_controls(self):
        result, pictures = self.go()
        self.assertEqual(result['wrong'], [])
        self.assertEqual(pictures, ['before', 'off-controls', 'off-menu', 'off-film', 'english-controls', 'english-menu', 'english-film', 'home-after'])
        self.assertEqual(result['menu']['off: the rows'], ['Off', 'English'])
        self.assertEqual(result['menu']['off: the menu is so much unlike the controls'], .5)
        self.assertEqual(len(result['menu']["seconds the menu's script ran"]), 2)

    def test_what_was_green_before_is_wrong_now(self):
        """Run 53180929380: no menu, and its picture was the one of the controls."""
        result, pictures = self.go(opens=False)
        self.assertIn('not so: off: the menu opens', result['wrong'])
        self.assertIn('off: the picture of the menu is the picture of the controls', result['wrong'])
        self.assertIn("the menu's script ran to its end 0 times, 2 are expected", result['wrong'])
        self.assertNotIn('english-controls', pictures)

    def test_a_menu_that_is_not_drawn_is_wrong(self):
        self.assertEqual(self.go(drawn=False)[0]['wrong'], [name + ': the picture of the menu is the picture of the controls' for name in ('off', 'english')])

    def test_a_script_that_is_over_at_once_is_wrong(self):
        self.assertEqual(self.go(short=True)[0]['wrong'], ["the menu's script was over after 0.17 s"] * 2)

    def test_a_choice_that_kodi_does_not_take_or_keep_is_wrong(self):
        self.assertIn('not so: off: Kodi took the choice', self.go(takes=False)[0]['wrong'])
        self.assertIn('not so: off: the choice stays', self.go(keeps=False)[0]['wrong'])

    def test_the_numbers_and_names_are_the_app_s(self):
        lib = shared_files.LIB
        self.assertRegex((lib / 'player_osd.py').read_text(encoding='utf-8'), r"\(%d,'closed-captioning\.png',TRACKS%%'subtitles'" % menu.BUTTON)
        text = (shared_files.BOOT / 'tracks.py').read_text(encoding='utf-8')
        self.assertIn('SUBS_LIST, T_MINUS_S, T_PLUS_S, SYNC = %d,' % menu.ROWS, text)
        self.assertIn("Menu('%s'" % menu.MENU, text)
        sys.path.insert(0, str(lib))
        try:
            import track_menu
            rows = track_menu.subtitle_rows([{'index': 0, 'language': 'eng', 'name': ''}], 0, True)
        finally:
            sys.path.remove(str(lib))
        self.assertEqual((rows[menu.OFF]['index'], rows[menu.ENGLISH]['index'], rows[menu.ENGLISH]['on'], len(rows)), (None, 0, True, 2))

    def test_the_subtitle_s_name_says_english(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp) / 'addons' / look.COMMANDS
            folder.mkdir(parents=True)
            (folder / 'test-film.srt').write_text('x')
            menu.english(Path(temp))
            self.assertEqual([path.name for path in folder.iterdir()], ['test-film.en.srt'])

    def test_it_never_ends_red(self):
        with tempfile.TemporaryDirectory() as temp, contextlib.redirect_stdout(io.StringIO()), mock.patch.dict(look.os.environ, {'GITHUB_STEP_SUMMARY': ''}), mock.patch.multiple(look, tour=None, add_helper=look.add_helper, LOOKS=look.LOOKS):
            self.assertIn('stopped', menu.main('a.ipa', 'iphone', Path(temp) / 'look'))


if __name__ == '__main__':
    unittest.main()
