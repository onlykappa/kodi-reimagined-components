"""Windows-only check over the finished skin: no button, switch or text of an app window stands below or beside the 1920x1080 canvas.

A phone sheet keeps the phone's numbers (a page 1080 wide and 2090 high). Left at those numbers on a PC its foot is below the screen: the bell of a show could be switched unseen
(HOME PC, 2026-12-31). `outside()` reads each window as Kodi lays it out (groups inside groups, `right`, `bottom`, the zoom that makes a card of a sheet) and names what ends outside.
What a list or a grouplist holds scrolls, so only the list itself is measured. A part that an animation moves in is fine when one of its places is on the screen.
"""
from pathlib import Path
import itertools
import re
import xml.etree.ElementTree as ET

CANVAS = (1920, 1080)
SLACK = 20                 # a text box is a little taller than its letters, a tap area a little wider than its picture
SCROLLS = ('list', 'panel', 'fixedlist', 'wraplist', 'grouplist', 'epggrid')
SAYS = ('button', 'togglebutton', 'radiobutton', 'selectbutton', 'edit', 'sliderex', 'slider', 'spincontrol', 'spincontrolex', 'label', 'textbox', 'fadelabel') + SCROLLS


def number(text, whole):
    """A length as Kodi reads it: 120, 50%, -40r (from the far side). None for none, auto or a param."""
    text = (text or '').strip()
    try:
        if text.endswith('%'):return float(text[:-1]) * whole / 100
        if text.endswith('r'):return whole - float(text[:-1])
        return float(text)
    except ValueError:
        return None


def place(node, wide, high):
    """(left, top, width, height) of a control inside a parent of that size."""
    get = lambda tag, whole: number(node.findtext(tag), whole)
    width, height = get('width', wide), get('height', high)
    left, right, top, bottom = get('left', wide), get('right', wide), get('top', high), get('bottom', high)
    middle, centre = get('centerleft', wide), get('centertop', high)
    if width is None:
        width = wide - (left or 0) - (right or 0)
    if height is None:
        height = high - (top or 0) - (bottom or 0)
    if left is None:
        left = middle - width / 2 if middle is not None else wide - right - width if right is not None else 0
    if top is None:
        top = centre - height / 2 if centre is not None else high - bottom - height if bottom is not None else 0
    return left, top, width, height


def pair(text, default):
    parts = [p for p in (text or '').split(',') if p.strip()]
    try:
        values = [float(p) for p in parts]
    except ValueError:
        return default
    return tuple(values[:2]) if len(values) >= 2 else (values[0], default[1] if default == (0.0, 0.0) else values[0]) if values else default


def moves(node, box):
    """The places the lasting animations of a control can give it: a list of (always, scale x, scale y, shift x, shift y)."""
    out = []
    for anim in node.findall('animation'):
        effects = [anim] if anim.get('effect') else []
        if (anim.text or '').strip().lower() != 'conditional' and (anim.get('type') or '').lower() != 'conditional':
            continue
        always = (anim.get('condition') or '').strip().lower() == 'true'
        for effect in effects + anim.findall('effect'):
            kind = effect.get('effect') or effect.get('type')
            if kind == 'slide':
                x, y = pair(effect.get('end'), (0.0, 0.0))
                out.append((always, 1, 1, x, y))
            elif kind == 'zoom':
                end = [p for p in (effect.get('end') or '100').split(',') if p.strip()]
                if len(end) > 2:
                    continue
                zx, zy = pair(effect.get('end'), (100.0, 100.0))
                centre = effect.get('center') or 'auto'
                cx, cy = (box[0] + box[2] / 2, box[1] + box[3] / 2) if centre == 'auto' else pair(centre, (0.0, 0.0))
                out.append((always, zx / 100, zy / 100, cx - cx * zx / 100, cy - cy * zy / 100))
    return out


def places(node, box):
    """Every transform a control can stand under: the lasting ones always, each of the others on or off (at most four, so that a page stays quick to read)."""
    all_of = moves(node, box)
    fixed, free = [m for m in all_of if m[0]], [m for m in all_of if not m[0]][:4]
    for chosen in itertools.product((False, True), repeat=len(free)):
        sx = sy = 1.0
        x = y = 0.0
        for _, zx, zy, dx, dy in fixed + [m for m, on in zip(free, chosen) if on]:
            sx, sy, x, y = sx * zx, sy * zy, x * zx + dx, y * zy + dy
        yield sx, sy, x, y


def name_of(node):
    words = ' '.join((node.findtext('label') or '').split())
    return '%s %s%s' % (node.get('type'), node.get('id') or '-', ' "%s"' % words[:40] if words and not words.startswith('$') else '')


