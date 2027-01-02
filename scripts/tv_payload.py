"""The app for a TV: the wide pages (the Windows version's) on any Kodi 21.3, for a remote alone. Plan: the vault's Version 1.6/TV version, plan.md.

  tv_payload.py --core KODI --output NEW_DIR [--parts DIR] [--rig]

It copies this checkout, changes only the copy, runs the same steps as the Windows package on it and turns the result into a TV app. Later fixes to the shared and wide files reach the TV
by themselves; where the TV needs something else, an exact text is asked for and a changed one stops the build.

--core   Kodi's own `addons`, `system` and `media`: a folder, or the official Android APK
--parts  a folder where downloaded parts are kept for the next build (each is still checked against its pinned number)
--rig    for a Windows Kodi on a desk: the program files of --core come along
NEW_DIR/app is the finished app. Not in it: accounts, the torrent engine and its search add-on, AirPlay from a PC, the PC's updater."""
import argparse
import ast
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
import zipfile

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / 'scripts') not in sys.path:
    sys.path.insert(0, str(ROOT / 'scripts'))
import shared_files
import tv_keys
import tv_questions

WIDE = 'migration/windows/service.kodi.windows.bootstrap'
TV = ROOT / 'migration/tv'
FOLDERS = ('addons', 'system', 'media')
DROPPED = ('plugin.video.elementum', 'script.elementum.burst')      # no peer-to-peer on a TV
UNUSED = ('service.xbmc.versioncheck',)      # Kodi's own check for a newer Kodi starts an outside program and froze Android 14 while stopping (TV rig run 51474661336)
# What a new profile starts with. A PC gets these from portable_data; Android gives the app an empty profile, so they are Kodi's own defaults here.
DEFAULTS = {'lookandfeel.skin': ('skin.estuary', 'skin.arctic.fuse.3'), 'general.addonupdates': ('0', '1'), 'filelists.showparentdiritems': ('true', 'false')}
# Start-up parts of the wide service that ask Windows itself: the engine, AirPlay, the PC's updates, its notices and its graphics card. Each is a `try` of its own; the whole of it goes.
NOT_HERE = ('elementum_stale', 'engine_job', 'cast_space', 'airplay_client', 'airplay_prewarm', 'gpu_probe', 'windows_alerts', 'safe_update_win')
# Jobs of the wide service for a PC alone: its engine, the note for its installer, and Kodi's version check, which is not in the TV app.
PC_ONLY = ('shut_engine', 'started_well', 'no_version_check')
# The first start: tv_start.py says why.
FIRST_START = (
    ("            seed_skin(xbmc, root, profile, log)\n", "            import tv_start\n            tv_start.steady(lambda: seed_skin(xbmc, root, profile, log), monitor, log)\n"),
    ("        welcome(xbmc, xbmcgui, root, profile, monitor, early=True)\n",
     "        import tv_start\n        tv_start.sheet(lambda: welcome(xbmc, xbmcgui, root, profile, monitor, early=True), xbmc, xbmcgui.Window(10000), monitor, lambda text: xbmc.log(text, xbmc.LOGINFO))\n"),
)
# What the wide service writes into the skin: tv_skin.py says where a TV puts it.
OWN_SKIN = (
    ("        skin = Path(root) / 'addons' / SKIN\n        versions = ", "        import tv_skin\n        skin = tv_skin.now()\n        versions = "),
    ("                atomic(stamp, versions)\n                atomic(built, versions)\n", "                atomic(stamp, versions)\n                tv_skin.mark(atomic, built, versions)\n"),
    ("            atomic(stamp, versions)\n            atomic(built, versions)\n        if done:", "            if tv_skin.mark(atomic, built, versions):\n                atomic(stamp, versions)\n        if done:"),
    ("        began = time.monotonic()\n        shared_startup.generate(", "        skin = tv_skin.own(log, load=True)\n        built = skin / INCLUDES_MARK\n        began = time.monotonic()\n        shared_startup.generate("),
    ("tab_preview.publish(xbmcgui.Window(10000), os.path.join(str(root), 'addons', SKIN, '1080i')", "tab_preview.publish(xbmcgui.Window(10000), str(__import__('tv_skin').now() / '1080i')"),
    ("args=(xbmc, _vfs, gentle, os.path.join(str(root), 'addons', SKIN, '1080i')", "args=(xbmc, _vfs, gentle, str(__import__('tv_skin').now() / '1080i')"),
)
STARTS = "    monitor = xbmc.Monitor()\n"
BEGIN = """    for _name, _begin in (('tv_room', lambda part: threading.Thread(target=part.make, args=(xbmc, _say), name='kodi-tv-room', daemon=True).start()),
                          ('tv_quit', lambda part: _KEEP.append(part.watch(xbmc, _say))),
                          ('tv_profile', lambda part: part.seed(root, profile, xbmc.executebuiltin, _say)),
                          ('tv_skin', lambda part: part.renew(_say))):
        try:
            _begin(__import__(_name))
        except Exception as error:      # one that fails takes nothing else with it
            xbmc.log('Kodi TV: %s: %s%s' % (_name, type(error).__name__, where(error)), xbmc.LOGWARNING)
"""
BEFORE = "def run():\n    import xbmc, xbmcgui, xbmcvfs\n"
SAY = "_KEEP = []      # TV: Kodi calls these as long as they live\n\n\n" + BEFORE + "    import threading\n    _say = lambda text: xbmc.log(text, xbmc.LOGINFO)\n"
# The app says "this PC" in many places; its words are found by their English, so the words themselves are changed where they come out (words()).
SAID = (('this PC', 'this TV'), ('This PC', 'This TV'), ('the PC', 'the TV'), ('The PC', 'The TV'), ('your PC', 'your TV'), ('this iPhone', 'this TV'), ('This iPhone', 'This TV'))


