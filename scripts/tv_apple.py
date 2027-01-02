"""The Apple TV file: official Kodi 21.3 for tvOS with the TV version in it, unsigned. Giving it out or installing it needs the owner's word.

  tv_apple.py --deb KODI.deb --output NEW_DIR [--parts DIR] [--look]        (the .deb is fetched when it is not there)

NEW_DIR gets the .ipa and a report. --look: no compiled Python (that needs Python 3.11), only to see on a PC that all steps fit; never for a real box.
What is different from Kodi elsewhere:

  the app's folder can't be written    what the skin makes for itself at a first start has to be in it ready-made (windows_bake.py)
  Python can't keep what it compiled   it is compiled here, and its library is one file, both as for the iPhone
  the Siri remote has its own numbers  tv_keys.siri()
  Back on Home left the app            one number in Kodi's program (tv_back_patch.py)
  the shelf above the Home Screen      left out: it needs a second signature and shows only Kodi's own library
  TV tuners, screensavers, games       left out: the iPhone's list (build_customized_ipa.PRUNE_PREFIXES)"""
import argparse
import hashlib
import io
import json
from pathlib import Path
import plistlib
import shutil
import subprocess
import sys
import tarfile
import urllib.request
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import build_customized_ipa as phone
import build_unsigned_ipa as unsigned
import phone_python_zip
import tv_back_patch
import tv_keys
import tv_payload
import windows_bake

URL = 'https://mirrors.kodi.tv/releases/darwin/tvos/org.xbmc.kodi-tvos_21.3-tvos.deb'
SHA = '0ab12ab674c931dfa14e3f50d3f31bdae13b9e191c044e40e0cf7b582bc5a5ff'
HOME = 'AppData/AppHome'
SKIN = 'addons/skin.arctic.fuse.3'
# The skin makes these at a first start, in a folder that can't be written here: the build has to have put them in ready-made (windows_bake.py).
MADE = tuple('1080i/' + name for name in windows_bake.INCLUDES) + (windows_bake.MARK,)


def fetch(path):
    path = Path(path)
    if not path.exists():
        with urllib.request.urlopen(URL, timeout=60) as source, open(path, 'wb') as target:
            shutil.copyfileobj(source, target)
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != SHA:
        raise ValueError('not the official Kodi 21.3 for tvOS')
    return data


def member(deb, begins):
    """One file of a .deb (an `ar` archive), by how its name begins."""
    if deb[:8] != b'!<arch>\n':
        raise ValueError('the .deb does not open')
    at = 8
    while at + 60 <= len(deb):
        name, size = deb[at:at + 16].decode().strip(), int(deb[at + 48:at + 58])
        if name.startswith(begins):
            return deb[at + 60:at + 60 + size]
        at += 60 + size + size % 2
    raise ValueError('the .deb has no ' + begins)


def unpack(deb, folder):
    folder.mkdir(parents=True)
    with tarfile.open(fileobj=io.BytesIO(member(deb, 'data.tar'))) as archive:
        archive.extractall(folder, filter='data')
    return folder / 'Applications/Kodi.app'


def prune(home):
    """What the app never uses, before anything of ours is put in: the same list as on the iPhone."""
    manifest = home / 'system/addon-manifest.xml'
    removed = phone.prune_unused_addons(home / 'addons', manifest)
    tree = ET.parse(manifest)
    for node in list(tree.getroot()):
        if node.text in removed:
            tree.getroot().remove(node)
    tree.write(manifest, encoding='utf-8', xml_declaration=True)
    return removed


def dress(app, payload):
    """Kodi.app with the TV version's folders in the place of its own."""
    home = app / HOME
    for name in tv_payload.FOLDERS:
        shutil.rmtree(home / name)
    for path in sorted(payload.iterdir()):
        shutil.move(str(path), str(home / path.name))
    skin = home / SKIN
    missing = [name for name in MADE if not (skin / name).is_file()]
    if missing:
        raise ValueError('the skin would have to make %s itself, and cannot on an Apple TV: run windows_bake.py capture on a TV test copy' % ', '.join(missing))
    (home / 'system/keymaps/zz-tv-siri.xml').write_text(tv_keys.siri((ROOT / 'migration/windows/keymaps/desktop.xml').read_text(encoding='utf-8')), encoding='utf-8')
    shutil.rmtree(app / 'PlugIns')
    path = app / 'Info.plist'
    info = plistlib.loads(path.read_bytes())
    info['CFBundleDisplayName'] = 'Kodi Reimagined'
    path.write_bytes(plistlib.dumps(info, fmt=plistlib.FMT_BINARY))


