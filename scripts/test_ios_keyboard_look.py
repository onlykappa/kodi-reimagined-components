"""The short look at Apple's keyboard (ios_keyboard_look.py), with a stand-in for the Mac and for Kodi."""
import contextlib, io, json, struct, tempfile, unittest
from pathlib import Path
from unittest import mock

import ios_keyboard_look as keyboard
look = keyboard.look


def bmp(width, height, blue_at=(), masks=False, down=False):
    """A picture as sips writes it: 24 bits from the bottom up, or 32 bits that say where each colour lies."""
    deep = 4 if masks else 3
    line = (width * deep + 3) // 4 * 4
    rows = []
    for y in range(height):
        row = b''.join((b'\xff\x00\x7a\xff' if (x, y) in blue_at else b'\xff\x40\x40\x40') if masks else (b'\xff\x7a\x00' if (x, y) in blue_at else b'\x40\x40\x40') for x in range(width))
        rows.append(row.ljust(line, b'\0'))
    start = 70 if masks else 54
    head = b'BM' + struct.pack('<IHHI', 0, 0, 0, start) + struct.pack('<IiiHHIIiiII', 40, width, -height if down else height, 1, deep * 8, 3 if masks else 0, 0, 0, 0, 0, 0)
    if masks:
        head += struct.pack('<IIII', 0xff00, 0xff0000, 0xff000000, 0xff)
    return head + b''.join(rows if down else rows[::-1])


class Keyboard(unittest.TestCase):
    def test_the_blue_key_is_found_whichever_way_the_picture_is_written(self):
        key = {(x, y) for x in range(4, 8) for y in range(30, 34)}
        for way in ({}, {'masks': True}, {'down': True}, {'masks': True, 'down': True}):
            share, x, y = keyboard.blue(bmp(20, 40, key, **way))
            self.assertEqual((round(share, 3), x, y), (.02, .3, .8), way)
        self.assertIsNone(keyboard.blue(bmp(20, 40, {(1, 1)})))      # the blue word Search is no key

    def test_its_place_on_the_mac_upright_and_on_its_side(self):
        key = (.02, .288, .9136)      # the picture of run 53131910657
        self.assertEqual(keyboard.places(key, False, (100, 50, 410, 590), (90, 10, 430, 640))[0], (100 + 410 * .288, 50 + 590 * .9136))
        x, y = keyboard.places(key, True, (100, 50, 590, 410), (90, 10, 610, 460))[0]
        self.assertEqual((round(x), round(y)), (639, 342))      # low and right, where "done" lies on an iPad on its side
        self.assertEqual(len(keyboard.places(key, True, None, (90, 10, 610, 460))), 2)

    def press(self, closes):
        """closes: after how many of the Mac's tries the keyboard is gone."""
        done = []
        with tempfile.TemporaryDirectory() as temp:
            keys = keyboard.Keys(lambda name: None, temp, temp, lambda text: None)
            def script(text, *words):
                if text == keyboard.SCREEN:
                    return json.dumps({'screen': [0, 0, 100, 200], 'window': [0, 0, 100, 228]})
                done.append(text)
            with mock.patch.object(keyboard, 'script', script), mock.patch.object(look, 'say', lambda *a, **k: ''), mock.patch.object(keyboard.time, 'sleep', lambda s: None), \
                    mock.patch.object(keys, 'wait', lambda name, there, seconds=25: (.02, .5, .9) if there or len(done) < closes else None):
                return keys.press('upright', False), done

    def test_a_touch_that_closes_it_is_told_from_the_return_key(self):
        self.assertEqual(self.press(1), ('closed by touch 1 (mouse)', [keyboard.MOUSE]))
        how, done = self.press(5)
        self.assertIn('NOT by a touch', how)
        self.assertEqual(done[-1], keyboard.RETURN)
        self.assertRaisesRegex(RuntimeError, 'still open', self.press, 9)

    def run_all(self, hangs=True, closes=True, arrives=True):
        state = {'word': '', 'wide': False, 'turns': 0}
        def rpc(method, params=None):
            if method == 'Input.SendText':
                if params['done'] and hangs:
                    raise TimeoutError('timed out')
                state['word'] = params['text'] if arrives else ''
            return {'Skin.String(%s)' % keyboard.KEPT: state['word']}
        def turn(wide):
            state['wide'] = wide
            (data / 'kodi.log').write_text((data / 'kodi.log').read_text() + look.TURNED + ('sideways\n' if wide else 'upright\n'))
            return "Apple's menu"
        def search(picture, press):
            press()
            return {'wrong': []}
        def press(self, name, wide):
            if not closes:
                raise RuntimeError('still open')
            return 'closed by touch 1 (mouse)'
        with tempfile.TemporaryDirectory() as temp:
            data = Path(temp)
            (data / look.BOOT).mkdir()
            (data / look.BOOT / 'startup-ready.json').write_text('{}')
            (data / 'kodi.log').write_text('copies made or refreshed\nKodi iOS startup timeline: 36.3 s set-up\n')
            result = {'wrong': [], 'made': 'X'}
            stand = {'rpc': rpc, 'builtins': lambda *a: None, 'say': lambda *a, **k: temp, 'on_home': lambda: False, 'is_wide': lambda: state['wide'], 'search_sideways': search,
                     'within': lambda seconds, true: bool(true())}
            with contextlib.ExitStack() as all_:
                for name, value in stand.items():
                    all_.enter_context(mock.patch.object(look, name, value))
                for name, value in {'press': press, 'wait': lambda self, name, there, seconds=25: (.02, .5, .9)}.items():
                    all_.enter_context(mock.patch.object(keyboard.Keys, name, value))
                all_.enter_context(mock.patch.object(keyboard.time, 'sleep', lambda s: None))
                keyboard.tour(data, lambda name: 9, lambda text: None, result, turn, work=temp, out=temp)
        return result

    def test_upright_sideways_and_the_old_way_each_say_what_happened(self):
        result = self.run_all()
        one, two, three = result['keyboard'].values()
        self.assertEqual((one['touch'], one['the word arrived'], two['touch']), ('closed by touch 1 (mouse)', True, 'closed by touch 1 (mouse)'))
        self.assertIn('no answer', three['Input.SendText with done'])
        self.assertEqual(result['wrong'], [])      # the old way is only there to compare
        self.assertIn('36.3', result['first start'])

    def test_what_does_not_work_is_wrong_and_the_rest_is_still_tried(self):
        self.assertEqual(len(self.run_all(closes=False)['wrong']), 2)
        self.assertEqual(len(self.run_all(arrives=False)['wrong']), 1)
        self.assertIn('answered', self.run_all(hangs=False)['keyboard']['3 upright, done by the remote control']['Input.SendText with done'])

    def test_it_never_ends_red(self):
        with tempfile.TemporaryDirectory() as temp, contextlib.redirect_stdout(io.StringIO()), mock.patch.object(look, 'say', side_effect=RuntimeError('no Mac here')):
            with mock.patch.dict(look.os.environ, {'GITHUB_STEP_SUMMARY': ''}), mock.patch.object(look, 'tour'), mock.patch.object(look, 'LOOKS'):
                self.assertIn('stopped', keyboard.main(Path(temp) / 'none.ipa', Path(temp) / 'look'))


if __name__ == '__main__':
    unittest.main()
