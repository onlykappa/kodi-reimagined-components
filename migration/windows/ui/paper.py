"""Light mode (boards v1.7/look-02 part 4 and 5, custom-03b), as the last build step of the Windows skin.

Kodi looks a colour up by its name before it reads it as a code, and a colour theme of the skin is a list of names. So colors/light.xml names the dark codes themselves (FF1C1C1E, a card) and says
what each is in light (white). Dark has no such list: every page is drawn from the very codes that stand in it, as always. Names tell capitals apart, and nothing else does: a code written in small
letters (ffffffff) is in no list and stays what it is in both. That is how the words on a blue button, on a picture or on a coloured tile keep their white: this step finds them and writes them small.
On the pages that are white in light and not light grey (Home, a film, Library) the page and its bars have names of their own, which are the same codes in dark.
The black that fades over a picture is a picture itself: each has a light twin, chosen by a variable."""
import colorsys
import json
from pathlib import Path
import re
import struct
import xml.etree.ElementTree as ET
import zlib

THEME, NOTE = 'light', 'extras/paper.json'      # the note: what the app needs to do the same to a Home it draws again
ON = 'String.IsEqual(Skin.CurrentColourTheme,%s)' % THEME
CODE = re.compile(r'(?i)^[0-9A-F]{8}$')
TEXTS = ('textcolor', 'focusedcolor', 'disabledcolor', 'selectedcolor', 'invalidcolor', 'shadowcolor')
MARK = re.compile(r'(?s)<!--.*?-->|<(texture\w*|bordertexture)((?: [^>]*[^/>])?)>([^<]+)<|<(%s)>([^<]+)<' % '|'.join(TEXTS))
DIFFUSE = re.compile(r'colordiffuse="([^"]*)"')
# Measured by the Designer: the board's greys, and the second shade of each colour (links, marks, small words).
SAID = {'FFFFFF': '000000', '000000': 'F2F2F7', '1C1C1E': 'FFFFFF', '2C2C2E': 'E5E5EA', '3A3A3C': 'E0E0E5', '39393D': 'E0E0E5', '48484A': 'C7C7CC', '636366': '8E8E93', '8E8E93': '6C6C70', 'A1A1A6': '5C5C61',
        '98989D': '5C5C61', 'AEAEB2': '5C5C61', 'C7C7CC': '3C3C43', 'D1D1D6': '1C1C1E', 'E5E5EA': '2C2C2E', 'F2F2F7': '1C1C1E', 'EBEBF5': '3C3C43', '121214': 'F2F2F7',
        'FF6961': 'C9252D', 'FF9F0A': 'B35300', 'FFD60A': '856800', '30D158': '1F7A35', '40C8E0': '00718A', '4FA8FF': '0063CC', '4EA1FF': '0063CC', '64B5FF': '0063CC', '8CC8FF': '0063CC',
        'C77DFF': '7A30C9', 'BF5AF2': '7A30C9', 'FF6B9D': 'C2255C'}
NAMES = {'Paper_Page': ('FF000000', 'FFFFFFFF'), 'Paper_Bar': ('FF1C1C1E', 'FFEEEEF0'),      # name: (dark, light)
         'Paper_Ink': ('80000000', '80FFFFFF'),      # grey words on a white button: in light the button is black
         'Paper_Glass': ('FFFFFFFF', '00FFFFFF'), 'Paper_Lid': ('00FFFFFF', 'FFFFFFFF')}
