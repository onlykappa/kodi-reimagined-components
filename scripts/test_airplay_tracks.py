"""Play on TV, an Apple TV: the film's sounds and subtitles as the TV's own tracks (airplay_tracks, airplay_stream). No ffmpeg and no TV are needed."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import os
import sys
import tempfile
import threading
import time
import types
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest import mock

import shared_files  # noqa: E402

for folder in ('migration/bundled-bootstrap/resources/lib', 'migration/windows/service.kodi.windows.bootstrap'):
    sys.path.insert(0, str(shared_files.path(folder)))
import airplay_client  # noqa: E402
import airplay_convert  # noqa: E402
import airplay_prewarm  # noqa: E402
import airplay_spike as spike  # noqa: E402
import airplay_stream as st  # noqa: E402
import airplay_subs as subs  # noqa: E402
import airplay_tracks as tr  # noqa: E402

SAID = """Input #0, matroska,webm, from 'x.mkv':
  Duration: 00:10:00.00, start: 0.000000, bitrate: 6585 kb/s
  Stream #0:0: Video: h264 (High), yuv420p(tv, progressive), 1920x1080 [SAR 1:1 DAR 16:9], 23.98 fps, 23.98 tbr, 1k tbn
    Metadata:
      title           : The film
  Stream #0:1(eng): Audio: ac3, 48000 Hz, 5.1(side), fltp, 640 kb/s (default)
    Metadata:
      title           : Surround "5.1"
  Stream #0:2(ger): Audio: aac (LC), 48000 Hz, stereo, fltp
  Stream #0:3(eng): Subtitle: subrip (srt)
  Stream #0:4(eng): Subtitle: subrip (srt) (hearing impaired)
  Stream #0:5(eng): Subtitle: hdmv_pgs_subtitle (pgssub), 1920x1080
  Stream #0:6(eng): Subtitle: subrip (srt) (forced)
    Metadata:
      title           : Signs
  Stream #0:7(ger): Subtitle: ass (ssa)
  Stream #0:8(ger): Subtitle: ass (ssa)
  Stream #0:9: Subtitle: subrip (srt)
