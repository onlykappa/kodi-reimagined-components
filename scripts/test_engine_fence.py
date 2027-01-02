"""No test may reach the torrent engine on this PC, however it is started. Nothing here sends a byte there: a connect is refused before it leaves the process."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import unittest
import urllib.request
from pathlib import Path
import shared_files

ROOT = Path(__file__).resolve().parents[1]
LIB = shared_files.LIB
WORDS = 'a test may not reach the engine'
# Tries the engine's port and says what happened. Nothing is sent even where it is not refused.
TRY = ("import socket\n"
       "s = socket.socket(); s.settimeout(1)\n"
       "try:\n    s.connect(('127.0.0.1', 18220)); print('CONNECTED')\n"
       "except OSError as error:\n    print(error)\n")
AWAY = 'a test may not leave this PC'


class Stays(unittest.TestCase):
    """192.0.2.1 is an address for examples: nobody has it. 0.0.0.1 is one no packet can go to, for the tries that are not refused."""
    def refused(self, work):
        with self.assertRaises(OSError) as caught:
            work()
        self.assertIn(AWAY, str(caught.exception))

    def test_no_way_out(self):
        self.refused(lambda: socket.create_connection(('192.0.2.1', 80), 1))
        self.refused(lambda: urllib.request.urlopen('http://site.invalid/', timeout=1))
        for ask in (socket.gethostbyname, socket.gethostbyname_ex, lambda name: socket.getaddrinfo(name.encode(), 80)):
            self.refused(lambda: ask('site.invalid'))
        self.refused(lambda: socket.gethostbyaddr('192.0.2.1'))
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            self.refused(lambda: s.connect(('192.0.2.1', 53)))
            for there in ('192.0.2.1', '239.255.255.250', '255.255.255.255'):
                self.refused(lambda: s.sendto(b'x', (there, 1900)))

    def test_many_threads_at_once(self):
        """A mark shared by all threads let some through while another one was being checked."""
        import threading
        seen, gate = [], threading.Barrier(16)

        def work():
            gate.wait(10)
            for _ in range(100):
                try:
                    socket.getaddrinfo('site.invalid', 80)
                    seen.append('out')
                except OSError as error:
                    seen.append(AWAY in str(error))
        threads = [threading.Thread(target=work) for _ in range(16)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(60)
        self.assertEqual(seen, [True] * 1600)

    def test_this_pc_itself_is_allowed(self):
        for name in ('localhost', '127.0.0.1', '::1', '0.0.0.0', '', None, socket.gethostname()):
            self.assertTrue(engine_fence._here(name), name)
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as server, socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            server.bind(('127.0.0.1', 0))
            server.settimeout(2)
            s.sendto(b'x', server.getsockname())
            self.assertEqual(server.recv(9), b'x')

    def test_a_test_that_needs_the_net_is_skipped_until_it_is_asked_for(self):
        probe = ('import sys; sys.path.insert(0, %r); import engine_fence, socket, unittest\n'
                 'def ask():\n    try: socket.create_connection(("0.0.0.1", 80), .05)\n    except OSError as error: return %r in str(error)\n'
                 'class T(unittest.TestCase):\n    @engine_fence.needs_net\n    def test_out(self): print("refused inside:", ask())\n'
                 'unittest.main(exit=False); print("refused after:", ask())\n') % (str(ROOT / 'scripts'), AWAY)
        for asked, words in (('', ('skipped=1', 'refused after: True')), ('test_out', ('refused inside: False', 'refused after: True'))):
            done = subprocess.run([sys.executable, '-B', '-c', probe], env=dict(os.environ, KODI_TEST_NET=asked), capture_output=True, text=True, timeout=60)
            for word in words:
                self.assertIn(word, done.stdout + done.stderr, asked)

    def test_a_tool_that_only_runs_the_file_keeps_the_net(self):
        code = ('import runpy, socket; runpy.run_path(%r, run_name="tool")\n'
                'try: socket.create_connection(("0.0.0.1", 80), .05)\nexcept OSError as error: print(%r in str(error))') % (str(ROOT / 'scripts/engine_fence.py'), AWAY)
        self.assertEqual(subprocess.run([sys.executable, '-B', '-c', code], capture_output=True, text=True, timeout=60).stdout.strip(), 'False')


class Fence(unittest.TestCase):
    def refused(self, work):
        with self.assertRaises(OSError) as caught:
            work()
        self.assertIn(WORDS, str(caught.exception))

    def test_a_socket_by_address_or_name(self):
        for host in ('127.0.0.1', 'localhost'):
            self.refused(lambda: socket.create_connection((host, 18220), 1))
        with socket.socket() as s:
            self.refused(lambda: s.connect_ex(('127.0.0.1', 18220)))

    def test_urllib_and_another_thread(self):
        self.refused(lambda: urllib.request.urlopen('http://127.0.0.1:18220/torrents/pause', timeout=1))
        import threading
        seen = []

        def work():
            try:
                socket.create_connection(('127.0.0.1', 18220), 1)
            except OSError as error:
                seen.append(str(error))
        thread = threading.Thread(target=work)
        thread.start()
        thread.join(5)
        self.assertIn(WORDS, seen[0])

    def test_other_ports_are_left_alone(self):
        with socket.socket() as server:
            server.bind(('127.0.0.1', 0))
            server.listen(1)
            socket.create_connection(server.getsockname(), 2).close()

    def run_python(self, *args, cwd=None):
        return subprocess.run([sys.executable, '-B'] + list(args), cwd=cwd, capture_output=True, text=True, timeout=60)

    def test_the_engine_modules_bring_the_guard_without_the_line(self):
        for name in ('p2p_engine_rest', 'engine_reload', 'engine_net', 'p2p_test', 'peer_download', 'elementum_engine'):
            code = 'import sys\nsys.path.insert(0, %r)\nimport %s\n%s' % (str(LIB), name, TRY)
            for flags in ([], ['-I'], ['-S']):
                done = self.run_python(*flags, '-c', code)
                self.assertIn(WORDS, done.stdout, (name, flags, done.stderr))

    def test_however_a_test_file_is_started(self):
        with tempfile.TemporaryDirectory() as folder:
            scripts = Path(folder) / 'scripts'
            scripts.mkdir()
            shutil.copy(ROOT / 'scripts/engine_fence.py', scripts)
            shutil.copy(ROOT / 'scripts/temp_room.py', scripts)
            line = Path(__file__).read_text(encoding='utf-8').splitlines()[1]
            probe = scripts / 'test_probe.py'
            probe.write_text(line + '\nimport unittest\n' + TRY + '\n\nclass T(unittest.TestCase):\n    def test_it(self):\n        pass\n', encoding='utf-8')
            for args, cwd in (([str(probe)], None), (['test_probe.py'], scripts), (['-m', 'unittest', 'scripts.test_probe'], folder),
                              (['-m', 'unittest', 'test_probe'], scripts), (['-I', str(probe)], None)):
                done = self.run_python(*args, cwd=cwd)
                self.assertIn(WORDS, done.stdout, (args, done.stderr))

    def test_every_test_file_has_the_line(self):
        missing = [p.name for p in sorted((ROOT / 'scripts').glob('test_*.py')) if b'; import engine_fence  #' not in p.read_bytes()]
        self.assertEqual(missing, [], 'add the engine_fence line of test_engine_fence.py to these')

    def test_a_built_kodi_has_no_guard(self):
        with tempfile.TemporaryDirectory() as folder:
            lib = Path(folder) / 'addons/service.kodi.ios.bootstrap/resources/lib'
            lib.mkdir(parents=True)
            shutil.copy(LIB / 'source_fence.py', lib)
            done = self.run_python('-c', 'import sys\nsys.path.insert(0, %r)\nimport source_fence\nprint(getattr(sys, "_engine_fence", False))' % str(lib))
            self.assertEqual(done.stdout.strip(), 'False', done.stderr)


if __name__ == '__main__':
    unittest.main()
