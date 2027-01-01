"""The look at Play (ios_play_look.py), with a stand-in for the Mac and for Kodi."""
import contextlib, io, json, sys, tempfile, unittest, urllib.error, urllib.request
from pathlib import Path
from unittest import mock

import ios_play_look as play
import shared_files
from test_ios_keyboard_look import bmp
look = play.look


class Play(unittest.TestCase):
    def go(self, does='card', there=True, device='iphone', turn=None, film='front', held='one', hand='back', below=False, sideways=False):
        """does: what a tap brings (card, shield, nothing, circle); there: Play is where it was; film: a film from Favourites plays in front, behind that page as before 086b26eb, or not at all (none).
        held: menus one long press opens; hand: where Stop leads after a film added by hand (back, or below as before feb35386). below: another Favourites comes up under the one Back closed; sideways: Kodi did not find the page at once."""
        state, clock, pressed = {'window': 10000, 'page': 10000, 'favourites': False, 'cards': [], 'video': None, 'keys': False, 'menus': 0, 'own': None, 'plays own': False, 'below': None}, [0.0], []
        with tempfile.TemporaryDirectory() as temp:
            data = Path(temp)
            ready = data / 'userdata/addon_data' / look.BOOT
            ready.mkdir(parents=True)
            (ready / 'startup-ready.json').write_text('{}')
            log = data / 'kodi.log'
            log.write_text('copies made or refreshed\n')
            def press_poster():
                if state['own']:
                    return state.update(video=clock[0], favourites=False, **{'plays own': True})
                if does == 'card':
                    state.update(window=13002, cards=[name for name, _ in play.CARDS])
            def builtins(*commands):
                if 'favourites_page' in commands[-1]:
                    kept = json.loads((ready / 'imported-favourites.json').read_text(encoding='utf-8'))
                    self.assertEqual(kept['items'][0]['tmdb'], play.FAVOURITE['tmdb'])
                    state.update(window=13001, page=13001, favourites=True)
                elif commands == ('SetFocus(%d)' % play.POSTER, 'Action(Select)'):
                    state['keys'] = True
                    press_poster()
                elif commands == ('SetFocus(%d)' % play.CANCEL, 'Action(Select)') and state['menus']:
                    state['menus'] -= 1
                elif commands == ('SetFocus(%d)' % play.SECOND, 'Action(Select)') and state['menus']:
                    state['menus'] -= 1
                    state['window'] = play.FILM
                elif commands[-1] == 'Action(Select)':
                    self.assertEqual(commands[0], 'SetFocus(%d)' % dict(play.CARDS)[state['cards'].pop(0)])
                    if not state['cards']:
                        state['window'] = 13001
                        if film != 'none':
                            state.update(video=clock[0], favourites=film != 'front')
                else:
                    state['window'] = state['page'] = play.VIDEOS
            def infos(names):
                card = state['cards'][:1]
                facts = {'Window.IsActive(%s)' % play.FAVOURITES: state['favourites'], 'Control.IsVisible(%d)' % play.POSTER: state['favourites'], 'Control.HasFocus(%d)' % play.POSTER: state['favourites'],
                         'Window.IsActive(fullscreenvideo)': state['video'] is not None}
                facts.update({'Window.IsActive(%s)' % name: name in card for name, _ in play.CARDS})
                facts['Window.IsActive(%s)' % play.MENU] = state['menus'] > 0
                facts.update({'!' + name: not value for name, value in list(facts.items())})
                return {name: facts[name] for name in names}
            def by_poster(*commands):
                state['window'] = state['page'] = play.FILM
            def rpc(method, params=None):
                if method == 'Favourites.AddFavourite':
                    self.assertEqual((params['type'], params['path']), ('media', 'http://mac/film.mp4'))
                    state['own'] = params
                    return 'OK'
                if method == 'Input.Back' and state['menus']:
                    state['menus'] -= 1
                    return 'OK'
                if method == 'XBMC.GetInfoBooleans':
                    return infos(params['booleans'])
                if method == 'Player.Stop' and below and not state['plays own']:
                    state['below'] = 1
                if method == 'Player.Stop' and sideways:
                    with log.open('a') as handle:
                        handle.write('2027-01-01 12:00:00.450 T:1   error <general>: EXCEPTION: %s\n' % play.SIDEWAYS)
                if method == 'Player.Stop':
                    state.update(video=None, favourites=hand == 'back' or not state['plays own'])
                if method == 'Input.Back':
                    if state['window'] == 13001 and state['favourites']:
                        state.update(window=10000, page=10000, favourites=False)
                        if state['below']:
                            state['below'] = clock[0] + 2      # in two seconds
                    state['window'] = state['page']
                return {'currentwindow': {'id': state['window']}}
            def script(text, *spot):
                if text == play.keyboard.SCREEN:
                    return json.dumps({'screen': [100, 50, 200, 400], 'window': [90, 20, 220, 440]})
                pressed.append(spot)
                if text == play.HOLD:
                    self.assertTrue(state['favourites'])
                    state['menus'] = {'none': 0, 'one': 1, 'two': 2}[held]
                    with log.open('a') as handle:
                        handle.write('2027-01-01 12:00:00.450 T:1    info <general>: Loading skin file: a/IOSChoiceSheet.xml, load type: LOAD_ON_GUI_INIT\n' * state['menus'])
                    return None
                if state['favourites']:
                    return press_poster()
                with log.open('a') as handle:
                    if does == 'shield':
                        handle.write('2027-01-01 12:00:00.450 T:1    info <general>: Kodi iOS watch: no window opened, Back ended the script\n')
                    if does == 'card':
                        handle.write('2027-01-01 12:00:00.450 T:1    info <general>: Kodi iOS own_play: plugin entered\n')
                state['window'] = {'card': 13001, 'circle': play.CIRCLES[0]}.get(does, state['window'])
            def on_home():
                if (state['below'] or 1) > 1 and clock[0] >= state['below']:
                    state.update(window=13001, page=13001, favourites=True, below=None)
                return state['window'] == 10000 and len(pressed) > 1
            (data / 'page.bmp').write_bytes(bmp(20, 40))
            stand = {'rpc': rpc, 'builtins': builtins, 'by_poster': by_poster, 'say': lambda *a, **k: temp, 'on_home': on_home, 'within': lambda seconds, true: bool(true()),
                     'video': lambda: None if state['video'] is None else 1, 'film_at': lambda: clock[0] - state['video']}
            result = {'wrong': [], 'made': 'X'}
            with contextlib.ExitStack() as every:
                for name, value in stand.items():
                    every.enter_context(mock.patch.object(look, name, value))
                every.enter_context(mock.patch.object(play.keyboard, 'script', script))
                every.enter_context(mock.patch.dict(play.GIVEN, film='http://mac/film.mp4'))
                every.enter_context(mock.patch.object(play, 'play_at', lambda *a: .6 if there else None))
                every.enter_context(mock.patch.object(play, 'colour', lambda *a: (255, 255, 255) if there else (20, 20, 20)))
                every.enter_context(mock.patch.object(play.time, 'sleep', lambda s: clock.__setitem__(0, clock[0] + s)))
                every.enter_context(mock.patch.object(play.time, 'monotonic', lambda: clock[0]))
                left = every.enter_context(mock.patch.object(play, 'leave_welcome'))      # on its own below
                play.tour(device, data, data, data, lambda name: 9, lambda text: None, result, turn and (lambda wide: turn(log, wide)), None, bool(turn))
        left.assert_called_once()
        self.pressed_by_keys = state['keys']
        return result, pressed

    def test_a_film_and_an_episode_each_bring_a_window(self):
        result, pressed = self.go()
        self.assertEqual(result['wrong'], [])
        self.assertEqual([tap['tap'] for tap in result['taps']], ['film', 'episode', 'favourite-held', 'favourite-view-details', 'favourite', 'favourite-by-hand'])
        self.assertTrue(all(tap['Back leads to the page'] for tap in result['taps'][:2]))
        self.assertEqual((result['taps'][3]['cards'], result['taps'][4]['cards'], result['taps'][5]['cards']), ([name for name, _ in play.CARDS],) * 2 + ([],))
        self.assertEqual([[round(part) for part in spot] for spot in pressed[2:]], [[139, 222], [139, 222], [154, 290], [139, 222], [139, 222]])      # held, held, Play on the film's page, tapped, tapped
        self.assertTrue(all(tap['a window of ours'] for tap in result['taps'][:2] + result['taps'][3:5]))
        self.assertEqual([round(part) for part in pressed[0]], [154, 258])

    def test_an_ipad_with_sideways_pages_is_tapped_on_its_side(self):
        def turn(log, wide):
            with log.open('a') as handle:
                handle.write(look.TURNED + 'sideways\n')
            return 'hand'
        result, pressed = self.go(device='ipad', turn=turn)
        self.assertEqual((result['wrong'], result['turned by'], len(pressed), self.pressed_by_keys), ([], 'hand', 2, True))      # Favourites by Kodi's own select
        self.assertEqual([round(part) for part in pressed[0]], [120, 238])      # a tenth from the left, a little above the middle: Play on the sideways page
        self.assertRaisesRegex(RuntimeError, 'did not follow', self.go, device='ipad', turn=lambda log, wide: 'hand')
        self.assertEqual([round(part) for part in self.go(device='ipad')[1][0]], [139, 180])      # a package without them: upright

    def test_the_shield_a_miss_and_a_circle_are_told_apart(self):
        first = lambda does: self.go(does)[0]['wrong'][:2]
        self.assertTrue(all('Back ended the script' in text for text in first('shield')))
        self.assertTrue(all('may have missed' in text for text in first('nothing')))
        self.assertTrue(all('no window of ours' in text for text in first('circle')))
        result, pressed = self.go(there=False)
        self.assertEqual((len(pressed), len(result['wrong'])), (5, 2))      # Play is pressed on neither page of a film

    def test_a_film_behind_favourites_and_one_that_never_plays_are_red(self):
        behind, never = self.go(film='behind')[0], self.go(film='none')[0]
        self.assertEqual(behind['wrong'], [name + ': not so: the film is in front' for name in ('favourite-view-details', 'favourite')])
        self.assertEqual(never['wrong'], [name + ': RuntimeError: no film plays' for name in ('favourite-view-details', 'favourite')])
        self.assertEqual(never['taps'][3]['cards'], [name for name, _ in play.CARDS])      # what came before is kept

    def test_two_menus_for_one_long_press_and_none_are_red(self):
        self.assertEqual(self.go(held='two')[0]['wrong'][:2], ['favourite-held: not so: one menu, not two', 'favourite-held: not so: one Cancel leads to Favourites'])
        self.assertIn('favourite-held: not so: a menu opens', self.go(held='none')[0]['wrong'])

    def test_a_film_added_by_hand_that_leads_below_favourites_is_red(self):
        self.assertIn('favourite-by-hand: not so: Stop leads to Favourites', self.go(hand='below')[0]['wrong'])

    def test_the_film_added_by_hand_is_one_the_page_shows_first(self):
        sys.path.insert(0, str(shared_files.LIB))
        import favourites_rows
        rows = favourites_rows.merged(favourites_rows.entries([dict(play.BY_HAND, path='http://mac/film.mp4')]), [favourites_rows.imported_entry(play.FAVOURITE)])
        self.assertEqual((rows[0]['action'], len(rows)), ('PlayMedia("http://mac/film.mp4")', 2))

    def test_the_stand_in_finds_this_one_film_and_it_is_given_out_in_parts(self):
        address = play.give_film()
        text = look.SEARCHES['hosted_sources.py'] + play.FOUND % (play.FAVOURITE['tmdb'], address)
        line, place = mock.Mock(), {'time': mock.Mock(monotonic=mock.Mock(side_effect=[0, 9, 0, 9]))}
        with mock.patch.dict(sys.modules, {'own_pipeline': mock.Mock(line=line)}):
            exec(text, place)
            self.assertIsNone(place['_scan']({'tmdb': '603'}, None, None))
            found = place['_scan']({'tmdb': '10378'}, None, None, shelf=None)
        self.assertFalse([one for one in line.call_args_list if look.ASKED.search(one[0][1])])
        whole = look.FILM.read_bytes()
        for asked, status, part in (('bytes=0-0', 206, whole[:1]), ('bytes=10-', 206, whole[10:]), (None, 200, whole)):
            with urllib.request.urlopen(urllib.request.Request(found['url'], headers={'Range': asked} if asked else {}), timeout=10) as answer:
                self.assertEqual((answer.status, answer.read()), (status, part))
        with self.assertRaises(urllib.error.HTTPError) as refused:
            urllib.request.urlopen(urllib.request.Request(found['url'], headers={'Range': 'bytes=%d-' % len(whole)}), timeout=10)
        self.assertEqual(refused.exception.code, 416)
        refused.exception.close()

    def test_the_favourite_is_one_the_app_knows(self):
        sys.path.insert(0, str(shared_files.LIB))
        import favourites_import, favourites_rows
        with tempfile.TemporaryDirectory() as temp:
            place = Path(favourites_import.path(temp))
            self.assertEqual(place.relative_to(temp).as_posix(), 'addon_data/%s/imported-favourites.json' % look.BOOT)      # beside startup-ready.json (service.py)
            place.parent.mkdir(parents=True)
            place.write_text(json.dumps({'items': [play.FAVOURITE], 'sort': 'list'}))
            kept = favourites_import.load(temp)
        row = favourites_rows.merged([], [favourites_rows.imported_entry(one) for one in favourites_import.ordered(kept['items'])])[0]
        self.assertEqual((row['title'], row['kind']), ('Big Buck Bunny', 'movie'))
        self.assertIn('tmdb_id=10378', row['action'])

    def test_play_is_found_where_it_is(self):
        white = lambda *rows: lambda bmp, x, y: (255, 255, 255) if any(a <= y < b for a, b in rows) else (20, 20, 20)
        with mock.patch.object(play, 'colour', white((.3, .31), (.55, .6))):
            self.assertAlmostEqual(play.play_at(b'', .1, .52), .575, 2)
        with mock.patch.object(play, 'colour', white((.3, .31))):
            self.assertIsNone(play.play_at(b'', .1, .52))
        with mock.patch.object(play, 'colour', white((.2, .277), (.493, .545))):      # trial 53160500688: a cloud was the longer white
            self.assertAlmostEqual(play.play_at(b'', .12, .519), .519, 2)

    @unittest.skipUnless('def film_over' in (shared_files.BOOT / 'favourites_page.py').read_text(encoding='utf-8'), 'the app here is older than 086b26eb: its Favourites does not come back after a film')
    def test_favourites_tries_at_once_while_the_screen_is_sideways_in_this_copy_only(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp) / 'Kodi.app/AppData/AppHome/addons' / look.BOOT
            (home / '__pycache__').mkdir(parents=True)
            (home / 'addon.xml').write_text('<addon/>')
            made = home / '__pycache__/favourites_page.cpython-311.pyc'
            made.write_bytes(b'x')
            (home / 'favourites_page.py').write_text((shared_files.BOOT / 'favourites_page.py').read_text(encoding='utf-8'), encoding='utf-8')
            play.at_once(Path(temp))
            text = (home / 'favourites_page.py').read_text(encoding='utf-8')
            self.assertRaisesRegex(ValueError, 'in another way', play.at_once, Path(temp))
            self.assertFalse(made.exists())
        place = {'__file__': str(shared_files.BOOT / 'favourites_page.py'), '__name__': 'the_page'}
        exec(compile(text, 'favourites_page.py', 'exec'), place)
        for size, here, waits in (((2622, 1206), True, 1), ((1206, 2622), True, 4), ((2622, 1206), False, 4)):
            waited, gui = [], mock.Mock(getScreenWidth=lambda: size[0], getScreenHeight=lambda: size[1])
            monitor, kodi = mock.Mock(waitForAbort=lambda s: waited.append(s)), mock.Mock(getCondVisibility=lambda what: False)
            with mock.patch.dict(sys.modules, xbmcgui=gui):
                self.assertEqual(place['film_over'](kodi, monitor, lambda: here), here)
            self.assertEqual(len(waited), waits, (size, here))

    def test_a_favourites_left_open_below_is_red_and_the_next_step_starts_from_home(self):
        result = self.go(below=True)[0]
        self.assertIn('favourite: not so: Back leads to Home', result['wrong'])
        self.assertFalse([text for text in result['wrong'] if 'Home afterwards' in text or text.startswith('favourite-by-hand')])

    def test_it_tells_whether_the_screen_was_still_sideways(self):
        self.assertEqual([tap.get('the screen was still sideways') for tap in self.go(sideways=True)[0]['taps'][3:]], [True] * 3)
        self.assertEqual([tap.get('the screen was still sideways') for tap in self.go()[0]['taps'][3:]], [False] * 3)

    def test_the_menu_s_numbers_are_its_own(self):
        text = (shared_files.LIB / 'choice_sheet.py').read_text(encoding='utf-8')
        self.assertIn('ROW0, LINK, CANCEL, DIM = %d, 9830, %d,' % (play.SECOND - 1, play.CANCEL), text)
        self.assertIn("WINDOW = '%s'" % play.MENU, text)

    def test_a_colour_is_read_in_either_form(self):
        for way in ({}, {'masks': True}, {'down': True}):
            picture = bmp(20, 40, {(5, 30)}, **way)
            self.assertEqual((play.colour(picture, .26, .76), play.colour(picture, .5, .5)), ((0, 122, 255), (64, 64, 64)), way)

    def test_it_looks_for_the_shield_s_own_words(self):
        self.assertIn("'Kodi iOS watch: %s' + why" % play.ENDED, (shared_files.LIB / 'back_shield.py').read_text(encoding='utf-8'))

    def test_back_waits_for_the_welcome_page_itself(self):
        """The Getting ready screen is no Home either: a Back sent then is lost, the page stays up and the iPad rightly does not turn (run 53212817826)."""
        self.assertIn(play.WELCOME, next(shared_files.BOOT.glob('service.py')).read_text(encoding='utf-8'))
        for misses in (0, 1, 3):
            now, sent = [0.0], []
            shown = lambda: now[0] >= 30
            home = lambda: len([at for at in sent if at >= 30]) > misses      # before the page comes: Getting ready, not Home either
            def within(seconds, true):
                end = now[0] + seconds
                while not true():
                    if now[0] >= end:
                        return False
                    now[0] += 1
                return True
            with mock.patch.multiple(look, within=within, on_home=home, rpc=lambda *a: sent.append(now[0])), mock.patch.object(play.time, 'sleep', lambda s: now.__setitem__(0, now[0] + s)):
                if misses == 3:
                    self.assertRaisesRegex(RuntimeError, 'did not leave', play.leave_welcome, lambda: play.WELCOME if shown() else '')
                else:
                    play.leave_welcome(lambda: play.WELCOME if shown() else '')
            self.assertTrue(sent and min(sent) >= 30, sent)

    def test_it_never_ends_red(self):
        with tempfile.TemporaryDirectory() as temp, contextlib.redirect_stdout(io.StringIO()), mock.patch.dict(look.os.environ, {'GITHUB_STEP_SUMMARY': ''}), mock.patch.object(look, 'tour'), mock.patch.object(look, 'add_helper'), mock.patch.object(look, 'LOOKS'), mock.patch.object(look, 'SEARCHES', dict(look.SEARCHES)), mock.patch.object(play, 'give_film', lambda: 'http://x'):
            self.assertIn('stopped', play.main('a.ipa', 'ipad', Path(temp) / 'look'))


if __name__ == '__main__':
    unittest.main()
