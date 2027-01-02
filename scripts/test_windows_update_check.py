"""The check of the finished Windows release (windows_update_check.py), without a Setup or a Kodi: the marks, what counts as lost, the zip, and that it never runs on a PC somebody uses."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
import zipfile
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import windows_update_check as check  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
LIBRARY = ('CREATE TABLE path (idPath integer primary key, strPath text)', 'CREATE TABLE files (idFile integer primary key, idPath integer, strFilename text)',
           'CREATE TABLE movie (idMovie integer primary key, idFile integer, c00 text, premiered text)',
           'CREATE TABLE videoversion (idFile INTEGER PRIMARY KEY, idMedia INTEGER, media_type TEXT, itemType INTEGER, idType INTEGER)')


class Case(unittest.TestCase):
    def setUp(self):
        held = tempfile.TemporaryDirectory()
        self.addCleanup(held.cleanup)
        self.folder = Path(held.name)


class Marks(Case):
    def setUp(self):
        super().setUp()
        self.userdata = self.folder / 'userdata'
        self.shared = self.userdata / 'addon_data' / check.SHARED
        (self.userdata / 'Database').mkdir(parents=True)
        base = sqlite3.connect(str(self.userdata / 'Database/MyVideos131.db'))
        for line in LIBRARY:
            base.execute(line)
        base.close()
        (self.userdata / 'guisettings.xml').write_text('<settings version="2"><setting id="musicplayer.crossfade">7</setting></settings>', encoding='utf-8')
        (self.userdata / 'favourites.xml').write_text('<favourites><favourite name="one before">x</favourite></favourites>', encoding='utf-8')
        check.put_marks(self.userdata)

    def test_all_are_found_and_nothing_of_the_person_is_replaced(self):
        self.assertEqual(check.lost_marks(self.userdata), [])
        self.assertEqual([one.get('name') for one in ET.parse(self.userdata / 'favourites.xml').getroot()], ['one before', check.MARK])

    def test_the_marks_are_what_the_app_itself_reads(self):
        import shared_files
        sys.path.insert(0, str(shared_files.LIB))
        import link_history, more_token, onboarding_state
        self.assertIn(check.LINK, link_history.load(str(self.shared)))
        self.assertEqual(more_token.read('premiumize', str(self.shared)), check.SIGN_IN)
        self.assertFalse(onboarding_state.pending(self.shared))

    def test_each_one_that_is_gone_is_named(self):
        def film():
            base = sqlite3.connect(str(self.userdata / 'Database/MyVideos131.db'))
            with base:
                base.execute('DELETE FROM movie')
            base.close()
        ways = {'the favourite': lambda: (self.userdata / 'favourites.xml').write_text('<favourites/>'), 'the film in the library': film,
                'the changed setting': lambda: (self.userdata / 'guisettings.xml').write_text('<settings/>'),
                'the link history': lambda: (self.shared / 'link-history.json').write_text('{"links": {}}'), 'the sign-in': lambda: (self.shared / 'premiumize.token').unlink()}
        gone = []
        for name, way in ways.items():
            way()
            gone.append(name)
            self.assertEqual(sorted(one.partition(' (')[0] for one in check.lost_marks(self.userdata)), sorted(gone))


class Looks(Case):
    def test_only_programs_out_of_the_apps_folder_count(self):
        text = '12|C:\\A\\Kodi Reimagined\\kodi.exe\n13|C:\\a\\kodi reimagined\\x\\Elementum.exe\r\n14|C:\\A\\Kodi Reimagined 2\\kodi.exe\n\n15|C:\\Windows\\explorer.exe'
        self.assertEqual(check.ours(text, 'C:\\A\\Kodi Reimagined\\'), {12: 'kodi.exe', 13: 'elementum.exe'})

    def test_what_ran_beside_setup_and_what_setup_said(self):
        text = '10:00:00.1|12|C:\\A\\kodi.exe\n10:00:00.1|9|C:\\Windows\\explorer.exe\n10:00:01.5|12|C:\\A\\kodi.exe\r\n10:00:01.5|77|C:\\T\\Kodi-Reimagined-Setup-x64.tmp\n'
        self.assertEqual(check.seen_running(text, 'C:\\A'), ['kodi.exe (12) 10:00:00.1 to 10:00:01.5', 'Kodi-Reimagined-Setup-x64.tmp (77) 10:00:01.5 to 10:00:01.5'])
        said = check.setup_words('\n'.join(['one: DeleteFile failed; code 5.'] + ['fine %d' % n for n in range(100)]))
        self.assertIn('one: DeleteFile failed; code 5.', said)
        self.assertEqual(said[-1], 'fine 99')
        self.assertNotIn('fine 30', said)

    def test_a_race_is_not_watched_and_shows_what_setup_said(self):
        data, said = self.folder / 'portable_data', []
        data.mkdir()
        (data / 'kodi.log').write_text('2027-01-01 16:21:21.357 T:1 info <general>: Stopping the application...\n', encoding='utf-8')
        log = self.folder / 'setup.log'

        class Setup(object):
            def __init__(self, line, **kw):
                self.line = line
                log.write_text('Message box (Abort/Retry/Ignore)\nfile x in use\n', encoding='utf-8')

            def wait(self, timeout=0):
                return 5
        with mock.patch.object(check.subprocess, 'Popen', side_effect=Setup) as popen, mock.patch.object(check.subprocess, 'run', return_value=mock.Mock(returncode=0)), \
                mock.patch.object(check, 'programs', return_value={7: 'kodi.exe'}), mock.patch.object(check, 'rpc', side_effect=OSError), mock.patch.object(check.time, 'sleep'), \
                mock.patch('builtins.print') as out:
            self.assertRaises(RuntimeError, check.run_setup, self.folder, ['setup.exe', '/relaunch=1'], self.folder, said.append, 0)
        self.assertEqual([call.args[0] for call in popen.call_args_list], [['setup.exe', '/relaunch=1', '/LOG=' + str(log)]])
        words = '\n'.join(str(call.args[0]) for call in out.call_args_list)
        self.assertIn('file x in use', words)
        self.assertIn('16:21:21.357', words)
        self.assertIn('running right after it: kodi.exe', said)

    def test_a_held_file_is_one_setup_replaces_and_windows_does_not_close_its_holder(self):
        self.assertEqual(check.HOLDS, {'held': 12, 'held-for-ever': None})
        self.assertNotIn(Path(check.HELD).suffix, ('.exe', '.dll', '.chm'))      # Inno Setup's CloseApplicationsFilter
        for what in check.HOLDS:
            self.assertIn(what, check.WHATS)

    def test_a_setup_that_must_give_up_is_red_when_it_says_it_went_well(self):
        for code in (0, 4):
            with mock.patch.object(check, 'programs', return_value={}), mock.patch.object(check, 'rpc', side_effect=OSError), mock.patch.object(check.subprocess, 'Popen') as popen, \
                    mock.patch('builtins.print'):
                popen.return_value.wait.return_value = code
                if code:
                    check.run_setup(self.folder, ['setup.exe'], self.folder, [].append, 0, gives_up=True)
                else:
                    self.assertRaises(RuntimeError, check.run_setup, self.folder, ['setup.exe'], self.folder, [].append, 0, gives_up=True)

    def test_a_version_that_is_not_whole_is_seen(self):
        for name in ('kodi.exe', 'addons/one/a.py', 'addons/one/__pycache__/a.pyc', 'portable_data/mine.txt'):
            (self.folder / name).parent.mkdir(parents=True, exist_ok=True)
            (self.folder / name).write_text('1')
        before = check.program_files(self.folder)
        self.assertEqual(sorted(before), ['addons/one/a.py', 'kodi.exe'])
        (self.folder / 'portable_data/mine.txt').write_text('2')
        self.assertEqual(check.changed(before, check.program_files(self.folder)), [])
        (self.folder / 'kodi.exe').write_text('2')
        (self.folder / 'addons/one/a.py').unlink()
        (self.folder / 'new.txt').write_text('2')
        self.assertEqual(check.changed(before, check.program_files(self.folder)), ['addons/one/a.py', 'kodi.exe', 'new.txt'])

    def test_python_errors_come_with_their_lines(self):
        self.assertEqual(check.python_errors('all well\n'), [])
        found = check.python_errors('a\nTraceback (most recent call last):\n  File "x.py"\nKeyError: 1\n')
        self.assertIn('KeyError: 1', found[0])

    def test_the_line_is_the_one_of_the_installed_updater(self):
        (self.folder / 'addons').mkdir()
        here = self.folder / 'addons' / check.ID
        import shutil
        shutil.copytree(ROOT / 'migration/windows' / check.ID, here, ignore=shutil.ignore_patterns('bin', 'lib*', '__pycache__'))
        line = check.app_command(self.folder, 'C:\\x\\Setup.exe')
        self.assertEqual((line[0], line[-1]), ('C:\\x\\Setup.exe', '/relaunch=1'))

    def test_what_a_safe_update_leaves_is_seen(self):
        with mock.patch.object(check, 'run_once', lambda: ['OneDrive']):
            self.assertEqual(check.after_an_ordinary_update(self.folder), [])
            (self.folder / '.update').mkdir()
            self.assertEqual(check.after_an_ordinary_update(self.folder), ['.update'])
        with mock.patch.object(check, 'run_once', lambda: ['KodiReimaginedUpdate']):
            self.assertEqual(len(check.after_an_ordinary_update(self.folder)), 2)


class NewSetup(Case):
    def github(self, **changed):
        digest = check.hashlib.sha256(b'setup').hexdigest()
        said = dict({'build': 241, 'setup_sha256': digest}, **changed)

        def answer(args):
            if args[0] == 'api':
                return json.dumps({'private': changed.get('private', True)})
            if args[1] == 'view':
                return json.dumps({'isDraft': changed.get('draft', False), 'targetCommitish': 'a' * 40, 'assets': [{'name': check.release.ASSET, 'digest': changed.get('digest', 'sha256:' + digest)}]})
            folder = Path(args[args.index('--dir') + 1])
            folder.mkdir(parents=True)
            (folder / check.release.ASSET).write_bytes(b'setup')
            (folder / 'windows-package-result.json').write_text(json.dumps(said), encoding='utf-8')
            return ''
        return answer

    def test_it_must_be_the_one_the_build_made(self):
        self.assertEqual(check.new_setup(self.folder / 'good', 241, self.github())[1], 'a' * 40)
        for n, changed in enumerate(({'build': 240}, {'setup_sha256': '0' * 64}, {'digest': 'sha256:' + '0' * 64}, {'digest': None}, {'draft': True}, {'private': False})):
            with self.subTest(changed=changed):
                self.assertRaises((RuntimeError, ValueError), check.new_setup, self.folder / str(n), 241, self.github(**changed))


class Zip(Case):
    def setUp(self):
        super().setUp()
        self.app = self.folder / 'app'
        for name, text in (('kodi.exe', 'x'), ('Start Reimagined.cmd', 'x'), ('unins000.exe', 'x'), ('unins000.dat', 'x'), ('portable_data/userdata/guisettings.xml', '<settings/>'),
                           ('windows-provenance.json', '{"google_client_configured": true}')):
            (self.app / name).parent.mkdir(parents=True, exist_ok=True)
            (self.app / name).write_text(text, encoding='utf-8')
        (self.app / 'portable_data/addons').mkdir()

    def test_it_is_whole_and_has_no_uninstaller(self):
        with zipfile.ZipFile(check.portable(self.app, self.folder / check.ZIP)) as archive:
            names = archive.namelist()
        self.assertFalse([name for name in names if 'unins' in name])      # run from a copy it would take the real app's icons and entry away
        for name in ('kodi.exe', 'Start Reimagined.cmd', 'portable_data/userdata/guisettings.xml', 'portable_data/addons/'):
            self.assertIn('Kodi-Reimagined/' + name, names)

    def test_a_started_install_or_one_without_google_is_refused(self):
        (self.app / 'portable_data/kodi.log').write_text('x')
        self.assertRaises(RuntimeError, check.portable, self.app, self.folder / 'a.zip')
        (self.app / 'portable_data/kodi.log').unlink()
        (self.app / 'windows-provenance.json').write_text('{"google_client_configured": false}')
        self.assertRaises(RuntimeError, check.portable, self.app, self.folder / 'b.zip')


class Where(Case):
    def test_it_never_runs_on_a_pc_somebody_uses(self):
        whole = {'GITHUB_ACTIONS': 'true', 'GITHUB_REPOSITORY': check.release.REPOSITORY, 'RUNNER_ENVIRONMENT': 'github-hosted', 'RUNNER_TEMP': str(self.folder)}
        with mock.patch.object(check.subprocess, 'run') as run, mock.patch.object(check.subprocess, 'Popen') as popen:
            for name in ('GITHUB_ACTIONS', 'GITHUB_REPOSITORY', 'RUNNER_ENVIRONMENT'):
                for what in check.WHATS:
                    with mock.patch.dict(os.environ, dict(whole, **{name: 'another'})):
                        self.assertRaises(SystemExit, check.main, what)
            run.assert_not_called()
            popen.assert_not_called()

    def test_the_workflow_is_for_the_private_repo_and_its_own_branch_only(self):
        text = (ROOT / '.github/workflows/windows-update-check.yml').read_text(encoding='utf-8')
        self.assertEqual(text.count("    if: ${{ github.repository == '%s' && " % check.release.REPOSITORY), text.count('runs-on:'))
        self.assertIn("branches: ['release/windows-*-check']", text)
        self.assertNotIn('upload-artifact', text)
        self.assertNotIn('GOOGLE', text)


if __name__ == '__main__':
    unittest.main()
