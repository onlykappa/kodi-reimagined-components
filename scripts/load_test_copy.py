"""Make a Windows test copy that holds one commit's code, from a test copy that holds another's. No build, no packing, and Kodi is not started.

  python scripts/load_test_copy.py --source C:/.../chat15 --holds e85697ef --dest C:/.../live15 --commit HEAD

The source copy is only read. The destination must not exist yet; with --update instead of --source, the destination is a copy made before, which holds
`--holds`, and it is brought up in place (its profile is left alone; close that copy's Kodi first). Add-on files are matched to repository files by their content at `--holds`; each gets the
content it has at `--commit`, new files of the same folders come in, files that are gone at `--commit` go, our pages in the skin are
drawn from the beginning as the build draws them (a few minutes), the package's own file list (windows-manifest.json) is brought up to date, and the copy's own start check is
run outside Kodi. Not done: what only the build puts together (the Chrome reader's files). Sir's own Kodi (a folder named U13) is refused."""
import argparse
import collections
import hashlib
import importlib
import importlib.util
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import draw_test_pages
import shared_files
import windows_addon_xml

OWN = ('u13',)      # folders that are Sir's own Kodi: never read, never written


LIGHT = 'addons/skin.arctic.fuse.3/extras/paper.json'      # ui/paper.py NOTE


def refused(path):
    return any(part.lower() in OWN for part in Path(path).resolve().parts)


def git(repo, *args):
    return subprocess.run(['git', '-C', str(repo), '-c', 'core.quotepath=false'] + list(args), capture_output=True, check=True).stdout


def in_app(path):
    """A shared file goes by its place in the app: the source is sorted by subject, and a move is no change (shared_files.py)."""
    start = shared_files.OLD + '/'
    return start + shared_files.place(path[len(start):]) if path.startswith(start) else path


def tree(repo, rev):
    out = git(repo, 'ls-tree', '-r', rev).decode('utf-8')
    return {in_app(line.split('\t', 1)[1]): line.split()[2] for line in out.splitlines() if line}


def blob_id(data):
    return hashlib.sha1(b'blob %d\0' % len(data) + data).hexdigest()


def plan(addons, old, new):
    """-> ({copy file: repo path at the new commit}, [copy files to remove]). `old`, `new`: {repo path: blob} at the two commits."""
    by_blob = collections.defaultdict(list)
    for path, sha in old.items():
        if not path.startswith('scripts/'):
            by_blob[sha].append(path)
    write, gone, folders = {}, [], collections.defaultdict(collections.Counter)
    for file in addons.rglob('*'):
        if not file.is_file() or '__pycache__' in file.parts:
            continue
        data = file.read_bytes()
        paths = by_blob.get(blob_id(data)) or by_blob.get(blob_id(data.replace(b'\r\n', b'\n'))) or []
        paths = [p for p in paths if p.rsplit('/', 1)[-1] == file.name]
        if not paths:
            continue
        # the same content in two places of the repository: the one whose folders agree with the copy's longest
        here = file.relative_to(addons).parts
        path = max(paths, key=lambda p: sum(1 for a, b in zip(reversed(p.split('/')), reversed(here)) if a == b))
        folders[path.rsplit('/', 1)[0]][file.parent] += 1
        if path not in new:
            gone.append(file)
        elif new[path] != old[path]:
            write[file] = path
    for path in new:                  # new files of a folder the copy holds
        if path in old or path.startswith('scripts/') or '/' not in path:
            continue
        folder, name = path.rsplit('/', 1)
        for target, count in folders.get(folder, {}).items():
            if count >= 2 or len(folders[folder]) == 1:
                write.setdefault(target / name, path)
    return write, gone


REPLACED = {'resources/lib/app_state.py': 'migration/windows/app_state.py', 'resources/lib/native_open.py': 'migration/windows/native_open.py'}      # the build puts another file there
OURS = {shared_files.OLD + '/': 'service.kodi.ios.bootstrap', 'migration/windows/service.kodi.windows.bootstrap/': 'service.kodi.windows.bootstrap',
        'migration/import-overlays/plugin.video.kodi.ios.watch/': 'plugin.video.kodi.ios.watch'}      # source folder: our add-on in the copy
