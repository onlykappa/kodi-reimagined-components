#!/usr/bin/env python3
"""1.6: what Sir took out stays out of the phone app, and an update clears it from a phone that has the app already (phone_leave_out.py, left_out.py)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock
import shared_files

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'scripts'), str(shared_files.LIB)]
import left_out             # noqa: E402
import p2p_switch           # noqa: E402
import phone_leave_out      # noqa: E402
import provider_addons      # noqa: E402
import retired_addons       # noqa: E402
import test_windows_leave_out as windows      # noqa: E402  its small copy of the old skin
out = phone_leave_out.shared
BOOT = 'service.kodi.ios.bootstrap'


def files(root):
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob('*') if p.is_file()}


class Case(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.addons = windows.package(self.root / 'package')
        shutil.rmtree(self.addons / out.ENGINE)      # no P2P on a phone
        for name in phone_leave_out.ADDONS:
            (self.addons / name).mkdir(exist_ok=True)
            (self.addons / name / 'addon.xml').write_text('<addon id="%s"/>' % name)
        self.home, self.profile = self.root / 'home', self.root / 'home/userdata'
        shutil.copytree(self.addons / out.SKIN, self.home / 'addons' / out.SKIN)      # the phone as it is before the update
        self.skin = self.home / 'addons' / out.SKIN
        self.boot = self.addons / BOOT
        self.boot.mkdir()
        self.said = []
        where = mock.patch.object(p2p_switch, 'windows', lambda: False)
        where.start()
        self.addCleanup(where.stop)

    def pack(self):
        note = phone_leave_out.run(self.addons)
        phone_leave_out.write(note, self.boot)
        phone_leave_out.check(self.addons)
        return note

    def start(self, rpc=lambda method, params: {'value': out.SKIN}):
        return left_out.run(self.boot, self.home, self.profile, rpc, self.said.append)


class Package(Case):
    def test_all_of_it_is_out_and_the_letters_for_japanese_and_chinese_stay(self):
        self.pack()
        there = {p.name for p in self.addons.iterdir()}
        self.assertFalse(there & set(phone_leave_out.ADDONS))
        self.assertEqual({p.name for p in (self.addons / out.FONT / 'resources').iterdir()}, set(out.CJK))

    def test_one_list_for_every_device(self):
        self.assertTrue(set(phone_leave_out.ADDONS) <= set(provider_addons.PHONE_DROPPED))
        self.assertEqual(set(provider_addons.PHONE_DROPPED) - set(provider_addons.PHONE_DROPPED_1_5), set(phone_leave_out.ADDONS))
        self.assertFalse(set(phone_leave_out.ADDONS) & {p['id'] for p in provider_addons.phone_lock()['packages']})

    def test_the_build_stops_when_a_part_comes_back_or_is_asked_for(self):
        self.pack()
        (self.addons / 'script.module.pytz').mkdir()
        self.assertRaises(ValueError, phone_leave_out.check, self.addons)
        (self.addons / 'script.module.pytz').rmdir()
        (self.addons / 'skin.x/1080i/New.xml').write_text('<texture>%s/a.png</texture>' % out.WEATHER)
        self.assertRaises(ValueError, phone_leave_out.check, self.addons)

    def test_a_changed_font_addon_stops_the_build_before_anything_is_taken_out(self):
        (self.addons / out.FILES[0]).unlink()
        before = files(self.addons)
        self.assertRaises(ValueError, phone_leave_out.run, self.addons)
        self.assertEqual(files(self.addons), before)

    def test_the_packer_runs_it_after_the_touch_pages_and_checks_the_finished_addons(self):
        text = (ROOT / 'scripts/build_customized_ipa.py').read_text(encoding='utf-8')
        order = ['_nav.patch_skin(skin)', 'phone_leave_out.run(addonroot)', 'provider_addons.drop_from_app(addonroot,system)', 'provider_addons.install(providers', 'phone_leave_out.check(addonroot)', 'ios_portrait.apply(target']
        places = [text.index(x) for x in order]
        self.assertEqual(places, sorted(places))


class Update(Case):
    def test_the_phones_own_skin_becomes_the_packages_once(self):
        mine = self.skin / '1080i/script-skinvariables-made.xml'      # Kodi's own rows, made on the phone
        mine.write_text('<includes/>')
        note = self.pack()
        gone = [n for n in note['gone'] if not n.startswith('portrait/')] + [n for n in note['gone'] if n.startswith('portrait/')]
        self.assertEqual(self.start(), len(gone) + len(note['changed']))
        have = files(self.skin)
        self.assertIsNotNone(have.pop('1080i/script-skinvariables-made.xml'))
        self.assertEqual(have, files(self.addons / out.SKIN))
        self.assertEqual(self.start(), 0)
        self.assertFalse((self.profile / 'addon_data' / BOOT / 'left-out-backup').exists())      # everything was as the last package had it

    def test_a_page_somebody_changed_is_kept_beside_it(self):
        page = self.skin / '1080i/Includes_Hubs.xml'
        page.write_text('mine')
        self.pack()
        self.start()
        self.assertEqual((self.profile / 'addon_data' / BOOT / 'left-out-backup/1080i/Includes_Hubs.xml').read_text(), 'mine')
        self.assertEqual(page.read_bytes(), (self.addons / out.SKIN / '1080i/Includes_Hubs.xml').read_bytes())

    def test_copies_kodi_put_there_go_and_what_a_persons_addon_needs_stays(self):
        for name, needs in ((out.WEATHER, ''), ('script.module.arrow', ''), ('script.module.pytz', ''), ('plugin.mine', '<import addon="script.module.pytz"/>')):
            (self.home / 'addons' / name).mkdir()
            (self.home / 'addons' / name / 'addon.xml').write_text('<addon id="%s"><requires>%s</requires></addon>' % (name, needs))
        saved = self.profile / 'addon_data/script.module.arrow/settings.xml'
        saved.parent.mkdir(parents=True)
        saved.write_text('kept')
        self.pack()
        self.start()
        self.assertEqual({p.name for p in (self.home / 'addons').iterdir()}, {out.SKIN, 'plugin.mine', 'script.module.pytz'})
        self.assertEqual(saved.read_text(), 'kept')

    def test_the_first_start_of_a_new_install_and_windows_have_nothing_to_do(self):
        self.pack()
        shutil.rmtree(self.skin)
        self.assertEqual(self.start(), 0)
        self.assertFalse((self.profile / 'addon_data' / BOOT / left_out.MARKER).exists())
        (self.boot / left_out.NOTE).unlink()
        self.assertEqual(self.start(), 0)

    def test_a_failure_is_tried_again(self):
        self.pack()
        with mock.patch.object(retired_addons, 'remove_dropped_once', lambda *a, **k: 'waiting'):
            self.start()
        self.assertFalse((self.profile / 'addon_data' / BOOT / left_out.MARKER).exists())
        self.start()
        self.assertTrue((self.profile / 'addon_data' / BOOT / left_out.MARKER).exists())

    def test_a_name_that_leads_out_of_the_skin_is_refused(self):
        outside = self.home / 'addons/mine.txt'
        outside.write_text('stays')
        for name in ('../mine.txt', '/mine.txt', '1080i/../../mine.txt', ''):
            (self.boot / left_out.NOTE).write_text(json.dumps({'addons': [], 'gone': [name], 'changed': {}}))
            self.assertRaises(ValueError, self.start)
        self.assertEqual(outside.read_text(), 'stays')

    def test_it_runs_before_the_pages_are_looked_at_and_the_skin_is_loaded_again(self):
        text = (shared_files.BOOT / 'service.py').read_text(encoding='utf-8')
        self.assertLess(text.index('cleared=left_out.run('), text.index('navigation=upgrade(home,profile)'))
        self.assertIn("(navigation.get('changed_files') or cleared) and xbmc.getSkinDir()==FUSE", text)


if __name__ == '__main__':
    unittest.main()