# The dark glass of a button (Info, the round x and star): a button's own picture cannot be swapped by a variable, so its light twin lies under it. In dark the twin is not to be seen, in light the glass is not.
GLASS = re.compile(r'/glass_\d+\.png$')
BUTTON = re.compile(r'(?s)<control type="button"(?:(?!<control[ >]).)*?</control>')
LID = re.compile(r'(?s)<!--light-->.*?<!--/light-->')
WHITE_PAGES = re.compile(r'^(Home|DialogVideoInfo|MyVideoNav|Custom_110[135]_\w+|IOSPerson|IOSLibraryShow|IOSSports\w*|IOSLive)\.xml$')
# Dark in both, with why: the whole page stands on a film or is made of pictures a button cannot swap.
DARK = re.compile(r'^(VideoOSD\w*|VideoFullScreen|DialogSeekBar|DialogSubtitles|IOSStream\w*|IOSSearching|IOSTrailer|DialogAddonSettings|DialogKeyboard|IOSPhone\w*|Custom_13\w*|Startup|IOSNextUp\w*|IOSUpNext|IOSStillWatching|IOSTrackMenu|IOS(Audio|Video|Subtitle)Settings|Custom_\w*(OSD|Buffering)\w*|IOSWatchHold|IOSSkip\w*)\.xml$')
GLYPH = re.compile(r'extras/icons/|_i_|(?i:glyph)|Property\([^)]*icon\)|Ctx_Icon|/chevron|/check')
TILE = re.compile(r'/(tile\d*|round_s|rp_tile20|avatar\w*|co_dot)\.png$')
# Pictures with colours of their own that mean something (a maker's mark, a switch that is on, the app's own sign): the same in both.
OWN = re.compile(r'/(brand_\w+|kodi_\w+|drive_mark|sl_drive|ic_letter|toggle_on|p2p_tg_on|p2p_proton|person_none|show_person|alert|wd_focus_52)\.png$')
KEEP = re.compile(r'/(co_screen|co_half|co_dot)\.png$|Setup\.\d+\.icon\)\]$')      # the Colour page shows a light and a dark screen, and the colours themselves; the makers' marks in Settings
SIGN = re.compile(r'/tile\d+\.png$')      # the small tile before a row's name: its white sign stays white
RING = re.compile(r'/(focus_\d+|show_ring_\w+|\w*ring\w*)\.png$')      # round what is chosen: black in light, also round a picture (board)
SWITCH = re.compile(r'/(toggle_off|rw_off|p2p_tg_off)\.png$')      # a switch that is off: its knob stays white
OURS = re.compile(r'^special://skin/extras/(portrait|windows)/[^$]+\.png$')


def _rgb(code):
    return tuple(int(code[n:n + 2], 16) for n in (0, 2, 4))


def colourful(code):
    r = _rgb(code[-6:])
    return max(r) - min(r) > 60 and max(r) > 110


def light(code):
    """The light code of a dark one (both eight figures, capitals), or the same when it stands for itself."""
    see, body = code[:2].upper(), code[2:].upper()
    if body == '000000' and see != 'FF':
        return see + body      # a veil: it darkens what is under it in both
    if body in SAID:
        return see + SAID[body]
    r, g, b = _rgb(body)
    if max(r, g, b) - min(r, g, b) <= 12:      # another grey: the nearest two of the board, in between
        known = sorted((_rgb(k)[1], _rgb(v)[1]) for k, v in SAID.items() if max(_rgb(k)) - min(_rgb(k)) <= 12 and k not in ('000000', '121214'))
        low, high = max([k for k in known if k[0] <= g] or known[:1]), min([k for k in known if k[0] >= g] or known[-1:])
        mid = low[1] if high[0] == low[0] else low[1] + (high[1] - low[1]) * (g - low[0]) / (high[0] - low[0])
        return see + '%02X' % round(mid) * 3
    h, l, s = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
    if l < .3:                  # a dark tint behind a coloured word
        return see + ''.join('%02X' % round(255 * v) for v in colorsys.hls_to_rgb(h, .9, min(s, .8)))
    return see + body           # a full colour stays


def _grey(v):
    """Where a grey of a picture goes: the board's greys, and in between what is in between."""
    steps = ((0, 255), (28, 250), (44, 229), (58, 224), (99, 142), (142, 108), (161, 92), (199, 60), (255, 0))
    for (a, x), (b, y) in zip(steps, steps[1:]):
        if v <= b:
            return x + (y - x) * (v - a) / (b - a)


