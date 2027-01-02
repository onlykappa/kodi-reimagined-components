"""Play on TV: how drawn subtitles look (the owner's photo, 2027-01-01): one see-through box with round corners behind plain white letters."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'migration/windows/service.kodi.windows.bootstrap'))
import airplay_look as look


def ten(lines):
    """Every letter ten wide."""
    return [10.0 * len(x) for x in lines]


def events(rows, width=ten, shape=look.SHAPE):
    return re.findall(r'Dialogue: (\d),([^,]+),([^,]+),(\w+),,0,0,0,,(.*)', look.document(rows, shape, width))


class TheLook(unittest.TestCase):
    def test_one_box_behind_all_lines_of_a_moment(self):
        box, words = events([(1, 3.5, 'Where were you?\nHere.')])
        self.assertEqual(box[:4], ('0', '0:00:01.00', '0:00:03.50', 'Box'))
        self.assertIn('{\\p1}m 14 0 l %d 0 ' % (150 + 36 - 14), box[4])                     # as wide as the longest line and its edges
        self.assertIn(' %d ' % (2 * look.SIZE + 16), box[4])
        self.assertEqual(words, ('1', '0:00:01.00', '0:00:03.50', 'Words', 'Where were you?\\NHere.'))

    def test_the_letters_stand_in_the_middle_of_the_box(self):
        margins = dict(re.findall(r'Style: (\w+),.*,(\d+),1\n', look.HEAD))
        self.assertEqual(int(margins['Words']) - int(margins['Box']), look.ABOVE)

    def test_lines_that_overlap_share_a_box(self):
        said = [(x[1], x[2], x[4]) for x in events([(0, 4, 'one'), (2, 6, 'two')]) if x[3] == 'Words']
        self.assertEqual(said, [('0:00:00.00', '0:00:02.00', 'one'), ('0:00:02.00', '0:00:04.00', 'one\\Ntwo'), ('0:00:04.00', '0:00:06.00', 'two')])

    def test_the_same_line_twice_is_one_line(self):
        self.assertEqual([x[4] for x in events([(0, 4, 'one'), (0, 4, 'one')]) if x[3] == 'Words'], ['one'])

    def test_a_line_at_the_top_stays_there_with_its_box(self):
        self.assertTrue(all(x[4].startswith('{\\an8}') for x in events([(0, 4, '{\\an8}Paris')])))
        self.assertEqual(len(events([(0, 4, '{\\an8}Paris'), (0, 4, 'below')])), 4)

    def test_slanted_stays_and_every_other_mark_goes(self):
        box, words = events([(0, 1, '<font color="#ff0000"><i>Yes</i></font> {\\pos(1,2)}{x')])
        self.assertEqual(words[4], '{\\i1}Yes{\\i0} (x')
        self.assertIn('l %d 0 ' % (60 + 36 - 14), box[4])

    def test_a_long_line_is_folded(self):
        words = events([(0, 1, ' '.join(['word'] * 40))])[1][4].split('\\N')
        self.assertEqual(len(words), 3)
        self.assertLessEqual(max(ten(words)), look.WIDE)

    def test_the_file_says_the_shape_of_the_picture(self):
        """libass sizes the box by the picture's width and the letters by its height: with 16:9 written for a 4:3 film the words stood out of the box (seen 2027-01-01)."""
        self.assertIn('PlayResX: 960\n', look.document([(0, 1, 'x')], 4 / 3.0, ten))
        self.assertIn('PlayResX: 1719\n', look.document([(0, 1, 'x')], 1920 / 804.0, ten))
        self.assertLessEqual(max(ten(events([(0, 1, ' '.join(['word'] * 40))], shape=0.75)[1][4].split('\\N'))), 720 * 0.75 * 0.9 - 36)

    def test_no_line_at_all_is_still_a_file_ffmpeg_takes(self):
        self.assertEqual([x[3] for x in events([])], ['Words'])
        self.assertEqual([x[3] for x in events([(0, 1, '<i></i>')])], ['Words'])

    @unittest.skipUnless(sys.platform == 'win32', 'the letters are measured by Windows')
    def test_windows_measures_the_words(self):
        small, wide, both = look.measure(['iiii', 'WWWW', 'iiiiWWWW'])
        self.assertLess(small * 2, wide)
        self.assertAlmostEqual(small + wide, both, delta=2)


if __name__ == '__main__':
    unittest.main()