NUMBERED = 'addon.xml'      # the build writes it: the source's text as the build changes it, with the copy's own version number (windows_addon_xml.py)
MARK = '# Windows desktop (ui/'      # ends a line the build changed in a shared file (library_page.py); the copy's own line stays


def with_build_lines(source, held):
    """`source` (bytes) with the lines the build had changed in the copy's file `held`."""
    lines = source.decode('utf-8').replace('\r\n', '\n').split('\n')
    for line in held.decode('utf-8').replace('\r\n', '\n').split('\n'):
        if MARK in line:
            name = line.split('=')[0]
            lines = [line if l.startswith(name + '=') else l for l in lines]
    return '\n'.join(lines).encode('utf-8')


def compare(addons, old, new, read):
    """After loading: every file of our three add-ons against the copy; read(blob) -> its content. -> ({copy file: what it should hold}, [names that need a real build]).
    A copy built between two commits holds files plan() cannot match; they stayed old without a word (2026-12-30: simkl_api, hosted_sources, library_page and four more)."""
    differ, build = {}, []
    for path, sha in new.items():
        start = next((s for s in OURS if path.startswith(s)), None)
        if start is None:
            continue
        place = path[len(start):]
        file = addons / OURS[start] / place
        if place == NUMBERED:
            try:
                held = file.read_bytes()
                wanted = windows_addon_xml.wanted(OURS[start], read(sha), held)
                if wanted != held:
                    differ[file] = wanted
            except (OSError, ValueError):      # none in the copy, so no version number either, or one that is no XML
                build.append('%s/%s' % (OURS[start], place))
            continue
        sha = new.get(REPLACED.get(place), sha)
        held = file.read_bytes() if file.is_file() else None
        if held is not None and sha in (blob_id(held), blob_id(held.replace(b'\r\n', b'\n'))):
            continue
        wanted = read(sha)
        if held is not None and MARK.encode() in held:
            wanted = with_build_lines(wanted, held)
            if wanted == held.replace(b'\r\n', b'\n'):
                continue
        differ[file] = wanted
    return differ, build


def _show_text(module, skin):      # show.py patches MyVideoNav once; on a copy that has the page, only its include file can be written again
    (skin / '1080i/Includes_WindowsShow.xml').write_text(module.variables(), encoding='utf-8')
    page, source = skin / '1080i/MyVideoNav.xml', getattr(module, 'CHIP_SOURCE', '')
    old = '<content target="videos">$INFO[Container.FolderPath]</content>'      # and the address of its season chips (2026-12-31: a change timed twice on a copy that never got it)
    if source and page.is_file():
        text = page.read_text(encoding='utf-8')
        if text.count(old) == 1:
            page.write_text(text.replace(old, '<content target="videos">$VAR[%s]</content>' % source), encoding='utf-8')


AGAIN = {'show': _show_text}
LAST = ('tvpill', 'focusring', 'tapcircle')      # the build's last steps on finished pages; each leaves a page that has its part alone


def drawn_anew(skin, folder):
    """Our pages and pictures, Home and the other kept originals, drawn from their first state by the commit's own build steps (draw_test_pages.py). Nothing in the copy changes here.
    -> ({file under the skin: bytes}, [our pages that are gone], {step: {'pages', 'error'}}). Patching finished pages kept old ones without a word (2027-01-01: Home, Favourites, the queue)."""
    room = Path(folder) / 'room'
    ran = subprocess.run([sys.executable, '-B', str(Path(__file__).with_name('draw_test_pages.py')), str(folder), str(skin), str(room)], capture_output=True, text=True,
                         encoding='utf-8', errors='replace', env=dict(os.environ, PYTHONUTF8='1'))
    if ran.returncode:
        raise RuntimeError((ran.stderr.strip().splitlines() or ['no reason given'])[-1][:200])
    steps = json.loads((room / 'drawn.json').read_text(encoding='utf-8'))
    out = {}
    for file in room.rglob('*'):
        place = file.relative_to(room).as_posix()
        if not file.is_file() or place in ('drawn.json', 'addon.xml') or '__pycache__' in place or \
                (place.startswith('1080i/') and file.name in draw_test_pages.HELD) or (place.startswith('portrait/') and not file.name.startswith('IOS')):      # the phone's look of Kodi's own pages: no PC opens it
            continue
        data = file.read_bytes()
        if not (skin / place).is_file() or (skin / place).read_bytes().replace(b'\r\n', b'\n') != data.replace(b'\r\n', b'\n'):
            out[place] = data
    return out, [f for f in (skin / '1080i').glob('IOS*.xml') if not (room / '1080i' / f.name).is_file()], steps


