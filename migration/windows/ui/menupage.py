"""Windows-only Menu page (IOSWinTabs.xml), boards v1.7/anime-03b (what is always on, and the order) and custom-02 (Reset to defaults), approved by Sir 2027-01-01.

Settings > Reimagined settings > Customisation > Menu: the app's own bar on top, which follows every change at once, then one switch for each page that can be the third button, and the six
buttons in their order. service.kodi.windows.bootstrap/menu_page.py fills it. Window properties: mp.on.<n> (the switch of pick n), mp.moving. Rows of the list: pos (first, mid, last), state
(the words on the right), moving.
The board is 1200 high; the rows are a little lower here, so the page with a third switch (Anime) still ends above 1080.
"""
from pathlib import Path
import sys
import xml.etree.ElementTree as ET
sys.path.append(str(Path(__file__).resolve().parents[3] / 'scripts'))
import shared_files

sys.path.insert(0, str(shared_files.LIB))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import portrait as p
import header
import home
import menuorder
import setpage
from customise import white_ring

NAME = 'IOSWinTabs.xml'
W, H, M = 1920, 1080, 72
CARD_W = W - 2 * M
PICKS = menuorder.mo.PICKS
PICK, LIST, RESET, BACK = 9920, 9400, 9890, setpage.BACK
PICK_H, ROW_H, RESET_H, TOP = 92, 68, 76, 112
CAP_H, NOTE_H = 34, 50
MOVING = 'String.IsEqual(Window.Property(mp.moving),1)'
PLAIN = '<scroll>false</scroll>'
PICKS_Y = TOP + CAP_H
NOTE_Y = PICKS_Y + len(PICKS) * PICK_H
ORDER_Y = NOTE_Y + NOTE_H + 10 + CAP_H
FOOT_Y = ORDER_Y + len(menuorder.THINGS) * ROW_H
RESET_Y = FOOT_Y + NOTE_H + 8


def _caption(y, text):
    return p.label(M, y, CARD_W, CAP_H - 6, '[B]%s[/B]' % text, 'wd_caption', p.GREY, 'left', PLAIN)


def _note(y, text, when=''):
    return p.label(M, y + 8, CARD_W, 34, text, 'wd_caption', p.GREY, 'left', PLAIN + when)


def _button(ident, y, h, moves):
    return ('<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label></label><texturefocus /><texturenofocus />%s</control>'
            % (ident, M, y, CARD_W, h, moves))


