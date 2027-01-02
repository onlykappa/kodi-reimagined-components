"""Windows: the one page between Play and the picture (boards v1.7 watch-01, custom-07 and custom-11, approved by Sir on 2027-01-01).

Stream or Download (watch.py), the quality card, All sources and Opening (quality.py) are the same page: the poster stands still at the left over its own soft colours and only the right side
changes. This module holds what they share: the frame, the rows, the buttons, the rings, the marks and the pictures. Places are the boards' own, in points of 1920 x 1080.
"""
from pathlib import Path
import math
import re
import struct
import sys
import zlib
sys.path.append(str(Path(__file__).resolve().parents[3] / 'scripts'))
import shared_files

sys.path.insert(0, str(shared_files.LIB))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import portrait as p
import source_marks

W, H = 1920, 1080
POSTER = (150, 132, 540, 816)
X, WIDE = 790, 980                       # the right side
MIDDLE = X + WIDE // 2
BLACK, RED = p.BG, 'FFFF453A'
part = lambda share, colour: share + colour[2:]      # a named colour seen through
GLASS, GLASS_MORE, SOFT, SOFT_DARK = part('14', p.WHITE), part('1F', p.WHITE), part('99', p.WHITE), part('99', BLACK)
FAINT = part('73', p.WHITE)
FONTS = (('wd_pl_title', 'Inter-Bold.ttf', '84'), ('wd_title', 'Inter-Bold.ttf', '64'), ('wd_p2p_head', 'Inter-Bold.ttf', '44'), ('wd_pl_sub', 'Inter-Regular.ttf', '32'),
         ('wd_tab', 'Inter-Bold.ttf', '38'), ('wd_lh_head', 'Inter-Bold.ttf', '48'), ('wd_v12_text', 'Inter-Regular.ttf', '28'), ('wd_s_label', 'Inter-Bold.ttf', '28'),
         ('wd_v12_row', 'Inter-Bold.ttf', '30'), ('wd_page', 'Inter-Bold.ttf', '46'), ('wd_v12_tip', 'Inter-Regular.ttf', '30'), ('wd_v12_small', 'Inter-Regular.ttf', '24'),
         ('wd_v12_title', 'Inter-Bold.ttf', '40'), ('wd_heading', 'Inter-Bold.ttf', '34'), ('wd_caption', 'Inter-Regular.ttf', '22'), ('wd_v12_head', 'Inter-Bold.ttf', '52'),
         ('wd_pe_more', 'Inter-Bold.ttf', '24'))
ONE_LINE = '<scroll>false</scroll>'


def vis(cond):
    return '<visible>%s</visible>' % cond


def both(*conds):
    """Conditions that must all hold, each kept whole."""
    return ' + '.join('[%s]' % c if ' | ' in c else c for c in conds if c)


def no(cond):
    """The opposite of a condition, never with two signs ("!!"): what Kodi makes of those is not written down anywhere."""
    if ' + ' in cond or ' | ' in cond:
        return '![%s]' % cond
    return cond[1:] if cond.startswith('!') else '!' + cond


def group(x, y, w, h, body, cond='', extra=''):
    return '<control type="group"><left>%d</left><top>%d</top><width>%d</width><height>%d</height>%s%s%s</control>' % (x, y, w, h, vis(cond) if cond else '', extra, body)


def slide(x, y, cond, time=0):
    return '<animation effect="slide" end="%d,%d" time="%d"%s condition="%s">Conditional</animation>' % (x, y, time, ' tween="cubic" easing="out"' if time else '', cond)


def fade(cond, time=160):
    return '<animation effect="fade" start="0" end="100" time="%d">Visible</animation>' % time if cond is None else '<animation effect="fade" start="100" end="0" time="%d" condition="%s">Conditional</animation>' % (time, cond)


def dimmed(cond, to):
    return '<animation effect="fade" start="100" end="%d" time="0" condition="%s">Conditional</animation>' % (to, cond)


def nav(**ways):
    """All four directions of a button, so the keyboard pass (dpad.py) adds none of its own: a list of (condition, id) per direction, none = stay ('noop')."""
    out = ''
    for way in ('up', 'down', 'left', 'right'):
        for condition, target in ways.get(way) or [('', 'noop')]:
            out += '<on%s%s>%s</on%s>' % (way, ' condition="%s"' % condition if condition else '', target, way)
    return out


