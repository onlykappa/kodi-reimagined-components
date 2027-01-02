"""Windows-only pop-up for every small question and notice (board v1.7/error-01-all-messages, section 3, approved by the owner 2027-01-01; before it the boards download-4 and popups-06).

One centred card over the dimmed page that replaces Kodi's yes/no and OK boxes. IOSWinConfirm.xml reads window properties: Confirm.title, Confirm.body, Confirm.b1 (the white pill),
Confirm.b2 and Confirm.b3 (grey pills, either may be empty), Confirm.red (the numbers of the red pills, as "2" or "23"), Confirm.shape = how many lines the heading and the words take, so
the card is as tall as it needs. The VPN card (Confirm.kind = vpn, board popups-08) has a shield and a small text besides, with the same pills.
Ids: win_dialogs.pill_id(), another one for every pill of every card. The Python side is resources/lib/win_dialogs.py.
"""
from pathlib import Path
import sys
sys.path.append(str(Path(__file__).resolve().parents[3] / 'scripts'))
import shared_files

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(shared_files.LIB))
sys.path.insert(0, str(HERE))
import portrait as p
import win_dialogs

import messageparts as mp

FILE = 'IOSWinConfirm.xml'
# The board's box at 3.28 times its size: 996 wide, as the stream cards were (popups-06).
W, PAD, R, BT, GAP, RING_GAP, RING = 996, 46, 56, 98, 24, 7, 10
INNER = W - 2 * PAD
TOP, HEAD_H, BODY_H, FOOT = 60, 64, 52, 52      # the edge above, one line of the heading, one of the words, the edge below
FONTS = (('wd_msg_title', 'Inter-Bold.ttf', '52'), ('wd_msg_text', 'Inter-Regular.ttf', '39'), ('wd_msg_btn', 'Inter-Bold.ttf', '38'))
HEADS, BODIES = (1, 2), (1, 2, 3, 4, 5, 6, 8)      # the lines there is a card for; win_dialogs.shape() picks one
# Board popups-08 (CSS x 2): the VPN off card. A shield tile, the title, the words, a small grey note, a yellow line, two capsules. resources/lib/hosted_vpn.py asks
# for it and win_dialogs.shape() says how many lines each text takes: title-body-note-yellow.
VPN = 'String.IsEqual(Window.Property(Confirm.kind),vpn)'
V_W, V_PAD, V_R = 996, 48, 56
V_INNER = V_W - 2 * V_PAD
SHAPES = [(title, body, note, status) for title in (1, 2) for body in (2, 3) for note in (0, 2, 3) for status in (0, 1)]
def _shield():
    """The board's icon (a 24 px box, stroke 1.8): a shield with a cross in it."""
    import addonbrowse as ab
    curve = lambda a, b, c, d: [tuple((1 - t) ** 3 * a[i] + 3 * (1 - t) ** 2 * t * b[i] + 3 * (1 - t) * t * t * c[i] + t ** 3 * d[i] for i in (0, 1))
                                for t in (n / 16.0 for n in range(17))]
    outline = [(12, 3), (5, 6), (5, 12)] + curve((5, 12), (5, 16.5), (8, 19.5), (12, 21)) + curve((12, 21), (16, 19.5), (19, 16.5), (19, 12)) + [(19, 6), (12, 3)]
    return ab.line_icon([outline, [(9.5, 9.5), (14.5, 14.5)], [(14.5, 9.5), (9.5, 14.5)]], 96, 1.8)


TEXTURES = dict({'confirm_vpn_tile.png': lambda: p.rounded(104, 104, 28), 'confirm_vpn_shield.png': _shield, 'confirm_card.png': lambda: p.rounded(128, 128, R)},
                **mp.pictures(BT, RING_GAP, RING))


def info(key):
    return '$INFO[Window.Property(Confirm.%s)]' % key


def _pill(ident, y, number, onup, ondown, pad, inner):
    red = 'String.Contains(Window.Property(Confirm.red),%d)' % number
    return mp.pill(ident, pad, y, inner, BT, info('b%d' % number), 'wd_msg_btn', number == 1, red, '<onup>%d</onup><ondown>%d</ondown>' % (onup, ondown), RING_GAP, RING)


def _pills(shape, first, buttons, pad=PAD, inner=INNER):
    ids = [win_dialogs.pill_id(shape, buttons, number) for number in range(1, buttons + 1)]
    return ''.join(_pill(ident, first + k * (BT + GAP), k + 1, ids[k - 1], ids[(k + 1) % buttons], pad, inner) for k, ident in enumerate(ids))