def _pick(n):
    key, name, line = PICKS[n]
    ident, y = PICK + n, PICKS_Y + n * PICK_H
    place = 'only' if len(PICKS) == 1 else 'first' if n == 0 else 'last' if n == len(PICKS) - 1 else 'mid'
    body = white_ring(ident, M, y, CARD_W, PICK_H, setpage.EDGE_PNG[place])
    if n:
        body += p.image(M + 36, y, CARD_W - 72, setpage.HAIR, p.MEDIA + 'white.png', setpage.SEP_W, '<visible>!Control.HasFocus(%d) + !Control.HasFocus(%d)</visible>' % (ident, ident - 1))
    body += p.label(M + 36, y + 10, CARD_W - 240, 40, '[B]%s[/B]' % name, 'wd_s_label', p.WHITE, 'left', PLAIN) + p.label(M + 36, y + 49, CARD_W - 240, 32, line, 'wd_caption', p.GREY, 'left', PLAIN)
    on = 'String.IsEqual(Window.Property(mp.on.%d),1)' % n
    for name, when in (('toggle_on.png', on), ('toggle_off.png', '!' + on)):
        body += p.image(M + CARD_W - 36 - 102, y + (PICK_H - 46) // 2, 102, 46, p.MEDIA + name, p.WHITE, '<visible>%s</visible>' % when)
    up, down = ident - 1 if n else BACK, ident + 1 if n < len(PICKS) - 1 else LIST
    return body + _button(ident, y, PICK_H, '<onup>%d</onup><ondown>%d</ondown>' % (up, down))


def _row(focused):
    """One button of the menu: the handle, its name, and what it is on the right."""
    pos = lambda edge: 'String.IsEqual(ListItem.Property(pos),%s)' % edge
    lifted = 'String.IsEqual(ListItem.Property(moving),1)'
    here = 'Control.HasFocus(%d)' % LIST
    body, ring = '', setpage.RING
    for edge in ('first', 'mid', 'last'):
        png = setpage.EDGE_PNG[edge]
        body += p.surface(0, 0, CARD_W, ROW_H, 'sp_%s.png' % png, p.SURFACE, setpage.CARD_R, '<visible>%s</visible>' % pos(edge))
        when = '<visible>%s + [%s | %s]</visible>' % (pos(edge), here, lifted) if focused else '<visible>%s + %s</visible>' % (pos(edge), lifted)
        body += p.surface(0, 0, CARD_W, ROW_H, 'sp_%s.png' % png, 'FFFFFFFF', setpage.CARD_R, when)
        body += p.surface(ring, ring, CARD_W - 2 * ring, ROW_H - 2 * ring, 'spi_%s.png' % png, 'FF3A3A3C', setpage.CARD_R - ring, when)
    body += p.icon(36, (ROW_H - 26) // 2, 26, 'bars.png', p.GREY)
    body += p.label(86, 0, 900, ROW_H, '[B]$INFO[ListItem.Label][/B]', 'wd_s_label', p.WHITE, 'left', PLAIN)
    for ink, when in ((p.ACCENT, lifted), (p.GREY, '!' + lifted)):
        body += p.label(CARD_W - 36 - 500, 0, 500, ROW_H, '$INFO[ListItem.Property(state)]', 'wd_caption', ink, 'right', PLAIN + '<visible>%s</visible>' % when)
    return body


def page(portrait_home=None):
    body = p.image(0, 0, W, H, p.MEDIA + 'white.png', p.BG)
    body += _caption(TOP, 'PICK ONE') + p.surface(M, PICKS_Y, CARD_W, len(PICKS) * PICK_H, 'sp_both.png', p.SURFACE, setpage.CARD_R)
    body += ''.join(_pick(n) for n in range(len(PICKS)))
    body += _note(NOTE_Y, 'Turning one on turns the other off.' if len(PICKS) == 2 else 'Turning one on turns the other two off.', '<visible>!Skin.HasSetting(%s)</visible>' % menuorder.mo.SIDE)
    body += _caption(ORDER_Y - CAP_H, 'YOUR MENU, IN ORDER')
    stay = '<on%s condition="' + MOVING + '">noop</on%s>'
    body += ('<control type="list" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><orientation>vertical</orientation><itemgap>0</itemgap><scrolltime>0</scrolltime>'
             '%s<onup>%d</onup>%s<ondown>%d</ondown><itemlayout width="%d" height="%d">%s</itemlayout><focusedlayout width="%d" height="%d">%s</focusedlayout></control>'
             % (LIST, M, ORDER_Y, CARD_W, len(menuorder.THINGS) * ROW_H, stay % ('up', 'up'), PICK + len(PICKS) - 1, stay % ('down', 'down'), RESET, CARD_W, ROW_H, _row(False), CARD_W, ROW_H, _row(True)))
    body += _note(FOOT_Y, 'Select a button to move it.', '<visible>!%s</visible>' % MOVING) + _note(FOOT_Y, 'Arrows move it. Press OK to drop it.', '<visible>%s</visible>' % MOVING)
    body += p.surface(M, RESET_Y, CARD_W, RESET_H, 'sp_both.png', p.SURFACE, setpage.CARD_R) + white_ring(RESET, M, RESET_Y, CARD_W, RESET_H, 'both')
    body += p.label(M, RESET_Y, CARD_W, RESET_H, '[B]Reset to defaults[/B]', 'wd_button', p.WHITE, 'center', PLAIN) + _button(RESET, RESET_Y, RESET_H, '<onup>%d</onup>' % LIST)
    bar = list(ET.fromstring('<g>%s</g>' % home.top_nav(None, PICK, BACK)))
    rings = header.rings(portrait_home, PICK, menuorder.at_end(home.NAV_BASE)) if portrait_home else []
    home.close_first(bar + rings)                # this page is a window of its own that holds the screen
    body += ''.join(ET.tostring(node, encoding='unicode') for node in bar + rings)
    body += setpage.back_button(PICK, ''.join('<onright condition="%s">%d</onright>' % where for where in menuorder.at_end(home.NAV_BASE, last=False)))
    body += p.label(setpage.TITLE_X, 30, 350, 78, '[B]Customisation[/B]', 'wd_v12_row', p.WHITE, 'left', PLAIN)
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- %s, the Menu page (boards v1.7/anime-03b and custom-02) -->\n<window type="dialog"><defaultcontrol always="true">%d</defaultcontrol>'
            '<animation effect="fade" start="0" end="100" time="160">WindowOpen</animation><animation effect="fade" start="100" end="0" time="120">WindowClose</animation>'
            '<controls>%s</controls></window>\n' % (p.MARKER, PICK, body))


def install(skin):
    shared = Path(skin) / 'portrait' / 'Home.xml'
    target, text = Path(skin) / '1080i' / NAME, page(shared.read_text(encoding='utf-8') if shared.is_file() else None)
    if target.is_file() and target.read_text(encoding='utf-8') == text:
        return []
    target.write_text(text, encoding='utf-8')
    return [NAME]
