"""Windows-only Layout page (IOSWinLayout.xml), board v1.7/custom-03, approved by Sir 2027-01-01. service.kodi.windows.bootstrap/layout_page.py fills it.

Two pictures to pick Home, Movies and TV from, two for the menu, the three sizes, and Reset to defaults. Each picture is the person's own Home in small, drawn here from the same measures Home has
(home.py, shifthome.py), and wears the other choices at once. The page is longer than the screen and scrolls, one block at a time.
Window properties: lp.home, lp.menu, lp.size (what stands now), lp.hero.*, lp.pick.*, lp.row.<n>, lp.cards.<n>, lp.poster.<n>.<card>, lp.wide.<n>.<card>."""
from pathlib import Path
import sys
sys.path.append(str(Path(__file__).resolve().parents[3] / 'scripts'))
import shared_files

sys.path.insert(0, str(shared_files.LIB))
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'service.kodi.windows.bootstrap'))
import portrait as p
import home
import layout_page as lp
import setpage
import shifthome
from customise import white_ring

NAME = 'IOSWinLayout.xml'
W, H, M, GAP = 1920, 1080, 72, 38
TILE_W = (W - 2 * M - GAP) // 2
SHOT_W = 819
SHOT_H = SHOT_W * 9 // 16
Z = SHOT_W / 1920
PIC_Y = 34
TILE_H = PIC_Y + SHOT_H + 124
CAP_H, TOP = 46, 172
SIZE_H, RESET_H = 92, 108
PLAIN = '<scroll>false</scroll>'
SIDE_W = 114
# a picture's `border` has to be its own corner, or the ends come out pointed (seen in Kodi, 2027-01-01)
TEXTURES = {'lp_tile.png': lambda: p.rounded(96, 96, 38), 'lp_bar.png': lambda: p.rounded(38, 38, 19), 'lp_pill.png': lambda: p.rounded(30, 30, 15), 'lp_seg.png': lambda: p.rounded(64, 64, 26),
            'lp_part.png': lambda: p.rounded(52, 52, 20), 'lp_seg_ring.png': lambda: p.outline(64, 64, 24, 6), 'lp_ring.png': lambda: p.outline(112, 112, 46, 6), 'lp_shade.png': lambda: p.png(256, 4, lambda x, y: (0, 0, 0, shifthome._left(x / 255))),
            'lp_low.png': lambda: p.png(4, 256, lambda x, y: (0, 0, 0, shifthome._bottom(1 - y / 255)))}
PROP = lambda name: 'Window.Property(%s)' % name
SAYS = lambda name, value: 'String.IsEqual(%s,%s)' % (PROP(name), value)


def _z(*values):
    return [int(round(v * Z)) for v in values]


def _pic(x, y, w, h, texture, color=p.WHITE, **more):
    return p.image(*_z(x, y, w, h), texture, color, **more)


def _text(x, y, w, h, text, font, color=p.WHITE, extra=''):
    return p.label(*_z(x, y, w, h), text, font, color, 'left', PLAIN + extra)


def _poster(x, y, w, h, n, c, wide=False):
    return _pic(x, y, w, h, '$INFO[%s]' % PROP('lp.%s.%d.%d' % ('wide' if wide else 'poster', n, c)), aspect='>scale', background=True,
                diffuse=p.MEDIA + ('thumb_mask.png' if wide else 'poster_mask.png'))


def _pill(x, y, w, color):
    x, y, w = _z(x, y, w)
    return p.image(x, y, w, 30, p.MEDIA + 'lp_pill.png', color, border=15)


def _top_menu():
    """The bar with the page one is on in the middle: the words are the app's own."""
    x, y, w, _ = _z(480, 18, 960, 88)
    out = p.image(x, y, w, 38, p.MEDIA + 'lp_bar.png', 'E61C1C1E', border=19) + _pill(500, 26, 150, p.SURFACE2)
    for n, name in enumerate(('Home', 'Movies', 'Sports', 'TV', 'Library', 'Search')):
        out += p.label(*_z(500 + n * 154, 26, 150, 72), '[B]%s[/B]' % name, 'wd_lp_12', p.ACCENT if not n else p.WHITE, 'center', PLAIN)
    return out + _text(72, 25, 300, 70, '[B]Home[/B]', 'wd_lp_head')