def window(root):
    """[(what, left, top, right, bottom)] of the parts of one window that end outside the canvas wherever they can stand."""
    out = []

    def walk(box, frames, wide, high):
        for node in box:
            if node.tag == 'controls':
                walk(node, frames, wide, high)
                continue
            if node.tag != 'control' or (node.findtext('visible') or '').strip().lower() == 'false':
                continue
            left, top, width, height = place(node, wide, high)
            here = set()
            for ax, ay, bx, by in frames:
                for sx, sy, x, y in places(node, (left, top, width, height)):
                    here.add((round(ax * sx, 4), round(ay * sy, 4), round(bx + ax * x, 1), round(by + ay * y, 1)))
            kind = node.get('type')
            behind = kind == 'button' and not node.findtext('label') and width > 1000 and height > 1000      # the layer behind a sheet: a click beside it closes
            if kind in SAYS and width > 2 and height > 2 and not behind:
                spots = [(bx + ax * left, by + ay * top, bx + ax * (left + width), by + ay * (top + height)) for ax, ay, bx, by in here]
                if not any(l >= -SLACK and t >= -SLACK and r <= CANVAS[0] + SLACK and b <= CANVAS[1] + SLACK for l, t, r, b in spots):
                    best = min(spots, key=lambda s: max(0, -s[0]) + max(0, -s[1]) + max(0, s[2] - CANVAS[0]) + max(0, s[3] - CANVAS[1]))
                    out.append((name_of(node),) + tuple(int(round(v)) for v in best))
            if kind not in SCROLLS:
                walk(node, [(ax, ay, bx + ax * left, by + ay * top) for ax, ay, bx, by in sorted(here)[:16]], width, height)
    walk(root, [(1.0, 1.0, 0.0, 0.0)], *CANVAS)
    return out


def outside(skin, names=None):
    """{window: [(what, left, top, right, bottom)]} for the finished windows of a skin."""
    out = {}
    for path in sorted((Path(skin) / '1080i').glob('*.xml')):
        if names is not None and path.name not in names:
            continue
        try:
            root = ET.fromstring(path.read_bytes())
        except ET.ParseError:
            continue
        found = window(root) if root.tag == 'window' else []
        if found:
            out[path.name] = found
    return out


# Parts that stand outside on purpose, or that are measured wrong by a reader that does not run Kodi. Every other window that is named is a fault.
FINE = {'Custom_1101_Hub.xml': 'Fuse: the row list runs under the top bar', 'Custom_1102_Hub.xml': 'the same', 'Custom_1104_Hub.xml': 'the same', 'Custom_1106_Hub.xml': 'the same',
        'Custom_1107_Hub.xml': 'the same', 'Custom_1108_Hub.xml': 'the same', 'Custom_1109_Hub.xml': 'the same',
        'DialogContextMenu.xml': 'labels parked beside the screen to hold the words of the rows', 'IOSLibraryItem.xml': 'the speed graph\'s label, parked (libraryitem.py)',
        'IOSPictureMenu.xml': 'the list is taller than what it holds: the card ends at 1061', 'IOSPlayOnTV.xml': 'the phone\'s sheet: Windows opens its own, IOSWinPlayOnTV',
        'IOSProfiles.xml': 'only the grey note under nine rows', 'MusicOSD.xml': 'Kodi\'s music player', 'MusicVisualisation.xml': 'the same', 'VideoOSDBookmarks.xml': 'Kodi\'s bookmarks',
        'MyVideoNav.xml': 'lists parked beside the screen'}


def cut_off(skin):
    """What is outside and not known to be fine."""
    return {name: found for name, found in outside(skin).items() if name not in FINE}


# --- two texts in one place --------------------------------------------------------------------------------------------------------------------------------------------------

TEXTS = ('label', 'textbox', 'fadelabel')
TAGS = re.compile(r'\[/?(?:B|I|LIGHT|UPPERCASE|LOWERCASE|CAPITALIZE|COLOR[^\]]*)\]')
TOUCH = 4                  # this much is no clash: a letter's own edge


def parts(condition):
    """What all has to be true for a condition: its members between the outer plus signs, without the spaces."""
    text, out, depth, start = re.sub(r'\s+', '', condition or ''), [], 0, 0
    while text.startswith('[') and text.endswith(']') and _closes(text) == len(text) - 1:
        text = text[1:-1]
    for n, sign in enumerate(text):
        depth += (sign in '[(') - (sign in '])')
        if depth == 0 and sign == '|':
            return [text]
        if depth == 0 and sign == '+':
            out.append(text[start:n])
            start = n + 1
    out.append(text[start:])
    return [inner for part in out if part for inner in (parts(part) if part.startswith('[') and part != text else [part])]