def patches(source):
    """The part of navigation.py that changes Kodi's own pages."""
    return source.split(b'def upgrade_inputs(')[0]


class Spoils(Exception):
    """A step that changes a finished page more each time it runs."""


def written_again(install, skin):
    """Run a build step on the copy's finished pages, and once more: the second run must change nothing. Else, or when the step stops, every page is as before and the error goes on.
    The film grid shrank its posters with every load, and nobody was told (2026-12-31); the steps wide and liveedit would do the like."""
    pages = skin / '1080i'
    read = lambda: {f: f.read_bytes() for f in pages.glob('*.xml')}
    held = read()
    try:
        install(skin)
        once = read()
        install(skin)
        twice = read()
        grown = sorted(f.name for f in twice if twice[f] != once.get(f))
        if grown:
            raise Spoils(', '.join(grown[:3]))
    except Exception:
        for file in pages.glob('*.xml'):
            if file not in held:
                file.unlink()
        for file, data in held.items():
            if not file.is_file() or file.read_bytes() != data:
                file.write_bytes(data)
        raise


def step_of(ui, name):
    """The step `name` of windows/ui, by its file: five names also stand for a file of the phone (startup, sports, person, trailer, onboarding)."""
    spec = importlib.util.spec_from_file_location(name, ui / (name + '.py'))
    module = sys.modules[name] = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def screens(repo, home, commit, old, new):
    """The pages of the skin as the build of this commit draws them. Ours, Home and the other kept originals: all, from their first state (drawn_anew). Kodi's own (draw_test_pages.HELD) are
    in the copy only finished: the steps whose module changed run over them; what cannot, or finds nothing to do there, is named in `failed`. -> (what was written, skin files that changed, failed)."""
    changed = sorted(p.rsplit('/', 1)[-1][:-3] for p in new if p.startswith('migration/windows/ui/') and p.endswith('.py') and old.get(p) != new[p])
    skin, pages_of = home / 'addons/skin.arctic.fuse.3', 'migration/windows/ui/'
    if not skin.is_dir():
        return [], [], []
    before = {f: f.stat().st_mtime_ns for f in skin.rglob('*') if f.is_file()}
    done, failed, steps = [], [], None
    sys.dont_write_bytecode = True
    with tempfile.TemporaryDirectory() as folder:
        with tarfile.open(fileobj=io.BytesIO(git(repo, 'archive', commit, 'migration', 'scripts'))) as packed:
            packed.extractall(folder, filter='data')
        ui = Path(folder) / pages_of
        path, ours = sys.path[:], sys.modules.pop('shared_files')      # the pages take the commit's own helper, not this checkout's
        loaded = set(sys.modules)
        sys.path[:0] = [str(ui), str(Path(folder) / 'scripts')]
        try:
            if 'scripts/windows_apply_ui.py' in new:
                try:
                    fresh, dropped, steps = drawn_anew(skin, folder)
                    failed += ['%s (the build\'s step stopped: %s)' % (name, said['error']) for name, said in steps.items() if said['error'] and name not in draw_test_pages.STOPS]
                    for place, data in fresh.items():
                        (skin / place).parent.mkdir(parents=True, exist_ok=True)
                        (skin / place).write_bytes(data)
                    for file in dropped:
                        file.unlink()
                    count = sum(place.startswith('1080i/') for place in fresh)
                    if count or dropped:
                        done.append('%d pages drawn from the beginning' % count)
                except Exception as error:      # noqa: BLE001
                    failed.append('ALL our pages (%s: %s)' % (type(error).__name__, error))
            held = {name: (skin / '1080i' / name).read_bytes() for name in draw_test_pages.HELD if (skin / '1080i' / name).is_file()}
            for name in changed:
                touches = set(held) & set((steps or {}).get(name, {}).get('pages', ())) | {n for n in held if n in (ui / (name + '.py')).read_text(encoding='utf-8')}
                if steps is not None and not touches and name not in draw_test_pages.STOPS:
                    continue      # its pages were all drawn from the beginning
                ours_now = {f: f.read_bytes() for f in (skin / '1080i').glob('*.xml') if steps is not None and f.name not in held}
                module = step_of(ui, name)
                if not hasattr(module, 'install'):
                    continue
                try:
                    written_again(module.install, skin)
                    if steps is None or any((skin / '1080i' / n).read_bytes() != held[n] for n in touches):
                        done.append(name)
                    else:
                        failed.append('%s (the step %s changed, and finds nothing to do on a finished page)' % (', '.join(sorted(touches)), name))
                except Spoils as error:
                    failed.append('%s (left out: every run changes its page more: %s)' % (name, error))
                except Exception as error:      # noqa: BLE001
                    if name in AGAIN:
                        AGAIN[name](module, skin)
                        done.append(name + ' (its text only)')
                    else:
                        failed.append('%s (%s)' % (name, type(error).__name__))
                for file, data in ours_now.items():      # the step ran over our finished pages too: those stay as they were drawn
                    if not file.is_file() or file.read_bytes() != data:
                        file.write_bytes(data)
            for name in LAST if done else ():
                if pages_of + name + '.py' in new:
                    step_of(ui, name).install(skin)
            if pages_of + 'tabbar.py' in new:      # the hub pages written again brought the phone's bar along the bottom back (tester, 2026-12-31)
                if step_of(ui, 'tabbar').install(skin):
                    done.append('tabbar')
            if pages_of + 'screenshape.py' in new:      # the build's last step on every page: on a 16:10 or 3:2 screen it reaches the foot (a finished page stays as it is)
                shape = step_of(ui, 'screenshape')
                shape.fill_height(skin)
                shape.fill_pages(skin)
            if pages_of + 'reimagined_wordsui.py' in new:      # after everything, as in the build: the pages' own words come from the word lists (they stayed English, 2026-12-30)
                step_of(ui, 'reimagined_wordsui').translate_skin(skin)
            page = home / 'addons/service.kodi.ios.bootstrap/resources/lib/library_page.py'
            if pages_of + 'status.py' in new and page.is_file() and MARK not in page.read_text(encoding='utf-8'):      # a copy that lost the PC's widths drew the green bar of Library status too low (2027-01-01)
                step_of(ui, 'status').patch_constants(page.parent)
                done.append('library_page.py (the widths of the PC)')
            place = shared_files.OLD + '/resources/lib/navigation.py'
            if steps is not None and place in old and old[place] != new.get(place, old[place]) and patches(git(repo, 'cat-file', 'blob', old[place])) != patches(git(repo, 'cat-file', 'blob', new[place])):
                failed.append('Kodi\'s own pages (navigation.py changed, which only a build runs over them)')
        finally:
            sys.path[:] = path
            for name in set(sys.modules) - loaded:
                del sys.modules[name]
            sys.modules['shared_files'] = ours
    return done, [f for f in skin.rglob('*') if f.is_file() and before.get(f) != f.stat().st_mtime_ns], failed