def _side_menu():
    """The narrow rail: icons alone, the page one is on in blue."""
    out = _pic(0, 0, SIDE_W, 1080, p.MEDIA + 'white.png', 'FF121214')
    glyphs = ['magnifying-glass.png'] + [next(g for _, key, _, g in home.TABS if key == want) for want in ('home', 'movies', 'live', 'sports', 'tv', 'library')]
    for n, glyph in enumerate(glyphs):
        out += p.icon(*_z(35, 162 + 20 + n * 99, 45), glyph, 'FF4EA1FF' if n == 1 else 'FFC7C7CC')
    for n, glyph in enumerate(('bell.png', 'gear.png', 'power.png')):
        out += p.icon(*_z(38, 1080 - 36 - 72 * (3 - n) + 16, 39), glyph, 'FF98989D')
    return out


def _big(left):
    """Today's Home: the big picture with Play and Info, and the first two rows."""
    x, out = 72 + left, ''
    out += _pic(680, 120, 1240, 450, '$INFO[%s]' % PROP('lp.hero.art'), aspect='>scale', background=True) + _pic(680, 120, 510, 450, 'special://skin/extras/windows/hero_left.png')
    out += _pic(0, 390, 1920, 180, p.MEDIA + 'hero_fade.png')
    out += _text(x, 170, 1300, 90, '[B]$INFO[%s][/B]' % PROP('lp.hero.title'), 'wd_lp_title') + _text(x, 264, 900, 42, '$INFO[%s]' % PROP('lp.hero.facts'), 'wd_lp_12', p.GREY)
    out += p.textbox(*_z(x, 324, 760, 100), '$INFO[%s]' % PROP('lp.hero.plot'), 'wd_lp_text_s', p.GREY)
    for n, (fill, ink, name) in enumerate((('FFFFFFFF', 'FF000000', 'Play'), ('FF2C2C2E', p.WHITE, 'Info'))):
        out += _pill(x + n * 258, 440, 240, fill) + p.label(*_z(x + n * 258, 440, 240, 72), '[B]%s[/B]' % name, 'wd_lp_12', ink, 'center', PLAIN)
    for wide, when in ((True, '!String.IsEmpty(%s)' % PROP('lp.cards.0')), (False, 'String.IsEmpty(%s)' % PROP('lp.cards.0'))):
        w, h, step, count, _, room = home.LOOK[wide]
        rows = _text(x, 590, 1200, 52, '[B]$INFO[%s][/B]' % PROP('lp.row.0'), 'wd_lp_head') + ''.join(_poster(x + c * step, 658, w, h, 0, c, wide) for c in range(count) if x + c * step < 1900)
        if wide:
            w, h, step, count = home.LOOK[False][:4]
            rows += _text(x, 590 + room + 20, 1200, 52, '[B]$INFO[%s][/B]' % PROP('lp.row.1'), 'wd_lp_head') + ''.join(_poster(x + c * step, 658 + room + 20, w, h, 1, c) for c in range(count) if x + c * step < 1900)
        out += '<control type="group"><visible>%s</visible>%s</control>' % (when, rows)
    return out