def once(text, old, new, where):
    if text.count(old) != 1:
        raise ValueError('%s changed: look at what the TV changes there (%s)' % (where, old.strip()[:70]))
    return text.replace(old, new)


def edit(path, *pairs):
    text = path.read_text(encoding='utf-8')
    for old, new in pairs:
        text = once(text, old, new, path.name)
    path.write_text(text, encoding='utf-8', newline='')


def without_parts(text, names):
    """The source without the `try` statements that begin one of these modules. Each has to be there."""
    gone, left = set(), set(names)
    for node in ast.walk(ast.parse(text)):
        if isinstance(node, ast.Try):
            here = {a.name for step in node.body if isinstance(step, ast.Import) for a in step.names} & set(names)
            if here:
                left -= here
                gone.add((node.lineno, node.end_lineno, node.col_offset))
    if left:
        raise ValueError('The wide service changed: no start of its own for ' + ', '.join(sorted(left)))
    lines = text.splitlines(True)
    for first, last, indent in sorted(gone, reverse=True):
        lines[first - 1:last] = [' ' * indent + 'pass      # TV: nothing of this here\n']
    text = ''.join(lines)
    compile(text, 'service.py', 'exec')
    return text


def without_body(text, name):
    """The same source, and this function of it does nothing."""
    found = [n for n in ast.parse(text).body if isinstance(n, ast.FunctionDef) and n.name == name]
    if len(found) != 1:
        raise ValueError('The wide service changed: no ' + name)
    lines = text.splitlines(True)
    lines[found[0].body[0].lineno - 1:found[0].end_lineno] = ['    return None      # TV: nothing of this here\n']
    return ''.join(lines)