def relist(home):
    """The app compares its files with this list when it starts. What changed after the list was made is put right in it; nothing may be missing from the app.
    Program files leave the list: the tool that installs the app signs each of them again, so no number known here would still be true on the TV."""
    path = home / 'windows-manifest.json'
    manifest = json.loads(path.read_text(encoding='utf-8'))
    changed = []
    for name, known in list(manifest['files'].items()):
        data = (home / name).read_bytes()
        if data[:4] == unsigned.MACHO:
            del manifest['files'][name]
            continue
        now = hashlib.sha256(data).hexdigest()
        if now != known:
            manifest['files'][name] = now
            changed.append(name)
    path.write_text(json.dumps(manifest, indent=1, sort_keys=True), encoding='utf-8')
    return changed


def strip(app):
    """Take the old signature off every program file, as for the iPhone; the tool that installs the app puts a new one on. -> how many there are."""
    count = 0
    for path in sorted(app.rglob('*')):
        if path.is_symlink():
            raise ValueError('a link in the app: ' + path.name)
        if path.is_file():
            if path.name == 'embedded.mobileprovision' or '_CodeSignature' in path.parts:
                path.unlink()
                continue
            with open(path, 'rb') as stream:
                magic = stream.read(4)
            if magic == b'\x7fELF' or magic[:2] == b'MZ' and path.suffix in ('.exe', '.dll', '.pyd'):
                raise ValueError("another system's program: " + path.relative_to(app).as_posix())
            if magic == unsigned.MACHO:
                data = path.read_bytes()
                if unsigned.build_object(data, path.relative_to(app).as_posix()):
                    path.unlink()
                    continue
                new, removed = unsigned.unsign(data)
                if removed:
                    path.write_bytes(new)
                count += 1
    return count


def build(deb, output, parts='', look=False):
    output = Path(output).resolve()
    if output.exists() or ROOT == output or ROOT in output.parents:
        raise ValueError('A new folder outside the checkout is required')
    work = output / 'work'
    app = unpack(fetch(deb), work / 'kodi')
    removed = prune(app / HOME)
    payload = tv_payload.build(app / HOME, work / 'tv', parts)
    stage = work / 'stage/Payload/Kodi.app'
    stage.parent.mkdir(parents=True)
    shutil.move(str(app), str(stage))
    dress(stage, payload)
    back = tv_back_patch.patch(stage / 'Kodi')
    compiled = None if look else phone.precompile(stage)
    zipped = None if look else phone_python_zip.run(stage)
    programs = strip(stage)
    changed = relist(stage / HOME)
    (stage / 'Kodi').chmod(0o755)
    ipa = output / 'Kodi-Reimagined-AppleTV-unsigned.ipa'
    digest = unsigned.zip_tree(work / 'stage', ipa)
    report = {'file': ipa.name, 'sha256': digest, 'megabytes': round(ipa.stat().st_size / 1e6), 'kodi': SHA, 'program_files': programs, 'back_on_home': back, 'left_out': len(removed), 'relisted': changed,
              'files': sum(1 for p in stage.rglob('*') if p.is_file()), 'python_files_compiled': compiled and compiled['added'], 'python_zip': zipped, 'accounts_included': False, 'signed': False,
              'only_for_a_look': look, 'tried_on_an_apple_tv': False}
    (output / 'report.json').write_text(json.dumps(report, indent=1) + '\n', encoding='utf-8')
    shutil.rmtree(work)
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--deb', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--parts', default='')
    parser.add_argument('--look', action='store_true')
    args = parser.parse_args()
    print(json.dumps(build(args.deb, args.output, args.parts, args.look), indent=1))
