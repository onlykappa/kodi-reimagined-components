"""The judge of the two iPhone packages (look16_judge.py). Made-up looks, no Mac."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import copy, json, sys, tempfile, unittest
from pathlib import Path
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent))
import look16_judge as judge

LINE = '2027-01-02 00:02:29.472 T:24533    info <general>: '
LOG = lambda build, imports=.4, ready=3.5: LINE + 'Kodi iOS startup: bootstrap entered (imports %.3fs: x)\n' % imports + LINE + 'Kodi iOS diagnostic {"build":"%s"}\n' % build + 'Traceback (most recent call last):\n  File "/A/x.py"\n    y()\nValueError: 12 is odd\n' + LINE + 'Kodi iOS startup: complete +%.3fs\n' % ready
RESULT = {'drawn': True, 'wrong': ['known'], 'pictures': [{'app runs': True, 'colours': 60}] * 3, 'pages': [{'page': 'home', 'window': {'id': 10000}, 'colours': 600}, {'page': 'film', 'window': {'id': 12003}, 'colours': 160, 'in the row': 4}], 'film': {'plays': True}}


class Judge(unittest.TestCase):
    def go(self, change=None, **logs):
        """change(result of 'after'); logs: name__file=text. Each look is good by itself."""
        with tempfile.TemporaryDirectory() as folder:
            for name, build in (('before', 1419), ('after', 1420), ('update', 1420)):
                look = Path(folder) / name / 'look'; look.mkdir(parents=True); result = copy.deepcopy(RESULT)
                if change and name == 'after': change(result)
                (look / 'result.json').write_text(json.dumps(result)); files = {'kodi': LOG(build, .9, 46)}
                if name == 'update': files['before_kodi'] = LOG(1418)
                else: files.update({'again_%d_kodi' % n: LOG(build, .4 + n / 100, 3.5 + n / 10) for n in (1, 2, 3)})
                files.update({key.split('__')[1]: text for key, text in logs.items() if key.startswith(name + '__')})
                for key, text in files.items(): (look / (key.replace('_', '-') + '.log')).write_text(text)
            return judge.judge(folder, '1420', '1418')

    def test_two_that_do_the_same_pass(self):
        wrong, notes = self.go(); self.assertEqual(wrong, []); self.assertEqual(len(notes), 2)

    def test_each_fault_of_a_look_is_red(self):
        for change, word in ((lambda r: r.update(stopped='x'), 'stopped'), (lambda r: r.update(drawn=False), 'drawn'), (lambda r: r['wrong'].append('new'), 'new'), (lambda r: r['pictures'][0].update({'app runs': False}), 'three'),
                             (lambda r: r['pages'].pop(), 'not opened'), (lambda r: r['pages'][0].update(failed='gone'), 'gone'), (lambda r: r['pages'][1].update(window={'id': 10000}), 'another window'), (lambda r: r['pages'][0].update(colours=2), 'empty'),
                             (lambda r: r['pages'][1].update({'in the row': 0}), 'row is empty'), (lambda r: r['film'].update(plays=False), 'film')):
            wrong, _ = self.go(change); self.assertEqual(len(wrong), 1, word); self.assertIn(word, wrong[0])

    def test_the_number_of_our_own_page_is_chance_and_a_dark_picture_is_red(self):
        self.assertEqual(judge.kind({'window': {'id': 13000}}), judge.kind({'window': {'id': 13002}})); self.assertNotEqual(judge.kind({'window': {'id': 13000}}), judge.kind({'window': {'id': 10000}}))
        wrong, _ = self.go(lambda r: r['pages'][0].update(colours=57)); self.assertEqual(len(wrong), 1); self.assertIn('dark', wrong[0])

    def test_the_log_is_read(self):
        good = LOG(1420)
        for name in ('after', 'update'):
            for text, word in ((good.replace('bootstrap entered', 'x'), 'start file'), (good.replace('startup: complete', 'x'), 'complete'), (good + LINE + "ImportError: No module named 'notices'\n", 'No module named'),
                               (good + 'Traceback (most recent call last):\n  File "a"\nKeyError: 1\n', 'KeyError'), (LOG(1419), 'not of build')):
                wrong, _ = self.go(**{name + '__kodi': text}); self.assertEqual(len(wrong), 1, word); self.assertIn(word, wrong[0]); self.assertTrue(wrong[0].startswith(name))

    def test_a_known_error_with_other_numbers_and_a_lost_connection_are_not_red(self):
        wrong, notes = self.go(after__kodi=LOG(1420).replace('12 is odd', '13 is odd') + 'Traceback (most recent call last):\nurllib.error.URLError: <urlopen error timed out>\n')
        self.assertEqual(wrong, []); self.assertIn('URLError', ' '.join(notes))

    def test_clearly_slower_is_red_a_little_is_not(self):
        slow = lambda imports, ready: {'after__again_%d_kodi' % n: LOG(1420, imports, ready) for n in (1, 2, 3)}
        self.assertEqual(self.go(**slow(.6, 4.5))[0], []); self.assertEqual([w.split(':')[0] for w in self.go(**slow(.8, 4.8))[0]], ['imports', 'ready'])

    def test_what_was_not_measured_or_not_run_is_red(self):
        self.assertEqual(len(self.go(**{'after__again_%d_kodi' % n: '' for n in (1, 2)})[0]), 2)
        self.assertIn('nothing can be compared', self.go(before__kodi='')[0][0]); self.assertIn('1.5', self.go(update__before_kodi='')[0][0])
        with tempfile.TemporaryDirectory() as folder: self.assertGreater(len(judge.judge(folder, '1420', '1418')[0]), 5)


if __name__ == '__main__': unittest.main()
