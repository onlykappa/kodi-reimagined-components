import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json
from pathlib import Path
import sys
import tempfile
import unittest
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import windows_package_size as size  # noqa: E402


def package(folder, files):
    path = Path(folder) / 'a.zip'
    with zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED) as archive:
        archive.writestr('App/', b'')
        for name, data in files.items():
            archive.writestr(name, data)
    return path


class Size(unittest.TestCase):
    def test_a_package_is_weighed_by_folder_without_the_folder_around_it(self):
        with tempfile.TemporaryDirectory() as folder:
            got = size.weigh(package(folder, {'App/kodi.exe': b'0' * 5000, 'App/addons/skin/fonts/a.ttf': b'1' * 3000, 'App/addons/skin/fonts/deep/er/b.ttf': b'2' * 1000}))
        self.assertEqual({f: (row[0], row[2]) for f, row in got.items()}, {'(beside the app)': (5000, 1), 'addons/skin/fonts': (4000, 2)})
        self.assertLess(got['(beside the app)'][1], 5000)

    def test_the_table_has_the_totals_and_the_twenty_largest_changes_both_ways(self):
        old = {'f%02d' % n: [n * 1000000, n * 500000, 1] for n in range(1, 31)}
        new = {'new': [99000000, 1000000, 2], 'f01': old['f01']}
        lines = size.table(old, new, '1.5').splitlines()
        self.assertIn('| MB unpacked | 465.0 | 100.0 | -365.0 |', lines)
        self.assertIn('| Files | 30 | 3 | -27 |', lines)
        rows = lines[lines.index('|---|---:|---:|---:|---:|') + 1:]
        self.assertEqual(rows[0], '| new | 0.0 | 99.0 | +99.0 | +1.0 |')
        self.assertEqual(rows[1], '| f30 | 30.0 | 0.0 | -30.0 | -15.0 |')
        self.assertEqual(len(rows), 21)
        self.assertTrue(rows[20].startswith('| 10 more folders |'))
        self.assertFalse([row for row in rows if 'f01' in row])      # nothing changed there

    def test_the_kept_package_is_1_5_whole(self):
        kept = json.loads(size.KEPT.read_text(encoding='utf-8'))
        self.assertTrue(kept['name'].startswith('1.5'))
        self.assertGreater(size.total(kept['folders'])[0], 880 * 10 ** 6)
        self.assertIn('addons/resource.images.weathericons.white/resources', kept['folders'])


if __name__ == '__main__':
    unittest.main()