def label(x, y, w, h, text, font, color=p.WHITE, align='left', cond=''):
    return p.label(x, y, w, h, text, font, color, align, ONE_LINE + (vis(cond) if cond else ''))


def picture(x, y, w, h, name, color=p.WHITE, cond='', border=0, extra=''):
    return p.image(x, y, w, h, p.MEDIA + name, color, (vis(cond) if cond else '') + extra, border=border or '')


def touch(ident, x, y, w, h, ways, cond=''):
    """What takes the arrows, the pointer and a finger; what it looks like is drawn beside it."""
    return ('<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label></label><texturefocus /><texturenofocus />%s%s</control>'
            % (ident, x, y, w, h, ways, vis(cond) if cond else ''))


# ---- the frame -----------------------------------------------------------------------------------------------------------------------------------------

def behind(glow, dim=''):
    """The poster's own colours, soft, over the whole screen. `dim`: when the page over it is a list (All sources)."""
    return (p.image(0, 0, W, H, p.MEDIA + 'white.png', BLACK) +
            p.image(0, 0, W, H, glow, p.WHITE, vis('!String.IsEmpty(%s)' % _inside(glow)) + '<fadetime>200</fadetime>', '>stretch') +
            (p.image(0, 0, W, H, p.MEDIA + 'white.png', part('66', BLACK), vis(dim)) if dim else ''))


def _inside(text):
    """'Window().Property(glow)' of '$INFO[Window().Property(glow)]'."""
    return text[len('$INFO['):-1]


def frame(read, name='title', line='sub', art='poster', size='ts'):
    """The poster with its shadow. `read(key)` gives the $INFO of a property."""
    x, y, w, h = POSTER
    shown = '!String.IsEmpty(%s)' % _inside(read(art))
    return (picture(x - 130, y - 90, w + 260, h + 260, 'pl_shade.png') +
            p.image(x + 2, y + 2, w - 4, h - 4, p.MEDIA + 'white.png', p.SURFACE2, diffuse=p.MEDIA + 'pl_poster.png') +      # the plate while the poster loads; a little smaller, or it shows round the corners
            p.image(x, y, w, h, read(art), p.WHITE, vis(shown), '>scale', p.MEDIA + 'pl_poster.png', background=True))


def heading(read, y, name='title', line='sub', size='ts'):
    """The title (84, a long one 64, a very long one two lines of 44: play_backdrop.title_size) and the line under it. 183 high with the space under it."""
    is_ = lambda value: 'String.IsEqual(%s,%s)' % (_inside(read(size)), value)
    text = read(name)
    return (label(X, y, WIDE, 88, text, 'wd_pl_title', cond='String.IsEmpty(%s)' % _inside(read(size))) + label(X, y + 6, WIDE, 88, text, 'wd_title', cond=is_('m')) +
            '<control type="textbox"><left>%d</left><top>%d</top><width>%d</width><height>112</height><font>wd_p2p_head</font><textcolor>%s</textcolor><aligny>bottom</aligny><label>%s</label>%s</control>'
            % (X, y - 20, WIDE, p.WHITE, text, vis(is_('s'))) +
            label(X, y + 98, WIDE, 45, read(line), 'wd_pl_sub', SOFT))


# ---- rows, buttons, circles ----------------------------------------------------------------------------------------------------------------------------

def face(x, y, w, h, radius, on, color=p.WHITE, off=GLASS, scale=1.0, gap=4, always=False, shade=True):
    """A row's or a button's ground. Where the remote is: `color`, a little bigger, with the white ring round it and a soft shadow under it; else `off`.
    `always`: the ground keeps `color` without the remote too (the green best fit, the red Cancel). `shade`: a ground one can see through has no shadow."""
    dx, dy = int(round(w * (scale - 1) / 2)), int(round(h * (scale - 1) / 2))
    bx, by, bw, bh, r = x - dx, y - dy, w + 2 * dx, h + 2 * dy, int(round(radius * scale))
    edge = gap + 5
    still = '' if on == 'true' else no(on)
    return ((picture(bx - 60, by - 38, bw + 120, bh + 120, 'pl_under.png', border=70, cond=on) if scale > 1 and shade else '') +
            (picture(x, y, w, h, 'pl_r%d.png' % radius, color if always else off, still, radius) if still else '') +
            picture(bx, by, bw, bh, 'pl_r%d.png' % r, color, on, r) +
            picture(bx - edge, by - edge, bw + 2 * edge, bh + 2 * edge, 'pl_o%d_%d.png' % (r, gap), p.WHITE, on, r + edge))


