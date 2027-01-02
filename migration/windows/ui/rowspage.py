"""Windows-only Rows page (IOSWinRows.xml), boards v1.7/custom-04 and custom-04c, approved by Sir 2027-01-01. service.kodi.windows.bootstrap/rows_board.py fills it.

Left the tabs, Add rows and Reset to defaults; right the chosen tab's rows in their order, each with its switch, the row you are on with its arrows. "All" shows the pages side by side.
"Add rows" is the same window with other contents: Trakt, Simkl, More. Window properties: rw.screen (empty or add), rw.tab, rw.source, rw.<n>.title / on / lock / up / down / note (slot n of the
list), rw.add.<n>.title / on / note, rw.all.<column>.<n>.title / on / lock, rw.head.<column>, rw.sign (the words of the sign-in button, empty: none).
The rows are real buttons, so a mouse, a finger and the arrows all reach the switch and the arrows of a row."""
from pathlib import Path
import sys
sys.path.append(str(Path(__file__).resolve().parents[3] / 'scripts'))
import shared_files

sys.path.insert(0, str(shared_files.LIB))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import portrait as p
import setpage

NAME = 'IOSWinRows.xml'
W, H = 1920, 1080
TABS = (('home', 'Home'), ('movies', 'Movies'), ('tv', 'TV'), ('all', 'All'))      # Anime comes with its own page (section 15)
SOURCES = (('trakt', 'Trakt', 'brand_trakt.png'), ('simkl', 'Simkl', 'brand_simkl.png'), ('more', 'More', ''))
COLUMNS = len(TABS) - 1
SLOTS, ADDS = 31, 30                                                     # Continue Watching and the 30 rows a person can have; the rows to add of one source
TAB, SOURCE, ADD, RESET, BACK, SIGN = 9300, 9320, 9310, 9890, setpage.BACK, 9330
LIST, ROW, DOWN, UP = 9061, 9400, 9440, 9480
ADD_LIST, ADD_ROW = 9062, 9520
ALL_LIST, CELL = 9063, 9600                                              # cell n of column c: CELL + 40 * c + n
BAR = 9070
SIDE, TAB_X, TAB_Y, TAB_W, TAB_H = 500, 40, 154, 418, 92
ALL_SIDE, ALL_X, ALL_W = 360, 380, 1494
NARROW = 40                                                              # "All": TAB + 40, ADD + 40, RESET + 40
MAIN_X, MAIN_W, ROW_H, GAP, ROW_R = 590, 1240, 104, 12, 24
CELL_H, CELL_GAP, CELL_R = 90, 10, 18
TOP = 51
SWITCH_W, SWITCH_H, ROUND = 112, 58, 72
PLAIN = '<scroll>false</scroll>'
PROP = lambda key: 'Window.Property(%s)' % key
TEXT = lambda key: '$INFO[%s]' % PROP(key)
IS = lambda key: '!String.IsEmpty(%s)' % PROP(key)
NOT = lambda key: 'String.IsEmpty(%s)' % PROP(key)
AT = lambda key, value: 'String.IsEqual(%s,%s)' % (PROP(key), value)
ON_ROWS, ON_ADD = NOT('rw.screen'), IS('rw.screen')
ON_ALL, ON_LIST = ON_ROWS + ' + ' + AT('rw.tab', 'all'), ON_ROWS + ' + !' + AT('rw.tab', 'all')
TEXTURES = {'rw_card.png': lambda: p.rounded(2 * ROW_R + 8, 2 * ROW_R + 8, ROW_R), 'rw_ring.png': lambda: p.outline(2 * 29 + 8, 2 * 29 + 8, 29, 5),
            'rw_cell.png': lambda: p.rounded(2 * CELL_R + 8, 2 * CELL_R + 8, CELL_R), 'rw_cellring.png': lambda: p.outline(2 * 23 + 8, 2 * 23 + 8, 23, 5),
            'rw_off.png': lambda: p.png(SWITCH_W, SWITCH_H, _off),
            'rw_fade.png': lambda: p.png(4, 130, lambda x, y: (0, 0, 0, int(255 * y / 129)))}