def _shift(left, size):
    """Shift: the art over the whole page, the picked poster bigger, the next row below."""
    look, tail = shifthome.SIZES[size], {'small': '_s', 'normal': '', 'large': '_l'}[size]
    (w, h), (bw, bh), line, (_, step), x = look['small'], look['big'], look['title'][1], look['facts'], shifthome.LEFT + (SIDE_W - 12 if left else 0)
    info = 78 if left else shifthome.INFO
    out = _pic(0, 0, 1920, 1080, '$INFO[%s]' % PROP('lp.pick.art'), aspect='>scale', background=True) + _pic(0, 0, 1920, 1080, p.MEDIA + 'lp_shade.png') + _pic(0, 0, 1920, 1080, p.MEDIA + 'lp_low.png')
    out += _text(x, info, shifthome.TEXT_W, line, '[B]$INFO[%s][/B]' % PROP('lp.pick.title'), 'wd_lp_title' + tail) + _text(x, info + line + 9, shifthome.TEXT_W, step, '$INFO[%s]' % PROP('lp.pick.facts'), 'wd_lp_text' + tail, 'FFD1D1D6')
    if look['plot']:
        out += p.textbox(*_z(x, info + line + 18 + step, shifthome.TEXT_W, 2 * step), '$INFO[%s]' % PROP('lp.pick.plot'), 'wd_lp_text' + tail, 'FFE5E5EA')
    title = look['row'][1]
    out += _text(x, shifthome.BOTTOM - bh - shifthome.HEAD - title, 1200, title, '[B]$INFO[%s][/B]' % PROP('lp.row.0'), 'wd_lp_head' + tail)
    at = x
    for c in range(lp.CARDS):
        cw, ch = (bw, bh) if not c else (w, h)
        if at > 1900:
            break
        out += _poster(at, shifthome.BOTTOM - ch, cw, ch, 0, c)
        if not c:
            out += _pic(at - 10, shifthome.BOTTOM - ch - 10, cw + 20, ch + 20, p.MEDIA + 'show_ring_posters.png', p.WHITE, extra='<visible>!String.IsEmpty(%s)</visible>' % PROP('lp.poster.0.0'))
        at += cw + shifthome.GAP
    below = shifthome.NEXT + title + 12
    out += _text(x, shifthome.NEXT, 1200, title, '[B]$INFO[%s][/B]' % PROP('lp.row.1'), 'wd_lp_head' + tail, 'FFC7C7CC')
    fade = '<animation effect="fade" start="85" end="85" time="0" condition="true">Conditional</animation>'
    return out + '<control type="group">%s%s</control>' % (fade, ''.join(_poster(x + c * (w + shifthome.GAP), below, w, h, 1, c) for c in range(lp.CARDS) if x + c * (w + shifthome.GAP) < 1900))


def _shot(x, y, home_kind=None, menu=None):
    """A small Home that wears what is chosen now, but for what its own tile stands for. A plain group cuts nothing off: the list around it does (posters went out past the card)."""
    out = ''
    for kind in ('big', 'shift'):
        for side in (False, True):
            for size in shifthome.SIZES if kind == 'shift' else ('normal',):
                when = [] if home_kind else [SAYS('lp.home', kind)]
                when += [] if menu else [SAYS('lp.menu', 'side' if side else 'top')]
                when += [SAYS('lp.size', size)] if kind == 'shift' else []
                if home_kind not in (None, kind) or menu not in (None, 'side' if side else 'top'):
                    continue
                left = SIDE_W if side else 0
                body = (_big(left) if kind == 'big' else _shift(left, size)) + (_side_menu() if side else _top_menu())
                out += '<control type="group"><visible>%s</visible>%s</control>' % (' + '.join(when) or 'true', body)
    return ('<control type="grouplist"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><orientation>vertical</orientation><itemgap>0</itemgap>'
            '<control type="group"><width>%d</width><height>%d</height>%s%s</control></control>'
            % (x, y, SHOT_W, SHOT_H, SHOT_W, SHOT_H, p.image(0, 0, SHOT_W, SHOT_H, p.MEDIA + 'white.png', 'FF000000'), out))


def _button(ident, x, y, w, h, **to):
    return ('<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label></label><texturefocus /><texturenofocus />%s</control>'
            % (ident, x, y, w, h, ''.join('<on%s>%d</on%s>' % (way, target, way) for way, target in to.items())))