def circle(x, y, size, color=p.WHITE, cond='', small=True):
    """The turning circle."""
    return ('<control type="image"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><texture colordiffuse="%s">%s%s</texture>%s'
            '<animation effect="rotate" end="-360" center="auto" time="1000" tween="linear" loop="true" reversible="false" condition="true">Conditional</animation></control>'
            % (x, y, size, size, color, p.MEDIA, 'pl_spin_s.png' if small else 'pl_spin.png', vis(cond) if cond else ''))


def capsule(ident, y, text, on, ways, color, off, w=420, ink=p.WHITE, ink_on=BLACK, cond='', always=False, move=''):
    """One of the centred buttons, 76 high."""
    x = MIDDLE - w // 2
    still = '' if on == 'true' else no(on)
    return group(x, y, w, 76, face(0, 0, w, 76, 38, on, color, off, always=always) +
                 label(20, 0, w - 40, 76, text, 'wd_v12_row', ink_on, 'center', on) + (label(20, 0, w - 40, 76, text, 'wd_v12_row', ink, 'center', still) if still else '') +
                 (touch(ident, 0, 0, w, 76, ways) if ident else ''), cond, move)


def cancel(ident, y, on, ways, w=420, cond='', move='', text='Cancel'):
    """The red Cancel; the ring tells when the remote is on it."""
    return capsule(ident, y, text, on, ways, RED, RED, w, p.WHITE, p.WHITE, cond, True, move)


def remote(*idents):
    """The remote, or the pointer, is on one of these."""
    return ' | '.join('Control.HasFocus(%d)' % n for n in idents)


# ---- the marks of a file -------------------------------------------------------------------------------------------------------------------------------

TALL, TALL_DISC, APART = 44, 38, 38      # a logo, the Blu-ray one, the space between two marks
# how wide the two words stand in wd_pe_more with the thin spaces (Inter Bold 24)
WIDTHS = {'dv': 200, 'hdr': 58, 'hdr10': 94, 'hdr10p': 112}


def words_wide(mk):
    """How far after the first word's place the logos begin."""
    return sum(WIDTHS[k] + APART for k in mk.split('-') if k)


