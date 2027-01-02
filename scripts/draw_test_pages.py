"""python draw_test_pages.py TREE SKIN ROOM: the finished skin of a Windows test copy, drawn from its first pages by the build's own code (TREE: migration/ and scripts/ of one commit).

Used by load_test_copy.py, in a process of its own: windows/ui and the phone's code both have a startup.py, sports.py, person.py, trailer.py and onboarding.py, and the wrong one made
Home fail and would leave four more steps out without a word (2027-01-01). SKIN is only read, ROOM must not exist. ROOM/drawn.json afterwards: {step: {'pages': [...], 'error': ''}}.

A copy holds Kodi's own pages finished, without their first state (HELD): a step that stops on one of them is undone and named, and the loader takes none of these pages from here."""
import importlib.util
import json
import re
import shutil
import sys
from pathlib import Path

ORIGINAL = 'windows-original-'      # Home, Settings, Search and five more: the build keeps how they came
STEPS = ('install', 'fill_', 'cover', 'translate_skin')
# Kodi's own pages that a second drawing changes again (found by drawing build 242's commit over its own package: every other page and picture came out the same).
HELD = frozenset(['Custom_11%s_Hub.xml' % n for n in ('01', '02', '04', '06', '07', '08', '09')] + ['My%s.xml' % n for n in (
    'Favourites', 'Games', 'MusicNav', 'MusicPlaylistEditor', 'Pics', 'Playlist', 'Programs', 'PVRChannels', 'PVRGuide', 'PVRRecordings', 'PVRSearch', 'PVRTimers', 'VideoNav', 'Weather')] + [
    'Custom_1115_Window_Shortcuts.xml', 'DialogVolumeBar.xml', 'Font.xml', 'Includes_Windows_AddonPictures.xml', 'SettingsCategory.xml', 'SettingsProfile.xml',
    'SettingsSystemInfo.xml', 'SkinSettings.xml', 'script-skinvariables-generator-includes-.xml'])

STOPS = ('settingscat', 'kodisettings')      # steps of Kodi's own settings pages: they always stop on finished ones


def first_state(skin, room):
    shutil.copytree(skin, room)
    pages = room / '1080i'
    for file in room.glob(ORIGINAL + '*'):
        shutil.copyfile(file, pages / file.name[len(ORIGINAL):])
        file.unlink()
    for file in pages.glob('IOS*.xml'):
        file.unlink()
    if (room / 'portrait').is_dir():
        shutil.rmtree(room / 'portrait')


def careful(name, step, pages, drawn, busy=[]):
    """`step` with its pages noted in `drawn`; when it stops, every page is as before."""
    def run(*args, **more):
        if busy:      # a step another step uses: the outer one answers for it
            return step(*args, **more)
        held = {f: f.read_bytes() for f in pages.glob('*.xml')}
        busy.append(name)
        said = drawn.setdefault(name, {'pages': [], 'error': ''})
        try:
            return step(*args, **more)
        except Exception as error:      # noqa: BLE001
            said['error'] = '%s: %s' % (type(error).__name__, ' '.join(str(error).split())[:160])
            for file in pages.glob('*.xml'):
                if file not in held:
                    file.unlink()
            for file, data in held.items():
                if not file.is_file() or file.read_bytes() != data:
                    file.write_bytes(data)
            return []
        finally:
            busy.pop()
            said['pages'] = sorted(set(said['pages']) | {f.name for f in pages.glob('*.xml') if held.get(f) != f.read_bytes()})
    return run


def watch_steps(ui, pages, drawn):
    """Every step windows_apply_ui.py loads from `ui` runs carefully."""
    plain = importlib.util.spec_from_file_location

    def spec_of(name, path, *args, **more):
        spec = plain(name, path, *args, **more)
        if spec and Path(path).resolve().parent == ui:
            load = spec.loader.exec_module

            def exec_module(module):
                load(module)
                for n, step in list(vars(module).items()):
                    if n.startswith(STEPS) and callable(step) and getattr(step, '__module__', '') == module.__name__:
                        setattr(module, n, careful(Path(path).stem, step, pages, drawn))
            spec.loader.exec_module = exec_module
        return spec
    importlib.util.spec_from_file_location = spec_of


def draw(tree, skin, room):
    sys.dont_write_bytecode = True
    first_state(skin, room)
    sys.path.insert(0, str(tree / 'scripts'))
    import shared_files
    sys.path.insert(0, str(shared_files.LIB))
    import navigation
    import portrait
    portrait.SPORTS_TAB = True      # as in windows_payload.build
    navigation.patch_skin(room)
    portrait.build(room, tree / 'migration/ios/userdata')
    drawn = {}
    watch_steps((tree / 'migration/windows/ui').resolve(), room / '1080i', drawn)
    import windows_apply_ui
    windows_apply_ui.apply(room)
    menu = room / '1080i/DialogContextMenu.xml'      # written from the phone's page, which takes over what stood at the held one's top: once is enough
    if menu.is_file():
        seen = set()
        text = re.sub(r'<onload\b[^>]*>[^<]*</onload>\s*', lambda m: '' if m[0].strip() in seen else seen.add(m[0].strip()) or m[0], menu.read_text(encoding='utf-8'))
        menu.write_text(text, encoding='utf-8')
    (room / 'drawn.json').write_text(json.dumps(drawn), encoding='utf-8')


if __name__ == '__main__':
    draw(*(Path(a).resolve() for a in sys.argv[1:4]))