def _tile(n, ident, key, value, name, line, shot, up, down):
    """Shot first, then the tile's own frame around it, so posters that hang out under the picture go behind the foot."""
    x = n * (TILE_W + GAP)
    px, foot = x + (TILE_W - SHOT_W) // 2, CAP_H + PIC_Y + SHOT_H
    chosen = '<visible>%s</visible>' % SAYS('lp.' + key, value)
    out = p.image(x, CAP_H, TILE_W, TILE_H, p.MEDIA + 'lp_tile.png', p.SURFACE, border=38) + shot(px, CAP_H + PIC_Y)
    out += p.image(x, foot, TILE_W, TILE_H - PIC_Y - SHOT_H, p.MEDIA + 'lp_tile.png', p.SURFACE, border=38) + p.image(x, foot, TILE_W, 60, p.MEDIA + 'white.png', p.SURFACE)
    # the name and its tick are centred together, whatever the name's length
    tick = '<control type="group"><width>43</width><height>50</height>%s%s%s</control>' % (chosen, p.image(0, 4, 43, 43, p.MEDIA + 'avatar.png', 'FF0A84FF'), p.icon(10, 14, 23, 'check.png', p.WHITE))
    word = p.label(0, 0, 10, 50, '[B]%s[/B]' % name, 'wd_v12_opt', p.WHITE, 'left', PLAIN).replace('<width>10</width>', '<width>auto</width>')
    out += ('<control type="grouplist"><left>%d</left><top>%d</top><width>%d</width><height>50</height><orientation>horizontal</orientation><align>center</align><itemgap>18</itemgap>'
            '<usecontrolcoords>true</usecontrolcoords>%s%s</control>' % (x + 20, foot + 16, TILE_W - 40, word, tick))
    out += p.label(x, foot + 66, TILE_W, 38, line, 'wd_v12_text', p.GREY, 'center', PLAIN)
    out += p.image(x - 10 + 2, CAP_H - 8, TILE_W + 16, TILE_H + 16, p.MEDIA + 'lp_ring.png', p.WHITE, '<visible>Control.HasFocus(%d)</visible>' % ident, border=46)
    return out + _button(ident, x, CAP_H, TILE_W, TILE_H, up=up, down=down, left=ident - 1 if n else ident, right=ident if n else ident + 1)


def _block(height, body):
    return '<control type="group"><left>0</left><top>0</top><width>%d</width><height>%d</height>%s</control>' % (W - 2 * M + 24, height, '<control type="group"><left>12</left><top>0</top>%s</control>' % body)


def _caption(text):
    return p.label(16, 0, 900, 34, '[B]%s[/B]' % text, 'wd_caption', p.GREY, 'left', PLAIN)


def _sizes():
    """Small, Normal, Large side by side; grey while the Big picture is chosen, which has one size (Designer, 2027-01-01)."""
    third, shift = TILE_W // 3, SAYS('lp.home', 'shift')
    out = _caption('SIZE') + p.image(0, CAP_H, TILE_W, SIZE_H, p.MEDIA + 'lp_seg.png', p.SURFACE, border=26)
    for n, (value, name) in enumerate((('small', 'Small'), ('normal', 'Normal'), ('large', 'Large'))):
        ident, x, on = lp.SIZE + n, n * third, SAYS('lp.size', value)
        for fill, when in (('FF0A84FF', shift), ('FF3A3A3C', '!' + shift)):
            out += p.image(x + 10, CAP_H + 10, third - 20, SIZE_H - 20, p.MEDIA + 'lp_part.png', fill, '<visible>%s + %s</visible>' % (on, when), border=20)
        for ink, when in ((p.WHITE, shift), ('FF6E6E73', '!' + shift)):
            out += p.label(x, CAP_H, third, SIZE_H, '[B]%s[/B]' % name, 'wd_v12_row', ink, 'center', PLAIN + '<visible>%s</visible>' % when)
        out += p.image(x + 2, CAP_H + 2, third - 4, SIZE_H - 4, p.MEDIA + 'lp_seg_ring.png', p.WHITE, '<visible>Control.HasFocus(%d)</visible>' % ident, border=24)
        out += _button(ident, x, CAP_H, third, SIZE_H, up=lp.MENU, down=lp.RESET, left=ident - 1 if n else ident, right=ident + 1 if n < 2 else ident).replace(
            '<label></label>', '<label></label><enable>%s</enable>' % shift)
    return out


