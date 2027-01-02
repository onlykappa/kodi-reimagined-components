"""The colour a person chooses (board v1.7/look-02, Version 1.7), as the last build step of the Windows skin: every blue of the finished pages becomes a skin variable.

Nothing chosen: each variable gives the very code that stood there, so the app looks as it always did. A chosen colour is a pair, as blue has been all along: one shade for filled buttons (Look.Fill)
and a lighter one for links, marks and small words on dark (Look.Text), and the colour of a word on a filled button (Look.Word: white, on yellow black). look_colour.py writes those skin strings.
Play, the page you are on and the chosen season are filled only once a colour is chosen: their generators mark them (lit), and the mark is taken out here.
The page files are never changed by hand, and a page written next year needs nothing: its blues are found here."""
from pathlib import Path
import re
import xml.etree.ElementTree as ET

BLUE = 'FF0A84FF'      # what a generator writes for the accent; this step makes the variable of it
BLUES = {'0A84FF': 'Fill', '4FA8FF': 'Text', '4EA1FF': 'Text', '64B5FF': 'Text'}
CODE = re.compile(r'(?i)^[0-9A-F]{8}$')
MARK = re.compile(r'(?s)<!--.*?-->|colordiffuse="([^"]*)"|<(?:textcolor|focusedcolor|disabledcolor|selectedcolor|invalidcolor)(?: look="[A-Za-z]+")?>([^<]*)<')
LOOK = re.compile(r' look="[A-Za-z]+"')
TEXTS = ('textcolor', 'focusedcolor', 'disabledcolor', 'selectedcolor', 'invalidcolor')
STATE = 'one of several state colours (green good, orange careful, red bad, blue at work): another colour would say another thing'
TILE = 'the tile of a row in a list of many coloured tiles: each thing has its own colour'
# What stays blue whatever is chosen: (page, what is drawn there: the picture's path or the words, why). Both are regular expressions.
STAYS = (
    (r'^(Settings|Custom_1130_Tools|IOSAddonsHome|IOSOnboarding)\.xml$', r'/tile84\.png$', TILE),
    (r'^IOSAccounts\.xml$|^IOSDriveAccount\.xml$|^IOSFilesBrowser\.xml$', r'/tile84\.png$', TILE),
    (r'^IOSWinCustom\.xml$', r'/tile84\.png$', TILE),
    (r'^Custom_1103_Hub\.xml$', r'/round_s\.png$', TILE),
    (r'^MyVideoNav\.xml$', r'/tile100\.png$', TILE),
    (r'^IOSWinReport\.xml$', r'/rp_tile20\.png$', TILE),
    (r'^IOSNotifications\.xml$', r'/r21\.png$|Property\((msg|nt|n)\S*icon\)|/icons/|Property\([^)]*(glyph|icon)\)', 'the kind of a notice: each kind has its own colour'),
    (r'^IOSLibraryShow\.xml$', r'/dot\.png$', STATE),
    (r'^IOSLibraryStatus\.xml$', r'/pill21\.png$', STATE),
    (r'^IOSBell', r'Property\(chip\)', STATE),
    (r'^IOS(SafeUpdate|Updates)\.xml$', r'/pill_108\.png$', STATE),
    (r'^IOSProviders(Page)?\.xml$', r'pv_i_|/avatar\.png$|Property\((word|prov\.\d+\.status)\)', STATE),
    (r'^IOSWin(AllLinks|Links?)\.xml$', r'lh_i_|Property\(lh\.', STATE),
    (r'^IOSWinHosted(Source)?\.xml$', r'hs_i_', STATE),
    (r'^IOSWinP2P\.xml$', r'Property\(p\.(r\d\.)?(icon|word|state)\)', STATE),
    (r'^IOSWinPeers\.xml$', r'Property\(pe\.(icon|note)\)|/pill_72\.png$', STATE),
    (r'^IOSWinSavedLinks\.xml$', r'/sl_link\.png$', STATE),
    (r'^IOSLibraryFiles\.xml$', r'Property\(mov\.\d+\.badge\)', STATE),
    (r'^IOSWinColour\.xml$', r'/co_dot\.png$', 'the colours one can pick'),
    (r'^IOSPhone', r'', 'a page of the phones: it never opens on a PC, and their build does not have the variables'),
)