def _off(x, y):
    """The switch that is off, on the lighter row one is on: the usual one has the colour of that row, and only its knob was seen."""
    knob, track = p.coverage(x - 5, y - 5, 2 * (SWITCH_H - 10) - 24, SWITCH_H - 10, (SWITCH_H - 10) / 2), p.coverage(x, y, SWITCH_W, SWITCH_H, SWITCH_H / 2)
    return tuple(int(99 + (255 - 99) * knob) for _ in 'rgb') + (int(255 * track),)


def _when(*parts):
    return '<visible>%s</visible>' % ' + '.join(part for part in parts if part)


def _group(body, x=0, y=0, w=W, h=H, when='', ident=0):
    return ('<control type="group"%s><left>%d</left><top>%d</top><width>%d</width><height>%d</height>%s%s</control>'
            % (' id="%d"' % ident if ident else '', x, y, w, h, _when(when) if when else '', body))


def _button(ident, x, y, w, h, when='', **to):
    return ('<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label></label><texturefocus /><texturenofocus />%s%s</control>'
            % (ident, x, y, w, h, _when(when) if when else '', ''.join('<on%s>%d</on%s>' % (way, target, way) for way, target in to.items())))


def _ring(x, y, w, h, png, radius, when):
    return p.surface(x - 5, y - 5, w + 10, h + 10, png, 'FFFFFFFF', radius, _when(when))


def _switch(x, y, w, h, key, here):
    """here: the condition of the row it lies in being the one chosen."""
    return ''.join(p.image(x, y, w, h, p.MEDIA + name, p.WHITE, _when(when)) for name, when in (('toggle_on.png', IS(key)), ('toggle_off.png', '%s + ![%s]' % (NOT(key), here)), ('rw_off.png', '%s + [%s]' % (NOT(key), here))))


def _side(n, count, ident, width, key, name, pointer, picture, below, right):
    """One tab (or source) at the left. right: the first row one can choose; Continue Watching is locked, and Right stopped there."""
    y, here = TAB_Y + n * TAB_H, AT(pointer, key)
    focus = 'Control.HasFocus(%d)' % ident
    out = p.surface(TAB_X, y, width, TAB_H, 'rw_card.png', 'FF2C2C2E', ROW_R, _when(here)) + _ring(TAB_X + 5, y + 5, width - 10, TAB_H - 10, 'rw_ring.png', 29, focus)
    x = TAB_X + 30
    if picture:
        out += p.image(x, y + 20, 52, 52, p.MEDIA + picture)
        x += 74
    for ink, when in ((p.WHITE, '[%s | %s]' % (here, focus)), ('FFA1A1A6', '!%s + !%s' % (here, focus))):
        out += p.label(x, y, width - 40 - (x - TAB_X), TAB_H, '[B]%s[/B]' % name, 'wd_v12_title', ink, 'left', PLAIN + _when(when))
    return out + _button(ident, TAB_X, y, width, TAB_H, up=ident - 1 if n else BACK, down=ident + 1 if n < count - 1 else below, left=ident, right=right)


def _left(tabs, narrow):
    """The left part: the tabs, Add rows and Reset to defaults. "All" has it narrower, with buttons of its own (NARROW higher)."""
    more, width, edge = (NARROW, ALL_SIDE - 56, ALL_SIDE) if narrow else (0, TAB_W, SIDE)
    add, reset, right = ADD + more, RESET + more, CELL + 1 if narrow else ROW + 1
    body = p.image(edge - 2, 0, 2, H, p.MEDIA + 'white.png', 'FF1C1C1E')
    body += ''.join(_side(n, len(tabs), TAB + more + n, width, key, name, 'rw.tab', '', add, right) for n, (key, name) in enumerate(tabs))
    body += p.surface(TAB_X, 872, width, 100, 'rw_card.png', 'FF0A84FF', ROW_R) + p.label(TAB_X, 872, width, 100, '[B]+  Add rows[/B]', 'wd_v12_title', p.WHITE, 'center', PLAIN)
    body += _ring(TAB_X, 872, width, 100, 'rw_ring.png', 29, 'Control.HasFocus(%d)' % add) + _button(add, TAB_X, 872, width, 100, up=TAB + more + len(tabs) - 1, down=reset, left=add, right=right)
    focus = 'Control.HasFocus(%d)' % reset
    for ink, when in ((p.WHITE, focus), (p.GREY, '!' + focus)):
        body += p.label(TAB_X, 988, width, 68, 'Reset all tabs' if narrow else 'Reset to defaults', 'wd_v12_tip', ink, 'center', PLAIN + _when(when))
    return body + _ring(TAB_X + 5, 993, width - 10, 58, 'rw_ring.png', 29, focus) + _button(reset, TAB_X, 988, width, 68, up=add, down=reset, left=reset, right=right)