def page():
    shift = '<ondown condition="%s">%d</ondown>' % (SAYS('lp.home', 'shift'), lp.SIZE + 1)
    column = _block(CAP_H + TILE_H + 26, _caption('HOME, MOVIES AND TV') +
                    _tile(0, lp.HOME, 'home', 'big', 'Big picture', '(default)', lambda x, y: _shot(x, y, 'big'), lp.BACK, lp.MENU) +
                    _tile(1, lp.HOME + 1, 'home', 'shift', 'Shift', '', lambda x, y: _shot(x, y, 'shift'), lp.BACK, lp.MENU + 1))
    menus = (_tile(0, lp.MENU, 'menu', 'top', 'Top', 'Six tabs', lambda x, y: _shot(x, y, None, 'top'), lp.HOME, lp.RESET) +
             _tile(1, lp.MENU + 1, 'menu', 'side', 'Side', 'More fit: Sports and Live TV', lambda x, y: _shot(x, y, None, 'side'), lp.HOME + 1, lp.RESET))
    column += _block(CAP_H + TILE_H + 26, _caption('MENU') + menus.replace('<ondown>%d</ondown>' % lp.RESET, shift + '<ondown>%d</ondown>' % lp.RESET))
    column += _block(CAP_H + SIZE_H + 34, _sizes())
    full = W - 2 * M
    reset = p.surface(0, 0, full, RESET_H, 'sp_both.png', p.SURFACE, setpage.CARD_R) + white_ring(lp.RESET, 0, 0, full, RESET_H, 'both')
    reset += p.label(0, 0, full, RESET_H, '[B]Reset to defaults[/B]', 'wd_button', p.WHITE, 'center', PLAIN)
    reset += _button(lp.RESET, 0, 0, full, RESET_H, up=lp.MENU, down=lp.RESET, left=lp.RESET, right=lp.RESET).replace('<onup>', '<onup condition="%s">%d</onup><onup>' % (SAYS('lp.home', 'shift'), lp.SIZE + 1))
    column += _block(RESET_H + 60, reset)
    body = p.image(0, 0, W, H, p.MEDIA + 'white.png', p.BG)
    body += ('<control type="grouplist" id="9050"><left>%d</left><top>%d</top><width>%d</width><bottom>0</bottom><orientation>vertical</orientation><itemgap>0</itemgap><usecontrolcoords>true</usecontrolcoords>'
             '<scrolltime tween="cubic" easing="out">220</scrolltime><pagecontrol>9051</pagecontrol>%s</control>' % (M - 12, TOP, W - 2 * M + 24, column)) + home.scrollbar(9051, TOP, None)
    body += p.image(0, 0, W, TOP, p.MEDIA + 'white.png', p.BG)
    body += setpage.back_button(lp.HOME, lp.HOME) + p.label(setpage.TITLE_X, 26, 1500, 81, '[B]Layout[/B]', 'wd_v12_head', p.WHITE, 'left', PLAIN)
    body += p.label(M + 16, 112, 1700, 40, 'These pictures are your own Home, as it is right now. Pick something and they change with it.', 'wd_v12_small', p.GREY, 'left', PLAIN)
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- %s, the Layout page (board v1.7/custom-03) -->\n<window type="dialog"><defaultcontrol always="true">%d</defaultcontrol>'
            '<animation effect="fade" start="0" end="100" time="160">WindowOpen</animation><animation effect="fade" start="100" end="0" time="120">WindowClose</animation>'
            '<controls>%s</controls></window>\n' % (p.MARKER, lp.HOME, body))


def install(skin):
    media = Path(skin) / 'extras/portrait'
    media.mkdir(parents=True, exist_ok=True)
    for name, draw in TEXTURES.items():
        (media / name).write_bytes(draw())
    target, text = Path(skin) / '1080i' / NAME, page()
    if target.is_file() and target.read_text(encoding='utf-8') == text:
        return []
    target.write_text(text, encoding='utf-8')
    return [NAME]