def lit(xml, **shades):
    """Marks a white button with black words, or any other piece (code='Fill' or 'Word'), that wears the chosen colour as a whole. Nothing chosen: it stays what it is."""
    for code, shade in (shades or {'FFFFFFFF': 'Fill', 'FF000000': 'Word'}).items():
        xml = xml.replace('colordiffuse="%s"' % code, 'colordiffuse="%s" look="%s"' % (code, shade))
        xml = re.sub(r'<(textcolor|focusedcolor)>%s<' % code, r'<\1 look="%s">%s<' % (shade, code), xml)
    return xml


def stays(page, drawn):
    """Why this blue is no accent, or ''."""
    return next((why for where, what, why in STAYS if re.search(where, page) and re.search(what, drawn)), '')


def name(shade, code):
    return 'Look_%s_%s' % (shade, code)


def variable(shade, code):
    """Kodi takes the first value whose condition holds. The see-through part of the code (the first two figures) stays as it is."""
    said, keep = 'Skin.String(Look.%s)' % shade, shade != 'Text'      # a fill and the word on it are the same in light mode: small letters (paper.py)
    return ('<variable name="%s"><value condition="!String.IsEmpty(%s)">$INFO[%s,%s]</value><value>%s</value></variable>' % (name(shade, code), said, said, code[:2].lower() if keep else code[:2], code.lower() if shade == 'Word' and code == 'FFFFFFFF' else code))


def _num(node, key):
    text = (node.findtext(key) or '').strip()
    return float(text) if re.match(r'^-?\d+(\.\d+)?$', text) else None


def _box(node):
    x, y, w, h = (_num(node, k) for k in ('left', 'top', 'width', 'height'))
    return None if w is None or h is None else (x or 0, y or 0, w, h)


def _sees(node):
    return {(v.text or '').strip() for v in node.findall('visible')}


def _accent(code):
    return bool(CODE.match(code)) and code[2:].upper() in BLUES


def on_filled(root, page):
    """The white words and glyphs that stand on a filled blue button: {element}. Only where the fill is there whenever the word is, so a word that also stands on grey keeps its white."""
    out = set()
    for holder in root.iter():
        fills = []
        for node in holder.findall('control'):
            pictures = [t for t in node.iter() if t.tag.startswith('texture') and t.get('colordiffuse')]
            box = _box(node)
            if node.get('type') == 'image' and box and pictures and pictures[0].get('colordiffuse').upper() == 'FF0A84FF' and min(box[2:]) >= 24 and not stays(page, pictures[0].text or ''):
                fills.append((box, _sees(node)))
            elif node.get('type') in ('label', 'image') and box:
                white = [e for e in ([node.find('textcolor')] if node.get('type') == 'label' else pictures[:1]) if e is not None and (e.text if e.tag == 'textcolor' else e.get('colordiffuse')) in ('FFFFFFFF', 'ffffffff')]
                middle = box[0] + box[2] / 2, box[1] + box[3] / 2
                if white and any(f[0] <= middle[0] <= f[0] + f[2] and f[1] <= middle[1] <= f[1] + f[3] and box[3] <= f[3] + 1 and see <= _sees(node) for f, see in fills):
                    out.add(white[0])
            if node.get('type') in ('button', 'togglebutton'):
                for tag, word in (('texturefocus', 'focusedcolor'), ('texturenofocus', 'textcolor')):
                    picture, ink = node.find(tag), node.find(word)
                    if picture is not None and ink is not None and (picture.get('colordiffuse') or '').upper() == 'FF0A84FF' and (ink.text or '').upper() == 'FFFFFFFF':
                        out.add(ink)
    return out


