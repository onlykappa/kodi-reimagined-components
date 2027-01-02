"""The Play pages of boards v1.7 custom-07 and custom-11: a file's marks, the list of every file, the next version, and the question when no file opened."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import os
import sys
import types
import unittest
import xml.etree.ElementTree as ET
from unittest import mock
import shared_files

sys.dont_write_bytecode = True
sys.path.insert(0, str(shared_files.LIB))
import own_pipeline
import play_backdrop
import source_marks
import stream_quality as sq


def row(letter, quality, gb, name='', **more):
    return dict({'provider': 'comet', 'torrent_hash': letter * 40, 'quality': quality, 'size': gb, 'seeders': 12, 'name': name or 'Film.2020.%s.WEB-DL.mkv' % quality, '_id': letter * 8}, **more)


class Xbmc(object):
    def sleep(self, ms): pass
    def log(self, *a): pass
    def executebuiltin(self, *a): pass
    def getCondVisibility(self, cond): return sq.ALL_SOURCES in cond


class Line(object):
    def __init__(self, label='', label2='', offscreen=False): self.label, self.label2, self.props = label, label2, {}
    def setProperties(self, values): self.props.update(values)


class Window(object):
    def __init__(self): self.props, self.items, self.at, self.focus = {}, [], 0, []
    def setProperty(self, key, value): self.props[key] = value
    def getControl(self, ident): return self
    def reset(self): self.items = []
    def addItems(self, items): self.items = list(items)
    def selectItem(self, at): self.at = at
    def getSelectedPosition(self): return self.at
    def setFocusId(self, ident): self.focus.append(ident)


class Marks(unittest.TestCase):
    def test_what_a_name_says(self):
        for name, mk, mi in (('Film.2020.2160p.BluRay.REMUX.DV.HDR10.TrueHD.Atmos-X.mkv', 'dv-hdr10', 'atmos-bluray'), ('Film.2020.1080p.WEB-DL.x264.mkv', '', ''), ('Film.2020.2160p.WEB-DL.HDR10+.DDP5.1.mkv', 'hdr10p', 'ddp')):
            got = source_marks.props({'name': name})
            self.assertEqual((got['mk'], got['mi']), (mk, mi), name)

    def test_a_note_stands_after_the_marks(self):
        self.assertEqual(source_marks.after('', '', 'May buffer'), 'May buffer')
        self.assertEqual(source_marks.after('dv', 'atmos', ''), '')
        self.assertGreater(len(source_marks.after('dv-hdr10', 'atmos', 'x')), len(source_marks.after('hdr', '', 'x')))

    def test_a_long_title_is_written_smaller(self):
        self.assertEqual(play_backdrop.title_size('Alien'), '')
        self.assertEqual(play_backdrop.title_size('The Lord of the Rings: The Fellowship of the Ring'), 's')


class AllFiles(unittest.TestCase):
    def test_best_first_and_never_one_the_service_has_not_ready(self):
        rows = [row('b', '1080p', 2, cache=own_pipeline.CACHED), row('a', '4k', 20, cache=own_pipeline.CACHED), row('c', '4k', 30, cache=own_pipeline.UNCACHED), row('d', '4k', 10)]
        with mock.patch('p2p_switch.with_debrid', return_value=True):
            got = sq.all_files(rows)
        self.assertEqual([one['file'] for one in got], [own_pipeline._key(rows[n]) for n in (1, 3, 0)])
        self.assertEqual([one['ready'] for one in got], [True, False, True])
        self.assertIn('Comet', got[0]['who'])
        with mock.patch('p2p_switch.with_debrid', return_value=False):
            self.assertEqual(len(sq.all_files(rows)), 4)


@unittest.skipUnless(os.name == 'nt', 'Windows only')
class TappedFile(unittest.TestCase):
    """own_pipeline: the file picked in All sources comes first, for this one play. Where nothing was picked (every phone: `exact` is not there) the order is today's."""
    def order(self, pool, **said):
        rows = [dict(row(letter, '1080p', gb, 'Heat.1995.1080p.x264-%s' % letter), cache=own_pipeline.CACHED if pool else '') for letter, gb in (('a', 8), ('b', 6), ('c', 4))]
        tried, choose = [], lambda ranked: '1080p'
        for name, value in said.items():
            setattr(choose, name, lambda value=value: value)

        def resolve(item, request, token, cancel=None, timeout=0):
            tried.append(item['torrent_hash'][0])
            raise RuntimeError('no')
        import p2p_switch
        with mock.patch.object(p2p_switch, 'peers', return_value=True):      # only the order is made here: nothing is opened
            result = own_pipeline.run({'media_type': 'movie', 'title': 'Heat', 'year': '1995'}, None, [object()] if pool else [], 't', resolve, choose=choose, saved=rows, log=lambda text: None)
        return tried if pool else [i['torrent_hash'][0] for i in result.candidates]

    def test_it_is_first_and_the_rest_keeps_its_order(self):
        for pool in (True, False):
            today = self.order(pool)
            last = own_pipeline._key(row(today[-1], '1080p', {'a': 8, 'b': 6, 'c': 4}[today[-1]], 'Heat.1995.1080p.x264-%s' % today[-1]))
            self.assertEqual(self.order(pool, file=last, exact=True), [today[-1]] + today[:-1], pool)
            self.assertEqual(self.order(pool), today)      # the next play knows nothing of it

    def test_peers_without_a_pick_keep_their_order(self):
        today = self.order(False)
        self.assertEqual(self.order(False, file=own_pipeline._key(row(today[-1], '1080p', 1)), exact=False), today)