def height_of(head, body, buttons):
    return TOP + head * HEAD_H + 14 + body * BODY_H + 36 + buttons * BT + (buttons - 1) * GAP + FOOT


def _card(head, body, buttons):
    """A heading of one or two lines, the words, one to three pills."""
    height = height_of(head, body, buttons)
    count = ['%sString.IsEmpty(Window.Property(Confirm.b2))' % ('' if buttons == 1 else '!')] + (['%sString.IsEmpty(Window.Property(Confirm.b3))' % ('!' if buttons == 3 else '')] if buttons > 1 else [])
    cond = ' + '.join(['String.IsEqual(Window.Property(Confirm.shape),%d-%d)' % (head, body)] + count)      # the VPN card's shape has four numbers, so the two never show together
    y = TOP + head * HEAD_H + 14
    return ('<control type="group"><visible>%s</visible><centerleft>50%%</centerleft><centertop>50%%</centertop><width>%d</width><height>%d</height>%s%s%s%s</control>'
            % (cond, W, height, p.surface(0, 0, W, height, 'confirm_card.png', p.SURFACE, R), mp.paragraph(PAD, TOP, INNER, head * HEAD_H + 8, '[B]%s[/B]' % info('title'), 'wd_msg_title', p.WHITE),
               mp.paragraph(PAD, y, INNER, body * BODY_H + 8, info('body'), 'wd_msg_text', mp.SOFT), _pills('%d-%d' % (head, body), y + body * BODY_H + 36, buttons)))


def _words(y, h, text, font, color):
    return ('<control type="textbox"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><font>%s</font><textcolor>%s</textcolor><align>center</align>'
            '<label>%s</label></control>' % (V_PAD, y, V_INNER, h, font, color, text))


def _vpn_card(title, body, note, status):
    out = p.image((V_W - 104) // 2, 48, 104, 104, p.MEDIA + 'confirm_vpn_tile.png', 'FF3A2D05')
    out += p.image((V_W - 60) // 2, 70, 60, 60, p.MEDIA + 'confirm_vpn_shield.png', 'FFFFD60A')
    y = 176
    out += _words(y, 52 * title, '[B]$INFO[Window.Property(Confirm.title)][/B]', 'wd_v12_title', p.WHITE)
    y += 52 * title + 16
    out += _words(y, 40 * body, '$INFO[Window.Property(Confirm.body)]', 'wd_v12_text', 'FFA1A1A6')
    y += 40 * body + 12
    if note:
        out += _words(y, 34 * note, '$INFO[Window.Property(Confirm.note)]', 'wd_v12_small', 'FF8E8E93')
        y += 34 * note + 12
    if status:
        out += _words(y, 34, '$INFO[Window.Property(Confirm.status)]', 'wd_v12_small', 'FFFFD60A')
        y += 34 + 12
    y += 20
    out += _pills('%d-%d-%d-%d' % (title, body, note, status), y, 2, V_PAD, V_INNER)
    height = y + 2 * BT + GAP + 48
    return ('<control type="group"><visible>%s + String.IsEqual(Window.Property(Confirm.shape),%d-%d-%d-%d)</visible><centerleft>50%%</centerleft><centertop>50%%</centertop>'
            '<width>%d</width><height>%d</height>%s%s</control>'
            % (VPN, title, body, note, status, V_W, height, p.surface(0, 0, V_W, height, 'confirm_card.png', p.SURFACE, V_R), out))


def window():
    dim = p.image(0, 0, 1920, 1080, p.MEDIA + 'white.png', 'C7000000')
    cards = ''.join(_card(head, body, n) for head in HEADS for body in BODIES for n in (1, 2, 3)) + ''.join(_vpn_card(*shape) for shape in SHAPES)
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- %s, confirm and notice card (download path) -->\n<window type="dialog">'
            '<animation effect="fade" start="0" end="100" time="160">WindowOpen</animation><animation effect="fade" start="100" end="0" time="120">WindowClose</animation>'
            '<controls>%s%s</controls></window>\n') % (p.MARKER, dim, cards)


def install(skin):
    mp.write(Path(skin) / 'extras' / 'portrait', TEXTURES)
    mp.add_fonts(Path(skin) / '1080i' / 'Font.xml', FONTS)
    target = Path(skin) / '1080i' / FILE
    text = window()
    if target.is_file() and target.read_text(encoding='utf-8') == text:
        return []
    target.write_text(text, encoding='utf-8')
    return [FILE]
