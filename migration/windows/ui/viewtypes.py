"""Windows-only View types (board v1.7/custom-05, approved by Sir 2027-01-01): the page under Customisation, and the two looks it offers besides today's.

Posters is today's grid and stays exactly as it is. Big posters: five across instead of seven, one line of title. List: names on the left, the one you are on shows its poster and story on the right.
A list of films is the same panel in all three (53 on the video page, 5201 in Search): it only takes other layouts, so keys, scrolling, the hold menu and the scroll bar work as they did.
service.kodi.windows.bootstrap/view_types.py fills the page. Window properties: vt.now, vt.title, vt.name.<n>, vt.art.<n>."""
from pathlib import Path
import copy
import re
import sys
import xml.etree.ElementTree as ET
sys.path.append(str(Path(__file__).resolve().parents[3] / 'scripts'))
import shared_files

sys.path.insert(0, str(shared_files.LIB))
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'service.kodi.windows.bootstrap'))
import portrait as p
import focusring
import grid
import home
import setpage
import view_types as vt
from customise import white_ring

NAME = 'IOSWinViews.xml'
CHOSEN = 'String.IsEqual(Skin.String(%s),%%s)' % vt.SETTING
BIG, LIST = CHOSEN % 'large', CHOSEN % 'list'
TODAY = '![%s] + ![%s]' % (BIG, LIST)
PLAIN = '<scroll>false</scroll>'
BIG_W, BIG_H = 325, 488
BIG_ITEM = (355, 588)
ROW_W, ROW_H = 1072, 88
DETAIL_X = 1206                       # where the poster and the story of a list begin
LINE = 32                             # one line of wd_body: the story ends with a whole line (seen in Kodi: its last line was cut in the middle)
DETAIL_W = 1920 - DETAIL_X - 78       # 78: the scroll bar at the edge
MARK = 'the chosen film of a list (viewtypes.py)'
ROW_PICTURE = 'vt_row.png'
TEXTURES = {ROW_PICTURE: lambda: p.rounded(52, 52, 20)}
# (page, panel, where the detail's top is, the poster's height, the left edge of the group the panel is in)
PLACES = (('MyVideoNav.xml', '53', 190, 540, grid.COLUMN), ('Custom_1105_Search.xml', '5201', 312, 440, 0))


def _layouts(body, body_on, size, when):
    return [ET.fromstring('<%s width="%d" height="%d" condition="%s">%s</%s>' % (name, size[0], size[1], when, inside, name)) for name, inside in (('itemlayout', body), ('focusedlayout', body_on))]


def _scaled(node, by):
    for tag in ('left', 'top', 'width', 'height'):
        for child in node.iter(tag):
            if re.fullmatch(r'-?\d+', child.text or ''):
                child.text = str(int(round(int(child.text) * by)))


def _under(layout, height):
    """What stands under the poster in a layout: its title lines."""
    return [(holder, c) for holder in layout.iter() for c in holder.findall('control') if c.get('type') in ('textbox', 'label') and int(c.findtext('top') or 0) >= height]


def _name(x, y, w, h, font, color):
    return p.label(x, y, w, h, '$INFO[ListItem.Label]', font, color, 'left', PLAIN)


def big(panel):
    """Today's poster with everything on it, larger; its title in one line under it."""
    out = []
    for name in ('itemlayout', 'focusedlayout'):
        made = copy.deepcopy(panel.find(name))
        pictures = [c for c in made.iter('control') if c.get('type') == 'image' and '(poster)' in (c.findtext('texture') or '')]
        width, height = int(pictures[0].findtext('width')), int(pictures[0].findtext('height'))
        at = int(pictures[0].findtext('left') or 0)
        for holder, title in _under(made, height):
            holder.remove(title)
        by = BIG_W / width
        for child in made:
            _scaled(child, by)
        for ring in made.iter('texture'):
            if focusring.NAMED.search(ring.text or ''):
                radius = int(round(int(focusring.NAMED.search(ring.text)[2]) * by))
                ring.text, _ = focusring.NAMED.subn(lambda m: '%s_%d.png' % (m[1], radius), ring.text)
                ring.set('border', str(radius))
        holder = next((c for c in made.findall('control') if (c.findtext('visible') or '') == grid.PARENT), made)
        left = int(round(at * by))
        holder.append(ET.fromstring(_name(left, left + BIG_H + 12, BIG_W, 36, 'wd_body', p.WHITE)))
        made.set('width', str(BIG_ITEM[0]))
        made.set('height', str(BIG_ITEM[1]))
        made.set('condition', BIG)
        out.append(made)
    return out