class Ways(unittest.TestCase):
    """What the keys reach on the drawn pages (the TV coder's reading, 2027-01-01)."""
    def setUp(self):
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'migration', 'windows', 'ui'))
        import quality
        import watch
        self.quality, self.watch = quality, watch

    def test_right_stays_on_the_file_and_the_bar_is_for_the_pointer(self):
        root = ET.fromstring(self.quality.quality_xml())
        files = next(n for n in root.iter('control') if n.get('id') == str(self.quality.LIST))
        self.assertEqual([n.text for n in files.findall('onright')], ['noop'])
        bar = str(self.quality.BAR)
        self.assertEqual(files.findtext('pagecontrol'), bar)
        self.assertFalse([n for n in root.iter() if n.tag in ('onup', 'ondown', 'onleft', 'onright') and n.text == bar])

    def test_the_chosen_file_is_never_under_the_fade_at_the_foot(self):
        """Seen in Kodi with 195 files: going down, the chosen row stood at the foot of the screen, half dark. Kodi takes as many rows as fit whole, the chosen one being higher."""
        root = ET.fromstring(self.quality.quality_xml())
        files = next(n for n in root.iter('control') if n.get('id') == str(self.quality.LIST))
        top, high = int(files.findtext('top')), int(files.findtext('height'))
        row, chosen = int(files.find('itemlayout').get('height')), int(files.find('focusedlayout').get('height'))
        fits = (high - chosen) // row + 1
        fade = next(int(n.findtext('top')) for n in root.iter('control') if 'pl_foot.png' in (n.findtext('texture') or ''))
        self.assertEqual(fits, 6)
        self.assertLessEqual(top + (fits - 1) * row + chosen, fade)
        self.assertGreater(top + high, fade + row - 30)      # and the next row shows under it

    def test_cancel_is_dim_while_nothing_can_press_it(self):
        root = ET.fromstring(self.watch.hold_xml())
        self.assertFalse([n for n in root.iter('control') if n.get('id')])
        owner = {child: parent for parent in root.iter() for child in parent}
        node = next(n for n in root.iter('control') if n.findtext('label') == 'Cancel')
        dim = False
        while node is not None:
            dim = dim or any(a.get('end') == '38' and a.get('condition') == 'true' for a in node.findall('animation'))
            node = owner.get(node)
        self.assertTrue(dim)