def service(copy):
    wide = copy / WIDE
    path = wide / 'service.py'
    text = without_parts(path.read_text(encoding='utf-8'), NOT_HERE)
    for name in PC_ONLY:
        text = without_body(text, name)
    for old, new in FIRST_START + OWN_SKIN:
        text = once(text, old, new, path.name)
    text = once(text, BEFORE, SAY, path.name)
    text = once(text, STARTS, STARTS + BEGIN, path.name)
    text = once(text, '        import card_focus\n', "        import tv_page\n        threading.Thread(target=tv_page.run, args=(xbmc, monitor, log), name='kodi-tv-page', daemon=True).start()      # the show page follows the remote\n        import card_focus\n", path.name)
    compile(text, path.name, 'exec')
    path.write_text(text, encoding='utf-8', newline='')
    for part in sorted((TV / 'service').glob('*.py')):
        shutil.copy2(part, wide / part.name)
    edit(wide / 'home_rows.py', ("        skin, profile, lib = _places()\n", "        skin, profile, lib = _places()\n        import tv_skin\n        skin = str(tv_skin.own(lambda text: xbmc.log(text, xbmc.LOGINFO)))\n"),
         # the copy may only come now: looked at in its old place, the start would wait its whole 12 seconds
         ("            if monitor.waitForAbort(0.25) or not needed(skin, profile, _trakt(xbmc)):\n", "            if monitor.waitForAbort(0.25) or not needed(str(__import__('tv_skin').now()), profile, _trakt(xbmc)):\n"))
    edit(wide / 'runtime.py', ("('vpn_reminder',vpn_reminder),", ''))      # torrent add-ons a person installs: not on a TV
    edit(wide / 'addons_data.py', ("INTEGRATED = ('plugin.video.elementum', 'script.elementum.burst', ", 'INTEGRATED = ('))
    edit(shared_files.find('navigation', copy), ("raise RuntimeError('Skin preference readback failed')", "raise RuntimeError('Skin preference readback failed: ' + str(id))"))      # the log names it
    edit(wide / 'addon_selfupdate.py', ("IDS = tuple(i for feed in FEEDS for i in feed['ids'])", "FEEDS = tuple(feed for feed in FEEDS if not set(feed['ids']) & set(%r))      # TV: not in the app\nIDS = tuple(i for feed in FEEDS for i in feed['ids'])" % (DROPPED,)))


def locks(copy):
    """Android 14 refuses locks on the shared storage where Kodi keeps its profile: the lock files go to the app's own (android_lock.py, the phones' answer). Anywhere else nothing changes."""
    import android_payload
    shutil.copy2(ROOT / 'migration/android/bootstrap/android_lock.py', copy / shared_files.OLD / 'base/android_lock.py')
    for name, old, new in android_payload.LOCKS:
        edit(shared_files.find(name, copy), (old, new))


def words(copy):
    """What the app says about the device it is on. Its English is also the key to the other languages, so the keys stay and the words change where they are given out; the wide pages take
    theirs from Kodi's language files by number, and those are changed."""
    def tv(text):
        for old, new in SAID:
            text = text.replace(old, new)
        return text
    folder = copy / WIDE / 'resources/language'
    english = folder / 'resource.language.en_gb/strings.po'
    shutil.copy2(english, folder / 'english.po')
    for path in sorted(folder.glob('resource.language.*/strings.po')):
        lines = path.read_text(encoding='utf-8').splitlines(True)
        path.write_text(''.join(tv(line) if line.startswith('msgid ' if path == english else 'msgstr ') else line for line in lines), encoding='utf-8', newline='')
    edit(shared_files.find('reimagined_words', copy),
         ("SOURCE = 'resources/language/resource.language.en_gb/strings.po'", "SOURCE = 'resources/language/english.po'      # TV: the English the code says; the file Kodi reads says TV"),
         ("    try:\n        return _lookup(english, ctx) or english\n    except Exception:       # no Kodi (tests, build host), or the add-on is not there: English\n        return english\n",
          "    try:\n        return _tv(_lookup(english, ctx) or english)\n    except Exception:       # no Kodi (tests, build host), or the add-on is not there: English\n        return _tv(english)\n"
          "\n\ndef _tv(text):\n    if not isinstance(text, str):      # a page may hand over (word, what it means)\n        return text\n    for old, new in %r:\n        text = text.replace(old, new)\n    return text\n" % (SAID,)))


