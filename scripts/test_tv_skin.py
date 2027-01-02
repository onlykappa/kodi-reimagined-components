"""An Apple TV's app folder can't be written: what then becomes of the skin (migration/tv/service/tv_skin.py). The wide service's own build step, changed as tv_payload.py changes it, against a
made-up Kodi. The real closed folder is tried in Apple's simulator (tv_simulator.py)."""
import ast
import json
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'scripts'), str(ROOT / 'migration/tv/service')]
import tv_payload
import tv_skin

VERSIONS = {'skin': '3.4.8', 'package': '1.0.0', 'nodes': 'r1'}


def service():
    text = (ROOT / tv_payload.WIDE / 'service.py').read_text(encoding='utf-8')
    for old, new in tv_payload.OWN_SKIN:
        text = tv_payload.once(text, old, new, 'service.py')
    module = types.ModuleType('tv_service')
    module.__file__ = str(ROOT / tv_payload.WIDE / 'service.py')
    exec(compile(text, 'service.py', 'exec'), module.__dict__)
    return module


class OwnSkin(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.service = service()

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root, self.home = Path(folder.name) / 'app', Path(folder.name) / 'person'
        self.theirs, self.mine = self.root / 'addons' / tv_skin.SKIN, self.home / 'addons' / tv_skin.SKIN
        self.profile = self.home / 'userdata'
        for path, text in ((self.theirs / 'addon.xml', '<addon id="skin.arctic.fuse.3" version="3.4.8"/>'), (self.theirs / '1080i/Home.xml', 'the package'),
                           (self.root / 'addons' / self.service.ID / 'addon.xml', '<addon version="1.0.0"/>'), (self.root / 'windows-manifest.json', 'build 1')):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
        self.nodes = self.profile / 'addon_data/script.skinvariables'
        (self.nodes / 'nodes' / tv_skin.SKIN).mkdir(parents=True)
        self.rows('as shipped')
        (self.nodes / (tv_skin.SKIN + '-viewtypes.json')).write_text('{"a": 1}')
        self.new_package()
        self.stamp = self.profile / tv_skin.STAMP
        self.stamp.parent.mkdir(parents=True)
        self.stamp.write_text(json.dumps(dict(VERSIONS, baked=True)))
        self.taken, self.takes, self.asked, self.said, self.built = self.theirs, True, [], [], []
        self.closed = True
        write, trial = self.service.atomic, tv_skin.open_to_us

        def atomic(path, value):
            if self.closed and self.theirs in Path(path).parents:
                raise PermissionError(1, 'Operation not permitted', str(path))
            write(path, value)

        def builtin(command, wait=False):
            self.asked.append(command)
            if command == 'UpdateLocalAddons':
                self.taken = self.mine if self.takes and self.mine.exists() else self.theirs
        self.xbmc = types.ModuleType('xbmc')
        self.xbmc.__dict__.update(executebuiltin=builtin, Monitor=lambda: types.SimpleNamespace(waitForAbort=lambda _: False), log=lambda *_: None, LOGINFO=1, LOGWARNING=2, getSkinDir=lambda: tv_skin.SKIN,
                                  getInfoLabel=lambda _: '', getCondVisibility=lambda _: True)
        at = {'special://xbmc/': self.root, 'special://home/': self.home, 'special://profile/': self.profile}
        vfs, addon, startup = (types.ModuleType(name) for name in ('xbmcvfs', 'xbmcaddon', 'startup'))
        vfs.translatePath = lambda path: str(at.get(path, path))
        addon.Addon = lambda _: types.SimpleNamespace(getAddonInfo=lambda _: str(self.taken))
        startup.generate = lambda skin, *_: self.built.append(Path(skin))
        for patch in (mock.patch.dict(sys.modules, {'xbmc': self.xbmc, 'xbmcvfs': vfs, 'xbmcaddon': addon, 'startup': startup}), mock.patch.object(self.service, 'atomic', atomic),
                      mock.patch.object(tv_skin, 'open_to_us', lambda folder: not self.closed and trial(folder))):
            patch.start()
            self.addCleanup(patch.stop)

    def rows(self, text):
        (self.nodes / 'nodes' / tv_skin.SKIN / 'skinvariables-shortcut-homewidgets.json').write_text(json.dumps([{'label': text}]))

    def new_package(self):
        self.key = self.service.rows_key(self.nodes)
        self.assertEqual(64, len(self.key))
        (self.theirs / tv_skin.MARK).write_text(json.dumps(dict(VERSIONS, baked=True, rows=self.key)))

    def start(self):
        return self.service.build_skin_includes(self.xbmc, self.root, self.profile, self.xbmc.Monitor(), self.said.append)

    def test_a_first_start_and_the_next_build_nothing(self):
        """Before: the mark could not be written, and all pages were built at every start."""
        for _ in range(3):
            self.assertFalse(self.start())
        self.assertEqual(([], [], False), (self.built, self.asked, self.mine.exists()))
        self.assertEqual(self.theirs, tv_skin.now())

    def test_ready_made_pages_that_do_not_say_their_rows(self):
        (self.theirs / tv_skin.MARK).write_text(json.dumps(dict(VERSIONS, baked=True)))
        for _ in range(3):
            self.assertFalse(self.start())
        self.assertEqual([], self.built)

    def test_who_changes_a_row_gets_a_copy_once(self):
        self.start()
        self.rows('my own')
        for _ in range(2):
            self.assertEqual(self.mine, tv_skin.own(self.said.append))
        self.assertEqual((['UpdateLocalAddons'], 1, self.mine), (self.asked, sum(line.startswith('Kodi TV') for line in self.said), tv_skin.now()))
        (self.mine / '1080i/Home.xml').write_text('mine')
        self.assertEqual('the package', (self.theirs / '1080i/Home.xml').read_text())
        self.assertFalse(self.start())      # the next start: the pages do not have to be built for it, as on a PC
        self.assertEqual([], self.built)
        self.assertEqual([self.mine.name], [p.name for p in self.mine.parent.iterdir()])

    def test_an_update_brings_its_pages_into_the_copy(self):
        self.start()
        tv_skin.own(self.said.append)
        (self.mine / '1080i/Home.xml').write_text('mine')
        self.assertFalse(tv_skin.renew(self.said.append))
        (self.root / 'windows-manifest.json').write_text('build 2')
        (self.theirs / '1080i/Home.xml').write_text('the new package')
        self.assertEqual(self.theirs, tv_skin.now())
        self.assertTrue(tv_skin.renew(self.said.append))
        self.assertEqual(('the new package', self.mine, 'ReloadSkin()'), ((self.mine / '1080i/Home.xml').read_text(), tv_skin.now(), self.asked[-1]))
        self.assertFalse(tv_skin.renew(self.said.append))

    def test_no_room_for_the_new_pages(self):
        tv_skin.own(self.said.append)
        (self.root / 'windows-manifest.json').write_text('build 2')
        with mock.patch.object(tv_skin.shutil, 'copytree', side_effect=OSError(28, 'No space left on device')):
            self.assertTrue(tv_skin.renew(self.said.append))
        self.assertEqual((False, self.theirs, self.theirs), (self.mine.exists(), self.taken, tv_skin.now()))

    def test_the_new_copy_cannot_take_the_old_ones_place(self):
        """The old one goes back where it stood."""
        tv_skin.own(self.said.append)
        (self.mine / '1080i/Home.xml').write_text('mine')
        real = tv_skin.os.replace

        def refused(source, target):
            if target == str(self.mine) and (Path(source) / '1080i/Home.xml').read_text() != 'mine':
                raise PermissionError(1, 'Operation not permitted')
            real(source, target)
        with mock.patch.object(tv_skin.os, 'replace', refused):
            self.assertRaises(OSError, tv_skin.copy, self.theirs, self.mine)
        self.assertEqual(('mine', [self.mine.name]), ((self.mine / '1080i/Home.xml').read_text(), [p.name for p in self.mine.parent.iterdir()]))

    def test_the_start_waits_only_for_the_draw(self):
        """The system cleared the copy of a person with own rows: the draw goes into a new one, and the start must look there."""
        text = (ROOT / tv_payload.WIDE / 'home_rows.py').read_text(encoding='utf-8')
        edits = next(node for node in ast.walk(ast.parse((ROOT / 'scripts/tv_payload.py').read_text(encoding='utf-8')))
                     if isinstance(node, ast.Call) and node.args and ast.unparse(node.args[0]).endswith("'home_rows.py'"))
        for pair in edits.args[1:]:
            text = tv_payload.once(text, *ast.literal_eval(pair), 'home_rows.py')
        rows = types.ModuleType('tv_home_rows')
        exec(compile(text, 'home_rows.py', 'exec'), rows.__dict__)
        rounds = []
        rows._places, rows._trakt = (lambda: (str(self.taken), str(self.profile), '')), (lambda _: False)
        rows.needed = lambda skin, *_: not (Path(skin) / '1080i/Home.xml').read_text() == 'mine'

        def wait(_):
            rounds.append(1)
            if len(rounds) == 3:
                tv_skin.own(self.said.append)
                (self.mine / '1080i/Home.xml').write_text('mine')
            return False
        self.assertTrue(rows.at_start(self.xbmc, types.SimpleNamespace(waitForAbort=wait), self.said.append))
        self.assertEqual(3, len(rounds))

    def test_pages_that_must_be_built_go_into_the_copy(self):
        self.rows('from an older version')
        self.stamp.write_text(json.dumps(dict(VERSIONS, package='0.9')))
        self.assertTrue(self.start())
        self.assertEqual([self.mine], self.built)
        self.assertEqual(VERSIONS, json.loads((self.mine / tv_skin.MARK).read_text()))
        self.assertFalse(self.start())
        self.assertEqual(1, len(self.built))

    def test_a_copy_kodi_does_not_take_goes_again(self):
        self.takes = False
        self.assertRaises(RuntimeError, tv_skin.own, self.said.append)
        self.assertEqual((False, []), (self.mine.exists(), self.said))

    def test_an_open_folder_stays_the_only_one(self):
        """Android and the rig."""
        self.closed = False
        self.assertEqual(self.theirs, tv_skin.own(self.said.append))
        self.assertFalse(self.start())
        self.assertEqual(VERSIONS, json.loads((self.theirs / tv_skin.MARK).read_text()))
        self.assertEqual([[], False], [self.asked, self.mine.exists()])
        self.assertEqual([], list((self.theirs / '1080i').glob(tv_skin.ASIDE + '*')))


if __name__ == '__main__':
    unittest.main(verbosity=1)