def _closes(text):
    depth = 0
    for n, sign in enumerate(text):
        depth += (sign == '[') - (sign == ']')
        if depth == 0:
            return n
    return -1


def never_both(one, other):
    """Whether two lists of members can be seen not to be true together: X with !X, or one property with two values."""
    turned = lambda part: part[2:-1] if part.startswith('![') and _closes(part[1:]) == len(part) - 2 else part[1:] if part.startswith('!') else '!' + part
    values = {}
    for part in one:
        found = re.fullmatch(r'String\.IsEqual\((.+),([^,]*)\)', part, re.I)
        if found:
            values.setdefault(found.group(1).lower(), set()).add(found.group(2).lower())
    low = {part.lower() for part in one} | {turned(turned(part)).lower() for part in one}
    for part in other:
        if turned(part).lower() in low or ('!' + part).lower() in low or ('![' + part + ']').lower() in low:
            return True
        found = re.fullmatch(r'String\.IsEqual\((.+),([^,]*)\)', part, re.I)
        if found and values.get(found.group(1).lower(), {found.group(2).lower()}) != {found.group(2).lower()}:
            return True
        found = re.fullmatch(r'String\.IsEmpty\((.+)\)', part, re.I)
        if found and found.group(1).lower() in values and '' not in values[found.group(1).lower()]:
            return True
    return False


def letters(node, box, sizes, words_of=None):
    """Where the letters of a text stand: a word that is written out takes about its own width, one that is filled in later can take the whole box."""
    left, top, width, height = box
    size = sizes.get((node.findtext('font') or '').strip(), 30)
    words = TAGS.sub('', re.sub(r'\$ADDON\[\S+ (\d+)\]', lambda m: (words_of or {}).get(m.group(1), m.group()), node.findtext('label') or '')).strip()
    if words and '$' not in words:
        long = min(width, .62 * size * len(words))
        align = (node.findtext('align') or 'left').strip()
        left += 0 if align == 'left' else width - long if align == 'right' else (width - long) / 2
        width = long
    if node.get('type') == 'textbox':
        return left, top, left + width, top + height
    middle = top + height / 2 if (node.findtext('aligny') or '').strip() == 'center' else top + size / 2
    return left, middle - size / 2, left + width, middle + size / 2


def shared(root, sizes, words_of=None):
    """[(text, text, pixels across, pixels down)] of the texts in one window that can run into each other. `sizes` is {font: size}, `words_of` {number: word} of the add-on's language.
    Not compared: one list row with another, the items of a grouplist, two texts that start at the same spot (two states of one line), and two conditions that exclude each other.
    It names places worth a look, not faults: whether a name ever gets that long, only its page knows."""
    out = []

    def gather(box, x, y, wide, high, seen):
        found = []
        for node in box:
            if node.tag == 'controls':
                found += gather(node, x, y, wide, high, seen)
                continue
            if node.tag != 'control' or (node.findtext('visible') or '').strip().lower() == 'false' or node.find('animation') is not None and node.get('type') == 'group':
                if node.tag == 'control' and node.find('animation') is not None:
                    compare(gather(node, 0, 0, *place(node, wide, high)[2:], []))      # it moves: only within itself
                continue
            left, top, width, height = place(node, wide, high)
            here = seen + [part for v in node.findall('visible') for part in parts(v.text)]
            kind = node.get('type')
            if kind in TEXTS and (node.findtext('label') or node.findtext('info')):
                found.append(((node.findtext('label') or node.findtext('info')).strip(), letters(node, (x + left, y + top, width, height), sizes, words_of), here, (round(x + left), round(y + top))))
            elif kind in SCROLLS:
                for layout in node.findall('itemlayout'):
                    compare(gather(layout, 0, 0, number(layout.get('width'), width) or width, number(layout.get('height'), height) or height, []))
                if kind == 'grouplist':
                    for child in node.findall('control'):
                        compare(gather([child], 0, 0, width, height, here))
            else:
                found += gather(node, x + left, y + top, width, height, here)
        return found

    def compare(found):
        for (a, p, one, here), (b, q, other, there) in itertools.combinations(found, 2):
            across, down = min(p[2], q[2]) - max(p[0], q[0]), min(p[3], q[3]) - max(p[1], q[1])
            if across > TOUCH and down > TOUCH and a != b and here != there and not never_both(one, other):
                out.append((a, b, int(round(across)), int(round(down))))
    compare(gather(root, 0, 0, *CANVAS, []))
    return list(dict.fromkeys(out))