"""
ONE = SAID.split('  Stream #0:2')[0]
SPS = b'\0\0\0\1\x67\x64\x00\x28\xac\xd9'


def packet(pid, body, begins=True, count=0):
    """One TS packet, filled up in front of its content."""
    room = 184 - len(body)
    head = bytes([0x47, (64 if begins else 0) | pid >> 8, pid & 255])
    if not room:
        return head + bytes([0x10 | count]) + body
    return head + bytes([0x30 | count, room - 1]) + (b'\0' + b'\xff' * (room - 2) if room > 1 else b'') + body


def table(section):
    section += tr._crc(section).to_bytes(4, 'big')
    return b'\0' + section


def clocked(pid, stream, seconds, body):
    t = int(seconds * 90000)
    pts = bytes([0x21 | t >> 29 & 14, t >> 22 & 255, 1 | t >> 14 & 254, t >> 7 & 255, 1 | t << 1 & 254])
    return packet(pid, b'\0\0\1' + bytes([stream]) + b'\0\0\x80\x80\5' + pts + body)


def ts(seconds=31.4):
    """A piece as ffmpeg makes it: the two tables, a picture and a sound."""
    pat = packet(0, table(b'\0\xb0\x0d\0\1\xc1\0\0\0\1\xf0\0'))
    pmt = packet(0x1000, table(b'\2\xb0\x17\0\1\xc1\0\0\xe1\0\xf0\0' + b'\x1b\xe1\0\xf0\0' + b'\x0f\xe1\1\xf0\0'))
    return pat + pmt + clocked(256, 0xe0, seconds, SPS + b'p' * 60) + clocked(257, 0xc0, seconds - .02, b's' * 90) + packet(256, b'q' * 184, False, 1)


class TheFilm(unittest.TestCase):
    def setUp(self):
        self.tracks = tr.Tracks(SAID, airplay_convert.TEXT_SUBS)

    def test_what_a_film_has(self):
        self.assertEqual([(s.number, s.language, s.name) for s in self.tracks.sounds], [(0, 'en', "English (Surround '5.1')"), (1, 'de', 'German')])
        self.assertEqual([(t.index, t.language, t.name, t.forced) for t in self.tracks.texts],
                         [(3, 'en', 'English', False), (4, 'en', 'English (SDH)', False), (6, 'en', 'English (Signs)', True), (7, 'de', 'German', False), (8, 'de', 'German 2', False), (9, '', '6', False)])
        self.assertEqual((self.tracks.width, self.tracks.height, self.tracks.fps), (1920, 1080, 23.98))

    def test_a_film_that_says_nothing_has_none(self):
        self.assertFalse(tr.Tracks('', airplay_convert.TEXT_SUBS).worth())
        self.assertFalse(tr.Tracks('  Stream #0:0: Video: h264, 10x10\n  Stream #0:1: Audio: aac', airplay_convert.TEXT_SUBS).worth())
        self.assertTrue(tr.Tracks(ONE, airplay_convert.TEXT_SUBS).worth())

    def test_of_many_sounds_the_one_played_here_is_always_made(self):
        many = tr.Tracks('\n'.join('  Stream #0:%d(eng): Audio: ac3' % n for n in range(1, 21)), ())
        many.pick_sounds(17)
        self.assertEqual([s.number for s in many.sounds], [0, 1, 2, 3, 4, 5, 6, 17])
        self.assertEqual(len({s.name for s in many.sounds}), 8)

    def test_one_reading_makes_all_with_one_clock(self):
        line = st.command('ffmpeg', 'x.mkv', ['-map', '0:v:0', '-c:v', 'h264_qsv', '-map', '0:a:0', '-c:a', 'aac'], 'f', 'ts', 4, 20, tracks=self.tracks)
        self.assertEqual(line.count('-i'), 1)
        self.assertEqual([line[n + 1] for n, x in enumerate(line) if x == '-output_ts_offset'], ['110'] * 9)      # the picture, two sounds, six texts
        self.assertEqual(line[line.index('0:a:1') + 1:][:2], ['-c:a', 'copy'])
        for name in ('s0_%05d.ts', 's1.m3u8', 'l3_00020.srt', 'l9_00020.srt'):
            self.assertIn(name, line)
        self.assertNotIn('0:5', line)                                                                            # a picture-based one
        plain = st.command('ffmpeg', 'x.mkv', ['-map', '0:v:0'], 'f', 'ts', 4, 20)
        self.assertEqual(plain[plain.index('-output_ts_offset') + 1], '80')
        self.assertEqual(plain[-1], 'index.m3u8')

    def test_a_single_sound_stays_with_the_picture(self):
        line = ' '.join(st.command('ffmpeg', 'x.mkv', ['-map', '0:v:0'], 'f', 'ts', 4, 0, tracks=tr.Tracks(ONE, airplay_convert.TEXT_SUBS)))
        self.assertNotIn('s0_', line)
        self.assertIn('-output_ts_offset 30', line)


class TheLists(unittest.TestCase):
    def rows(self, text, **more):
        tracks = tr.Tracks(SAID, airplay_convert.TEXT_SUBS)
        return [line for line in tr.main_list(tracks, 'film.m3u8', more.get('sound', 0), text, 'avc1.640028', 9000000, 3000000, (1920, 1080), 88).splitlines()]

    def test_only_what_is_on_may_be_picked_by_the_tv_itself(self):
        for text, sound, on in ((None, 0, ["English (Surround '5.1')"]), (3, 1, ['German', 'English']), (6, 0, ["English (Surround '5.1')", 'English (Signs)'])):
            rows = self.rows(text, sound=sound)
            self.assertEqual([row.split('NAME="')[1].split('"')[0] for row in rows if 'DEFAULT=YES' in row], on)
            self.assertTrue(all('AUTOSELECT=YES' in row for row in rows if 'DEFAULT=YES' in row))
            self.assertEqual([row for row in rows if 'AUTOSELECT=YES' in row and 'DEFAULT=NO' in row and 'FORCED=YES' not in row], [])
            forced = [row.split('NAME="')[1].split('"')[0] for row in rows if 'AUTOSELECT=YES,FORCED=YES' in row]      # one at most, or the TV takes the wrong one
            self.assertEqual(forced, [on[1] + ' +'] if text is not None else ['English (Signs)'])
        row = [row for row in self.rows(3, sound=1) if 'English +' in row][0]      # English lines to a German sound: an Apple TV shows forced ones in the sound's language by itself, and no others
        self.assertIn('LANGUAGE="de",DEFAULT=NO,AUTOSELECT=YES,FORCED=YES,URI="t3.m3u8"', row)
        self.assertIn('FORCED=NO', [row for row in self.rows(6) if 'Signs' in row][0])      # picked by hand it must show: the TV hides a forced one from its menu

    def test_the_list_says_what_the_picture_is_and_where_to_begin(self):
        rows = self.rows(None)
        self.assertEqual(rows[-1], 'film.m3u8')
        for part in ('CODECS="avc1.640028,mp4a.40.2"', 'RESOLUTION=1920x1080', 'FRAME-RATE=23.980', 'AUDIO="sound"', 'SUBTITLES="text"', 'AVERAGE-BANDWIDTH=3000000'):
            self.assertIn(part, rows[-2])
        self.assertIn('#EXT-X-START:TIME-OFFSET=88.000,PRECISE=YES', rows)
        self.assertEqual([row for row in rows if 'LANGUAGE=""' in row], [])

    def test_a_list_says_where_each_piece_lies(self):
        plain = st.exact_playlist(10, 4, '.ts', 1)
        self.assertEqual(tr.spans(plain), {1: (0.0, 4.0), 2: (4.0, 6.0)})
        self.assertEqual(st.listed(tr.renamed(plain, lambda n: 't3_%05d.vtt' % n)), ['t3_00001.vtt', 't3_00002.vtt'])


class TheLines(unittest.TestCase):
    def test_a_line_over_a_cut_stands_in_both_pieces(self):
        rows = [(3.0, 5.0, 'over'), (6.0, 7.0, 'in')]
        first, second = tr.piece(rows, 0, 4).decode(), tr.piece(rows, 4, 8).decode()
        self.assertIn('00:00:03.000 --> 00:00:05.000\nover\n', first)
        self.assertIn('00:00:03.000 --> 00:00:05.000\nover\n', second)
        self.assertNotIn('in\n', first)
        self.assertTrue(first.startswith('WEBVTT\nX-TIMESTAMP-MAP=MPEGTS:2826000,LOCAL:00:00:00.000\n'))      # 31.4 s: what we move by, and what ffmpeg adds

    def test_the_old_line_goes_when_the_new_one_comes_and_none_stands_twice(self):
        rows = tr.tidy([(1, 5, 'a'), (3, 6, 'b'), (3, 6, 'c'), (3.01, 6, 'b'), (8, 9, 'b')])
        self.assertEqual(rows, [(1, 3, 'a'), (3, 6, 'b'), (3, 6, 'c'), (8, 9, 'b')])

    def test_what_the_tv_takes_of_the_film_s_marks(self):
        self.assertEqual(tr.shown('<font color="#fff"><i>Hi</i></font> & <you> 1 < 2'), ('<i>Hi</i> &amp;  1 &lt; 2', False))
        self.assertEqual(tr.shown('{\\an8}Up there\\hnow'), ('Up there now', True))
        self.assertIn(' line:5%\nUp', tr.piece([(1, 2, '{\\an8}Up')], 0, 4).decode())
        self.assertNotIn('-->', tr.piece([(1, 2, '<i> </i>')], 0, 4).decode())      # nothing to read, no empty box

    def test_the_lines_of_all_runs_are_one(self):
        with tempfile.TemporaryDirectory() as folder:
            book, track = tr.Book(folder), tr.Tracks(SAID, airplay_convert.TEXT_SUBS).text(3)
            clock = lambda x: '00:%02d:%02d,%03d' % (x // 60, x % 60, round(x % 1 * 1000))
            row = lambda a, words: '1\n%s --> %s\n%s\n\n' % (clock(a), clock(a + 1), words)
            (Path(folder) / 'l3_00000.srt').write_text(row(31, 'one') + row(33, 'two'), encoding='utf-8')
            self.assertEqual(book.rows(track), [(1, 2, 'one'), (3, 4, 'two')])
            (Path(folder) / 'l3_00010.srt').write_text(row(33.04, 'two') + row(71, 'three') + '9\n00:01', encoding='utf-8')      # the last is still being written
            (Path(folder) / 'l30_00000.srt').write_text(row(31, 'not this track'), encoding='utf-8')
            self.assertEqual([words for _, _, words in book.rows(track)], ['one', 'two', 'three'])


class ThePicture(unittest.TestCase):
    def test_a_piece_without_its_sound(self):
        whole = ts()
        bare = tr.only_picture(whole)
        self.assertEqual([pid for _, pid in tr._packets(whole)], [0, 4096, 256, 257, 256])
        self.assertEqual([pid for _, pid in tr._packets(bare)], [0, 4096, 256, 256])
        section = bare[188 + 5:][:3 + ((bare[188 + 6] & 15) << 8 | bare[188 + 7])]
        self.assertEqual(tr._crc(section), 0)                          # the table is right again
        self.assertIn(b'\x1b\xe1\0', section)
        self.assertNotIn(b'\x0f\xe1\1', section)
        self.assertEqual(bare[376:564], whole[376:564])
        self.assertEqual(tr.only_picture(bare), bare)
        self.assertEqual(tr.only_picture(b'x' * 400), b'x' * 400)

    def test_the_picture_says_itself_what_it_is(self):
        self.assertEqual(tr.codec_of(ts()), 'avc1.640028')
        self.assertIsNone(tr.codec_of(b''))
        self.assertAlmostEqual(tr.first_time(ts(29.4)), 29.4, 3)


class Process(object):
    returncode = None

    def poll(self):
        return self.returncode

    def kill(self):
        self.returncode = 1

    def wait(self, timeout=None):
        return self.returncode


class TheStream(unittest.TestCase):
    """A stream whose ffmpeg is made up: its files are put into the folder by hand."""
    def setUp(self):
        self.said = []
        self.addCleanup(st.NO_TRACKS.clear)
        self.addCleanup(spike.SENT_TO.clear)
        self.sent('AppleTV14,1')
        self.maker = m = st.StreamConverter('film.mkv', 'ffmpeg', log=self.said.append)
        self.addCleanup(self.end)
        m.kind, m.segment, m.duration, m.run_from, m.done, m.lock, m.total = 'ts', 4, 40.0, 0, set(), threading.Lock(), 10
        m.args, m.process, m.activity, m.seekable, m.begin = [], Process(), st.Activity(), True, 12.0
        m.exact = lambda: st.starting(st.exact_playlist(40, 4, '.ts', m.first), m.start_at())
        m.tracks, m.book = tr.Tracks(SAID, airplay_convert.TEXT_SUBS), tr.Book(m.folder)
        m.server, port = st.serve_folder(m.folder, activity=m.activity, duration=40.0, ready=m.piece_ready, playlist=m.exact, offer=m.offer)
        m.base = 'http://127.0.0.1:%d/' % port
        st.RUNNING.add(m)
        self.made(0, 1, 2, 3, 4)

    def end(self):
        self.maker.shown_again = ()
        self.maker.stop()

    def sent(self, raw, model=''):
        with mock.patch.object(airplay_client.Helper, '_call', lambda h, request, wait: {'ok': True, 'devices': [{'id': 'tv', 'raw': raw, 'model': model}]}):
            helper = airplay_client.Helper('nowhere')
            helper.call({'cmd': 'scan'})
            helper.call({'cmd': 'start', 'id': 'tv', 'url': 'http://x/y'})

    def made(self, *numbers):
        folder = Path(self.maker.folder)
        for name in ('seg', 's0_', 's1_'):
            for n in numbers:
                (folder / ('%s%05d.ts' % (name, n))).write_bytes(ts(31.4 + 4 * n))
            listed = sorted(p.name for p in folder.glob(name + '*.ts'))
            (folder / ('index.m3u8' if name == 'seg' else name[:-1] + '.m3u8')).write_text('#EXTM3U\n' + ''.join('#EXTINF:4.0,\n%s\n' % x for x in listed), encoding='utf-8')

    def get(self, name, timeout=20):
        try:
            with urllib.request.urlopen(self.maker.base + name, timeout=timeout) as answer:
                return answer.read()
        except urllib.error.HTTPError as error:
            return error.code

    def test_an_apple_tv_gets_the_tracks_and_every_other_tv_the_plain_list(self):
        self.assertIn(b'#EXT-X-STREAM-INF', self.get('index.m3u8'))
        self.sent('', 'DeviceModel.Gen4K')
        self.assertIn(b'#EXT-X-STREAM-INF', self.get('index.m3u8'))
        for raw, model in (('', 'DeviceModel.Unknown'), ('', ''), ('AudioAccessory5,1', 'DeviceModel.HomePodMini'), ('C135X', '')):
            self.sent(raw, model)
            plain = self.get('index.m3u8')
            self.assertNotIn(b'STREAM-INF', plain)
            self.assertIn(b'\nseg00000.ts\n', plain)
        self.assertEqual(self.get('seg00001.ts'), ts(35.4))               # with its sound in it

    def test_all_the_lists_and_pieces_belong_together(self):
        film = self.get('film.m3u8').decode()
        self.assertEqual(st.listed(film)[:2], ['v00000.ts', 'v00001.ts'])
        for name, piece in (('s1.m3u8', 's1_00000.ts'), ('t3.m3u8', 't3_00000.vtt')):
            other = self.get(name).decode()
            self.assertEqual(st.listed(other)[0], piece)
            self.assertEqual([x for x in other.splitlines() if x.startswith('#')], [x for x in film.splitlines() if x.startswith('#')])
        self.assertEqual(self.get('v00001.ts'), tr.only_picture(ts(35.4)))
        self.assertEqual(self.maker.activity.top, 1)                      # a piece like any other for what the TV has in hand
        self.assertEqual(self.get('s1_00001.ts'), ts(35.4))
        self.assertTrue(self.get('t3_00001.vtt').startswith(b'WEBVTT'))
        for name in ('s7.m3u8', 't5.m3u8', 't3_00099.vtt'):
            self.assertEqual(self.get(name), 404)

    def test_lines_that_are_not_known_yet_are_waited_for_and_never_sent_empty(self):
        """The phone sent empty pieces for what was late, and the TV showed none of those lines (ISSUE-147)."""
        got, began = [], time.monotonic()
        asking = threading.Thread(target=lambda: got.append((self.get('t3_00004.vtt'), time.monotonic() - began)), daemon=True)
        asking.start()
        asking.join(1)
        self.assertEqual(got, [])
        (Path(self.maker.folder) / 'l3_00000.srt').write_text('1\n00:00:49,500 --> 00:00:50,500\nlate\n\n', encoding='utf-8')
        self.made(5)
        asking.join(5)
        self.assertIn(b'00:00:19.500 --> 00:00:20.500\nlate\n', got[0][0])

    def test_lines_and_sounds_do_not_say_where_the_film_is_made_from_while_the_picture_does(self):
        with mock.patch.object(self.maker, 'jump') as jump:
            asking = threading.Thread(target=self.get, args=('t3_00009.vtt', 30), daemon=True)
            asking.start()
            time.sleep(1.5)
            jump.assert_not_called()
            self.made(9)
            self.maker.process.returncode = 0
            asking.join(5)
            self.assertFalse(asking.is_alive())
            jump.assert_not_called()

    def test_a_tv_that_takes_no_piece_after_the_list_gets_the_plain_one(self):
        now = [100.0]
        self.maker.activity.clock = lambda: now[0]
        self.assertIn(b'STREAM-INF', self.get('index.m3u8'))
        now[0] += 2
        self.assertIn(b'STREAM-INF', self.get('index.m3u8'))             # it only looked twice
        now[0] += 20
        self.assertNotIn(b'STREAM-INF', self.get('index.m3u8'))
        self.assertNotIn(b'STREAM-INF', self.get('index.m3u8'))
        self.assertFalse(self.maker.takes_tracks())
        self.assertEqual(self.get('index.m3u8?sound=0&text=3'), 404)      # with lines picked the page must hear that it did not work, not show "English" over a picture without them
        self.assertNotIn(b'STREAM-INF', self.get('index.m3u8?sound=0'))
        self.maker.named = None
        self.maker.source = 'another film'                                # once may have been a hole in the Wi-Fi: the next film is tried again
        self.assertIn(b'STREAM-INF', self.get('index.m3u8'))
        now[0] += 20
        self.assertNotIn(b'STREAM-INF', self.get('index.m3u8'))
        self.maker.named = None
        self.maker.source = 'a third one'                                 # twice is the TV
        self.assertNotIn(b'STREAM-INF', self.get('index.m3u8'))

    def test_a_tv_that_plays_them_gets_them_again_later(self):
        now = [100.0]
        self.maker.activity.clock = lambda: now[0]
        for _ in range(3):
            self.assertIn(b'STREAM-INF', self.get('index.m3u8'))
            now[0] += 1
            self.get('v00002.ts')
            now[0] += 60

    def choice(self, want=0):
        choice = subs.Choice('film.mkv', 'ffmpeg', lambda: self.fail('a new stream was made'), None, airplay_convert.TEXT_SUBS, log=self.said.append)
        choice.sound = types.SimpleNamespace(want=want)
        return choice

    def on(self, maker):
        with urllib.request.urlopen(maker.link, timeout=10) as answer:
            return [row.split('NAME="')[1].split('"')[0] for row in answer.read().decode().splitlines() if 'DEFAULT=YES' in row]

    def test_the_button_sends_the_same_stream_again(self):
        """Sir, 2027-01-01: 34 s from the press are far too long, 5 or less."""
        self.get('index.m3u8')
        self.get('v00002.ts')
        began, choice = time.monotonic(), self.choice()
        first = choice.stream(3, lambda: 14.0)
        self.assertLess(time.monotonic() - began, 1)
        self.assertEqual(self.on(first), ["English (Surround '5.1')", 'English'])
        self.assertEqual(first.start_at(), 14.0)
        self.maker.stop()                                                 # the page lets the first one go: another plays
        choice.keep(first)
        self.assertFalse(self.maker.cancelled.is_set())
        self.get('v00003.ts')
        choice.sound.want = 1
        second = choice.stream(None, lambda: 16.0)
        self.assertEqual(self.on(second), ['German'])
        choice.keep(second)
        self.assertFalse(self.maker.cancelled.is_set())
        self.get('v00003.ts')
        choice.stream(3, lambda: 16.0)
        choice.drop()                                                     # not taken: the one before goes on
        self.assertFalse(self.maker.cancelled.is_set())
        choice.stop()
        self.assertTrue(self.maker.cancelled.is_set())
        self.assertFalse(os.path.exists(self.maker.folder))

    def test_found_lines_become_a_track_of_the_running_stream(self):
        self.get('index.m3u8')
        self.get('v00002.ts')
        choice = self.choice()
        choice.found = ('a.srt', b'')
        with mock.patch.object(choice, '_found_rows', lambda: [(1.0, 2.0, 'found')]):
            for _ in range(2):                                            # looked for twice: still one
                self.assertEqual(self.on(choice.stream('found', lambda: 14.0)), ["English (Surround '5.1')", 'English 2'])
                self.get('v00002.ts')
        self.assertIn(b'00:00:01.000 --> 00:00:02.000\nfound\n', self.get('t900_00000.vtt'))

    def test_what_the_stream_has_not_got_needs_another_one(self):
        place = lambda: 14.0
        self.assertIsNone(self.maker.again(3, 0, place))                  # the TV was never given the tracks
        self.get('index.m3u8')
        self.assertIsNone(self.maker.again(3, 0, place))                  # nor took a piece after
        self.assertFalse(self.choice().quick())
        self.get('v00002.ts')
        self.assertTrue(self.choice().quick())
        self.assertIsNone(self.maker.again(5, 0, place))
        self.assertIsNone(self.maker.again(3, 6, place))
        self.assertIsNotNone(self.maker.again(3, 1, place))
        self.maker.tracks.sounds = self.maker.tracks.sounds[:1]           # a copied picture with its one sound in it
        self.assertIsNone(self.maker.again(3, 1, place))
        self.assertIsNotNone(self.maker.again(3, 0, place))

    def test_a_new_run_keeps_the_sounds_made_before(self):
        with mock.patch.object(self.maker, '_spawn'):
            self.maker._next(8)
        self.assertTrue({'seg00003.ts', 's0_00003.ts', 's1_00004.ts'} <= self.maker.done)
        self.assertEqual([p.name for p in Path(self.maker.folder).glob('*.m3u8')], [])
        self.assertEqual(self.get('s1_00003.ts'), ts(31.4 + 12))

    def test_lines_drawn_in_begin_soon_on_a_quick_line(self):
        """The real send of 2027-01-01: the new stream was ready after 4 s, and 25 s more were waited for its place."""
        self.assertLessEqual(subs.SOON, 8)
        self.sent('', 'DeviceModel.Unknown')
        began = time.monotonic()
        place = lambda: 300.5 + time.monotonic() - began
        for quick, begins in ((1.0, 302.5), (6.0, 302.5), (12.0, 308.0), (None, 308.0)):      # quick: as far on as it takes, at any second
            self.maker.ready_after = quick
            new = mock.Mock(link=None, folder=self.maker.folder, info={'duration': 3000}, **{'start.return_value': None})
            choice = subs.Choice('film.mkv', 'ffmpeg', lambda: new, None, airplay_convert.TEXT_SUBS, log=self.said.append)
            with mock.patch.multiple(subs, SOON=2, COMES=6), mock.patch.object(choice, '_wait_store'), mock.patch.object(choice, '_plays', lambda place: True):
                choice.stream(3, place)
            self.assertAlmostEqual(new.begin, begins, delta=0.3)
            self.assertEqual(new.exactly, quick is not None and quick <= subs.QUICK)

    def test_the_lines_it_wrote_beside_the_picture_serve_the_next_stream(self):
        m = self.maker
        (Path(m.folder) / 'l3_00000.srt').write_text('1\n00:00:42,000 --> 00:00:44,000\none\n\n2\n00:00:43,000 --> 00:00:45,000\ntwo\n\n', encoding='utf-8')
        rows, known = m.lines_known(3, 5.0)
        self.assertEqual([(round(a, 2), round(b, 2), words) for a, b, words in rows], [(12.0 + 42 - tr.SHIFT - 12, 44 - tr.SHIFT, 'one'), (43 - tr.SHIFT, 45 - tr.SHIFT, 'two')])      # two at once stay as they are
        self.assertEqual(known, 5 * 4 - subs.MARGIN)                      # five pieces are made
        self.assertIsNone(m.lines_known(3, 18.0))                         # beyond what is known
        self.assertIsNone(m.lines_known(99, 5.0))
        m.shift = 2.0                                                     # begun at 2 s of the film
        self.assertEqual((m.lines_known(3, 7.0)[0][0][0], m.lines_known(3, 7.0)[1]), (42 - tr.SHIFT + 2, 18.0))
        m.shift = 0.0
        self.made(*range(5, 10))
        self.assertEqual(m.lines_known(3, 5.0)[1], float('inf'))          # the film's end


class TheStart(unittest.TestCase):
    """What the tracks do to the making of the stream."""
    def start(self, said, fails=(), **more):
        runs, log = [], []

        def popen(line, cwd=None, **kw):
            process = Process()
            runs.append(line)
            if len(runs) in fails:
                process.returncode = 1
            else:
                names = ['seg%05d.ts' % n for n in range(3)]
                for name in names:
                    (Path(cwd) / name).write_bytes(ts())
                (Path(cwd) / 'index.m3u8').write_text('#EXTM3U\n' + ''.join('#EXTINF:4.0,\n%s\n' % n for n in names), encoding='utf-8')
            process.stderr = mock.Mock(**{'readline.return_value': b''})
            return process
        maker = st.StreamConverter('film.mkv', 'ffmpeg', log=log.append, info={'streams': [{'kind': 'video', 'codec': 'h264'}, {'kind': 'audio', 'codec': 'ac3'}], 'duration': 600})
        maker.kind = 'ts'
        for key, value in more.items():
            setattr(maker, key, value)
        self.addCleanup(maker.stop)
        with mock.patch.object(st.subprocess, 'Popen', popen), mock.patch.object(airplay_convert, 'encoder', lambda f: 'h264_qsv'), mock.patch.object(subs, '_probe', lambda *a: said), \
                mock.patch.dict(subs._SAID, clear=True), mock.patch.object(airplay_prewarm, 'tap_mark', lambda s: lambda: None), mock.patch.object(st.cast_space, 'full', lambda f: False):
            return maker, maker.start(), runs, log

    def test_the_sounds_and_lines_are_made_with_the_picture(self):
        maker, link, runs, _ = self.start(SAID)
        self.assertTrue(link)
        self.assertEqual(len(runs), 1)
        self.assertIn('s1.m3u8', runs[0])
        self.assertTrue(maker.tracks.apart())

    def test_a_track_ffmpeg_cannot_make_does_not_cost_the_film(self):
        maker, link, runs, log = self.start(SAID, fails=(1,))
        self.assertTrue(link, log)
        self.assertIsNone(maker.tracks)
        self.assertNotIn('s1.m3u8', runs[1])

    def test_a_film_that_does_not_say_what_it_has_is_sent_as_before(self):
        maker, link, runs, _ = self.start('')
        self.assertTrue(link)
        self.assertIsNone(maker.tracks)
        self.assertNotIn(str(tr.SHIFT), runs[0])

    def test_a_copied_picture_keeps_its_sound_and_gets_the_lines(self):
        maker, link, runs, _ = self.start(SAID, copy_only=True, sound=1)
        self.assertTrue(link)
        self.assertEqual([s.number for s in maker.tracks.sounds], [1])
        self.assertFalse(maker.tracks.apart())
        self.assertNotIn('s1.m3u8', runs[0])
        self.assertIn('l3_00000.srt', runs[0])

    def test_lines_drawn_in_have_no_tracks_beside_them(self):
        lines = mock.Mock(**{'until.return_value': 1e9, 'write.return_value': 1})
        maker, link, runs, _ = self.start(SAID, lines=lines)
        self.assertTrue(link)
        self.assertIsNone(maker.tracks)


if __name__ == '__main__':
    unittest.main()
