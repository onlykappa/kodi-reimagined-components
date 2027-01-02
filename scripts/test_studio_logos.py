"""The studio logos smaller (studio_logos.py): every name and size stays, no colour moves further than the limit, the source is not touched, and the packing is real LZO."""
import random
import struct
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import studio_logos as sl


def logo(wide, high, seed):
    """Something like a real one: see-through round it, soft edges, and many nearly equal shades inside."""
    rng, out = random.Random(seed), bytearray()
    for y in range(high):
        for x in range(wide):
            edge = min(x, y, wide - 1 - x, high - 1 - y)
            out += bytes((rng.randrange(40, 46), 90 + x % 8, 200, min(255, edge * 60))) if edge else b'\xff\xff\xff\0'
    return bytes(out)


def book(pictures):
    """A Kodi picture file; pictures: (name, wide, high, bytes). Two names with the same bytes share them, as in the real file."""
    head, body, places = bytearray(b'XBTF2' + struct.pack('<I', len(pictures))), b'', {}
    start = 9 + len(pictures) * (264 + sl.FRAME.size)
    for name, wide, high, raw in pictures:
        packed = sl.pack(raw)
        if raw not in places:
            places[raw] = start + len(body)
            body += packed
        head += name.encode().ljust(256, b'\0') + struct.pack('<II', 0, 1) + sl.FRAME.pack(wide, high, 16, len(packed), len(raw), 0, places[raw])
    return bytes(head) + body


def read(data):
    return {name: (v[0], v[1], sl.unpack(data[v[6]:v[6] + v[3]], v[4]) if v[3] != v[4] else data[v[6]:v[6] + v[3]]) for name, _, v in sl.frames(data)[0]}