def _arrow(ident, x, glyph, key, n, row, **to):
    """Seen only on the chosen row; the button itself is always there, or the ring could not follow a row that moved (Kodi gives nothing hidden the focus)."""
    focus, y = 'Control.HasFocus(%d)' % ident, (ROW_H - ROUND) // 2
    out = p.surface(x, y, ROUND, ROUND, 'pill_72.png', 'FF636366', 36, _when('!' + focus, IS(key))) + p.surface(x, y, ROUND, ROUND, 'pill_72.png', 'FFFFFFFF', 36, _when(focus))
    for ink, when in (('FF000000', focus), (p.WHITE, '!%s + %s' % (focus, IS(key)))):
        out += p.image(x + 14, y + 14, ROUND - 28, ROUND - 28, p.MEDIA + glyph, ink, _when(when))
    return _group(out, 0, 0, MAIN_W, ROW_H, row) + _button(ident, x, y, ROUND, ROUND, IS(key), **to)


def _row(n):
    """Slot n of the list. Right goes to the arrows, OK on the row turns it on or off."""
    key, ident = 'rw.%d.' % n, ROW + n
    here = ' | '.join('Control.HasFocus(%d)' % i for i in (ident, UP + n, DOWN + n))
    y = 5
    out = p.surface(5, y, MAIN_W - 10, ROW_H, 'rw_card.png', p.SURFACE, ROW_R, _when('![%s]' % here)) + p.surface(5, y, MAIN_W - 10, ROW_H, 'rw_card.png', 'FF3A3A3C', ROW_R, _when('[%s]' % here))
    out += _ring(5, y, MAIN_W - 10, ROW_H, 'rw_ring.png', 29, '[%s]' % here)
    right = MAIN_W - 5 - 34
    out += p.label(39, y, 640, ROW_H, '[B]%s[/B]' % TEXT(key + 'title'), 'wd_v12_title', p.WHITE, 'left', PLAIN)
    out += p.label(right - 540, y, 400, ROW_H, 'Always first', 'wd_v12_tip', p.GREY, 'right', PLAIN + _when(IS(key + 'lock'))) + p.icon(right - 74, y + 34, 36, 'lock.png', p.GREY, _when(IS(key + 'lock')))
    out += p.label(right - 620, y, 300, ROW_H, TEXT(key + 'note'), 'wd_v12_small', p.GREY, 'right', PLAIN)
    out += _group(_switch(right - SWITCH_W, y + (ROW_H - SWITCH_H) // 2, SWITCH_W, SWITCH_H, key + 'on', here), w=MAIN_W, h=ROW_H + GAP, when=NOT(key + 'lock'))
    out += _button(ident, 5, y, MAIN_W - 10, ROW_H, NOT(key + 'lock'), left=TAB, right=UP + n)
    down_x = right - SWITCH_W - 26 - ROUND
    arrows = _arrow(UP + n, down_x - 26 - ROUND, 'arrow_up.png', key + 'up', n, '[%s]' % here, left=ident, right=DOWN + n) + _arrow(DOWN + n, down_x, 'arrow_down.png', key + 'down', n, '[%s]' % here, left=UP + n, right=ident)
    out += _group(arrows, 0, y, MAIN_W, ROW_H)
    return _group(out, 0, 0, MAIN_W, ROW_H + GAP, IS(key + 'title'))


def _add(n):
    key, ident = 'rw.add.%d.' % n, ADD_ROW + n
    here, y, right = 'Control.HasFocus(%d)' % ident, 5, MAIN_W - 5 - 34
    out = p.surface(5, y, MAIN_W - 10, ROW_H, 'rw_card.png', p.SURFACE, ROW_R, _when('!' + here)) + p.surface(5, y, MAIN_W - 10, ROW_H, 'rw_card.png', 'FF3A3A3C', ROW_R, _when(here))
    out += _ring(5, y, MAIN_W - 10, ROW_H, 'rw_ring.png', 29, here)
    out += p.label(39, y, 760, ROW_H, '[B]%s[/B]' % TEXT(key + 'title'), 'wd_v12_title', p.WHITE, 'left', PLAIN)
    out += p.label(right - SWITCH_W - 26 - 320, y, 320, ROW_H, TEXT(key + 'note'), 'wd_v12_small', p.GREY, 'right', PLAIN)
    out += _group(_switch(right - SWITCH_W, y + (ROW_H - SWITCH_H) // 2, SWITCH_W, SWITCH_H, key + 'on', here), w=MAIN_W, h=ROW_H + GAP, when=NOT(key + 'open'))
    out += p.icon(right - 30, y + 37, 30, 'chevron-right.png', p.GREY, _when(IS(key + 'open')))
    return _group(out + _button(ident, 5, y, MAIN_W - 10, ROW_H, left=SOURCE), 0, 0, MAIN_W, ROW_H + GAP, IS(key + 'title'))


def _line(n, columns):
    """Line n of "All": the row n of every tab beside each other."""
    wide = ALL_W // COLUMNS
    out = ''
    for c in range(columns):
        key, ident, x = 'rw.all.%d.%d.' % (c, n), CELL + 40 * c + n, c * wide + 5
        here, w = 'Control.HasFocus(%d)' % ident, wide - 14
        body = p.surface(x, 5, w, CELL_H, 'rw_cell.png', p.SURFACE, CELL_R, _when('!' + here)) + p.surface(x, 5, w, CELL_H, 'rw_cell.png', 'FF3A3A3C', CELL_R, _when(here)) + _ring(x, 5, w, CELL_H, 'rw_cellring.png', 23, here)
        body += p.label(x + 12, 5, w - 24 - 82, CELL_H, '[B]%s[/B]' % TEXT(key + 'title'), 'wd_button', p.WHITE, 'left', PLAIN + '<wrapmultiline>true</wrapmultiline>')
        body += p.icon(x + w - 12 - 46, 5 + 31, 28, 'lock.png', p.GREY, _when(IS(key + 'lock')))
        body += _group(_switch(x + w - 12 - 74, 5 + (CELL_H - 38) // 2, 74, 38, key + 'on', here), w=ALL_W, h=CELL_H + 20, when=NOT(key + 'lock'))
        body += _button(ident, x, 5, w, CELL_H, NOT(key + 'lock'), left=ident - 40 if c else TAB + NARROW + COLUMNS, right=ident + 40 if c < columns - 1 else ident)
        out += _group(body, 0, 0, ALL_W, CELL_H + CELL_GAP, IS(key + 'title'))
    return _group(out, 0, 0, ALL_W, CELL_H + CELL_GAP, '[%s]' % ' | '.join(IS('rw.all.%d.%d.title' % (c, n)) for c in range(columns)))


def _column(ident, x, y, w, bar, when, lines, up):
    return ('<control type="grouplist" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height>%s<orientation>vertical</orientation><itemgap>0</itemgap><usecontrolcoords>true</usecontrolcoords>'
            '<scrolltime tween="cubic" easing="out">180</scrolltime><pagecontrol>%d</pagecontrol><onup>%d</onup><ondown>%d</ondown>%s<control type="image"><height>110</height><texture /></control></control>'
            % (ident, x, y, w, H - y, _when(when), bar, up, ident, lines))


def _bar(ident, x, y, when):
    tex = lambda tag, ink: '<%s border="8" colordiffuse="%s">%spill_16.png</%s>' % (tag, ink, p.MEDIA, tag)
    return ('<control type="scrollbar" id="%d"><left>%d</left><top>%d</top><width>16</width><height>%d</height>%s%s%s<textureslidernib /><textureslidernibfocus /><orientation>vertical</orientation>'
            '<showonepage>false</showonepage>%s</control>' % (ident, x, y, H - y - 24, tex('texturesliderbackground', 'FF1C1C1E'), tex('texturesliderbar', 'FF8E8E93'), tex('texturesliderbarfocus', 'FFFFFFFF'), _when(when)))


def page(tabs=TABS, columns=COLUMNS):
    body = p.image(0, 0, W, H, p.MEDIA + 'white.png', p.BG)
    body += _group(_left(tabs, False), when=ON_LIST) + _group(_left(tabs, True), when=ON_ALL)
    sources = ''.join(_side(n, len(SOURCES), SOURCE + n, TAB_W, key, name, 'rw.source', picture, SOURCE + n, ADD_ROW) for n, (key, name, picture) in enumerate(SOURCES))
    body += _group(p.image(SIDE - 2, 0, 2, H, p.MEDIA + 'white.png', 'FF1C1C1E') + sources, when=ON_ADD).replace('<onright>%d</onright>' % ADD_ROW, '<onright condition="%s">%d</onright><onright>%d</onright>' % (IS('rw.sign'), SIGN, ADD_ROW))
    body += _column(LIST, MAIN_X - 5, TOP, MAIN_W, BAR, ON_LIST, ''.join(_row(n) for n in range(SLOTS)), BACK)
    sign = ('Control.HasFocus(%d)' % SIGN, IS('rw.sign'))
    head = p.surface(5, 5, MAIN_W - 10, ROW_H, 'rw_card.png', 'FF0A84FF', ROW_R) + p.label(5, 5, MAIN_W - 10, ROW_H, '[B]%s[/B]' % TEXT('rw.sign'), 'wd_v12_title', p.WHITE, 'center', PLAIN)
    head += _ring(5, 5, MAIN_W - 10, ROW_H, 'rw_ring.png', 29, sign[0]) + _button(SIGN, 5, 5, MAIN_W - 10, ROW_H, left=SOURCE)
    body += _column(ADD_LIST, MAIN_X - 5, TOP, MAIN_W, BAR + 1, ON_ADD, _group(head, 0, 0, MAIN_W, ROW_H + 24, sign[1]) + ''.join(_add(n) for n in range(ADDS)), BACK)
    wide = ALL_W // COLUMNS
    heads = ''.join(p.label(ALL_X + c * wide + 15, 40, wide - 20, 56, '[B]%s[/B]' % TEXT('rw.head.%d' % c), 'wd_v12_title', p.WHITE, 'left', PLAIN) for c in range(columns))
    body += _group(heads, when=ON_ALL) + _column(ALL_LIST, ALL_X, 104, ALL_W, BAR + 2, ON_ALL, ''.join(_line(n, columns) for n in range(SLOTS)), BACK)
    for edge, when in ((SIDE, '![%s]' % ON_ALL), (ALL_SIDE, ON_ALL)):
        body += p.image(edge + 2, H - 130, W - edge - 60, 130, p.MEDIA + 'rw_fade.png', extra=_when(when))
    body += _bar(BAR, 1882, 56, ON_LIST) + _bar(BAR + 1, 1882, 56, ON_ADD) + _bar(BAR + 2, 1892, 44, ON_ALL)
    body += setpage.back_button(TAB, TAB)
    for name, when in (('Rows', ON_ROWS), ('Add rows', ON_ADD)):
        body += p.label(setpage.TITLE_X, 26, 370, 81, '[B]%s[/B]' % name, 'wd_v12_head', p.WHITE, 'left', PLAIN + _when(when))
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- %s, the Rows page (boards v1.7/custom-04 and 04c) -->\n<window type="dialog"><defaultcontrol always="true">%d</defaultcontrol>'
            '<animation effect="fade" start="0" end="100" time="160">WindowOpen</animation><animation effect="fade" start="100" end="0" time="120">WindowClose</animation>'
            '<controls>%s</controls></window>\n' % (p.MARKER, TAB, body))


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