def names(ident):
    """One line for each film; the one chosen on a grey card with the white ring, which goes with the focus."""
    body = lambda ink, card='': '<control type="group"><visible>%s</visible>%s%s</control>' % (grid.PARENT, card, _name(36, 0, ROW_W - 72, ROW_H, 'wd_v12_name', ink))
    card = p.image(0, 2, ROW_W, ROW_H - 4, p.MEDIA + ROW_PICTURE, 'FF3A3A3C', border=20) + focusring.image(0, 2, ROW_W, ROW_H - 4, 20, ident)
    return _layouts(body('FFC7C7CC'), body(p.WHITE, card), (ROW_W, ROW_H), LIST)


def _of(node, ident):
    """The same drawing, told of the chosen film of a list instead of a list's own item."""
    return ET.fromstring(re.sub(r'(?<![\w).])ListItem\.', 'Container(%s).ListItem.' % ident, ET.tostring(node, encoding='unicode')))


def detail(panel, ident, top, height, origin):
    """The poster with its marks, the name, the facts and the story of the film one is on."""
    item = panel.find('itemlayout')
    picture = next(c for c in item.iter('control') if c.get('type') == 'image' and '(poster)' in (c.findtext('texture') or ''))
    tall, off = int(picture.findtext('height')), int(picture.findtext('left') or 0)
    shown = ET.fromstring('<control type="group"><left>%d</left><top>%d</top></control>' % (DETAIL_X - origin - int(off * height / tall), top - int(off * height / tall)))
    poster = copy.deepcopy(item)
    for holder, title in _under(poster, tall):
        holder.remove(title)
    for child in poster:
        _scaled(child, height / tall)
        shown.append(_of(child, ident))
    for hidden in [c for c in shown.iter('visible') if (c.text or '').endswith('IsEqual(Container(%s).ListItem.Label,..)' % ident)]:
        hidden.text = '!String.IsEqual(Container(%s).ListItem.Label,..)' % ident
    says = lambda what, before='': '$INFO[Container(%s).ListItem.%s%s]' % (ident, what, ',' + before if before else '')
    x, y = DETAIL_X - origin, top + height + 24
    known = '!String.IsEmpty(Container(%s).ListItem.Genre)' % ident
    title = p.label(x, y, DETAIL_W, 50, '[B]%s[/B]' % says('Label'), 'wd_v12_opt', p.WHITE, 'left', PLAIN)
    facts = ''.join(p.label(x, y + 52, DETAIL_W, 36, text, 'wd_v12_small', p.GREY, 'left', PLAIN + '<visible>%s</visible>' % when) for text, when in (
        (says('Genre') + says('Year', ' · ') + says('MPAA', ' · '), known), (says('Year') + says('MPAA', ' · '), '!' + known)))
    story = p.textbox(x, y + 100, DETAIL_W, (1080 - 24 - (y + 100)) // LINE * LINE, says('Plot'), 'wd_body', 'FFD1D1D6')
    out = ET.fromstring('<control type="group"><description>%s</description><visible>%s + Control.IsVisible(%s) + Integer.IsGreater(Container(%s).NumItems,0)</visible>%s%s%s</control>'
                        % (MARK, LIST, ident, ident, title, facts, story))
    out.insert(2, shown)
    return out


def looks(text, ident, top, height, origin):
    """A page with its film panel in three looks. Runs again on a page that has them."""
    root = ET.fromstring(text)
    parents = {c: q for q in root.iter() for c in q}
    panel = next(c for c in root.iter('control') if c.get('id') == ident)
    holder = parents[panel]
    for old in [c for c in holder.findall('control') if c.findtext('description') == MARK]:
        holder.remove(old)
    for layout in panel.findall('itemlayout') + panel.findall('focusedlayout'):
        if vt.SETTING in (layout.get('condition') or '') and layout.get('condition') != TODAY:
            panel.remove(layout)
    for name in ('itemlayout', 'focusedlayout'):
        panel.find(name).attrib.pop('condition', None)
    made = big(panel) + names(ident)
    beside = detail(panel, ident, top, height, origin)
    at = list(panel).index(panel.find('focusedlayout')) + 1
    for name in ('itemlayout', 'focusedlayout'):
        panel.find(name).set('condition', TODAY)
    for n, layout in enumerate(made):
        panel.insert(at + n, layout)
    holder.insert(list(holder).index(panel) + 1, beside)
    return ET.tostring(root, encoding='unicode')


# ---- the page --------------------------------------------------------------------------------------------------------------------------------------------
W, H, M, GAP = 1920, 1080, 72, 30
TILE_W = (W - 2 * M - 2 * GAP) // 3
SHOT_W = 528
SHOT_H = SHOT_W * 9 // 16
Z = SHOT_W / 1920
PIC = (TILE_W - SHOT_W) // 2
TILE_H = PIC + SHOT_H + 124
TOP, RESET_H = 190, 108
PROP = lambda name: 'Window.Property(%s)' % name
SAYS = lambda name, value: 'String.IsEqual(%s,%s)' % (PROP(name), value)


def _z(*values):
    return [int(round(v * Z)) for v in values]


def _pic(x, y, w, h, texture, color=p.WHITE, **more):
    return p.image(*_z(x, y, w, h), texture, color, **more)


def _text(x, y, w, h, text, font, color=p.WHITE, extra=''):
    return p.label(*_z(x, y, w, h), text, font, color, 'left', PLAIN + extra)


def _film(x, y, w, h, n):
    return _pic(x, y, w, h, '$INFO[%s]' % PROP('vt.art.%d' % n), aspect='>scale', background=True, diffuse=p.MEDIA + 'poster_mask.png')


def _said(n):
    return '$INFO[%s]' % PROP('vt.name.%d' % n)


def _head():
    return (p.icon(*_z(84, grid.BAR_CENTRE - 22, 44), 'chevron-left.png', p.WHITE) + _text(grid.SIDE + 90, grid.BAR_CENTRE - 40, 900, 80, '[B]$INFO[%s][/B]' % PROP('vt.title'), 'wd_vt_head') +
            _pic(1896, 190, 14, 870, p.MEDIA + 'white.png', 'FF1C1C1E') + _pic(1896, 190, 14, 380, p.MEDIA + 'white.png', 'FF8E8E93'))


def _small(kind):
    """Each look in small, from the same measures as the page itself."""
    out, x0 = _head(), grid.SIDE
    if kind == '':
        for n in range(14):
            x, y = x0 + n % 7 * grid.ITEM[0], grid.TOP + n // 7 * grid.ITEM[1]
            out += _film(x, y, *grid.POSTER, n) + _text(x, y + grid.POSTER[1] + 8, grid.POSTER[0], 36, _said(n), 'wd_vt_small')
    elif kind == 'large':
        for n in range(10):
            x, y = x0 + n % 5 * BIG_ITEM[0], grid.TOP + n // 5 * BIG_ITEM[1]
            out += _film(x, y, BIG_W, BIG_H, n) + _text(x, y + BIG_H + 12, BIG_W, 36, _said(n), 'wd_vt_small')
    else:
        out += _pic(x0, grid.TOP + 2, ROW_W, ROW_H - 4, p.MEDIA + 'vt_row_small.png', 'FF3A3A3C', border=5, extra='<visible>!String.IsEmpty(%s)</visible>' % PROP('vt.name.0'))
        out += ''.join(_text(x0 + 36, grid.TOP + n * ROW_H, ROW_W - 72, ROW_H, _said(n), 'wd_vt_name', 'FFC7C7CC' if n else p.WHITE) for n in range(10))
        out += _film(DETAIL_X, grid.TOP, 360, 540, 0) + _text(DETAIL_X, grid.TOP + 564, DETAIL_W, 50, _said(0), 'wd_vt_name')
    return out


TEXTURES['vt_row_small.png'] = lambda: p.rounded(14, 14, 5)
TEXTURES['lp_tile.png'] = lambda: p.rounded(96, 96, 38)
TEXTURES['lp_ring.png'] = lambda: p.outline(112, 112, 46, 6)


def _button(ident, x, y, w, h, **to):
    return ('<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label></label><texturefocus /><texturenofocus />%s</control>'
            % (ident, x, y, w, h, ''.join('<on%s>%d</on%s>' % (way, target, way) for way, target in to.items())))


def _tile(n, key, name):
    """The small picture first, then the tile's foot over what hangs out below it."""
    x, ident, foot = M + n * (TILE_W + GAP), vt.FIRST + n, TOP + PIC + SHOT_H
    on = SAYS('vt.now', key or 'posters')
    out = p.image(x, TOP, TILE_W, TILE_H, p.MEDIA + 'lp_tile.png', p.SURFACE, border=38)
    out += p.image(x, TOP, TILE_W, TILE_H, p.MEDIA + 'lp_tile.png', p.SURFACE2, '<visible>%s</visible>' % on, border=38)
    out += '<control type="group"><left>%d</left><top>%d</top>%s%s</control>' % (x + PIC, TOP + PIC, p.image(0, 0, SHOT_W, SHOT_H, p.MEDIA + 'white.png', p.BG), _small(key))
    for color, when in ((p.SURFACE, '!' + on), (p.SURFACE2, on)):
        seen = '<visible>%s</visible>' % when
        out += p.image(x, foot, TILE_W, TILE_H - PIC - SHOT_H, p.MEDIA + 'lp_tile.png', color, seen, border=38) + p.image(x, foot, TILE_W, 60, p.MEDIA + 'white.png', color, seen)
    tick = '<control type="group"><width>43</width><height>50</height><visible>%s</visible>%s%s</control>' % (on, p.image(0, 4, 43, 43, p.MEDIA + 'avatar.png', 'FF0A84FF'), p.icon(10, 14, 23, 'check.png', p.WHITE))
    word = p.label(0, 0, 10, 50, '[B]%s[/B]' % name, 'wd_v12_opt', p.WHITE, 'left', PLAIN).replace('<width>10</width>', '<width>auto</width>')
    out += ('<control type="grouplist"><left>%d</left><top>%d</top><width>%d</width><height>50</height><orientation>horizontal</orientation><align>center</align><itemgap>18</itemgap>'
            '<usecontrolcoords>true</usecontrolcoords>%s%s</control>' % (x + 20, foot + 18, TILE_W - 40, word, tick))
    if not key:
        out += p.label(x, foot + 68, TILE_W, 38, '(default)', 'wd_v12_text', p.GREY, 'center', PLAIN)
    out += p.image(x - 8, TOP - 8, TILE_W + 16, TILE_H + 16, p.MEDIA + 'lp_ring.png', p.WHITE, '<visible>Control.HasFocus(%d)</visible>' % ident, border=46)
    last = len(vt.CHOICES) - 1
    return out + _button(ident, x, TOP, TILE_W, TILE_H, up=vt.BACK, down=vt.RESET, left=ident - 1 if n else ident, right=ident + 1 if n < last else ident)


def page():
    full, y = W - 2 * M, TOP + TILE_H + 44
    body = p.image(0, 0, W, H, p.MEDIA + 'white.png', p.BG) + setpage.back_button(vt.FIRST, vt.FIRST)
    body += p.label(setpage.TITLE_X, 26, 1500, 81, '[B]View types[/B]', 'wd_v12_head', p.WHITE, 'left', PLAIN)
    body += p.label(M + 16, 112, 1760, 40, 'How movies and shows look when you open a row, Library or Search. These pictures are your own.', 'wd_v12_small', p.GREY, 'left', PLAIN)
    body += ''.join(_tile(n, key, name) for n, (key, name) in enumerate(vt.CHOICES))
    body += p.surface(M, y, full, RESET_H, 'sp_both.png', p.SURFACE, setpage.CARD_R) + white_ring(vt.RESET, M, y, full, RESET_H, 'both')
    body += p.label(M, y, full, RESET_H, '[B]Reset to defaults[/B]', 'wd_button', p.WHITE, 'center', PLAIN)
    body += _button(vt.RESET, M, y, full, RESET_H, up=vt.FIRST, down=vt.RESET, left=vt.RESET, right=vt.RESET)
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- %s, the View types page (board v1.7/custom-05) -->\n<window type="dialog"><defaultcontrol always="true">%d</defaultcontrol>'
            '<animation effect="fade" start="0" end="100" time="160">WindowOpen</animation><animation effect="fade" start="100" end="0" time="120">WindowClose</animation>'
            '<controls>%s</controls></window>\n' % (p.MARKER, vt.FIRST, body))


def install(skin):
    skin = Path(skin)
    media = skin / 'extras/portrait'
    media.mkdir(parents=True, exist_ok=True)
    for name, draw in TEXTURES.items():
        (media / name).write_bytes(draw())
    done = []
    made = {NAME: page()}
    for name, *where in PLACES:
        target = skin / '1080i' / name
        if target.is_file():
            made[name] = looks(target.read_text(encoding='utf-8'), *where)
    for name, text in made.items():
        target = skin / '1080i' / name
        if not target.is_file() or target.read_text(encoding='utf-8') != text:
            target.write_text(text, encoding='utf-8')
            done.append(name)
    return done
