"""The parts every message of 1.7 is drawn with (board v1.7/error-01-all-messages, approved by the owner 2027-01-01): a pill (white, grey or red), the white ring with a gap around the
one the remote is on, and the letters. Used by the pop-ups (confirmsheet.py) and by the messages on the quality card.

Which pill is red is decided in Python (resources/lib/win_dialogs.py, tones()): only Close, Not now, Cancel and Delete. The page is told by a window property: `red` names it.
"""
import portrait as p

RED = 'FFFF453A'
GREY_PILL = '1FFFFFFF'      # the board's #ffffff1f
SOFT = 'B3FFFFFF'           # the board's words under the heading
FAINT = '99FFFFFF'          # the line above it
BLACK = 'FF000000'


def ring_picture(height, gap, stroke):
    """A white capsule outline that stands `gap` outside a pill of this height; the middle stays clear, so a picture behind it shows through the gap."""
    full = height + 2 * (gap + stroke)
    return lambda: p.outline(full, full, full / 2.0, stroke)


def pictures(height, gap, stroke):
    """{file: drawing} for pills of one height."""
    return {'msg_pill_%d.png' % height: lambda: p.rounded(height, height, height / 2.0), 'msg_ring_%d.png' % height: ring_picture(height, gap, stroke)}


def pill(ident, x, y, w, h, text, font, first, red, nav, gap, stroke, shown='', move='', late=False):
    """One pill. first: the white one (black letters) unless `red` holds; the others are grey. It may be a Kodi condition too. late: the remote may come before Kodi has worked out
    what is visible. red: a Kodi condition. nav: the moves. shown: when it is there. move: an animation that
    places it. The button is as large as the ring around it, so the ring is its own focus picture."""
    out, edge = gap + stroke, h // 2
    back = lambda color, cond: p.image(out, out, w, h, p.MEDIA + 'msg_pill_%d.png' % h, color, '<visible>%s</visible>' % cond, border=edge)
    letters = lambda ink, cond: (
        '<control type="label"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><font>%s</font><textcolor>%s</textcolor><align>center</align><aligny>center</aligny>'
        '<scroll>false</scroll><label>[B]%s[/B]</label><visible>%s</visible></control>' % (out + 24, out, w - 48, h, font, ink, text, cond))
    if isinstance(first, str):
        ground = back(p.WHITE, '%s + !%s' % (first, red)) + back(GREY_PILL, '!%s + !%s' % (first, red))
        words = letters(BLACK, '%s + !%s' % (first, red)) + letters(p.WHITE, '!%s | %s' % (first, red))
    else:
        ground = back(p.WHITE if first else GREY_PILL, '!' + red)
        words = letters(BLACK, '!' + red) + letters(p.WHITE, red) if first else letters(p.WHITE, 'true')
    return ('<control type="group"><left>%d</left><top>%d</top><width>%d</width><height>%d</height>%s%s%s%s%s'
            '<control type="button" id="%d"><left>0</left><top>0</top><width>%d</width><height>%d</height><label>%s</label><font>%s</font><textcolor>00FFFFFF</textcolor>'
            '<focusedcolor>00FFFFFF</focusedcolor><texturefocus border="%d">%smsg_ring_%d.png</texturefocus><texturenofocus />%s</control></control>'
            % (x - out, y - out, w + 2 * out, h + 2 * out, '<visible%s>%s</visible>' % (' allowhiddenfocus="true"' if late else '', shown) if shown else '', move,
               ground, back(RED, red), words, ident, w + 2 * out, h + 2 * out, text, font, edge + out, p.MEDIA, h, nav))


def paragraph(x, y, w, h, text, font, color):
    return ('<control type="textbox"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><font>%s</font><textcolor>%s</textcolor><align>center</align><label>%s</label></control>'
            % (x, y, w, h, font, color, text))


def write(media, drawings):
    """Write the pictures that are missing or changed."""
    media.mkdir(parents=True, exist_ok=True)
    for name, draw in drawings.items():
        data = draw()
        if not (media / name).is_file() or (media / name).read_bytes() != data:
            (media / name).write_bytes(data)


def add_fonts(target, fonts):
    """Put the letters this page needs in Font.xml when they are not there yet."""
    if not target.is_file():
        return
    text = target.read_text(encoding='utf-8')
    missing = [font for font in fonts if '<name>%s</name>' % font[0] not in text]
    if missing:
        import column
        column.add_fonts(target, missing)