def read_png(data):
    """-> (width, height, [(r, g, b, a)]) of a PNG of eight bits a part; the build machine and the app have no picture library."""
    at, head, packed, colours, clear = 8, None, [], b'', b''
    while at < len(data):
        size, name = struct.unpack('>I4s', data[at:at + 8])
        body = data[at + 8:at + 8 + size]
        at += size + 12
        if name == b'IHDR':
            head = struct.unpack('>IIBBBBB', body)
        elif name == b'PLTE':
            colours = body
        elif name == b'tRNS':
            clear = body
        elif name == b'IDAT':
            packed.append(body)
    width, height, bits, form, _, _, laced = head
    step = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[form]
    if bits != 8 or laced:
        raise ValueError('a PNG this reader does not know')
    raw, line, before, out = zlib.decompress(b''.join(packed)), width * step, bytearray(width * step), []
    for y in range(height):
        start = y * (line + 1)
        way, row = raw[start], bytearray(raw[start + 1:start + 1 + line])
        if way == 2:
            row = bytearray((a + b) & 255 for a, b in zip(row, before))
        elif way:
            for n in range(line):
                left, up, corner = row[n - step] if n >= step else 0, before[n], before[n - step] if n >= step else 0
                if way == 1:
                    add = left
                elif way == 3:
                    add = (left + up) >> 1
                else:
                    p = left + up - corner
                    a, b, c = abs(p - left), abs(p - up), abs(p - corner)
                    add = left if a <= b and a <= c else up if b <= c else corner
                row[n] = (row[n] + add) & 255
        before = row
        if form == 6:
            out.extend(zip(row[0::4], row[1::4], row[2::4], row[3::4]))
        elif form == 2:
            out.extend((r, g, b, 255) for r, g, b in zip(row[0::3], row[1::3], row[2::3]))
        elif form == 4:
            out.extend((v, v, v, a) for v, a in zip(row[0::2], row[1::2]))
        elif form == 0:
            out.extend((v, v, v, 255) for v in row)
        else:
            out.extend((colours[3 * v], colours[3 * v + 1], colours[3 * v + 2], clear[v] if v < len(clear) else 255) for v in row)
    return width, height, out


def write_png(width, height, pixels):
    flat = bytes(v for p in pixels for v in p)
    rows = b''.join(b'\0' + flat[y * width * 4:(y + 1) * width * 4] for y in range(height))
    part = lambda name, body: struct.pack('>I', len(body)) + name + body + struct.pack('>I', zlib.crc32(name + body) & 0xffffffff)
    return b'\x89PNG\r\n\x1a\n' + part(b'IHDR', struct.pack('>IIBBBBB', width, height, 8, 6, 0, 0, 0)) + part(b'IDAT', zlib.compress(rows, 9)) + part(b'IEND', b'')


def twin(data, switch=False):
    """The light twin of a picture (both PNG files): dark becomes bright and bright dark, a tint stays that tint, and how much one sees through it stays."""
    width, height, pixels = read_png(data)
    seen = {}

    def turn(r, g, b):
        if switch:      # the knob white, what it runs in the grey that is seen on white and on the page
            k = max(0, (g - 110) / 145)
            return tuple(round(v + (255 - v) * k) for v in (199, 199, 204))
        h, l, s = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
        if max(r, g, b) - min(r, g, b) > 90 and l > .3:
            return r, g, b
        return tuple(round(255 * v) for v in colorsys.hls_to_rgb(h, _grey(255 * l) / 255, s))
    for p in set(pixels):
        seen[p] = turn(*p[:3]) + (p[3],)
    return write_png(width, height, [seen[p] for p in pixels])


def is_white(data):
    """A plain white picture takes whatever colour it is given."""
    return all(min(p[:3]) > 225 for p in set(read_png(data)[2]) if p[3] > 24)


def twins_of(pages, whites):
    """The pictures on these pages that need a light twin."""
    found = {t.strip() for text in pages for t in re.findall(r'<(?:texture\w*|bordertexture)(?: [^>]*[^/>])?>([^<]+)<', text)}
    return {t for t in found if OURS.match(t) and t.rsplit('/', 1)[-1] not in whites and not OWN.search(t)}


def _num(node, key):
    text = (node.findtext(key) or '').strip()
    return float(text) if re.match(r'^-?\d+(\.\d+)?$', text) else None


def _sees(node):
    return {(v.text or '').strip() for v in node.findall('visible')}


def _code(node, tag):
    return (node.get('colordiffuse') if tag.startswith(('texture', 'border')) else node.text) or ''


def kind(texture, whites):
    """'glyph' (drawn in its colour), 'shape' (a plain white picture that takes its colour) or 'picture' (it has colours of its own)."""
    if GLYPH.search(texture):
        return 'glyph'
    if '$' in texture:
        return 'picture'
    return 'shape' if texture.rsplit('/', 1)[-1] in whites else 'picture'


def full(code, texture=''):
    """Is this a piece in a strong colour? White words on it stay white."""
    if CODE.match(code):
        return colourful(code) and code[:2].upper() >= '80'
    return 'Look_Fill' in code and not re.search('FFFFFF|[0-9A-F]{2}([0-9A-F]{2})\\1|FF2C2C2E|FF1C1C1E|FF3A3A3C', code) or '$INFO' in code and bool(TILE.search(texture))