def signin(copy):
    """The sign-in card for a TV: a picture to scan and the code (migration/tv/ui/signin.py, tv_code.py), and each service's address for the picture."""
    shutil.copy2(TV / 'ui/signin.py', copy / 'migration/windows/ui/signin.py')
    shutil.copy2(TV / 'shared/tv_code.py', copy / shared_files.OLD / 'accounts/tv_code.py')
    edit(shared_files.find('signin_sheet', copy),
         ("                for key, value in props.items():\n", "                import tv_code\n                tv_code.show(self, block.get('url') or '')\n                for key, value in props.items():\n"),
         ('self.setFocusId(OPEN if can_open else CANCEL)', 'self.setFocusId(CANCEL)'))
    for name, line in (('debrid_signin_ui', "else PAGE   # AllDebrid's own address for this code, else its pin page\n"), ('torbox_signin_ui', "else 'https://torbox.app/oauth/device'\n"),
                       ('more_signin_ui', "else 'https://' + service.PAGE\n")):
        edit(shared_files.find(name, copy), (line, line + "        spec['signin']['url'] = where['url']\n"))
    edit(shared_files.find('simkl_signin_ui', copy), ("        picked = choose(pin_spec(pin['user_code'], pin.get('expires_in') or 900, can_open=open_link is not None))\n",
         "        sheet = pin_spec(pin['user_code'], pin.get('expires_in') or 900)\n        sheet['signin']['url'] = url\n        picked = choose(sheet)\n"))
    edit(shared_files.find('tmdb_signin', copy), ("                    self.getControl(204).setLabel(signin_dialogs.spaced(code))\n",
         "                    self.getControl(204).setLabel('[B]%s[/B]' % code)\n                    import tv_code\n                    tv_code.show(self, 'https://trakt.tv/activate/' + str(code))\n"))
    google = shared_files.find('google_direct', copy)      # Google's own sign-in for TVs: a code in place of a browser on this device
    google.write_text(google.read_text(encoding='utf-8').rstrip('\n') + '\n' + (TV / 'shared/google_code.py').read_text(encoding='utf-8'), encoding='utf-8', newline='')


def setup(copy):
    """What the first start and Settings ask for on a TV: not the home network (it only serves the VPN check for peer-to-peer), and no sentence about a P2P VPN or Windows."""
    edit(shared_files.find('firstrun', copy), ("('MORE', ('home', 'subtitles', 'notify'))", "('MORE', ('subtitles', 'notify'))"),
         ("COUNTED_WINDOWS = ('alldebrid', 'drive', 'trakt', 'home')", "COUNTED_WINDOWS = ('alldebrid', 'drive', 'trakt')"))
    edit(shared_files.find('setup_items', copy), ("WINDOWS_ORDER = ('drive', 'alldebrid', 'home', 'trakt', 'subtitles', 'notify')", "WINDOWS_ORDER = ('drive', 'alldebrid', 'trakt', 'subtitles', 'notify')"))
    edit(copy / 'migration/windows/ui/onboarding.py', ("HOME = KEYS.index('home')", 'HOME = -1      # TV: no such row'),
         ("X('No debrid service? A P2P VPN works too; sources start a little slower. Windows may ask to let Kodi use the network. Choose Allow.')", "''"))
    # the library's round looks for finished torrents; without an engine that is an error line in the log every 16 seconds
    edit(copy / shared_files.OLD / 'base/start/service.py', ("  try:\n   torrents=[] if __import__('engine_want').off()", "  try:\n   raise ImportError('no engine on a TV')\n   torrents=[] if __import__('engine_want').off()"))


def leaving(copy):
    """The exit card on a TV: Quit Kodi or Cancel. There is no taskbar to hide in, and an app cannot start itself again there."""
    edit(copy / 'migration/windows/ui/exitcard.py',
         ("'Close hides Kodi to the taskbar. Quit ends it.' if not busy else 'Your accounts, library and settings are kept.'", "'Your accounts, library and settings are kept.'"),
         ("    body += _pill(close, y, p.WHITE, 'Close', cancel, restart, True)\n    body += _pill(restart, y + 96, p.SURFACE2, 'Restart', close, quit_)\n"
          "    body += _pill(quit_, y + 192, RED, 'Quit Kodi', restart, cancel)\n    body += _link(cancel, y + 288, 'Cancel', quit_, close)\n    height = y + 288 + 60 + 40\n",
          "    body += _pill(quit_, y, RED, 'Quit Kodi', cancel, cancel)\n    body += _link(cancel, y + 96, 'Cancel', quit_, quit_)\n    height = y + 96 + 60 + 40\n"),
         ("% (p.MARKER, IDLE[0], dim, cards)", "% (p.MARKER, IDLE[2], dim, cards)"))
    # Back pressed twice in a hurry asks for the card twice: the second one is left out while the first is on its way. By the clock, for a card that Kodi takes away never says it is gone.
    edit(copy / WIDE / 'service.py', ("        exit_page.show()\n", "        import tv_exit\n        tv_exit.once(exit_page.show)\n"))
    edit(copy / WIDE / 'exit_page.py', ("FIRST = {'ask': 9801, 'ask_busy': 9811, 'confirm': 9821}", "FIRST = {'ask': 9803, 'ask_busy': 9813, 'confirm': 9821}"))


