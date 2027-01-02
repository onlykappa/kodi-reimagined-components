"""Windows: what the quality card says instead of its rows (board v1.7/error-01-all-messages, sections 1 and 2, approved by the owner 2027-01-01): the title, a service's own logo, one
reason, at most four pills, all in the middle of the page's right side; and the list of debrid services in the same look.

The contract stays: buttons 9821 to 9824, services 9831 to 9833 and 9835, the window properties `msg`, `msg.*` (stream_quality.MESSAGE_KEYS). Kodi cannot measure a text, so
win_dialogs.message_look() says how many lines the heading and the words take (msg.hl, msg.bl) and which pills are red (msg.red: only Close, Not now, Cancel).
"""
from pathlib import Path
import sys
sys.path.append(str(Path(__file__).resolve().parents[3] / 'scripts'))
import shared_files

sys.path.insert(0, str(shared_files.LIB))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import portrait as p
import messageparts as mp

X, WIDE, H = 790, 980, 1080      # the page's right side (playpage.X, WIDE)
# The board's card at three times its size: one line of the heading and of the words, a pill, the white ring round it.
TEXT_W, HEAD_H, BODY_H = 900, 70, 54
PILL_W, PILL_H, GAP, RING_GAP, RING = 760, 90, 28, 6, 9
LOGO = (390, 66)
OUT = RING_GAP + RING
HEADS, BODIES = (1, 2, 3), (1, 2, 3, 4, 5)
MESSAGE_FONTS = (('wd_ms_head', 'Inter-Bold.ttf', '58'), ('wd_ms_body', 'Inter-Regular.ttf', '40'), ('wd_ms_line', 'Inter-Regular.ttf', '34'), ('wd_ms_btn', 'Inter-Bold.ttf', '38'),
                 ('wd_ms_side', 'Inter-Regular.ttf', '30'))
PICTURES = mp.pictures(PILL_H, RING_GAP, RING)


def prop(key):
    return '$INFO[Window().Property(%s)]' % key


def has(key):
    return '!String.IsEmpty(Window().Property(%s))' % key


def empty(key):
    return 'String.IsEmpty(Window().Property(%s))' % key


def is_(key, value):
    return 'String.IsEqual(Window().Property(%s),%s)' % (key, value)


def vis(cond):
    return '<visible>%s</visible>' % cond


def _nav(**ways):
    """All four directions of a button, so the keyboard pass (dpad.py) adds none of its own: a list of (condition, id) per direction, none = stay ('noop')."""
    out = ''
    for way in ('up', 'down', 'left', 'right'):
        for condition, target in ways.get(way) or [('', 'noop')]:
            out += '<on%s%s>%s</on%s>' % (way, ' condition="%s"' % condition if condition else '', target, way)
    return out


def _part(height, inner, cond=''):
    """One part of the column: a hidden part takes no room, so the rest stands in the middle whatever a message has."""
    return '<control type="group"><width>%d</width><height>%d</height>%s%s</control>' % (WIDE, height, vis(cond) if cond else '', inner)


def _column(parts, cond):
    return ('<control type="group">%s<control type="grouplist"><left>%d</left><top>0</top><width>%d</width><height>%d</height><orientation>vertical</orientation><align>center</align>'
            '<itemgap>0</itemgap><usecontrolcoords>true</usecontrolcoords>%s</control></control>' % (vis(cond), X, WIDE, H, parts))