class Logos(unittest.TestCase):
    def test_packing_gives_every_byte_back(self):
        rng = random.Random(3)
        samples = [b'\1\2\3\4', bytes(70000), bytes(range(256)) * 5, rng.randbytes(300), rng.randbytes(20000) + bytes(40000) + rng.randbytes(9), logo(161, 109, 1)]
        far = rng.randbytes(64)
        samples += [far + rng.randbytes(gap - 64) + far + b'end!' for gap in (2047, 2048, 2049, 16383, 16384, 16385, 32768, 49150, 49151, 49152)]
        samples += [rng.randbytes(8) * 3 + rng.randbytes(extra) + bytes(40) for extra in range(1, 40)]
        samples += [bytes(rng.choice((0, 0, 0, 9)) for _ in range(size)) for size in range(4, 400, 4)]
        for raw in samples:
            self.assertEqual(sl.unpack(sl.pack(raw), len(raw)), raw)

    def test_a_known_lzo_text(self):
        # by hand from the LZO description: 4 plain bytes, then 8 more copied from 4 back, then the end
        self.assertEqual(sl.unpack(b'\x15abcd' + bytes((7 << 5 | 3 << 2, 0)) + b'\x11\0\0', 12), b'abcdabcdabcd')
        self.assertEqual(sl.pack(b'abcdabcdabcd'), b'\x15abcd' + bytes((7 << 5 | 3 << 2, 0)) + b'\x11\0\0')

    def test_no_colour_moves_further_than_the_limit(self):
        raw = logo(80, 60, 7)
        new = sl.fewer(raw)
        pairs = [(raw[i:i + 4], new[i:i + 4]) for i in range(0, len(raw), 4)]
        self.assertTrue(all(sl.alike(a, b) for a, b in pairs))
        self.assertLess(len({b for _, b in pairs}), len({a for a, _ in pairs}) / 4)
        self.assertFalse(sl.alike((0, 0, 0, 255), (0, 0, sl.LIMIT + 1, 255)))
        self.assertFalse(sl.alike((0, 0, 0, 255), (0, 0, 0, 254 - sl.LIMIT)))

    def test_every_name_and_size_stays_and_the_source_is_not_touched(self):
        one, two = logo(161, 109, 1), logo(40, 90, 2)
        with tempfile.TemporaryDirectory() as folder:
            source, target = Path(folder, 'a.xbt'), Path(folder, 'b.xbt')
            data = book([('hbo.png', 161, 109, one), ('hbo max.png', 161, 109, one), ('nbc.png', 40, 90, two)])
            source.write_bytes(data)
            before, after, names, pictures = sl.shrink(source, target, workers=1)
            self.assertEqual(source.read_bytes(), data)
            self.assertEqual((names, pictures, before, after), (3, 2, len(data), target.stat().st_size))
            self.assertLess(after, before * .6)
            old, new = read(data), read(target.read_bytes())
            self.assertEqual({k: v[:2] for k, v in old.items()}, {k: v[:2] for k, v in new.items()})
            self.assertTrue(all(sl.alike(old[k][2][i:i + 4], new[k][2][i:i + 4]) for k in old for i in range(0, len(old[k][2]), 4)))

    def staged(self, folder):
        """An add-ons folder with the logos' file; -> its path, its sum and the two sums of its small version."""
        path = Path(folder, sl.FILE)
        path.parent.mkdir(parents=True)
        path.write_bytes(book([('hbo.png', 161, 109, logo(161, 109, 1))]))
        small = Path(folder, 'small')
        sl.shrink(path, small, workers=1)
        return path, sl._sum(path), (sl._sum(small), sl.holds(small))

    def test_the_build_step(self):
        with tempfile.TemporaryDirectory() as folder:
            self.assertIn('not in this build', sl.in_build(folder))
            path, before, after = self.staged(folder)
            changed = []
            with patch.object(sl, 'SUMS', {before: after}):
                self.assertIn('all 1 names', sl.in_build(folder, changed))
                self.assertIn('already', sl.in_build(folder, changed))      # a second time: nothing to do
            self.assertEqual(sl._sum(path), after[0])
            self.assertEqual([p.name for p in path.parent.iterdir()], ['Textures.xbt'])
            self.assertEqual(changed, [{'path': 'addons/' + sl.FILE, 'before_sha256': before, 'after_sha256': after[0]}])

    def test_another_version_or_another_result_stops_the_build(self):
        with tempfile.TemporaryDirectory() as folder:
            path, before, after = self.staged(folder)
            for sums, said in (({}, 'another version'), ({before: ('f' * 64, 'f' * 64)}, 'not the checked ones')):
                with patch.object(sl, 'SUMS', sums), self.assertRaisesRegex(ValueError, said):
                    sl.in_build(folder)
                self.assertEqual(sl._sum(path), before)      # untouched
                self.assertEqual([p.name for p in path.parent.iterdir()], ['Textures.xbt'])
        for before, after in sl.SUMS.items():
            self.assertRegex(before + ''.join(after), '^[0-9a-f]{192}$')

    def test_a_file_packed_otherwise_is_good_when_it_holds_the_same(self):
        with tempfile.TemporaryDirectory() as folder:
            path, before, after = self.staged(folder)
            changed = []
            with patch.object(sl, 'SUMS', {before: ('f' * 64, after[1])}):
                self.assertIn('all 1 names', sl.in_build(folder, changed))
            self.assertEqual(changed[0]['after_sha256'], sl._sum(path))      # the phones' list names the file that was really made
            raw = logo(20, 20, 4)
            one, two = Path(folder, 'one'), Path(folder, 'two')
            one.write_bytes(book([('a.png', 20, 20, raw)]))
            pack, sl.pack = sl.pack, lambda data: data      # the same picture, not packed at all
            try:
                two.write_bytes(book([('a.png', 20, 20, raw)]))
            finally:
                sl.pack = pack
            self.assertNotEqual(sl._sum(one), sl._sum(two))
            self.assertEqual(sl.holds(one), sl.holds(two))
            for other in (('b.png', 20, 20, raw), ('a.png', 10, 40, raw), ('a.png', 20, 20, logo(20, 20, 5))):
                two.write_bytes(book([other]))
                self.assertNotEqual(sl.holds(one), sl.holds(two))

    def test_every_package_has_the_step(self):
        here = Path(__file__).parent
        text = (here / 'windows_initialize.py').read_text(encoding='utf-8')
        self.assertLess(text.index('studio_logos.in_build(addons)'), text.index('files = {}'))      # before the files are counted and sealed
        text = (here / 'build_customized_ipa.py').read_text(encoding='utf-8')
        self.assertLess(text.index('drive_files=repair_receipt('), text.index('studio_logos.in_build(addonroot,drive_files)'))      # the list as build() gets it
        self.assertIn('ipa.prepare(', (here / 'android_payload.py').read_text(encoding='utf-8'))      # Android's app is laid out by the iPhone's assembly

    def test_the_iphone_build_accepts_the_changed_file_and_no_other(self):
        import build_customized_ipa as ipa
        name, was, now = 'addons/' + sl.FILE, b'big', b'small'
        listed = {name: {'before_sha256': ipa.digest(was), 'after_sha256': ipa.digest(now)}}
        with tempfile.TemporaryDirectory() as folder:
            for body, patches, right in ((now, listed, True), (now, {}, False), (b'else', listed, False)):
                with zipfile.ZipFile(Path(folder, 'x.ipa'), 'w') as z:
                    z.writestr('base/' + name, body)
                with zipfile.ZipFile(Path(folder, 'x.ipa')) as z:
                    if right:
                        ipa.require_bundled_files(z, 'base', {name: was}, patches)
                    else:
                        self.assertRaises(AssertionError, ipa.require_bundled_files, z, 'base', {name: was}, patches)


if __name__ == '__main__':
    unittest.main()