def google_values(env):
    """The shared step writes the client it finds under the PC's names into the app. A TV needs Google's other kind of client, kept under names of its own; the PC's never goes into a TV."""
    env = dict(env)
    for part in ('ID', 'SECRET'):
        env['GOOGLE_DESKTOP_CLIENT_' + part] = env.pop('GOOGLE_TV_CLIENT_' + part, '')
    return env


def library(copy):
    """Library's chosen row was a grey bar alone: too weak from a sofa. It gets the white line the other pages have (focusring.py). The PC's page stays as it is."""
    edit(copy / 'migration/windows/ui/hubs.py', ("    xml += _text(W - 2 * M - 70, 0, 38, LIBRARY_ROW, '›', 'wd_heading', '66EBEBF5', '', 'right')\n    return xml\n",
         "    xml += _text(W - 2 * M - 70, 0, 38, LIBRARY_ROW, '›', 'wd_heading', '66EBEBF5', '', 'right')\n    if focused:\n"
         "        import focusring\n        xml += focusring.image(8, 6, W - 2 * M - 16, LIBRARY_ROW - 12, 36, ident)\n    return xml\n"))


def home_back(copy):
    """Back on Home, asked of whatever is chosen there (the Siri remote's key says only "Back"). Movies and TV go to the Home tab: their rows say so already (home.py to_home_tab), the menu and
    the three rings learn it here. On the Home tab there is nowhere to go, so the exit card comes. In header.py, the step that adds the rings: a row change draws Home again with it."""
    edit(copy / 'migration/windows/ui/header.py', ("    return ET.tostring(home, encoding='unicode')\n", """    empty = 'String.IsEmpty(Window(home).Property(Portrait.Tab))'
    for button in home.iter('control'):
        ident = button.get('id') or ''
        if button.get('type') in ('button', 'list', 'fixedlist', 'wraplist', 'panel') and ident and button.find('onback') is None:
            ET.SubElement(button, 'onback', condition=empty).text = EXIT_ACTION
            ET.SubElement(button, 'onback', condition='!' + empty).text = 'ClearProperty(Portrait.Tab,home)'
            if ident in RINGS or 101 <= int(ident) <= 107:      # on top: the choice goes to the Home tab with the page
                ET.SubElement(button, 'onback').text = '101'
    return ET.tostring(home, encoding='unicode')
"""))


def outside(addons):
    """Trakt's and Google Drive's own add-ons open the card from their own code: the picture is asked for there."""
    drive = addons / 'script.module.clouddrive.common/clouddrive/common/ui'
    dialog = (drive / 'dialog.py').read_text(encoding='utf-8')
    first, last = dialog.find('        import pyqrcode\n'), dialog.find('        self.update(self.percent, self.line1, self.line2, self.line3)\n')
    if not 0 < last - first < 1500:
        raise ValueError("Google Drive's sign-in page changed: check it on a TV")
    dialog = (dialog[:first] + "        self.getControl(self._heading_control).setLabel(self.heading)\n        self.setProperty('KodiIOS.direct', 'true')\n"
              "        self.setProperty('KodiIOS.code', str(getattr(self, 'tv_code', '') or ''))\n        try:      # the picture for the phone's camera (tv_code.py)\n            import os, sys, xbmcaddon\n"
              "            sys.path.append(os.path.join(xbmcaddon.Addon('service.kodi.ios.bootstrap').getAddonInfo('path'), 'resources', 'lib'))\n"
              "            import tv_code\n            tv_code.show(self, self.qr_code)\n        except Exception:\n            pass\n" + dialog[last:])
    (drive / 'dialog.py').write_text(dialog, encoding='utf-8', newline='')
    edit(drive / 'dialog.py', ('assert qr_code.startswith("https://accounts.google.com/")', 'assert qr_code.startswith("https://www.google.com/device")'),
         ("        xbmcvfs.delete(self._image_path)\n        pass\n", "        pass\n"),
         # every second the page gave its new time and also took the remote back to Cancel: the other buttons could not be reached
         ("        self.getControl(self._text_control).setText(text)\n        self.setFocus(self.getControl(self._cancel_btn_control))\n",
          "        self.getControl(self._text_control).setText(text)\n        if not getattr(self, 'tv_ready', False):\n            self.tv_ready = True\n"
          "            self.setFocus(self.getControl(self._cancel_btn_control))\n"))
    edit(drive / 'signin.py', ("        self.pin_dialog.open_link = pin_info['url']\n", "        self.pin_dialog.tv_code = pin_info.get('user_code')\n"),
         # on a TV Google is asked before the card is there, so it can refuse without one
         ("            self.pin_dialog.close()      # first: the sentence must not stand behind the sheet\n            self._sheet_gone()\n",
          "            if self.pin_dialog:\n                self.pin_dialog.close()      # first: the sentence must not stand behind the sheet\n                self._sheet_gone()\n"))
    edit(addons / 'script.trakt/resources/lib/deviceAuthDialog.py', ("        authcode.setLabel(self.code)\n",
         "        authcode.setLabel('[B]%s[/B]' % self.code)\n        try:      # the picture for the phone's camera (tv_code.py)\n            import os, sys\n"
         "            sys.path.append(os.path.join(xbmcaddon.Addon('service.kodi.ios.bootstrap').getAddonInfo('path'), 'resources', 'lib'))\n"
         "            import tv_code\n            tv_code.show(self, 'https://trakt.tv/activate/' + str(self.code))\n        except Exception:\n            pass\n"))


