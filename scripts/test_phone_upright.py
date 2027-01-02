"""An iPhone's pages stay upright while a film holds it sideways: Kodi's change (migration/ios-portrait/phone_upright.py). Reads text only: no Kodi source, no Mac."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import hashlib, json, re, sys, tempfile, unittest
from pathlib import Path
sys.dont_write_bytecode = True
IOS = Path(__file__).resolve().parents[1] / 'migration/ios-portrait'
sys.path.insert(0, str(IOS))
import ipad_turn
import phone_upright

PATCH = (IOS / 'kodi-21.3-portrait.patch').read_text(encoding='utf-8')


def before(name):
    """What the patch shows of this file, with the iPad's change in."""
    section = re.search(r'diff --git a/%s .*?(?=\ndiff --git |\Z)' % re.escape(name), PATCH, re.S)[0]
    return ipad_turn.turned(name, '\n'.join(line[1:] for line in section.split('\n') if line == '' or line[0] in ' +' and not line.startswith('+++')) + '\n')


class Kodi(unittest.TestCase):
    def setUp(self):
        self.screen, self.told = (phone_upright.turned(name, before(name)) for name in (ipad_turn.CONTROLLER, ipad_turn.BUILTINS))

    def test_an_iphone_says_that_it_turned_before_the_pages_are_laid_out(self):
        turn = self.screen[self.screen.index('static void ApplyRotatedScreen(void*)'):]
        self.assertIn('  if (!OnTablet() || s_tabletTurns)\n    KODI_IOS::TabletScreenTurned();\n', turn)
        self.assertLess(turn.index('UpdateResolutions()'), turn.index('TabletScreenTurned()'))      # the new size is known
        self.assertLess(turn.index('TabletScreenTurned()'), turn.index('SetVideoResolution('))      # nothing is laid out yet

    def test_what_it_sets_is_android_s_rule(self):
        says = self.told[self.told.index('void TabletScreenTurned()\n'):self.told.index('static int ReimaginedTurn')]
        self.assertIn('SetPhoneSideways(sideways);', says)
        self.assertRegex(says, r'if \(!sideways && ADDON::CSkinInfo::TakeWaitingReload\(\)\)\n  \{\n    CLog::Log\(LOGINFO, "%s[^"]*"\);\n.*"ReloadSkin"\);\n  \}' % re.escape(phone_upright.SAID))
        pages = ''.join(new for _, _, new in ipad_turn.PAGES)
        self.assertIn('s_phoneSideways && target.iWidth > target.iHeight', pages)
        self.assertIn('if (!s_phoneSideways || s_pagesSideways)\n    return false;', pages)

    def test_the_rest_of_an_ipad_and_an_iphone_is_as_it_was(self):
        for name, after in ((ipad_turn.CONTROLLER, self.screen), (ipad_turn.BUILTINS, self.told)):
            old = before(name)
            self.assertEqual(after.replace('if (!OnTablet() || s_tabletTurns)', 'if (s_tabletTurns)').count('\n') - old.count('\n'), 3 if name == ipad_turn.BUILTINS else 2, name)
            for left, right in ('{}', '()'):
                self.assertEqual(after.count(left) - after.count(right), old.count(left) - old.count(right), name)
            with self.assertRaises(ValueError):
                phone_upright.turned(name, after)                       # never twice
        self.assertIn('&& KODI_IOS::TabletTurns())\n    ADDON::CSkinInfo::SetPagesSideways', self.told)       # an iPhone never takes the folder for a sideways iPad

    def test_only_the_iphone_s_build_takes_it_after_the_ipad_s_change(self):
        script = (IOS / 'build-kodi-ios.sh').read_text(encoding='utf-8')
        places = [script.index(part) for part in ('kodi-21.3-locks-for-r46.patch"\n# The letters', ' apply "$HERE/kodi-21.3-letters-for-r46.patch"', 'python3 -B "$HERE/ipad_turn.py" "$SRC"', 'python3 -B "$HERE/phone_upright.py" "$SRC"',
                                                  'python3 -B "$HERE/read_hold.py" "$SRC"', 'xcodebuild')]
        self.assertEqual(places, sorted(places))
        self.assertIn('"$OUT/phone-upright.sha256"', script)
        for path in (IOS.parent / 'android').rglob('*.sh'):
            self.assertNotIn('phone_upright', path.read_text(encoding='utf-8'))

    def test_the_lock_knows_every_file_that_goes_into_the_pinned_kodi(self):
        lock = json.loads((IOS / 'source-lock.json').read_text(encoding='utf-8'))
        script = (IOS / 'build-kodi-ios.sh').read_text(encoding='utf-8')
        files = {'patch': 'kodi-21.3-portrait.patch', 'locks': 'kodi-21.3-locks-for-r46.patch', 'letters': 'kodi-21.3-letters-for-r46.patch',
                 'ipad_turn': 'ipad_turn.py', 'phone_upright': 'phone_upright.py', 'read_hold': 'read_hold.py'}
        self.assertEqual(set(re.findall(r'^(?:git -C "\$SRC" apply|python3 -B) "\$HERE/([\w.-]+)"', script, re.M)), set(files.values()))
        for key, name in files.items():
            self.assertEqual(lock[key + '_sha256'], hashlib.sha256((IOS / name).read_bytes()).hexdigest(), name)
        check = (IOS.parents[1] / '.github/workflows/kodi-ios-portrait.yml').read_text(encoding='utf-8')
        for name in files.values():
            self.assertEqual(check.count("- 'migration/ios-portrait/%s'" % name), 2, name)      # a changed one starts the build, on a pull request and on main

    def test_nothing_is_written_when_one_place_moved(self):
        with tempfile.TemporaryDirectory() as folder:
            files = {Path(folder) / ipad_turn.CONTROLLER: before(ipad_turn.CONTROLLER), Path(folder) / ipad_turn.BUILTINS: 'moved\n'}
            for path, text in files.items():
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(text, encoding='utf-8')
            with self.assertRaises(ValueError):
                phone_upright.apply(folder)
            self.assertEqual([path.read_text(encoding='utf-8') for path in files], list(files.values()))


if __name__ == '__main__':
    unittest.main()
