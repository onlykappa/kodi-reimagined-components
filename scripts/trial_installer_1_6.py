"""Tries the real installer script of 1.6 on tiny made-up packages: 1.5 installed, 1.6 over it, then uninstalled. Windows only, and Inno Setup has to be there.

    python -B scripts/trial_installer_1_6.py            (--check: only what would be packed, no installer)

Nothing of an installed app is touched: the trial has an ID, a name and a folder of its own, and it stops when its folder is not the one it made. The packages hold the real names of
everything 1.6 takes out, with a few bytes in each file."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
import windows_installer as installer  # noqa: E402
import windows_leave_out as out  # noqa: E402

ID, NAME = 'KodiReimaginedTrial16MadeUp', 'Kodi Reimagined trial 1.6'
STAYS = ('kodi.exe', 'addons/skin.arctic.fuse.3/addon.xml', 'addons/service.kodi.ios.bootstrap/main.py', 'system/python/Lib/json/__init__.py', 'system/keymaps/keyboard.xml',
         'addons/%s/resources/%s' % (out.FONT, out.CJK[0]), 'addons/' + out.SECOND.replace('.dll', '.exe'))
GONE = tuple('addons/' + name for name in out.FILES + (out.SECOND,)) + tuple('addons/%s/addon.xml' % name for name in out.WHOLE + tuple(out.HELPERS))
NEEDS, KEPT = 'script.module.tzlocal', ('script.module.tzlocal', 'script.module.tzdata', 'script.module.backports.zoneinfo')      # an add-on of the person's names the first; the others are what it needs
MINE = 'portable_data/addons/plugin.video.mine/addon.xml'
# What the app compiles after the install: beside a file that stays, in Python's own folder, and in a part that is gone with 1.6.
COMPILED = ('addons/service.kodi.ios.bootstrap/__pycache__/main.cpython-38.pyc', 'system/python/Lib/json/__pycache__/__init__.cpython-38.pyc', 'addons/script.module.pytz/__pycache__/a.cpython-38.pyc')


# The speed graphs it draws into the skin's folder (transfers.py, library_status.py).
DRAWN = tuple('addons/skin.arctic.fuse.3/extras/portrait/' + name for name in ('graph/transfers-a/1.png', 'spark/spark-b/2.png'))


def package(folder, names, build):
    for name in names:
        path = Path(folder) / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(build, encoding='utf-8')
    updater = Path(folder) / installer.UPDATER
    updater.parent.mkdir(parents=True, exist_ok=True)
    updater.write_text('SAFE = False\n', encoding='utf-8')
    seed = Path(folder) / 'portable_data/userdata/guisettings.xml'
    seed.parent.mkdir(parents=True, exist_ok=True)
    seed.write_text('seed ' + build, encoding='utf-8')
    return Path(folder)


def packages(work):
    return package(work / 'old', STAYS + GONE, 'old'), package(work / 'new', STAYS, 'new')


def compile_setup(source, work, build):
    iss, folder = work / (build + '.iss'), work / ('setup-' + build)
    text = installer.script(source, folder, '1.%s' % build, int(build), app_id=ID, name=NAME)
    if installer.APP_ID.strip('{}') in text:
        raise ValueError('The trial would use the ID of the real app')
    iss.write_text(text, encoding='utf-8')
    subprocess.run([installer.find_compiler(), '/Q', str(iss)], check=True, timeout=300)
    return folder / (installer.OUTPUT + '.exe')


def install(setup, home):
    subprocess.run([str(setup), '/DIR=%s' % home, '/NORESTART', '/SUPPRESSMSGBOXES', '/VERYSILENT', '/NOICONS'], check=True, timeout=300)


def uninstall(home):
    subprocess.run([str(home / 'unins000.exe'), '/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART'], check=True, timeout=120)
    end = time.time() + 60      # the uninstaller goes on in a copy of itself
    while (home / 'unins000.exe').exists() and time.time() < end:
        time.sleep(.5)
    time.sleep(2)


def write(home, name, text):
    path = home / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding='utf-8')


def life(work, old, new, link):
    """One life of the app in a folder of its own; what went wrong, in words."""
    home, bad = work / ('home-link' if link else 'home'), []
    want = lambda what, true: true or bad.append(what)
    install(old, home)
    want('1.5 is there', all((home / name).is_file() for name in STAYS + GONE))
    write(home, MINE, '<addon id="plugin.video.mine"><requires><import addon="%s"/></requires></addon>' % NEEDS)
    write(home, 'portable_data/userdata/guisettings.xml', 'mine')
    for name in COMPILED + DRAWN:
        write(home, name, 'made by the app')
    outside = work / 'outside/__pycache__/other.cpython-38.pyc'
    if link:
        outside.parent.mkdir(parents=True, exist_ok=True)
        outside.write_text('not ours')
        subprocess.run(['cmd', '/c', 'mklink', '/J', str(home / 'addons/linked'), str(work / 'outside')], check=True, stdout=subprocess.DEVNULL)
    install(new, home)
    for name in STAYS:
        want('new after the update: ' + name, (home / name).is_file() and (home / name).read_text() == 'new')
    for name in GONE:
        kept = name.split('/')[1] in KEPT
        want(('still there, a person\'s add-on needs it: ' if kept else 'gone after the update: ') + name, (home / name).exists() == kept)
    for name, text in ((MINE, NEEDS), ('portable_data/userdata/guisettings.xml', 'mine')):
        want('untouched by the update: ' + name, text in (home / name).read_text())
    uninstall(home)
    left = sorted(p.relative_to(home).as_posix() for p in home.rglob('*') if p.is_file() and 'linked' not in p.parts) if home.exists() else []
    want('only the person\'s own files stay after the uninstall, found: ' + ', '.join(left[:12]), left == sorted([MINE, 'portable_data/userdata/guisettings.xml']))
    want('no folder system stays', not (home / 'system').exists())
    if link:
        want('a file behind a link stays', outside.is_file())
    else:
        want('no folder addons stays', not (home / 'addons').exists())
    return bad


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args(argv)
    work = Path(tempfile.mkdtemp(prefix='kodi-trial-1-6-')).resolve()
    try:
        old, new = packages(work)
        if args.check:
            print('1.5:', sum(p.is_file() for p in old.rglob('*')), 'files, 1.6:', sum(p.is_file() for p in new.rglob('*')), 'files')
            return 0
        setups = compile_setup(old, work, '5'), compile_setup(new, work, '6')
        bad = []
        for link in (False, True):
            found = life(work, *setups, link)
            print('with a linked folder:' if link else 'plain:', 'fine' if not found else 'NOT FINE')
            bad += found
        print('\n'.join('  not true: ' + line for line in bad))
        return 1 if bad else 0
    finally:
        linked = work / 'home-link/addons/linked'
        if linked.exists():
            os.rmdir(linked)      # the link alone, before the folder goes
        shutil.rmtree(work, ignore_errors=True)


if __name__ == '__main__':
    sys.exit(main())