def tv_copy(copy):
    """This checkout in `copy`, changed into the TV's. -> how many questions were answered, by letter."""
    for folder in ('scripts', 'migration'):
        shutil.copytree(ROOT / folder, copy / folder, ignore=shutil.ignore_patterns('__pycache__', shared_files.FLAT + '*', 'test_*'))
    for name in ('LICENSE', 'COPYING', 'docs/licenses'):
        if (ROOT / name).is_file():
            (copy / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / name, copy / name)
    count = tv_questions.run(copy)
    service(copy)
    locks(copy)
    words(copy)
    signin(copy)
    setup(copy)
    leaving(copy)
    library(copy)
    home_back(copy)
    shutil.copy2(TV / 'shared/native_open.py', copy / 'migration/windows/native_open.py')
    keys = copy / 'migration/windows/keymaps/desktop.xml'
    keys.write_text(tv_keys.remote(keys.read_text(encoding='utf-8')), encoding='utf-8', newline='')
    return count


def core(origin, app, rig=False):
    """Kodi's own files: from a folder, or from the official APK."""
    app.mkdir(parents=True)
    origin = Path(origin)
    if origin.is_dir():
        for item in sorted(origin.iterdir()):
            if item.is_dir() and item.name in FOLDERS:
                shutil.copytree(item, app / item.name)
            elif item.is_file() and rig:
                shutil.copy2(item, app / item.name)
    else:
        with zipfile.ZipFile(origin) as archive:
            for item in archive.infolist():
                parts = item.filename.split('/')
                if parts[0] == 'assets' and len(parts) > 2 and parts[1] in FOLDERS and '..' not in parts and not item.is_dir():
                    target = app.joinpath(*parts[1:])
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(archive.read(item))
    for name in UNUSED:
        shutil.rmtree(app / 'addons' / name, ignore_errors=True)
    path = app / 'system/settings/settings.xml'
    text = path.read_text(encoding='utf-8')
    for ident, (old, new) in DEFAULTS.items():
        text, count = re.subn(r'(<setting id="%s"[^>]*>(?:(?!</setting>).)*?<default>)%s(</default>)' % (re.escape(ident), re.escape(old)), r'\g<1>%s\g<2>' % new, text, flags=re.S)
        if count != 1:
            raise ValueError("Kodi's own settings changed: " + ident)
    path.write_text(text, encoding='utf-8', newline='')
    path = app / 'system/addon-manifest.xml'
    tree = ET.parse(path)
    for node in list(tree.getroot()):
        if node.text in UNUSED:
            tree.getroot().remove(node)
    tree.write(path, encoding='utf-8', xml_declaration=True)


def kept_parts(folder):
    """Downloads are read from `folder` when they are there, and kept in it. The callers' own checks of each part stay."""
    import hashlib
    import build_import_review as review
    folder, fetch = Path(folder), review.fetch
    folder.mkdir(parents=True, exist_ok=True)

    def get(url, *args, **kwargs):
        place = folder / (hashlib.sha256(url.encode()).hexdigest()[:16] + '-' + re.sub(r'[^\w.-]', '_', url.split('?')[0].rsplit('/', 1)[-1])[:60])
        if place.is_file():
            return place.read_bytes()
        data = fetch(url, *args, **kwargs)
        place.with_suffix('.part').write_bytes(data)
        os.replace(place.with_suffix('.part'), place)
        return data
    review.fetch = get
    return get


