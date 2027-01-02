"""For 1.6: the pins and the list of parts of our own ffmpeg.exe, and the judge of the side-by-side script. Nothing is fetched, built or started here."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json
import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import shared_files  # noqa: E402
sys.path.insert(0, str(shared_files.LIB))
import windows_convert  # noqa: E402
import windows_ffmpeg_compare as compare  # noqa: E402

HERE = ROOT / 'migration/windows/ffmpeg'
SCRIPT = (HERE / 'build-ffmpeg.sh').read_text(encoding='utf-8')
SOURCES = json.loads((HERE / 'sources.json').read_text(encoding='utf-8'))['sources']
PARTS = {name: re.sub(r'#.*', '', body).split() for name, body in re.findall(r'^([A-Z_]+)=\(([^)]*)\)', SCRIPT, re.M)}
OWN_NAMES = {'dts': 'dca', 'mp3': 'mp3float', 'mov_text': 'movtext', 'hdmv_pgs_subtitle': 'pgssub', 'dvd_subtitle': 'dvdsub', 'dvb_subtitle': 'dvbsub'}      # ffmpeg's name for the reader, where it is not the codec's


class Pins(unittest.TestCase):
    def test_every_source_is_fixed_and_over_https(self):
        for row in SOURCES:
            if 'url' in row:
                self.assertRegex(row['sha256'], r'^[0-9a-f]{64}$', row['id'])
            else:
                self.assertRegex(row['commit'], r'^[0-9a-f]{40}$', row['id'])
            self.assertTrue(row.get('url', row.get('git')).startswith('https://'), row['id'])
            self.assertTrue(row['licence'] and row['version'] and row['said_by'], row['id'])

    def test_the_script_takes_each_one_and_no_other(self):
        used = set(re.findall(r'^(?:get|meson_lib) ([a-z0-9-]+)', SCRIPT, re.M))
        self.assertEqual(used, {row['id'] for row in SOURCES})
        self.assertNotRegex(SCRIPT, r'https?://')      # addresses are in sources.json only


class Notices(unittest.TestCase):
    """The words that go with the new exe: about these sources and this build line, and no licence text left out."""
    TEXT = (HERE / 'THIRD-PARTY-NOTICES.txt').read_text(encoding='utf-8')

    def test_every_source_is_named_as_it_is_pinned(self):
        for row in SOURCES:
            self.assertIn(row.get('url') or row['git'], self.TEXT)
            self.assertIn(row.get('sha256') or row['commit'], self.TEXT, row['id'])
            self.assertIn(' %s' % row['version'], self.TEXT, row['id'])

    def test_the_build_line_is_the_one_of_the_script(self):
        for flag in PARTS['FLAGS']:
            self.assertRegex(self.TEXT, r'(?m)(^| )%s( |$)' % re.escape(flag))

    def test_each_short_licence_is_there_in_full(self):
        for name in ('dav1d', 'libass', 'FreeType', 'HarfBuzz', 'zimg', 'zlib', 'Intel VPL', 'NVIDIA codec headers', 'AMD AMF headers', 'MinGW-w64 runtime', 'winpthreads', 'GCC Runtime Library Exception'):
            text = self.TEXT.split('--- %s ---\n' % name)[1].split('\n--- ')[0]
            self.assertGreater(len(text), 400, name)
        self.assertRegex(self.TEXT, r'sha256 [0-9a-f]{64}\n   Used for')


class Parts(unittest.TestCase):
    def test_all_our_code_makes_or_reads_is_in_the_build(self):
        readers = PARTS['VIDEO_IN'] + PARTS['AUDIO_IN'] + PARTS['TEXT_IN']
        for codec in windows_convert.COPY_VIDEO + windows_convert.MP4_AUDIO + ('dts', 'truehd', 'vorbis') + windows_convert.TEXT_SUBTITLES + windows_convert.PICTURE_SUBTITLES:
            self.assertIn(OWN_NAMES.get(codec, codec), readers)
        windows = ROOT / 'migration/windows/service.kodi.windows.bootstrap'
        code = ''.join((windows / (name + '.py')).read_text(encoding='utf-8') for name in ('airplay_convert', 'airplay_stream', 'airplay_subs'))
        for card in set(re.findall(r'\bh264_(?:nvenc|qsv|amf)\b', code)) | {'libx264', 'aac', 'movtext', 'srt', 'wrapped_avframe'}:
            self.assertIn(card, PARTS['MADE'])
        for name in ('zscale', 'tonemap', 'vpp_qsv', 'hwdownload', 'subtitles', 'scale', 'format'):
            self.assertIn(name, code)
            self.assertIn(name, PARTS['FILTERS'])

    def test_no_part_is_named_twice(self):
        for name, parts in PARTS.items():
            if name != 'FLAGS':
                self.assertEqual(len(parts), len(set(parts)), name)

    def test_the_script_reads_well(self):
        bash = shutil.which('bash')
        if not bash or 'system32' in bash.lower():      # Windows' own bash needs a Linux
            self.skipTest('no bash here')
        self.assertEqual(subprocess.run([bash, '-n'], input=SCRIPT.encode(), stderr=subprocess.PIPE).stderr, b'')


class Judge(unittest.TestCase):
    GOOD = {'code': 0, 'said': '', 'files': ['a'], 'streams': ['Video: h264, bt709'], 'copied': ['0,v,MD5=1'], 'pictures': 288, 'length': 12.0, 'words': [], 'like': None, 'made': False}

    def wrong(self, **new):
        return compare.judge(self.GOOD, dict(self.GOOD, **new))

    def test_equal_is_equal(self):
        self.assertEqual(self.wrong(), [])
        self.assertEqual(self.wrong(length=12.05, took=9), [])

    def test_each_difference_is_named(self):
        for new in ({'code': 1, 'said': 'Unknown decoder'}, {'files': []}, {'streams': ['Video: h264, bt2020']}, {'copied': ['0,v,MD5=2']}, {'pictures': 287}, {'length': 8.0}, {'words': ['x']}, {'like': 20.0}):
            self.assertEqual(len(self.wrong(**new)), 1, new)

    def test_both_refusing_is_the_same_only_with_the_same_words(self):
        old = {'code': 5, 'said': 'HTTP error 403', 'files': [], 'words': ['HTTP error']}
        self.assertEqual(compare.judge(old, dict(old, code=8)), [])
        self.assertEqual(len(compare.judge(old, dict(old, words=[]))), 1)

    def test_a_picture_made_anew_must_be_compared(self):
        self.assertTrue(compare.judge(dict(self.GOOD, made=True), dict(self.GOOD, made=True)))
        self.assertEqual(compare.judge(dict(self.GOOD, made=True), dict(self.GOOD, made=True, like=55.0)), [])


if __name__ == '__main__':
    unittest.main()