def _lines(key, count, height, font, color, sizes, bold=False):
    """A text with room for as many lines as it needs."""
    text = '[B]%s[/B]' % prop(key) if bold else prop(key)
    return ''.join(_part(n * height, mp.paragraph((WIDE - TEXT_W) // 2, 0, TEXT_W, n * height + 10, text, font, color), is_(count, n)) for n in sizes)


def _pill(ident, number, nav):
    red = 'String.Contains(Window().Property(msg.red),%d)' % number
    inner = mp.pill(ident, (WIDE - PILL_W) // 2, OUT, PILL_W, PILL_H, prop('msg.b%d' % number), 'wd_ms_btn', number == 1, red, nav, RING_GAP, RING)
    return _part(PILL_H + GAP, '<control type="group"><top>%d</top>%s</control>' % (-OUT, inner), has('msg.b%d' % number))


def _title():
    return _part(54, p.label(0, 0, WIDE, 44, prop('msg.line'), 'wd_ms_line', mp.FAINT, 'center', '<scroll>false</scroll>'), has('msg.line'))


def message_state():
    """The title, the service's logo, the reason (heading and words) and its pills."""
    logo = p.image((WIDE - LOGO[0]) // 2, 0, LOGO[0], LOGO[1], prop('msg.logo'), 'FFFFFFFF', aspect='>keep')
    parts = (_title() + _part(LOGO[1] + 28, '<control type="group"><top>10</top>%s</control>' % logo, has('msg.logo')) + _lines('msg.h', 'msg.hl', HEAD_H, 'wd_ms_head', p.WHITE, HEADS, True) + _part(8, '') +
             _lines('msg.b', 'msg.bl', BODY_H, 'wd_ms_body', mp.SOFT, BODIES) + _part(36, ''))
    for number in (1, 2, 3, 4):
        ident = 9820 + number
        down = [(has('msg.b%d' % (number + 1)), ident + 1)] if number < 4 else []
        parts += _pill(ident, number, _nav(up=[('', ident - 1)] if number > 1 else [], down=down + [('', 'noop')]))
    return _column(parts, is_('msg', 'text'))


def _service(number, nav):
    """A signed-in service to ask instead: its logo and name on a grey pill, what it is at the right."""
    ident, key = 9830 + number, 'msg.r%d' % number
    left, width = (WIDE - PILL_W) // 2, PILL_W
    inner = (mp.pill(ident, left, OUT, width, PILL_H, '', 'wd_ms_btn', False, 'false', nav, RING_GAP, RING) +
             p.image(left + 30, OUT + 17, 56, 56, prop(key + '.logo'), 'FFFFFFFF', aspect='>keep') +
             p.label(left + 108, OUT, 330, PILL_H, '[B]%s[/B]' % prop(key), 'wd_ms_btn', p.WHITE, 'left', '<scroll>false</scroll>') +
             p.label(left + width - 264, OUT, 230, PILL_H, prop(key + '.sub'), 'wd_ms_side', mp.FAINT, 'right', '<scroll>false</scroll>'))
    return _part(PILL_H + GAP, '<control type="group"><top>%d</top>%s</control>' % (-OUT, inner), has(key))


def list_state():
    """The other debrid services one is signed in to, and Cancel."""
    parts = (_title() + _lines('msg.h', 'msg.hl', HEAD_H, 'wd_ms_head', p.WHITE, HEADS, True) + _part(8, '') + _lines('msg.b', 'msg.bl', BODY_H, 'wd_ms_body', mp.SOFT, BODIES) + _part(36, ''))
    for number in (1, 2, 3):
        ident, after = 9830 + number, 'msg.r%d' % (number + 1)
        down = [('', 9835)] if number == 3 else [(has(after), ident + 1), (empty(after), 9835)]
        parts += _service(number, _nav(up=[('', ident - 1)] if number > 1 else [], down=down))
    last = [(has('msg.r3'), 9833), (empty('msg.r3') + ' + ' + has('msg.r2'), 9832), (empty('msg.r2'), 9831)]      # Up from Cancel: the last row shown
    parts += _pill(9835, 1, _nav(up=last))
    return _column(parts, is_('msg', 'list'))


def install(skin):
    """The fonts and the pictures of the messages."""
    mp.write(Path(skin) / 'extras' / 'portrait', PICTURES)
    mp.add_fonts(Path(skin) / '1080i' / 'Font.xml', MESSAGE_FONTS)
