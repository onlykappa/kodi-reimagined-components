"""A tablet turned while Favourites is open: the page steps aside, the pages for the other direction are loaded, and it opens again at its place (page_turn.py). The real turn loop, the real
page and the real helper in a made-up Kodi; no network."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import tempfile
import threading
import time
import types
import unittest
from contextlib import nullcontext
from pathlib import Path
from unittest import mock

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
import shared_files
sys.path[:0] = [str(shared_files.LIB), str(shared_files.LIB.parent.parent), str(ROOT / 'migration/android/bootstrap')]
import android_turn
import favourites_page as fp
import how_it_works_page as how
import page_cover
import page_turn
import tablet_turn

ROWS = [{'title': name, 'kind': 'movie', 'action': 'PlayMedia(x)', 'removable': False, 'thumb': '', 'remove': {}} for name in 'ABC']


class List:
    def __init__(self):
        self.at = 0

    def reset(self):
        pass

    def addItems(self, items):
        pass

    def selectItem(self, number):
        self.at = number

    def getSelectedPosition(self):
        return self.at


class Kodi:
    """One screen, one home window, pages that lie over each other."""
    def __init__(self, loop=android_turn):
        self.home, self.open, self.shown, self.did = {}, [], [], []
        self.side, self.film, self.ended, self.reloads, self.loop = False, False, threading.Event(), True, loop
        kodi = self

        class Window:
            def __init__(self, *_):
                self.props, self.ring, self.done = {}, 9702, threading.Event()
                kodi.shown.append((self, kodi.pages))

            def setProperty(self, key, value):
                self.props[key] = value

            def getProperty(self, key):
                return self.props.get(key, '')

            def setFocusId(self, number):
                self.ring = number

            def getFocusId(self):
                if not self.ring:
                    raise RuntimeError('nothing has the ring')
                return self.ring

            def doModal(self):
                kodi.open.append(self)
                self.onInit()
                self.done.wait(20)
                kodi.open.remove(self)
                if hasattr(self, 'busy'):
                    self.busy.join(20)                  # a click of this page that has not come back yet

            def getControl(self, number):
                return self.props.setdefault('list', kodi.list_box())

            def close(self):
                self.done.set()
        self.list_box = List
        self.pages = 'upright'
        home = types.SimpleNamespace(setProperty=self.home.__setitem__, getProperty=lambda key: self.home.get(key, ''), clearProperty=lambda key: self.home.pop(key, None))
        self.xbmcgui = types.SimpleNamespace(WindowXMLDialog=Window, Dialog=lambda: None, ListItem=lambda label: types.SimpleNamespace(setProperty=lambda *_: None), getCurrentWindowId=lambda: 10000, getCurrentWindowDialogId=lambda: 13000,
                                             Window={10000: home}.__getitem__)      # no page is ever opened by its number: it could close under it
        self.xbmc = types.SimpleNamespace(LOGINFO=1, log=lambda *_: None, sleep=lambda ms: None, Monitor=lambda: types.SimpleNamespace(waitForAbort=self.ended.wait),
                                          getLocalizedString=str, getInfoLabel=lambda name: (self.open[-1].props.get(page_turn.MARK, '') if self.open else '') if name == 'Window.Property(%s)' % page_turn.MARK else {'System.ScreenWidth': ('1200', '1920'), 'System.ScreenHeight': ('1920', '1200')}.get(name, ('', ''))[self.side],
                                          getCondVisibility=lambda what: self.film if what == 'Player.HasVideo' else bool(self.open) or self.film if 'Modal' in what else False,
                                          executebuiltin=self.builtin)

    def builtin(self, text, *_):
        self.did.append((text, len(self.open)))
        if text.startswith('ReimaginedTurn(') and 'free' not in text:
            self.coming = text[15:-1]
        if text == 'ReloadSkin()':
            self.pages = self.coming

    def until(self, test, seconds=5):
        end = time.time() + seconds
        while time.time() < end and not test():
            time.sleep(.005)
        return test()


class Evening(unittest.TestCase):
    def evening(self, what, turns=True, loop=android_turn, named=True, page=fp.run, ready='filter'):
        kodi = Kodi(loop)
        with tempfile.TemporaryDirectory() as skin:
            (Path(skin) / 'tablet').mkdir()
            (Path(skin) / 'tablet/Home.xml').write_text('<window/>')
            kodi.list = Path(skin) / 'addon.xml'
            kodi.list.write_text('<res folder="tablet" />' if named else '<res folder="1080i" />')
            quick = lambda seconds: kodi.ended.wait(seconds / 20)
            kodi.xbmc.Monitor = lambda: types.SimpleNamespace(waitForAbort=quick, abortRequested=kodi.ended.is_set)
            with mock.patch.dict(sys.modules, xbmc=kodi.xbmc, xbmcgui=kodi.xbmcgui, xbmcvfs=types.SimpleNamespace(translatePath=lambda path: path, listdir=lambda path: None, File=lambda path: open(_os.devnull))), mock.patch.object(page_cover, 'covering', nullcontext), \
                    mock.patch.object(tablet_turn, 'is_ipad', lambda: True), mock.patch.object(fp, 'read', lambda *_: (list(ROWS), 'list')):
                threads = [threading.Thread(target=page, daemon=True)]
                if turns:
                    threads.insert(0, threading.Thread(target=loop.run, args=(kodi.xbmc, skin, quick, lambda: True, lambda text: None, (2150, 3440)), daemon=True))
                for thread in threads:
                    thread.start()
                    kodi.until(lambda: kodi.home.get(page_turn.PAGES) or not turns, 1)
                try:
                    self.assertTrue(kodi.until(lambda: kodi.open and kodi.open[-1].props.get(ready)))
                    what(kodi)
                finally:
                    while kodi.open:
                        kodi.open[-1].turned = False
                        kodi.open[-1].close()
                        time.sleep(.01)
                    threads[-1].join(5)
                    kodi.ended.set()
                    for thread in threads:
                        thread.join(5)
        return kodi

    def again(self, kodi, pages, ready='filter'):
        return kodi.until(lambda: len(kodi.shown) == pages and kodi.open and kodi.open[-1] is kodi.shown[-1][0] and kodi.open[-1].props.get(ready))


class Turned(Evening):
    def test_the_page_comes_back_right_with_its_ring_and_its_filter(self):
        for loop in (android_turn, tablet_turn):
            def turn(kodi):
                page = kodi.open[-1]
                page.onClick(9021)
                page.ring, kodi.side = 9703, True
                self.assertTrue(self.again(kodi, 2))
                page, drawn = kodi.shown[-1]
                self.assertEqual((drawn, page.ring, page.filter), ('sideways', 9703, fp.fr.FILTERS[1][0]))
                kodi.side = False                                       # and back again
                self.assertTrue(self.again(kodi, 3))
                self.assertEqual((kodi.shown[-1][1], kodi.shown[-1][0].ring), ('upright', 9703))
            with self.subTest(loop=loop.__name__):
                kodi = self.evening(turn, loop=loop)
                self.assertEqual([pages for text, pages in kodi.did if text == 'ReloadSkin()'], [0, 0])       # never over an open page: Kodi would close it

    def test_edit_stays_on(self):
        def turn(kodi):
            kodi.open[-1].onClick(fp.EDIT)
            kodi.side = True
            self.assertTrue(self.again(kodi, 2))
            self.assertEqual(kodi.open[-1].props['editing'], 'true')
        self.evening(turn)

    def test_a_film_and_a_sheet_over_the_page_are_left_alone(self):
        def sheet(kodi):
            over = kodi.xbmcgui.WindowXMLDialog()
            kodi.shown.pop()
            kodi.open.append(over)
            kodi.side = True
            time.sleep(.3)
            self.assertEqual((len(kodi.shown), kodi.did), (1, [('ReimaginedTurn(free)', 0)]))
            kodi.open.remove(over)
            self.assertTrue(self.again(kodi, 2))                        # once the sheet is gone
        self.evening(sheet)

    def test_a_closed_page_stays_closed(self):
        def back(kodi):
            kodi.open[-1].close()
            self.assertTrue(kodi.until(lambda: not kodi.open))
            kodi.side = True
            self.assertTrue(kodi.until(lambda: ('ReloadSkin()', 0) in kodi.did))
            self.assertEqual(len(kodi.shown), 1)
        self.evening(back)

    def test_without_a_turn_loop_nothing_runs(self):
        """Windows, every phone, and a tablet without sideways pages."""
        def turn(kodi):
            kodi.side = True
            time.sleep(.3)
            self.assertEqual((len(kodi.shown), kodi.did, kodi.open[-1].turned), (1, [], False))
            self.assertIsNone(page_turn.watch(kodi.xbmc, kodi.xbmcgui, None, kodi.open[-1]))
        self.evening(turn, turns=False)

    def test_pages_that_never_come_bring_the_page_back_once(self):
        def turn(kodi):
            kodi.xbmc.executebuiltin = lambda *_: kodi.ended.wait(20)   # the loop hangs in Kodi
            kodi.side = True
            self.assertTrue(self.again(kodi, 2))
            time.sleep(.3)
            self.assertEqual(len(kodi.shown), 2)
        self.evening(turn)

    def test_an_ipad_s_first_minute_after_an_update(self):
        """The skin does not name the sideways folder yet (tablet_turn.named). Kodi lets nothing turn in that minute, so the page simply stays; should the screen stand sideways all the same,
        the page opens again as it was. Never the old skin: nothing is loaded. Once the folder is named, the same open page follows the turn."""
        def stays(kodi):
            time.sleep(.3)
            self.assertEqual((len(kodi.shown), kodi.did), (1, []))      # no ReimaginedTurn(free): the app stands upright
            kodi.list.write_text('<res folder="tablet" />')
            self.assertTrue(kodi.until(lambda: ('ReimaginedTurn(free)', 1) in kodi.did))
            kodi.open[-1].ring, kodi.side = 9703, True
            self.assertTrue(self.again(kodi, 2))
            self.assertEqual((kodi.shown[-1][1], kodi.shown[-1][0].ring), ('sideways', 9703))
        self.evening(stays, loop=tablet_turn, named=False)

        def sideways(kodi):
            kodi.open[-1].ring, kodi.side = 9703, True
            self.assertTrue(self.again(kodi, 2))
            time.sleep(.3)
            self.assertEqual((len(kodi.shown), kodi.did), (2, []))
            self.assertEqual((kodi.shown[-1][1], kodi.shown[-1][0].ring, kodi.home.get(page_turn.ASK)), ('upright', 9703, None))
        self.evening(sideways, loop=tablet_turn, named=False)

    def test_a_page_over_a_page(self):
        """How it works > Watching: both step aside, the upper one comes back with its switch and ring, and once it is closed the lower one stands there right as well."""
        def turn(kodi):
            below = kodi.open[-1]
            below.ring = how.ROW_BASE + 1
            opened = threading.Thread(target=below.onClick, args=(how.ROW_BASE + 1,), daemon=True)      # Kodi: doModal() of the lower page goes on only after this
            below.busy = opened
            opened.start()
            self.assertTrue(self.again(kodi, 2, 'steps'))
            kodi.open[-1].onClick(how.SWITCH_BASE + 1)
            kodi.open[-1].ring, kodi.side = how.SWITCH_BASE + 1, True
            self.assertTrue(self.again(kodi, 3, 'steps'))
            upper, drawn = kodi.shown[-1]
            kodi.until(lambda: upper.ring != 9702)          # set right after the page has drawn itself
            self.assertEqual((drawn, upper.ring, upper.variant), ('sideways', how.SWITCH_BASE + 1, how.hw.SWITCH[1][0]))
            self.assertEqual([pages for text, pages in kodi.did if text == 'ReloadSkin()'], [0])
            upper.close()
            self.assertTrue(self.again(kodi, 4, 'sec.1.name'))
            kodi.until(lambda: kodi.shown[-1][0].ring != 9702)
            self.assertEqual((kodi.shown[-1][1], kodi.shown[-1][0].ring), ('sideways', how.ROW_BASE + 1))
        self.evening(turn, page=how.run, ready='sec.1.name')

    def test_a_page_over_one_that_cannot_step_aside_stays(self):
        """The lower page would keep the other pages from being loaded, and this one would be gone for five seconds."""
        def reader(kodi):
            import text_reader
            other = kodi.xbmcgui.WindowXMLDialog()
            kodi.shown.pop()
            kodi.open[-1].close()
            self.assertTrue(kodi.until(lambda: not kodi.open))
            kodi.open.append(other)
            thread = threading.Thread(target=text_reader.show, args=('Title', 'Text'), kwargs={'path': 'x', 'xbmcgui': kodi.xbmcgui}, daemon=True)
            thread.start()
            self.assertTrue(self.again(kodi, 2, 'tr.title'))
            kodi.side = True
            time.sleep(.4)
            self.assertEqual((len(kodi.shown), kodi.open[-1].turned, kodi.did), (2, False, [('ReimaginedTurn(free)', 0)]))
            kodi.open[-1].close()
            thread.join(5)
            self.assertFalse(thread.is_alive())
            kodi.open.remove(other)
        with mock.patch('text_reader.windows', lambda *_: True):
            self.evening(reader)

    def test_only_the_page_on_top_steps_aside(self):
        """Seen in the small Kodi: Dialog.Close(all) takes a page away without its script hearing of it. It took the next page for itself and came back at the next turn."""
        def turn(kodi):
            lost = kodi.open.pop()                                      # gone from the screen, its doModal() goes on
            thread = threading.Thread(target=how.run, daemon=True)
            thread.start()
            self.assertTrue(self.again(kodi, 2, 'sec.1.name'))
            kodi.side = True
            self.assertTrue(self.again(kodi, 3, 'sec.1.name'))
            time.sleep(.3)
            self.assertEqual((len(kodi.shown), lost.turned), (3, False))
            kodi.open[-1].close()
            thread.join(5)
            kodi.open.append(lost)
        self.evening(turn)


class OtherPage(Evening):
    """Pages that are another page sideways: other rows, other numbers. The ring goes by what it is on."""
    NOW = 1794768300

    def setUp(self):
        import sports_leagues, sports_model, sports_upcoming
        self.up, self.lg, self.sm = sports_upcoming, sports_leagues, sports_model
        team = lambda name: {'name': name, 'short': name, 'code': name[:3].upper(), 'record': '', 'logo': ''}
        game = lambda n, league, hours: {'id': '%s-%d' % (league, n), 'league': league, 'league_name': league, 'sport': 'Football', 'state': 'upcoming', 'start': self.NOW + hours * 3600,
                                         'title': '', 'away': team('Away%d' % n), 'home': team('Home%d' % n), 'score': None}
        games = [game(n, 'NFL', 30 + n * .1) for n in range(5)] + [game(9, 'NBA', 30.05)]
        leagues = [{'code': code, 'name': code, 'sport': sport, 'live': 0, 'next': self.NOW + 9000} for code, sport in (('NFL', 'Football'), ('NBA', 'Basketball'), ('NHL', 'Hockey'))]
        self.provider = types.SimpleNamespace(upcoming_games=lambda: list(games), overview=lambda: {'updated': self.NOW}, refresh=lambda: None, leagues=lambda: list(leagues), off=lambda: [],
                                              all_leagues=lambda: [], has_answer=lambda: False)
        for patch in (mock.patch.object(self.up, 'DESK', False), mock.patch.object(self.up, '_CACHE', (games, self.NOW)), mock.patch.object(self.lg, '_CACHE', (leagues, self.NOW)),
                      mock.patch.object(self.sm, 'device_offset', lambda *_: 0), mock.patch('sports_fresh.start', lambda *_: None), mock.patch('sports_logos.crests', lambda *_: {}),
                      mock.patch('sports_logos.saved_crests', lambda *_: {}), mock.patch('sports_logos.cached_crest', lambda *_: ''), mock.patch('sports_logos.paths', lambda *_: {}),
                      mock.patch.object(self.lg, 'saved_logos', lambda *_: {}), mock.patch.object(self.lg, 'keep_order', lambda *_: None)):
            patch.start()
            self.addCleanup(patch.stop)

    def upcoming(self, what, args=()):
        return self.evening(what, page=lambda: self.up.run(args, provider=self.provider, clock=lambda: self.NOW), ready='state')

    def rest(self, kodi):
        page = kodi.open[-1]
        kodi.until(lambda: page.ring != 9702, 1)
        return page

    def ringed(self, page):
        base, step = (self.up.DESK_TAP, 2) if self.up.DESK else (self.up.page.ROW, 2)
        return page.rows[(page.ring - base) // step]

    def to(self, kodi, number, game):
        n = next(i for i, row in enumerate(kodi.open[-1].rows) if row['game'] and row['game']['id'] == game)
        kodi.open[-1].ring = self.up.DESK_TAP + 2 * n if self.up.DESK else self.up.page.ROW + 2 * n + int(kodi.open[-1].rows[n]['lines']) - 1
        kodi.side = not kodi.side
        self.assertTrue(self.again(kodi, number, 'state'))
        return self.rest(kodi)

    def test_upcoming_is_filled_for_the_side_it_is_held(self):
        def turn(kodi):
            self.assertFalse(any('vleague' in row for row in kodi.open[-1].rows))
            page = self.to(kodi, 2, 'NBA-9')
            self.assertTrue(self.up.DESK and any(row.get('vleague') == 'NFL' for row in page.rows))
            self.assertEqual(self.ringed(page)['game']['id'], 'NBA-9')
            page = self.to(kodi, 3, 'NFL-1')
            self.assertEqual((self.up.DESK, len(page.rows), self.ringed(page)['game']['id']), (False, 6, 'NFL-1'))
            page = self.to(kodi, 4, 'NFL-4')                            # sideways it stands behind "View all 5 games"
            self.assertEqual(self.ringed(page)['vleague'], 'NFL')
            kodi.side = False
            self.assertTrue(self.again(kodi, 5, 'state'))
            self.assertEqual(self.ringed(self.rest(kodi))['game']['id'], 'NFL-3')       # the first of those behind it
        self.upcoming(turn)

    def test_upcoming_keeps_its_league(self):
        def turn(kodi):
            page = self.to(kodi, 2, 'NFL-0')
            self.assertEqual((page.league, {row['game']['league'] for row in page.rows if row['game']}), ('NFL', {'NFL'}))
        self.upcoming(turn, ('NFL',))

    def test_one_league_s_day_opens_out_again(self):
        """"View all" sideways, turned upright: the plain list, the ring on the same game."""
        def turn(kodi):
            page = self.to(kodi, 2, 'NFL-0')
            n = next(i for i, row in enumerate(page.rows) if row.get('vleague'))
            page.onClick(self.up.DESK_TAP + 2 * n)
            self.assertEqual(len(page.rows), 5)
            page = self.to(kodi, 3, 'NFL-4')
            self.assertEqual((page.view, len(page.rows), self.ringed(page)['game']['id']), (None, 6, 'NFL-4'))
        self.upcoming(turn)

    def test_upcoming_as_it_was_when_the_pages_never_come(self):
        def turn(kodi):
            kodi.xbmc.executebuiltin = lambda *_: kodi.ended.wait(20)
            page = self.to(kodi, 2, 'NFL-1')
            self.assertEqual((self.up.DESK, self.ringed(page)['game']['id']), (False, 'NFL-1'))       # the upright page with the upright page's rows
        self.upcoming(turn)

    def test_leagues_by_league_not_by_number(self):
        import wide_page
        ids = lambda page: {row.get('code'): self.lg.page.ROW + n * len(self.lg.page.FORMS) + int(row['form']) for n, row in enumerate(page.rows) if row.get('code')}

        def turn(kodi):
            with mock.patch.object(wide_page, 'wide', lambda *_: kodi.pages == 'sideways'):
                before = ids(kodi.open[-1])
                kodi.open[-1].ring, kodi.side = before['NHL'], True
                self.assertTrue(self.again(kodi, 2, 'state'))
                page = self.rest(kodi)
                self.assertNotEqual(ids(page)['NHL'], before['NHL'])
                self.assertEqual(page.ring, ids(page)['NHL'])
                kodi.side = False
                self.assertTrue(self.again(kodi, 3, 'state'))
                self.assertEqual(self.rest(kodi).ring, before['NHL'])
        with mock.patch.object(wide_page, 'wide', lambda *_: False):           # this PC would say yes
            self.evening(turn, page=lambda: self.lg.run(provider=self.provider, clock=lambda: self.NOW), ready='state')

    def test_the_sports_page_is_filled_for_the_side_it_is_held(self):
        import sports
        import sports_provider
        drawn = []

        def first(page, *_):
            drawn.append(sports.DESK)
            page.last = {'state': 'ok'}
            page.setProperty('state', 'ok')
            return True

        def turn(kodi):
            kodi.open[-1].ring, kodi.side = sports.sp.LEAGUES, True
            self.assertTrue(self.again(kodi, 2, 'state'))
            self.assertEqual((drawn, self.rest(kodi).ring, kodi.shown[0][0].stop.is_set()), ([False, True], sports.sp.LEAGUES, True))
            kodi.side = False
            self.assertTrue(self.again(kodi, 3, 'state'))
            self.assertEqual(drawn, [False, True, False])
        with mock.patch.object(sports, 'DESK', False), mock.patch.object(sports, 'draw_first', first), mock.patch.object(sports, 'load', lambda *_, **__: {'state': 'error'}), \
                mock.patch.object(sports_provider, 'get', lambda: self.provider), mock.patch('sports_fresh.remembered', lambda *_: False), mock.patch('sports_warm.start', lambda *_, **__: None):
            self.evening(turn, page=sports.run, ready='state')

    def test_skin_settings_keep_their_row(self):
        """Sideways the large title is the list's first row, so every other row stands one further down."""
        import skin_settings_page as skin
        import wide_page
        entries = [{'kind': 'switch', 'label': name, 'value': '', 'selected': ''} for name in 'ABC']

        def turn(kodi):
            with mock.patch.object(wide_page, 'wide', lambda *_: kodi.pages == 'sideways'):
                kodi.open[-1].getControl(9310).at = 2
                kodi.side = True
                self.assertTrue(self.again(kodi, 2, 'title'))
                lst = kodi.open[-1].getControl(9310)
                self.assertTrue(kodi.until(lambda: lst.at == 3, 1))
                kodi.side = False
                self.assertTrue(self.again(kodi, 3, 'title'))
                lst = kodi.open[-1].getControl(9310)
                self.assertTrue(kodi.until(lambda: lst.at == 2, 1))
        with mock.patch.object(skin, 'entries_by_include', lambda *_: {}), mock.patch.object(skin.ss, 'visible_entries', lambda *_: list(entries)), mock.patch.object(wide_page, 'wide', lambda *_: False):
            self.evening(turn, page=lambda: skin.run(str(skin.ss.SECTIONS[0][0])), ready='title')

    def skin_list(self, what):
        import skin_settings_page as skin
        import wide_page
        entries = [{'kind': 'switch', 'label': name, 'value': '', 'selected': ''} for name in 'ABC']
        with mock.patch.object(skin, 'entries_by_include', lambda *_: {}), mock.patch.object(skin.ss, 'visible_entries', lambda *_: list(entries)), \
                mock.patch.object(skin.ss, 'click_actions', lambda *_: []), mock.patch.object(wide_page, 'wide', lambda *_: False):
            self.evening(what, page=lambda: skin.run(str(skin.ss.SECTIONS[0][0])), ready='title')

    def test_a_tap_that_fills_the_list_ends_before_the_page_steps_aside(self):
        """Its rows are freed once the page is closed: a list filled after that ends Kodi."""
        def turn(kodi):
            page, go, filled = kodi.open[-1], threading.Event(), []
            fill = page.fill
            page.fill = lambda keep=None: (filled.append(page.done.is_set()), fill(keep))
            kodi.xbmc.sleep = lambda ms: go.wait(5)
            tap = threading.Thread(target=page.onClick, args=(9310,), daemon=True)
            tap.start()
            kodi.side = True
            time.sleep(.3)
            self.assertFalse(page.done.is_set())
            go.set()
            self.assertTrue(self.again(kodi, 2, 'title'))
            tap.join(5)
            page.onClick(9310)                                          # one that comes too late does nothing
            self.assertEqual(filled, [False])
        self.skin_list(turn)

    def test_a_settings_category_keeps_its_row(self):
        import settings_category as category
        import wide_page
        rows = [{'type': 'title', 'label': 'Group'}] + [{'type': 'row', 'id': 'x.' + name, 'kind': 'switch'} for name in 'abc']

        def turn(kodi):
            with mock.patch.object(wide_page, 'wide', lambda *_: kodi.pages == 'sideways'):
                kodi.open[-1].getControl(category.LIST).at = 3
                for pages, side, at in ((2, True, 4), (3, False, 3)):
                    kodi.side = side
                    self.assertTrue(self.again(kodi, pages, 'title'))
                    lst = kodi.open[-1].getControl(category.LIST)
                    self.assertTrue(kodi.until(lambda: lst.at == at, 1), (side, lst.at))
        with mock.patch.object(wide_page, 'wide', lambda *_: False), mock.patch.object(category, 'rpc', lambda *_, **__: {}), mock.patch.object(category, 'build_items', lambda *_: list(range(5))), \
                mock.patch.object(category.cat, 'parse_groups', lambda *_: [('', [])]), mock.patch.object(category.cat, 'rows', lambda *_: list(rows)), \
                mock.patch.object(category.cat, 'category_title', lambda *_: 0), mock.patch.object(category.cat, 'setting_labels', lambda *_: {}), mock.patch.object(category, 'level_of', lambda *_: 'standard'), \
                mock.patch('win_dialogs.wrap', lambda dialog: dialog):
            self.evening(turn, page=lambda: category.run('player', 'videoplayer'), ready='title')

    def test_edit_sports_by_league(self):
        import sports_edit
        import sports_edit_page
        import sports_filter
        import wide_page
        leagues = [{'code': code, 'name': code, 'sport': sport, 'live': 0, 'next': None} for code, sport in (('NFL', 'Football'), ('NCAAF', 'Football'), ('NBA', 'Basketball'), ('NHL', 'Hockey'))]
        self.provider.all_leagues = lambda: list(leagues)

        def turn(kodi):
            with mock.patch.object(wide_page, 'wide', lambda *_: kodi.pages == 'sideways'):
                number = lambda: next(sports_edit_page.ROW0 + n for n, item in enumerate(kodi.open[-1].items) if item.get('code') == 'NBA')
                before = number()
                kodi.open[-1].ring, kodi.side = before, True
                self.assertTrue(self.again(kodi, 2, 'edit.help'))
                self.assertEqual(self.rest(kodi).ring, number())
                self.assertNotEqual(number(), before)
        with mock.patch('sports_provider.get', lambda: self.provider), mock.patch('sports_provider.saved_only', nullcontext), mock.patch.object(sports_filter, 'load', lambda *_: set()), \
                mock.patch.object(wide_page, 'wide', lambda *_: False), mock.patch('sports_logos.cached', lambda *_: ''):
            self.evening(turn, page=sports_edit.run, ready='edit.help')


if __name__ == '__main__':
    unittest.main()