def line_marks(x, h, words, mi, color=p.WHITE):
    """The marks of a row of the card: one text (source_marks.written) and the logos behind it. Only two things to draw; `marks` below has them all ready, for a list, whose rows know no such line."""
    return ('<control type="grouplist"><left>%d</left><top>0</top><width>760</width><height>%d</height><orientation>horizontal</orientation><itemgap>%d</itemgap><usecontrolcoords>true</usecontrolcoords>'
            '<control type="label"><width>auto</width><height>%d</height><font>wd_pe_more</font><textcolor>%s</textcolor><aligny>center</aligny><label>$INFO[%s]</label>%s%s</control>'
            '<control type="image"><top>%d</top><width>300</width><height>%d</height><aspectratio align="left">keep</aspectratio><texture colordiffuse="%s">$INFO[%s,%spl_m_,.png]</texture>%s</control></control>'
            % (x, h, APART, h, part('EB', color), words, ONE_LINE, vis('!String.IsEmpty(%s)' % words), (h - TALL) // 2, TALL, part('EB', color), mi, p.MEDIA, vis('!String.IsEmpty(%s)' % mi)))


def marks(x, y, h, mk, mi, color=p.WHITE, cond=''):
    """The words and the logos of a file in a row `h` high. `mk`, `mi`: infolabels (source_marks.props)."""
    said = lambda value: 'String.IsEqual(%s,%s)' % (mk, value)
    out = ''
    for value in source_marks.WORDS:
        at = x
        for key in value.split('-'):
            out += label(at, y, WIDTHS[key] + 20, h, source_marks.spaced(source_marks.VIDEO[key]), 'wd_pe_more', part('EB', color), 'left', both(cond, said(value)))
            at += WIDTHS[key] + APART
    for value in ('',) + source_marks.WORDS:
        out += ('<control type="image"><left>%d</left><top>%d</top><width>300</width><height>%d</height><aspectratio align="left">keep</aspectratio>'
                '<texture colordiffuse="%s">$INFO[%s,%spl_m_,.png]</texture>%s</control>'
                % (x + words_wide(value), y + (h - TALL) // 2, TALL, part('EB', color), mi, p.MEDIA,
                   vis(both(cond, said(value) if value else 'String.IsEmpty(%s)' % mk, '!String.IsEmpty(%s)' % mi))))
    return out


# ---- pictures (the repository takes none, so they are drawn here) ----------------------------------------------------------------------------------------

def _round(radius):
    side = 2 * radius + 8
    return lambda: p.rounded(side, side, radius)


def _ring(radius, gap):
    r = radius + gap + 5
    side = 2 * r + 8
    return lambda: p.outline(side, side, r, 5)


def _soft(w, h, left, top, wide, high, sigma, dark):
    """A shadow: a box blurred by `sigma`, everything in points of the small picture it is drawn in."""
    step = lambda v: .5 * (1 + math.erf(v / (sigma * 2 ** .5)))
    across = [step(x + .5 - left) - step(x + .5 - left - wide) for x in range(w)]
    down = [step(y + .5 - top) - step(y + .5 - top - high) for y in range(h)]
    return lambda: p.png(w, h, lambda x, y: (0, 0, 0, int(round(255 * dark * across[x] * down[y]))))


def _spin(size, stroke, empty):
    """The board's circle: from nothing to white once round, as a ring `stroke` wide."""
    half = size / 2.0

    def pixel(x, y):
        dx, dy = x + .5 - half, y + .5 - half
        far = (dx * dx + dy * dy) ** .5
        edge = min(1, max(0, half - far)) * min(1, max(0, far - (half - stroke)))
        turn = (math.atan2(dx, -dy) / (2 * math.pi)) % 1
        return (255, 255, 255, int(round(255 * edge * max(0, (turn - empty) / (1 - empty)))))
    return lambda: p.png(size, size, pixel)


PICTURES = {'pl_shade.png': _soft(200, 269, 32.5, 32.5, 135, 204, 11.25, .67),      # the poster's shadow, a quarter of its size: 0 40 90 on the board
            'pl_under.png': _soft(160, 160, 60, 60, 40, 40, 25, .53), 'pl_poster.png': lambda: p.rounded(270, 408, 14),
            'pl_foot.png': lambda: p.png(8, 120, lambda x, y: (255, 255, 255, int(round(225 * (y + .5) / 120)))),      # what fades a list out at the foot
            'pl_spin.png': _spin(160, 15, .12), 'pl_spin_s.png': _spin(88, 14, .15)}
SHAPE, RING = re.compile(r'pl_r(\d+)\.png'), re.compile(r'pl_o(\d+)_(\d+)\.png')      # a round corner, and the ring that stands a little off it


def drawing(name):
    """What draws the picture of that name, or None."""
    shape, ring = SHAPE.fullmatch(name), RING.fullmatch(name)
    return _round(int(shape[1])) if shape else _ring(int(ring[1]), int(ring[2])) if ring else PICTURES.get(name)


# The logos are the app's own flags (the skin's), in white; a row that is white or green draws them black.
FLAGS = {'atmos': 'audio/atmos.png', 'dtsx': 'audio/dtsx.png', 'truehd': 'audio/truehd.png', 'dtshd': 'audio/dtshd_ma.png', 'ddp': 'audio/eac3.png', 'dts': 'audio/dts.png',
         'dd': 'audio/dolbydigital.png', 'bluray': 'source/bluray.png'}


def read_png(data):
    """-> (width, height, [alpha rows]) of an 8-bit RGBA picture. Only what the skin's flags need."""
    if data[:8] != b'\x89PNG\r\n\x1a\n':
        raise ValueError('not a PNG')
    at, packed, head, clear, colours = 8, b'', None, b'', b''
    while at < len(data):
        size, tag = struct.unpack('>I4s', data[at:at + 8])
        body = data[at + 8:at + 8 + size]
        at += 12 + size
        if tag == b'IHDR':
            head = struct.unpack('>IIBBBBB', body)
        elif tag == b'IDAT':
            packed += body
        elif tag == b'tRNS':
            clear = body
    w, h, depth, kind, _, _, laced = head
    if depth != 8 or laced or kind not in (3, 4, 6):
        raise ValueError('a PNG of another kind')
    step = {3: 1, 4: 2, 6: 4}[kind]
    raw, line, rows, old = zlib.decompress(packed), w * step, [], bytearray(w * step)
    for y in range(h):
        way, now = raw[y * (line + 1)], bytearray(raw[y * (line + 1) + 1:(y + 1) * (line + 1)])
        for i in range(line):
            a, b, c = now[i - step] if i >= step else 0, old[i], old[i - step] if i >= step else 0
            if way == 1:
                now[i] = (now[i] + a) & 255
            elif way == 2:
                now[i] = (now[i] + b) & 255
            elif way == 3:
                now[i] = (now[i] + (a + b) // 2) & 255
            elif way == 4:
                guess = a + b - c
                near = min((abs(guess - a), 0, a), (abs(guess - b), 1, b), (abs(guess - c), 2, c))[2]
                now[i] = (now[i] + near) & 255
        rows.append([clear[v] if v < len(clear) else 255 for v in now] if kind == 3 else list(now[step - 1::step]))
        old = now
    return w, h, rows


def _logo(path, tall):
    """The shape of one logo, cut to its edges, `tall` high: (width, [alpha rows])."""
    w, h, rows = read_png(path.read_bytes())
    used = [y for y in range(h) if max(rows[y]) > 8]
    cols = [x for x in range(w) if max(rows[y][x] for y in range(h)) > 8]
    left, top, wide, high = cols[0], used[0], cols[-1] + 1 - cols[0], used[-1] + 1 - used[0]
    width = int(round(wide * tall / float(high)))

    def at(x, y):
        fx, fy = min(max((x + .5) * wide / width - .5, 0), wide - 1), min(max((y + .5) * high / float(tall) - .5, 0), high - 1)
        x0, y0 = int(fx), int(fy)
        x1, y1, dx, dy = min(x0 + 1, wide - 1), min(y0 + 1, high - 1), fx - x0, fy - y0
        get = lambda a, b: rows[top + b][left + a]
        return (get(x0, y0) * (1 - dx) + get(x1, y0) * dx) * (1 - dy) + (get(x0, y1) * (1 - dx) + get(x1, y1) * dx) * dy
    return width, [[at(x, y) for x in range(width)] for y in range(tall)]


def mark_pictures(skin):
    """{'pl_m_atmos-bluray.png': picture}: each logo by itself and beside the Blu-ray one, twice its size. A flag that is not there or cannot be read is left out: its row then says less."""
    drawn = {}
    for key, name in FLAGS.items():
        try:
            drawn[key] = _logo(Path(skin) / 'media/flags/color' / name, 2 * (TALL_DISC if key == 'bluray' else TALL))
        except (OSError, ValueError, IndexError, TypeError):
            continue
    out = {}
    for one in source_marks.LOGOS + ('',):
        for other in ('', 'bluray'):
            parts = [key for key in (one, other) if key]
            if not parts or any(key not in drawn for key in parts):
                continue
            wide = sum(drawn[key][0] for key in parts) + 2 * APART * (len(parts) - 1)
            lines = []
            for y in range(2 * TALL):
                line = []
                for key in parts:
                    width, rows = drawn[key]
                    at = y - (2 * TALL - len(rows)) // 2
                    line += ([0] * 2 * APART if line else []) + (rows[at] if 0 <= at < len(rows) else [0] * width)
                lines.append(line)
            out['pl_m_%s.png' % '-'.join(parts)] = p._draw_png(wide, 2 * TALL, lambda x, y: (255, 255, 255, int(round(lines[y][x]))))
    return out


def furnish(skin, used):
    """The fonts, and the pictures the finished pages name (`used`: their text)."""
    skin = Path(skin)
    fonts = skin / '1080i' / 'Font.xml'
    missing = [font for font in FONTS if '<name>%s</name>' % font[0] not in fonts.read_text(encoding='utf-8')] if fonts.is_file() else []
    if missing:
        import column
        column.add_fonts(fonts, missing)
    media = skin / 'extras' / 'portrait'
    media.mkdir(parents=True, exist_ok=True)
    made = {name: drawing(name)() for name in set(re.findall(r'pl_[a-z]+\d*(?:_\w+)?\.png', used)) if drawing(name)}
    if 'pl_m_' in used:
        made.update(mark_pictures(skin))
    for name, data in made.items():
        if not (media / name).is_file() or (media / name).read_bytes() != data:
            (media / name).write_bytes(data)
    return sorted(made)