class Tablet(unittest.TestCase):
    """A tablet held sideways has the computer's pages (tablet_pages.py), a phone and an upright tablet have their own card: the page is asked for, not the system (2027-01-01)."""
    def system(self, name, loaded, wide=False):
        """`loaded`: what the turn loop says, '' where none runs; `wide`: how the screen stands then."""
        import wide_page
        home = types.SimpleNamespace(getProperty=lambda key: loaded if key == 'KodiIOS.Turn.Pages' else '', setProperty=lambda key, value: None, clearProperty=lambda key: None)
        for patch in (mock.patch.object(play_backdrop, 'os', types.SimpleNamespace(name=name, path=os.path)), mock.patch.object(wide_page, 'wide', lambda: wide),
                      mock.patch.dict(sys.modules, {'xbmcgui': types.SimpleNamespace(Window=lambda ident: home)})):
            patch.start()
            self.addCleanup(patch.stop)

    def sheet(self, cards=()):
        return sq.Sheet(list(cards), 'Film', '2020', xbmcgui=types.SimpleNamespace(ListItem=Line), xbmc=Xbmc())

    def test_which_page_it_is(self):
        for name, loaded, wide, answer in (('nt', '', False, True), ('posix', 'sideways', False, True), ('posix', 'upright', True, False), ('posix', '', True, True), ('posix', '', False, False)):
            with self.subTest(name=name, loaded=loaded, wide=wide):
                self.system(name, loaded, wide)
                self.assertEqual((play_backdrop.computers_page(), play_backdrop.maker() is play_backdrop), (answer, answer))

    def test_a_tablet_sideways_is_told_what_its_page_asks(self):
        self.system('posix', 'sideways')
        said = self.sheet().props()
        self.assertEqual((said['say_state'], bool(said['say'])), ('busy', True))      # Finding sources
        sheet = self.sheet(sq.model([row('a', '4k', 20), row('c', '1080p', 2)]))
        sheet.window, sheet.state['tapped'] = Window(), '4k'
        sheet.trying(row('b', '4k', 15))
        said = sheet.props()
        self.assertEqual((said['next'], said['q.1.size']), ('1', sq.gb_text(15)))
        sheet.end('none')
        self.assertEqual((sheet.props()['msg'], sheet.window.focus[-1]), ('ended', sq.ENDED_IDS[2]))

    def test_the_phones_card_is_told_what_it_was(self):
        self.system('posix', 'upright')
        sheet = self.sheet(sq.model([row('a', '4k', 20)]))
        said = sheet.props()
        self.assertFalse({'say', 'say_state', 'next', 'view', 'ts', 'more'} & set(said))
        sheet.window = Window()
        sheet.pick('4k')
        sheet.end('none')
        self.assertEqual((sheet.props()['msg'], sheet.window.focus), ('', []))

    def test_an_open_card_stays_the_page_it_was(self):
        self.system('posix', 'sideways')
        sheet = self.sheet()
        self.system('posix', 'upright')
        self.assertIn('say', sheet.props())

    def test_a_finished_download_has_a_row_on_the_computers_page_only(self):
        import watch_get
        for loaded, answer in (('sideways', True), ('upright', False)):
            self.system('posix', loaded)
            self.assertIs(watch_get.usable([watch_get.COPY, 'Stream']), answer)


