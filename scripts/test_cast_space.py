"""Play on TV never fills the disk and leaves no film folders behind; and the Advisor's two fixes: Kodi reads its add-ons again after ours is put back, and ends only when it is really closing."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import os
import subprocess
import sys
import tempfile
import time
import types
import unittest
from pathlib import Path
import shared_files

ROOT = Path(__file__).resolve().parents[1]
for folder in ('migration/bundled-bootstrap/resources/lib', 'migration/windows/service.kodi.windows.bootstrap'):
    sys.path.insert(0, str(shared_files.path(folder)))
import cast_space
import kept_addons
import service
import quitter


class Space(unittest.TestCase):
    def test_sweep_removes_only_what_no_running_kodi_uses(self):
        with tempfile.TemporaryDirectory() as temp:
            def make(name, owner=None, age=0):
                folder = os.path.join(temp, cast_space.PREFIX + name)
                os.mkdir(folder)
                if owner is not None:
                    Path(folder, cast_space.OWNER).write_text(str(owner))
                Path(folder, 'video.mp4').write_bytes(b'x')
                when = time.time() - age
                for path in [os.path.join(folder, f) for f in os.listdir(folder)] + [folder]:
                    os.utime(path, (when, when))
                return folder
            mine, other, dead = make('mine', os.getpid()), make('other', 111), make('dead', 222)
            old, new = make('old', age=13 * 3600), make('new', age=3600)
            os.mkdir(os.path.join(temp, 'something-else'))
            self.assertEqual(cast_space.sweep(lambda pid: pid == 111, temp=temp), 2)
            self.assertEqual([os.path.isdir(x) for x in (mine, other, dead, old, new)], [True, True, False, False, True])
            self.assertTrue(os.path.isdir(os.path.join(temp, 'something-else')))

    def test_a_folder_with_an_empty_owner_file_goes_after_an_hour(self):
        """One of 64 MB stayed in Temp for good (2027-01-01): its file named nobody."""
        with tempfile.TemporaryDirectory() as temp:
            def make(name, owner, age):
                folder = os.path.join(temp, cast_space.PREFIX + name)
                os.mkdir(folder)
                Path(folder, cast_space.OWNER).write_bytes(owner)
                when = time.time() - age
                for path in (os.path.join(folder, cast_space.OWNER), folder):
                    os.utime(path, (when, when))
                return folder
            made = [make('empty', b'', 4000), make('noise', b'\xff\x00?', 4000), make('zero', b'0', 4000), make('just', b'', 3000), make('mine', str(os.getpid()).encode(), 4000)]
            self.assertEqual(cast_space.sweep(lambda pid: False, temp=temp, free=lambda f: 0), 3)
            self.assertEqual([os.path.isdir(x) for x in made], [False, False, False, True, True])

    def test_a_folder_an_old_ffmpeg_holds_is_freed_first(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = os.path.join(temp, cast_space.PREFIX + 'dead')
            os.mkdir(folder)
            Path(folder, cast_space.OWNER).write_text('222')
            seen = []
            self.assertEqual(cast_space.sweep(lambda pid: False, temp=temp, free=lambda f: seen.append((f, os.path.isdir(f)))), 1)
            self.assertEqual(seen, [(folder, True)])      # before anything in it is removed

    def test_only_our_own_ffmpeg_is_ended(self):
        ended = []
        system = types.SimpleNamespace(look=lambda pid: ({1: 'D:\\Kodi\\addons\\service.kodi.windows.bootstrap\\bin\\FFMPEG.exe', 2: 'D:\\tools\\ffmpeg.exe', 3: None}[pid], 0),
                                       long=lambda path: path, end=lambda pid: ended.append(pid) or True)
        self.assertEqual(cast_space.free('folder', system, lambda folder: [1, 2, 3], wait=0), 1)
        self.assertEqual(ended, [1])

    @unittest.skipUnless(os.name == 'nt', 'Windows')
    def test_windows_says_who_holds_a_folder(self):
        with tempfile.TemporaryDirectory() as temp:
            Path(temp, 'seg00001.ts').write_bytes(b'x')
            self.assertEqual(cast_space.holders(temp), [])
            child = subprocess.Popen([sys.executable, '-c', 'import sys,time;f=open(sys.argv[1],"ab");print(1,flush=True);time.sleep(60)', os.path.join(temp, 'seg00001.ts')], stdout=subprocess.PIPE)
            try:
                child.stdout.readline()
                self.assertEqual(cast_space.holders(temp), [child.pid])
            finally:
                child.kill()
                child.wait()
                child.stdout.close()

    @unittest.skipUnless(os.name == 'nt', 'Windows')
    def test_a_converter_ends_with_kodi_also_while_it_is_held_still(self):
        """Killed while the old stream rests: its ffmpeg stayed for good and held its folder (2027-01-01)."""
        code = ('import subprocess,sys,time;sys.path.insert(0,sys.argv[1]);import airplay_convert as c,airplay_stream as s;'
                'p=subprocess.Popen([sys.executable,"-c","import time;time.sleep(60)"]);print(p.pid,c.tie(p),s.freeze(p,True),flush=True);time.sleep(60)')
        kodi = subprocess.Popen([sys.executable, '-c', code, str(ROOT / 'migration/windows/service.kodi.windows.bootstrap')], stdout=subprocess.PIPE, universal_newlines=True)
        try:
            pid, tied, frozen = kodi.stdout.readline().split()
            self.assertEqual((tied, frozen), ('True', 'True'))
        finally:
            kodi.kill()
            kodi.wait()
            kodi.stdout.close()
        end = time.monotonic() + 5
        while quitter.Windows().running(int(pid)) and time.monotonic() < end:
            time.sleep(0.1)
        self.assertFalse(quitter.Windows().running(int(pid)))

    def test_every_ffmpeg_of_a_film_is_tied(self):
        for name, calls in (('airplay_convert', 1), ('airplay_stream', 2), ('airplay_subs', 1)):
            text = (ROOT / 'migration/windows/service.kodi.windows.bootstrap' / (name + '.py')).read_text(encoding='utf-8')
            self.assertEqual((text.count('self.process = '+'subprocess.Popen(') + text.count('self.process = self.popen('), text.count('tie(self.process)')), (calls, calls), name)

    def test_what_is_no_real_program_is_left_alone(self):
        import airplay_convert
        self.assertFalse(airplay_convert.tie(types.SimpleNamespace(pid=os.getpid())))

    def test_under_five_gigabytes_is_full(self):
        for free, full in ((cast_space.FLOOR - 1, True), (cast_space.FLOOR, False)):
            self.assertEqual(cast_space.full('.', lambda f: types.SimpleNamespace(free=free)), full)


class Advisor(unittest.TestCase):
    def test_kodi_reads_again_until_our_copy_is_the_one(self):
        root, ran = os.path.abspath('kodi'), []
        paths = [os.path.join(root, 'portable_data', 'addons', 'a'), os.path.join(root, 'addons', 'a')]
        old = kept_addons.data.rpc
        kept_addons.data.rpc = lambda k, m, p: {'addon': {'path': paths.pop(0) if len(paths) > 1 else paths[0]}}
        try:
            left = kept_addons.rescan(types.SimpleNamespace(executebuiltin=ran.append), ['a'], root, lambda t: None, lambda s: False)
        finally:
            kept_addons.data.rpc = old
        self.assertEqual((ran, left), (['UpdateLocalAddons'], []))

    def test_a_stopped_service_does_not_end_kodi(self):
        class Monitor(object):
            def waitForAbort(self, seconds):
                return True
        for pressed, ends in (('', 0), ('quit', 1)):
            done = []
            home = types.SimpleNamespace(getProperty=lambda key: pressed if key == quitter.QUIT else '')
            xbmc = types.SimpleNamespace(Monitor=Monitor, Player=lambda: None, log=lambda *a: None, LOGINFO=1, LOGWARNING=2)
            thread = service.exit_guard(xbmc, Monitor(), home, finish=lambda *a: done.append(1))
            if thread:
                thread.join(5)
                self.assertEqual(len(done), ends, pressed)


if __name__ == '__main__':
    unittest.main()