def choices(root, page):
    """Every colour place of the page in the order of the file: [(code, shade or '')]."""
    words, out = on_filled(root, page), []
    parents = {c: q for q in root.iter() for c in q}
    for node in root.iter():
        code = node.get('colordiffuse')
        if code is not None:
            drawn, glyph = node.text or '', 'extras/icons/' in (node.text or '') or '_i_' in (node.text or '')
            shade = node.get('look') if node.get('look') else 'Word' if node in words else '' if not _accent(code) or stays(page, drawn) else 'Text' if glyph else BLUES[code[2:].upper()]
            out.append((code, shade))
        if node.tag in TEXTS:
            code = node.text or ''
            owner = parents.get(node)
            drawn = '' if owner is None else owner.findtext('label') or ''
            out.append((code, node.get('look') if node.get('look') else 'Word' if node in words else '' if not _accent(code) or stays(page, drawn) else 'Text'))      # a word on dark takes the lighter shade, whatever blue it has today
    return out


def page(text, file_name):
    """-> (the page with variables, {(shade, code)})."""
    todo, used = iter(choices(ET.fromstring(text.encode('utf-8')), file_name)), set()

    def swap(m):
        if m[0].startswith('<!--'):
            return m[0]
        old = m[1] if m[1] is not None else m[2]
        code, shade = next(todo)
        if old != code:
            raise ValueError('%s: %r is not the colour %r that was read there' % (file_name, old, code))
        if not shade:
            return m[0]
        used.add((shade, code.upper()))
        return m[0].replace(old, '$VAR[%s]' % name(shade, code.upper()))
    done = LOOK.sub('', MARK.sub(swap, text))
    if next(todo, None) is not None:
        raise ValueError('%s: a colour was read that the text does not have' % file_name)
    return done, used


def plain(text):
    """The page as it looks when nothing is chosen: each variable with its own code again."""
    return re.sub(r'\$VAR\[Look_[A-Za-z]+_([0-9A-F]{8})\]', r'\1', text)


def unmarked(skin):
    """Instead of install, where nobody can choose a colour yet (a tablet held sideways): the marks of lit() go, every colour stays the code it is. -> the pages."""
    done = []
    for path in sorted((Path(skin) / '1080i').glob('*.xml')):
        raw = path.read_bytes().decode('utf-8')
        if ' look="' in raw:
            path.write_bytes(LOOK.sub('', raw).encode('utf-8'))
            done.append(path.name)
    return done


def install(skin):
    folder, every, done = Path(skin) / '1080i', set(), []
    for path in sorted(folder.glob('*.xml')):
        if path.name.startswith('Includes'):
            continue
        raw = path.read_bytes().decode('utf-8')
        if ' look="' not in raw and not re.search('(?i)' + '|'.join(BLUES), raw):
            continue
        new, used = page(raw, path.name)
        if used:
            if plain(new).upper() != plain(LOOK.sub('', raw)).upper():      # plain on both: a test copy brings pages that have some of their variables already
                raise ValueError('%s would look different with nothing chosen' % path.name)
            path.write_bytes(new.encode('utf-8'))
            every |= used
            done.append(path.name)
    if every:
        target = folder / 'Includes.xml'
        text = target.read_bytes().decode('utf-8')
        have = {m[1]: m[0] for m in re.finditer(r'<variable name="(Look_[^"]+)">.*?</variable>\n?', text, re.S)}
        for shade, code in every:      # a copy that has them from an older step: what they say may have changed
            text = text.replace(have.pop(name(shade, code), '\0'), '')
        end = text.rindex('</includes>')
        target.write_bytes((text[:end] + ''.join(variable(*one) + '\n' for one in sorted(every) if name(*one) not in have) + text[end:]).encode('utf-8'))
    return done
