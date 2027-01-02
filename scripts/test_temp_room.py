"""A test run leaves nothing in the PC's Temp, whether it ends, is red, or is killed (temp_room.py)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
import temp_leftovers
import temp_room

START = 'import sys; sys.path.insert(0, %r)\nimport engine_fence, os, tempfile, subprocess, stat, time\n' % str(Path(__file__).resolve().parent)
MAKE = ("d = tempfile.mkdtemp()\nopen(os.path.join(d, 'a.txt'), 'w').close()\nos.chmod(os.path.join(d, 'a.txt'), stat.S_IREAD)\n"
        "held = open(os.path.join(d, 'held.txt'), 'w')\ntempfile.mkstemp()\n"
        "subprocess.run([sys.executable, '-c', 'import tempfile; tempfile.mkdtemp()'])\n")


def python(code):
    return [sys.executable, '-B', '-c', START + code]


class Room(unittest.TestCase):
    def test_a_finished_a_red_and_a_quitting_run_leave_nothing(self):
        self.assertEqual(temp_leftovers.left_by(python(MAKE)), ([], 0))
        self.assertEqual(temp_leftovers.left_by(python(MAKE + 'raise ValueError')), ([], 1))
        self.assertEqual(temp_leftovers.left_by(python(MAKE + 'os.chdir(d)\nos._exit(3)')), ([], 3))      # no clean-up of Python's runs here

    def test_a_killed_run_leaves_nothing(self):
        for family in (False, True):
            with self.subTest(family=family), tempfile.TemporaryDirectory() as folder:
                ready = os.path.join(folder, 'ready')
                command = python(MAKE + 'open(%r, "w").close()\ntime.sleep(60)' % ready)
                self.assertEqual(temp_leftovers.left_by(command, kill_after=4, family=family), ([], None))
                self.assertTrue(os.path.exists(ready))      # it had made its folders

    def test_the_check_sees_what_a_test_leaves(self):
        left, code = temp_leftovers.left_by([sys.executable, '-c', 'import tempfile; tempfile.mkdtemp(prefix="old-")'], patience=.5)
        self.assertEqual((len(left), left[0][:4], code), (1, 'old-', 0))

    def test_a_folder_without_an_owner_goes_and_one_with_an_owner_stays(self):
        with tempfile.TemporaryDirectory() as temp:
            for name in ('ktest-dead', 'ktest-runs', 'ktest-new', 'tmpother'):
                os.makedirs(os.path.join(temp, name, 't'))
            open(os.path.join(temp, 'ktest-dead', temp_room.ALIVE), 'w').close()
            other = subprocess.Popen([sys.executable, '-B', '-c', START + 'import temp_room\nmark = temp_room.hold(%r)\nprint(1, flush=True)\nsys.stdin.read()' % os.path.join(temp, 'ktest-runs')],
                                     stdin=subprocess.PIPE, stdout=subprocess.PIPE)
            try:
                other.stdout.readline()
                temp_room.sweep(temp)
                self.assertEqual(sorted(os.listdir(temp)), ['ktest-new', 'ktest-runs', 'tmpother'])
            finally:
                other.communicate()
            old = time.time() - 2 * temp_room.YOUNG
            os.utime(os.path.join(temp, 'ktest-new'), (old, old))
            temp_room.sweep(temp)
            self.assertEqual(os.listdir(temp), ['tmpother'])

    def test_a_link_goes_and_what_it_points_to_stays(self):
        with tempfile.TemporaryDirectory() as temp:
            kept, room = os.path.join(temp, 'kept'), os.path.join(temp, 'room')
            os.mkdir(kept), os.mkdir(room)
            open(os.path.join(kept, 'mine.txt'), 'w').close()
            if os.name == 'nt':
                subprocess.run(['cmd', '/c', 'mklink', '/J', os.path.join(room, 'link'), kept], check=True, stdout=subprocess.DEVNULL)
            else:
                os.symlink(kept, os.path.join(room, 'link'))
            self.assertTrue(temp_room.remove(room))
            self.assertEqual(os.listdir(kept), ['mine.txt'])

    def test_this_run_and_what_it_starts_are_in_the_room(self):
        room = os.path.join(temp_room.PREFIX, '')[:-1]
        self.assertIn(room, tempfile.gettempdir())
        said = subprocess.run(python('print(tempfile.gettempdir())'), capture_output=True, text=True).stdout.strip()
        self.assertEqual(said, tempfile.gettempdir())      # a test started by a test uses the same one

    def test_a_tool_that_only_brings_the_guard_keeps_the_real_temp(self):
        """source_fence.py runs the file for the tools of this project too; what they make in Temp is theirs to keep."""
        code = 'import runpy, tempfile\nrunpy.run_path(%r)\nprint(tempfile.gettempdir())' % str(Path(__file__).resolve().parent / 'engine_fence.py')
        with tempfile.TemporaryDirectory() as own:
            env = dict({k: v for k, v in os.environ.items() if k != temp_room.MARK}, TMP=own, TEMP=own, TMPDIR=own)
            said = subprocess.run([sys.executable, '-B', '-c', code], env=env, capture_output=True, text=True).stdout.strip()
            self.assertEqual(os.path.normcase(said), os.path.normcase(own))


if __name__ == '__main__':
    unittest.main()