def glass(node):
    """Is this a button of dark glass that gets a light one under it?"""
    own = node.find('texturenofocus')
    return node.get('type') == 'button' and own is not None and bool(GLASS.search((own.text or '').strip())) and _num(node, 'width') is not None and _num(node, 'height') is not None


def sign(code):
    """Does a small tile keep this colour? A strong one, white (a maker's mark stands on it), the middle grey, and the one the app says."""
    return '$INFO' in code or full(code) or bool(re.search('(?i)(FFFFFF|636366|8E8E93)$', code))


def fixed(root, whites, twins):
    """The colour places that keep their code in light: {element}."""
    out = set()

    def backdrop(at, under, see):
        """Is the last thing painted under this point one that keeps its colour?"""
        for box, sees, stays in reversed(under):
            if box[0] <= at[0] <= box[0] + box[2] and box[1] <= at[1] <= box[1] + box[3] and sees <= see:
                return stays
        return False

    def walk(holder, x, y, under, see):
        signs = []      # the small tiles of this group: their signs are beside them, whatever is shown when
        for node in holder:
            if node.tag in ('itemlayout', 'focusedlayout', 'channellayout', 'focusedchannellayout', 'rulerlayout'):
                walk(node, 0, 0, list(under[-1:]) if under and under[-1][2] else [], see)
                continue
            if node.tag in ('include', 'definition', 'includes'):
                walk(node, 0, 0, [], set())
                continue
            if node.tag != 'control':
                continue
            left, top, w, h = (x + (_num(node, 'left') or 0), y + (_num(node, 'top') or 0), _num(node, 'width'), _num(node, 'height'))
            mine = see | _sees(node)
            if node.get('type') in ('group', 'grouplist', 'list', 'fixedlist', 'panel', 'wraplist'):
                inner = node.find('controls')
                walk(node if inner is None else inner, left, top, under, mine)
                continue
            box = (left, top, w, h) if w and h else None
            middle = (left + (w or 0) / 2, top + (h or 0) / 2)
            stays = backdrop(middle, under, mine) or any(abs(middle[0] - a) < 3 and abs(middle[1] - b) < 3 for a, b in signs)
            pictures = [e for e in node if e.tag.startswith(('texture', 'bordertexture')) and (e.text or '').strip()]
            for e in pictures:
                code, what = e.get('colordiffuse') or '', kind((e.text or '').strip(), whites)
                if glass(node) and GLASS.search(e.text.strip()) and e.text.strip() in twins:
                    continue
                if KEEP.search(e.text) or SIGN.search(e.text) and sign(code):
                    out.add(e)
                    if SIGN.search(e.text) and box:
                        signs.append(middle)
                twin_here = e.text.strip() in twins and e.tag == 'texture'
                if what == 'picture' and (not twin_here or code.upper().endswith('FFFFFF')) or what == 'glyph' and stays or what == 'shape' and not RING.search(e.text) and (full(code, e.text) or stays and not code.upper().endswith('1C1C1E')):
                    out.add(e)
            if node.get('type') == 'image' and box and pictures and min(w, h) >= 18:
                e = pictures[0]; code, text = e.get('colordiffuse') or '', e.text.strip(); what = kind(text, whites)
                if text in twins:
                    under.append((box, mine, False))
                elif what == 'picture' and not OWN.search(text):
                    under.append((box, mine, min(w, h) >= 60))
                elif what == 'shape' and not RING.search(text):
                    veil = bool(re.match(r'(?i)^[3-9A-E][0-9A-F]000000$', code))
                    faint = CODE.match(code) and code[:2].upper() < '60' and not veil
                    if not faint and '$INFO' not in code or full(code, text):
                        under.append((box, mine, bool(full(code, text) or veil)))
            for e in node:
                if e.tag in TEXTS:
                    tag = {'focusedcolor': 'texturefocus', 'textcolor': 'texturenofocus'}.get(e.tag)
                    own = node.find(tag) if tag and node.get('type') in ('button', 'togglebutton', 'radiobutton') else None
                    if own is not None and (own.text or '').strip():
                        code = own.get('colordiffuse') or ''
                        if full(code) or own.text.strip() in twins and not glass(node):      # a button's own picture cannot be swapped
                            out.add(e)
                    elif stays:
                        out.add(e)
    top = root.find('controls')
    walk(root if top is None else top, 0, 0, [], set())
    return out


def small(code):
    return code.lower()


