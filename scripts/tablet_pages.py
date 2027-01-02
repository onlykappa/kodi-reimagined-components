"""The pages of a tablet held sideways: the Windows pages, in a folder of their own beside the phone's (Sir, 2026-12-31; board v1.6/tablet-01-shrink).

make(skin) is given the finished skin of a phone package. It builds the Windows pages in a copy, as the Windows package does, and brings back into skin/tablet only
what differs from the phone's own 1080i folder (Kodi takes a page missing in a folder from 1080i), plus pictures the phone's skin has not got. The phone's own files
are never changed: a phone keeps every page to the byte, and deleting skin/tablet turns the whole thing off.

    python scripts/tablet_pages.py --skin <package>/addons/skin.arctic.fuse.3 [--work <empty folder outside the source>]
"""
import argparse
import importlib.util
from pathlib import Path
import shutil
import sys
import tempfile
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / 'migration/tablet'))
from tablet_home import EXIT, P2P_WORDS, cover_the_foot, no_p2p_words, no_power_button, no_ring_yet, open_tabs  # noqa: E402,F401 - a tablet draws its Home again with these same steps
FOLDER = 'tablet'                       # android_turn.FOLDER: the same name
SEED = ROOT / 'migration/ios/userdata'  # the clean settings the Windows package is built from, nobody's own
KEPT = 'windows-original-'              # the page makers put the stock page aside under this name, in the skin's root, and read it again while they draw; nothing on a device does