class Sheet(unittest.TestCase):
    def setUp(self):
        self.gui = types.SimpleNamespace(ListItem=Line)
        self.rows = [row('a', '4k', 20), row('b', '4k', 15), row('c', '1080p', 2)]
        self.sheet = sq.Sheet(sq.model(self.rows), 'Film', '2020', xbmcgui=self.gui, xbmc=Xbmc())
        self.sheet.window = Window()
        self.sheet.rows = lambda: self.rows
        self.sheet.files = lambda: [dict(key=own_pipeline.bucket_of(r['quality']), file=own_pipeline._key(r), label='4K', size='', mk='', mi='', note='', who='Comet', name=r['name'], ready=False) for r in self.rows]

    def test_the_chosen_file_is_the_one_that_plays_first(self):
        s = self.sheet
        s.open_list()
        self.assertEqual((s.state['view'], len(s.window.items)), ('all', 3))
        s.window.at = 1
        self.assertTrue(s.list_click(sq.LIST_ID))
        self.assertEqual((s.state['answer'], s.state['file'], s.state['exact'], s.state['view']), ('4k', own_pipeline._key(self.rows[1]), True, ''))

    def test_a_filter_leaves_one_quality_and_back_goes_to_the_card(self):
        s = self.sheet
        s.open_list()
        s.list_click(sq.FILTER_IDS[2])
        self.assertEqual(len(s.window.items), 1)
        s.list_click(sq.FILTER_IDS[3])      # no 720p: nothing happens
        self.assertEqual(s.state['filter'], 2)
        s.list_click(sq.LIST_BACK_ID)
        self.assertEqual((s.state['view'], s.state['closed']), ('', False))

    def test_a_long_list_asks_each_thing_once(self):
        """200 files: who is signed in was read from the disk for every file the service does not hold, and a filter made the whole list twice (0.4 s and 1.9 s, 2027-01-02)."""
        import p2p_switch
        rows = [dict(row('a', ('4k', '1080p')[n % 2], 5, 'Film.%d.mkv' % n), torrent_hash='%040x' % n, cache=own_pipeline.UNCACHED) for n in range(200)]
        with mock.patch.object(p2p_switch, 'with_debrid', return_value=False) as asked:
            self.assertEqual(len(sq.all_files(rows)), 200)
        self.assertEqual(asked.call_count, 1)
        s, calls = self.sheet, []
        files = s.files()
        s.files = lambda: calls.append(1) or files
        s.open_list()
        s.list_click(sq.FILTER_IDS[1])
        s.list_click(sq.FILTER_IDS[2])
        self.assertEqual((len(calls), [one['key'] for one in s.state['listed']]), (1, ['1080p']))

    def test_a_card_brought_back_with_the_list_open_has_its_files(self):
        """Seen in Kodi: the card's window was closed by Kodi and opened again (stay_up), and the list stood there empty."""
        s, old = self.sheet, self.sheet.window

        class Again(Window):
            def __init__(self, *a): Window.__init__(self)
            def doModal(self): pass
        s.xbmcgui.WindowXMLDialog = Again
        s.open_list()
        s.open()
        self.assertIsNot(s.window, old)
        s.window.onInit()
        self.assertEqual((len(s.window.items), s.window.focus[-1]), (len(self.rows), sq.LIST_ID))

    def test_a_next_version_says_it_stays_in_the_quality(self):
        s = self.sheet
        s.state['tapped'] = '4k'
        s.trying(self.rows[1])
        told = s.props()
        self.assertEqual((told['next'], told['next.line']), ('1', sq.NEXT_LINE % '4K'))

    def test_no_value_in_a_condition_has_a_plus(self):
        self.assertFalse([w for w in source_marks.WORDS + source_marks.LOGOS if '+' in w])      # seen in Kodi: "unmatched parentheses", and HDR10+ was never shown

    def test_another_file_after_a_lost_one_says_only_that(self):
        s = self.sheet
        s.state['moved_on'] = True      # own_play: a play of its own (lost_step 2); it may have been lost in the middle of the film, so "didn't open" is not said
        s.pick('4k')
        told = s.props()
        self.assertEqual((told['next'], told['next.line'], told['q.1.on']), ('1', '', '1'))

    def test_none_opened_asks_and_changes_nothing_by_itself(self):
        s = self.sheet
        for press, others, want in ((1, True, 'again'), (2, True, 'other'), (3, True, '')):
            seen = {}
            with mock.patch.object(s, '_asked', side_effect=lambda message, *a: (seen.update(message), press if press < 3 else 0)[1]):
                self.assertEqual(s.none_opened('4k', 3, others), want)
            self.assertEqual((seen['msg'], seen['msg.h'], seen['msg.b']), ('ended', sq.NOT_OPENED % '4K', sq.TRIED % 3))
            self.assertEqual(seen['msg.b2'], sq.CHOOSE_OTHER)


if __name__ == '__main__':
    unittest.main()