def page(text, file_name, whites, twins, names=()):
    """-> (the page, {codes that light names}, {pictures with a twin}). `names`: {name: code} of the skin's own colour names."""
    root = ET.fromstring(text.encode('utf-8'))
    dark, white = bool(DARK.match(file_name)), bool(WHITE_PAGES.match(file_name))
    stay = set() if dark else fixed(root, whites, twins)
    todo = iter([e for e in root.iter() if e.text and (re.match(r'(texture\w*|bordertexture)$', e.tag) or e.tag in TEXTS and not e.attrib)])
    used, drawn = set(), set()
    lids = set() if dark else {e for c in root.iter('control') if glass(c) for e in c if e.tag.startswith('texture') and GLASS.search((e.text or '').strip()) and e.text.strip() in twins}

    def one(code, e):
        if not CODE.match(code):
            return names[code].lower() if dark and code in names else code
        if e in lids:
            return 'Paper_Glass' if code.upper() == 'FFFFFFFF' else small(code)
        if dark or e in stay:
            return small(code)
        code = code.upper()
        if e.tag in TEXTS and code == NAMES['Paper_Ink'][0]:
            return 'Paper_Ink'
        if white and e.tag not in TEXTS and code in ('FF000000', 'FF1C1C1E'):
            return 'Paper_Page' if code == 'FF000000' else 'Paper_Bar'
        used.add(code)
        return code

    def swap(m):
        if m[0].startswith('<!--'):
            return m[0]
        e = next(todo)
        if m[4]:
            if e.tag != m[4] or (e.text or '') != m[5]:
                raise ValueError('%s: %r is not %r' % (file_name, m[0], e.tag))
            return '<%s>%s<' % (m[4], one(m[5], e))
        if e.tag != m[1]:
            raise ValueError('%s: %r is not %r' % (file_name, m[0], e.tag))
        said, name = DIFFUSE.sub(lambda d: 'colordiffuse="%s"' % one(d[1], e), m[2]), m[3]
        if not dark and name.strip() in twins and e.tag == 'texture':
            drawn.add(name.strip())
            name = '$VAR[%s]' % variable_name(name.strip())
        return '<%s%s>%s<' % (m[1], said, name)
    done = MARK.sub(swap, text)
    if next(todo, None) is not None:
        raise ValueError('%s: a colour was read that the text does not have' % file_name)
    return BUTTON.sub(lambda m: lid(m[0]) + m[0], done) if lids else done, used, drawn


def lid(button):
    """The light glass under a button of dark glass: as large, shown and moved as the button."""
    own = re.search(r'<texturenofocus([^>]*)>([^<]+)<', button)
    if not own or 'Paper_Glass' not in own[1]:
        return ''
    place = ''.join(m[0] for m in re.finditer(r'(?s)<(left|right|top|bottom|centerleft|centertop|width|height|visible|animation)[ >].*?</\1>', button))
    return '<!--light--><control type="image">%s<texture%s>%s</texture></control><!--/light-->' % (place, own[1].replace('Paper_Glass', 'Paper_Lid'), twin_path(own[2].strip()))


def variable_name(texture):
    return 'Paper_' + re.sub(r'\W', '_', texture.rsplit('/', 1)[-1].rsplit('.', 1)[0])


def twin_path(texture):
    return texture[:-4] + '_light.png'


def variable(texture):
    return '<variable name="%s"><value condition="%s">%s</value><value>%s</value></variable>' % (variable_name(texture), ON, twin_path(texture), texture)


def plain(text):
    """The page as it looks in dark, written as it was: names and variables with their own codes again."""
    text = LID.sub('', text)
    for name, (code, _) in NAMES.items():
        text = text.replace('"%s"' % name, '"%s"' % code).replace('>%s<' % name, '>%s<' % code)
    return text


def same_in_dark(before, after, twins, names=()):
    """Does dark see the very page it saw? The same codes, capitals aside; a name of the skin is the code it stands for."""
    def codes(text):
        for name in names:
            text = re.sub(r'(?<=[">])%s(?=["<])' % re.escape(name), names[name], text)
        return text.upper()
    for texture in twins:
        after = after.replace('$VAR[%s]' % variable_name(texture), texture)
    return codes(before) == codes(plain(after))


def named(text):
    """{name: code} of a list of colours."""
    return {c.get('name'): (c.text or '').strip() for c in ET.fromstring(text.encode('utf-8')).iter('color')}