def manifest_up_to_date(home, written, gone):
    """The list the build made, brought up to the files laid over it (the app checks every code file against it at each start)."""
    path = home / 'windows-manifest.json'
    data = json.loads(path.read_text(encoding='utf-8'))
    files = data['files']
    listed_at = path.stat().st_mtime      # a file changed since the list was last written is hashed again, also after a run that stopped half way
    written = list(written) + [home / name for name in files if (home / name).is_file() and (home / name).stat().st_mtime > listed_at]
    for file in gone:
        files.pop(file.relative_to(home).as_posix(), None)
    for file in written:
        files[file.relative_to(home).as_posix()] = hashlib.sha256(file.read_bytes()).hexdigest()
    for name in list(files):
        if not (home / name).is_file():
            files.pop(name)
    data['revision'] = hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest()
    path.write_text(json.dumps(data, sort_keys=True), encoding='utf-8')


def own_check(home):
    """The copy's OWN start check (initialize), outside Kodi, with a throwaway profile. -> '' or what failed."""
    boot = home / 'addons/service.kodi.windows.bootstrap'
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(boot))
    try:
        spec = importlib.util.spec_from_file_location('copy_service', boot / 'service.py')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        with tempfile.TemporaryDirectory() as profile:
            module.initialize(home, Path(profile), lambda addon: True, hash_files=True)
        return ''
    except Exception as error:      # noqa: BLE001
        return '%s: %s' % (type(error).__name__, error)
    finally:
        sys.path.remove(str(boot))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, default=Path(__file__).resolve().parent.parent)
    parser.add_argument('--source', type=Path)
    parser.add_argument('--update', action='store_true', help='bring the existing destination up to --commit')
    parser.add_argument('--holds', required=True, help='the commit whose code the source copy holds')
    parser.add_argument('--dest', type=Path, required=True)
    parser.add_argument('--commit', default='HEAD')
    args = parser.parse_args()
    if bool(args.source) == args.update:
        parser.error('give either --source or --update')
    if refused(args.dest) or (args.source and refused(args.source)):
        parser.error("Sir's own Kodi is never touched")
    if args.dest.exists() != args.update:
        parser.error('the destination is missing' if args.update else 'the destination exists already')
    if ((args.dest if args.update else args.source) / LIGHT).is_file():      # its pages are finished once: one written again would stay without light mode (seen on Library, Search and Live)
        parser.error('this copy has light mode already: take the one from before light mode as --source')
    if not ((args.dest if args.update else args.source) / 'windows-manifest.json').is_file():
        parser.error('not a test copy')
    home = args.dest.resolve()
    if not args.update:
        shutil.copytree(args.source, home, ignore=shutil.ignore_patterns('__pycache__', '*.log'))
    old, new = tree(args.repo, args.holds), tree(args.repo, args.commit)
    write, gone = plan(home / 'addons', old, new)
    for file, path in write.items():
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(git(args.repo, 'cat-file', 'blob', new[path]))
    for file in gone:
        os.remove(file)
    read = lambda sha: git(args.repo, 'cat-file', 'blob', sha)
    whole, build = compare(home / 'addons', old, new, read)
    for file, data in whole.items():
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(data)
    pages, skin_files, unwritten = screens(args.repo, home, args.commit, old, new)
    manifest_up_to_date(home, list(write) + list(whole) + skin_files, gone)
    print('written %d, removed %d' % (len(write), len(gone)))
    print('pages written into the skin: %s (%d skin files)' % (', '.join(pages) or 'none', len(skin_files)))
    if whole:
        print('not matched, taken whole from the source: %s' % ', '.join(sorted(f.name for f in whole)))
    differ = sorted(f.name for f in compare(home / 'addons', old, new, read)[0])
    if differ or build:
        print('STOP, do not test this copy. Differs from the source: %s. Needs a real build: %s' % (', '.join(differ) or 'none', ', '.join(build) or 'none'))
        return 1
    failed = own_check(home)
    print('own start check: %s' % (failed or 'passed'))
    if unwritten:
        print('STOP, do not judge these in this copy, they may be OLD (a build draws them):')
        for line in unwritten:
            print('  - ' + line)
    return 1 if failed or unwritten else 0


if __name__ == '__main__':
    raise SystemExit(main())