def assemble(copy, output, parts='', rig=False):
    """Runs in a Python of its own, on the copy: the Windows package's steps, then what makes it a TV's."""
    sys.path.insert(0, str(copy / 'scripts'))
    if parts:
        get = kept_parts(parts)
        import provider_addons
        provider_addons.fetch = get
        provider_addons.run.__defaults__ = tuple(get if getattr(d, '__name__', '') == 'fetch' else d for d in provider_addons.run.__defaults__)
    import windows_payload
    stage(windows_payload.build(output / 'payload'), output / 'app', rig)


def stage(addons, app, rig=False):
    """The made add-ons into Kodi's folders."""
    import windows_initialize
    for name in DROPPED:
        shutil.rmtree(addons / name)
    receipt = addons.parent / 'payload-provenance.json'      # says which add-ons are kept at our version
    text = json.loads(receipt.read_text(encoding='utf-8'))
    text['changed'] = [name for name in text.get('changed', ()) if name not in DROPPED]
    receipt.write_text(json.dumps(text), encoding='utf-8')
    outside(addons)
    if not rig:
        (app / 'kodi.exe').write_bytes(b'')      # the step asks for a Kodi folder; this only marks it as one
    windows_initialize._stage(app, addons)
    for name in ('Start Reimagined.cmd', 'windows-provenance.json') + (() if rig else ('kodi.exe',)):
        if (app / name).exists():
            (app / name).unlink()
    if not rig:      # HTTP/2 is off for the old curl of Kodi on Windows alone
        path = app / 'system/advancedsettings.xml'
        tree = ET.parse(path)
        network = tree.getroot().find('network')
        network.remove(network.find('disablehttp2'))
        tree.write(path, encoding='utf-8', xml_declaration=True)


def peers(app):
    """['file: why'] for anything of a torrent engine in the finished app (android_no_p2p.py's own look, without its run of the code)."""
    import android_no_p2p as stop
    found = []
    for path in sorted((Path(app) / 'addons').rglob('*')):
        name = path.relative_to(app).as_posix()
        if path.is_file() and (stop.ADDONS.search(name) or stop.ENGINE.search(name)):
            found.append(name)
    return found


def build(origin, output, parts='', rig=False, keep=False):
    output = Path(output).resolve()
    if output.exists() or ROOT == output or ROOT in output.parents:
        raise ValueError('A new folder outside the checkout is required')
    output.mkdir(parents=True)
    count = tv_copy(output / 'source')
    core(origin, output / 'app', rig)
    subprocess.run([sys.executable, '-B', str(output / 'source/scripts/tv_payload.py'), '--assemble', str(output)] + (['--parts', str(Path(parts).resolve())] if parts else []) + (['--rig'] if rig else []),
                   check=True, cwd=output, env=dict(google_values(os.environ), PYTHONDONTWRITEBYTECODE='1', PYTHONUTF8='1'))
    app = output / 'app'
    found = peers(app)
    if found:
        raise ValueError('Peer-to-peer in the TV app: ' + ', '.join(found[:5]))
    (output / 'tv-payload.json').write_text(json.dumps({
        'questions': count, 'accounts_included': False, 'peer_to_peer': False,
        'megabytes': round(sum(p.stat().st_size for p in app.rglob('*') if p.is_file()) / 1e6)}, indent=1), encoding='utf-8')
    for name in () if keep else ('source', 'payload'):
        shutil.rmtree(output / name, ignore_errors=True)
    return app


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--core', type=Path)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--parts', default='')
    parser.add_argument('--rig', action='store_true')
    parser.add_argument('--keep', action='store_true', help='leave the changed source and the made add-ons beside the app')
    parser.add_argument('--assemble', type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.assemble:
        assemble(args.assemble / 'source', args.assemble, args.parts, args.rig)
    elif not args.core or not args.output:
        parser.error('--core and --output are needed')
    else:
        print(build(args.core, args.output, args.parts, args.rig, args.keep))