def windows_file(name):
    """One file of migration/windows/ui, by its place as windows_apply_ui.py does: `import ui` finds nothing when a package is made (two builds stopped there, 2027-01-01)."""
    spec = importlib.util.spec_from_file_location('tablet_' + name, ROOT / 'migration/windows/ui' / (name + '.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def windows_pages(skin):
    """The Windows pages into this skin copy. The machine that builds may be Linux or a Mac: the phone pages underneath are asked for as a PC's (ON_PC)."""
    sys.path[:0] = [str(ROOT / 'scripts')]
    import shared_files
    sys.path.insert(1, str(shared_files.LIB))
    import navigation
    import portrait
    import windows_apply_ui
    before = portrait.ON_PC, getattr(portrait, 'SPORTS_TAB', None)
    portrait.ON_PC, portrait.SPORTS_TAB = True, True
    try:
        navigation.patch_skin(skin)
        portrait.build(skin, SEED)
        windows_apply_ui.apply(skin, colours=False)      # nobody can choose a colour on a tablet yet, and the phone's skin does not have the names of light mode
    finally:
        portrait.ON_PC, portrait.SPORTS_TAB = before
    phone_only(skin, windows_apply_ui.PHONE_PAGES)
    shape = windows_file('screenshape')
    shape.fill_height(skin)
    shape.fill_pages(skin)
    home = windows_file('home')
    page = skin / '1080i/Home.xml'
    page.write_text(no_ring_yet(open_tabs(page.read_text(encoding='utf-8'), home.open_rows)), encoding='utf-8')
    page = skin / '1080i/Custom_1105_Search.xml'
    page.write_text(search_box(page.read_text(encoding='utf-8'), windows_file('hubs')), encoding='utf-8')
    import pages
    page = skin / '1080i/DialogBusy.xml'      # a finger taps Play twice on a tablet too: the phone's rule for a circle that has just come
    page.write_text(pages.young_circle(page.read_text(encoding='utf-8')), encoding='utf-8')


ADDONS_OWN = ('DeckSourceSelect.xml', 'source_progress.xml')       # an add-on brings these itself and Kodi finds them there, as on a PC


def phone_only(skin, names):
    """The pages a PC has no use for (names: it drops them; Android's own it never had), such as Check for updates: a tablet opens them sideways too, and Kodi never looks in
    `portrait` then, so nothing would open. The whole phone page, as high as the screen, as the stream card is shown (column.wrap, fit)."""
    column, unused = windows_file('column'), windows_file('quietwindows').GONE       # unused: the old side menu, which no wide page opens
    done = []
    for path in sorted((skin / 'portrait').glob('*.xml')):
        wide = skin / '1080i' / path.name
        if path.name in ADDONS_OWN or path.name in unused or wide.is_file() and path.name not in names:
            continue
        page = column.wrap(path.read_text(encoding='utf-8'), fit=True)
        low = '<left>%d</left><top>0</top><width>%d</width><height>%d</height>' % (column.LEFT, column.COLUMN, column.CANVAS[1])
        if page.count(low) != 1:
            raise ValueError('The column has a new form')
        # as high as the page inside it: a button placed from the bottom stands where the phone has it
        wide.write_text(page.replace(low, low.replace('<height>%d<' % column.CANVAS[1], '<height>%d<' % column.PORTRAIT_HEIGHT)), encoding='utf-8')
        done.append(path.name)
    print('Phone pages shown whole:', ', '.join(done))


def search_box(text, hubs):
    """The Search box of a tablet. On a PC a keyboard types into it and a thread of the Windows service reads it (startup_loader.SearchWatch); a tablet has neither: a tap only
    put the mark into the box, and nothing was searched. Here a tap opens the tablet's keyboard, and the page itself searches when the words have changed. And the box is
    always there: an iPad marks at its start that it has Apple's search field, which it shows upright only, so the wide page had no title and no box (run 53126196191)."""
    if 'Property(Portrait.SearchBar)' not in text:
        raise ValueError('The wide Search page has a new form')
    root = ET.fromstring(text.replace('Property(Portrait.SearchBar)', 'Property(Tablet.SearchBar)'))      # nobody sets that one
    parents = {child: parent for parent in root.iter() for child in parent}
    box, cover = (next(n for n in root.iter('control') if n.get('id') == str(i)) for i in (hubs.SEARCH_BOX, hubs.SEARCH_COVER))
    parents[cover].remove(cover)            # it lay over the box and kept a press from opening the keyboard
    font = box.find('font')
    if font is not None:
        font.text = 'wd_body'               # as large as the grey words that stand there first
    typed = 'Control.GetLabel(%d).index(1)' % hubs.SEARCH_BOX
    chosen = 'String.IsEqual(Window(Home).Property(Portrait.Search.Type),%s)'
    steps = [('', 'Skin.SetString(Windows.Search.Text,$ESCINFO[%s])' % typed), ('', 'SetProperty(Portrait.Search.Query,$ESCINFO[%s],home)' % typed)]
    for kind in ('', 'movie', 'tv'):
        here = chosen % kind if kind else '![%s | %s]' % (chosen % 'movie', chosen % 'tv')
        steps.append((here, 'SetProperty(Portrait.Search.Path,$ESCINFO[%s,%s],home)' % (typed, hubs._search(kind))))
    for condition, action in steps:
        node = ET.SubElement(box, 'ontextchange')
        node.text = action
        if condition:
            node.set('condition', condition)
    start = root.find('onload')
    for name in ('Query', 'Path', 'Type'):      # the box opens empty, so the last search goes too; not on the way back from a show that was found
        node = ET.Element('onload', {'condition': '!Window.Previous(videos)'})
        node.text = 'ClearProperty(Portrait.Search.%s,home)' % name
        root.insert(list(root).index(start), node)
    return ET.tostring(root, encoding='unicode')


def bring(made, skin):
    """From the built copy into the phone's skin. Returns (pages, pictures, clashes): a clash is a file outside 1080i that both have and that differs; it is left as the
    phone has it and named, never overwritten."""
    made, skin = Path(made), Path(skin)
    target = skin / FOLDER
    if target.exists():
        raise ValueError('%s is there already: give the skin of a fresh package' % target)
    pages, pictures, clashes = [], [], []
    for path in sorted(p for p in made.rglob('*') if p.is_file()):
        name = path.relative_to(made)
        if name.parts[0] in ('portrait', FOLDER) or '__pycache__' in name.parts or name.name.startswith(KEPT):
            continue
        own = skin / name
        if own.is_file() and own.read_bytes() == path.read_bytes():
            continue
        if name.parts[0] == '1080i':
            to = target.joinpath(*name.parts[1:])
            pages.append('/'.join(name.parts[1:]))
        elif own.exists():
            clashes.append(name.as_posix())
            continue
        else:
            to = own
            pictures.append(name.as_posix())
        to.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, to)
    return pages, pictures, clashes


# Not on a tablet (board v1.6/tablet-01-shrink): P2P, and the keyboards drawn for a PC. Without these pages Kodi takes the phone's own.
LEAVE_OUT = ('IOSWinP2P.xml', 'IOSWinPeers.xml', 'DialogKeyboard.xml', 'DialogNumeric.xml')
# A film keeps the phone's player and its Play on TV: portrait.py writes these into 1080i on the device, and Kodi must find them there.
PLAYER = ('VideoOSD.xml', 'VideoFullScreen.xml', 'DialogSeekBar.xml', 'IOSAirPlayFlow.xml', 'IOSPlayOnTV.xml', 'IOSTVBanner.xml', 'IOSTVCard.xml')
def leave_out(folder):
    """Takes what a tablet must not have out of the built pages. Returns what was changed."""
    done = []
    for name in LEAVE_OUT + PLAYER:
        if (folder / name).is_file():
            (folder / name).unlink()
            done.append('no ' + name)
    for path in sorted(folder.glob('*.xml')):
        text = path.read_text(encoding='utf-8')
        new = no_p2p_words(no_power_button(text))
        if new != text:
            path.write_text(new, encoding='utf-8')
            done.append('no power button or P2P words: ' + path.name)
        text, new = new, cover_the_foot(path.name, new)
        if new != text:
            path.write_text(new, encoding='utf-8')
            done.append('a cover down to the edge: ' + path.name)
    return done


def make(skin, work=None, build=windows_pages):
    skin = Path(skin).resolve()
    with tempfile.TemporaryDirectory(dir=work) as folder:
        copy = Path(folder) / 'addons' / skin.name
        shutil.copytree(skin, copy)
        build(copy)
        result = bring(copy, skin)
    for line in leave_out(skin / FOLDER):
        print(line)
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--skin', type=Path, required=True)
    parser.add_argument('--work', type=Path)
    args = parser.parse_args()
    if args.skin.resolve().is_relative_to(ROOT):
        parser.error('give a skin outside the source')
    pages, pictures, clashes = make(args.skin, args.work)
    print('Sideways pages: %d, pictures: %d' % (len(pages), len(pictures)))
    print('Left as the phone has them (%d): %s' % (len(clashes), ', '.join(clashes)))