def named_light(name, code):
    """The skin below us names its colours itself: words (fg) and what is behind them (bg)."""
    kind_of = re.match(r'(?:main|dialog)_(fg|bg)_', name)
    return code[:2] + {'fg': '1c1c1e', 'bg': 'f2f2f7'}[kind_of[1]] if kind_of else light(code.upper())


def theme(codes, names=()):
    rows = {code: light(code) for code in codes}
    rows.update({name: named_light(name, names[name]) for name in names if re.match(r'(main|dialog)_', name)})
    rows.update({name: bright for name, (_, bright) in NAMES.items()})
    return '<?xml version="1.0" encoding="UTF-8"?>\n<colors>\n%s</colors>\n' % ''.join('    <color name="%s">%s</color>\n' % row for row in sorted(rows.items()) if row[0] != row[1])


def _file(skin, texture):
    return Path(skin) / texture[len('special://skin/'):]


def whites_of(skin, pages):
    """The names of the plain white pictures these pages use. One that cannot be read counts as white, as it was drawn before."""
    found = {t.strip() for text in pages for t in re.findall(r'<(?:texture\w*|bordertexture)(?: [^>]*[^/>])?>([^<$]+)<', text)}
    out = set()
    for texture in found:
        path = _file(skin, texture) if texture.startswith('special://skin/') else Path(skin) / 'media' / texture
        try:
            if GLYPH.search(texture) or path.suffix.lower() != '.png' or not path.is_file() or is_white(path.read_bytes()):
                out.add(path.name)
        except (ValueError, KeyError, zlib.error):
            out.add(path.name)
    return out


def drawn_later():
    """The codes of the pages the app itself draws again (home_rows.py): Shift and the menu at the side may stand there tomorrow."""
    here = Path(__file__).resolve().parent
    return {c for name in ('home', 'shifthome', 'sidemenu', 'header') for c in re.findall(r"'([0-9A-F]{8})'", (here / (name + '.py')).read_text(encoding='utf-8')) if re.search('[A-F]', c)}


def install(skin):
    """The build's step: writes colors/light.xml, the light twins and the pages that need either; where that is done already (the app drawing Home again) only the pages. -> the pages."""
    skin, done, codes, drawn = Path(skin), [], {'FF' + k for k in SAID}, set()
    pages = {p: p.read_bytes().decode('utf-8') for p in sorted((skin / '1080i').glob('*.xml'))}
    pages = {p: text for p, text in pages.items() if 'special://skin/extras/' in text or 'colordiffuse="FF' in text}
    note = skin / NOTE
    again = note.is_file()
    if not again and not (skin / 'colors/defaults.xml').is_file():
        return []      # the app draws Home again on a skin that has no light mode
    if again:
        said = json.loads(note.read_text(encoding='utf-8'))
        whites, twins, names = set(said['whites']), set(said['twins']), said['names']
    else:
        names = named((skin / 'colors/defaults.xml').read_bytes().decode('utf-8'))
        whites = whites_of(skin, pages.values())
        twins = {t for t in twins_of([text for p, text in pages.items() if not DARK.match(p.name)], whites) if _file(skin, t).is_file()}
    for path, text in pages.items():
        if again and (path.name != 'Home.xml' or 'Paper_Page' in text):
            continue
        new, used, pictures = page(text, path.name, whites, twins, names)
        codes |= used
        drawn |= pictures
        if new != text:
            if not same_in_dark(text, new, pictures, names):
                raise ValueError('%s would look different in dark' % path.name)
            path.write_bytes(new.encode('utf-8'))
            done.append(path.name)
    if again:
        return done
    for texture in sorted(twins):
        _file(skin, twin_path(texture)).write_bytes(twin(_file(skin, texture).read_bytes(), bool(SWITCH.search(texture))))
    for path, last, lines in ((skin / '1080i/Includes.xml', '</includes>', [variable(t) for t in sorted(twins)]),
                              (skin / 'colors/defaults.xml', '</colors>', ['<color name="%s">%s</color>' % (n, dark) for n, (dark, _) in sorted(NAMES.items())])):
        text = path.read_bytes().decode('utf-8')
        end = text.rindex(last)
        path.write_bytes((text[:end] + ''.join(line + '\n' for line in lines) + text[end:]).encode('utf-8'))
    (skin / 'colors' / (THEME + '.xml')).write_bytes(theme(codes | drawn_later(), names).encode('utf-8'))
    note.write_bytes(json.dumps({'whites': sorted(whites), 'twins': sorted(twins), 'names': names}).encode('utf-8'))
    return done
