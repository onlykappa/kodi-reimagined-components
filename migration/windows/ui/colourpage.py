"""Windows-only Colour page (IOSWinColour.xml), board v1.7/look-02, approved by Sir 2027-01-01. service.kodi.windows.bootstrap/look_colour.py fills it.

Left the nine colours and Reset to defaults; right a small picture of the app that shows at once what changes. Window properties: co.picked (the key of the chosen colour, empty: none, no tick),
co.fill, co.word, co.pill, co.pillword, co.text (colours of the picture), co.art and co.title (the person's own Home). co.paper (auto, light, dark or nothing) is the chosen one of "Light or dark";
co.card, co.raise and co.ink are the picture's own greys, so it shows light before the app is light.
The codes on this page are the colours themselves, so lookcolour.py leaves the page alone but for its Back."""
from pathlib import Path
import importlib.util
import sys
sys.path.append(str(Path(__file__).resolve().parents[3] / 'scripts'))
import shared_files

sys.path.insert(0, str(shared_files.LIB))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import portrait as p
import setpage
from customise import white_ring

_spec = importlib.util.spec_from_file_location('windows_look_colour', Path(__file__).resolve().parents[1] / 'service.kodi.windows.bootstrap/look_colour.py')
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'service.kodi.windows.bootstrap'))
lc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(lc)

NAME = 'IOSWinColour.xml'
W, H, M = 1920, 1080, 72
LEFT_W, RIGHT_X, TOP = 1000, 1128, 140
RIGHT_W = W - M - RIGHT_X
ACROSS, GAP, CARD_H, DOT = 5, 20, 196, 98
CARD_W = (LEFT_W - (ACROSS - 1) * GAP) // ACROSS
GRID_Y = TOP + 44
PAPER_TOP = GRID_Y + 2 * (CARD_H + GAP) + 16
PAPER_Y, PAPER_H = PAPER_TOP + 44, 150
PAPER_W = (LEFT_W - 2 * GAP) // 3
HINT_Y = PAPER_Y + PAPER_H + 10
RESET_Y, RESET_H = HINT_Y + 50, 100
SHOT_H = 700
ART_W, ART_H = RIGHT_W - 56, 290
PLAIN = '<scroll>false</scroll>'


def _half():
    """The dark half of the screen of Automatic, cut slantwise (board: 115 degrees), with the screen's round corners."""
    w, h, r = 118, 70, 17

    def dot(x, y):
        dx, dy = max(r - x - .5, x + .5 - (w - r), 0), max(r - y - .5, y + .5 - (h - r), 0)
        inside = max(0, min(1, r - (dx * dx + dy * dy) ** .5 + .5))
        side = max(0, min(1, (x + .5 - w / 2) * .906 + (y + .5 - h / 2) * .423 + .5))
        return 255, 255, 255, round(255 * inside * side)
    return p.png(w, h, dot)


TINT = lambda name: '$INFO[Window.Property(%s)]' % name
TEXTURES = {'co_ring.png': lambda: p.outline(2 * 26 + 8, 2 * 26 + 8, 26, 6), 'co_dot.png': lambda: p.rounded(DOT, DOT, DOT / 2), 'co_ring_in.png': lambda: p.outline(64, 64, 26, 5), 'co_screen.png': lambda: p.rounded(48, 48, 17), 'co_half.png': _half, 'co_art.png': lambda: p.rounded(ART_W // 2, ART_H // 2, 12)}


def _caption(x, text, y=TOP):
    return p.label(x + 16, y, 700, 32, '[B]%s[/B]' % text, 'wd_caption', p.GREY, 'left', PLAIN)


def _button(ident, x, y, w, h, **to):
    return ('<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label></label><texturefocus /><texturenofocus />%s</control>'
            % (ident, x, y, w, h, ''.join('<on%s>%d</on%s>' % (way, target, way) for way, target in to.items())))


def _colour(n):
    key, name, fill, word, _ = lc.COLOURS[n]
    ident, x, y = lc.FIRST + n, M + n % ACROSS * (CARD_W + GAP), GRID_Y + n // ACROSS * (CARD_H + GAP)
    last, row = len(lc.COLOURS) - 1, n // ACROSS
    body = p.surface(x, y, CARD_W, CARD_H, 'round_s.png', p.SURFACE, 26)
    body += p.image(x + (CARD_W - DOT) // 2, y + 24, DOT, DOT, p.MEDIA + 'co_dot.png', ('FF' + fill).lower())
    body += p.icon(x + (CARD_W - 40) // 2, y + 24 + (DOT - 40) // 2, 40, 'check.png', ('FF' + word).lower(), '<visible>String.IsEqual(Window.Property(co.picked),%s)</visible>' % key)
    body += p.label(x, y + 134, CARD_W, 44, name, 'wd_body', p.WHITE, 'center', PLAIN)
    body += p.surface(x - 6, y - 6, CARD_W + 12, CARD_H + 12, 'co_ring.png', 'FFFFFFFF', 29, '<visible>Control.HasFocus(%d)</visible>' % ident)
    return body + _button(ident, x, y, CARD_W, CARD_H, up=ident - ACROSS if row else lc.BACK, down=min(ident + ACROSS, lc.FIRST + last) if not row else lc.PAPER + min(2, n % ACROSS * 3 // ACROSS),
                          left=ident - 1 if n % ACROSS else ident, right=ident + 1 if n % ACROSS < ACROSS - 1 and n < last else ident)


def _paper(n):
    """Automatic, Light or Dark: a small screen in it, its name, and the chosen one in a ring of the colour."""
    key, name = lc.look_paper.CHOICES[n]
    ident, x = lc.PAPER + n, M + n * (PAPER_W + GAP)
    w, h, top = 118, 70, PAPER_Y + 20
    left = x + (PAPER_W - w) // 2
    picked = '<visible>String.IsEqual(Window.Property(co.paper),%s)</visible>' % key
    body = p.surface(x, PAPER_Y, PAPER_W, PAPER_H, 'round_s.png', p.SURFACE, 26)
    body += p.surface(x, PAPER_Y, PAPER_W, PAPER_H, 'round_s.png', 'FF2C2C2E', 26, picked)
    body += p.surface(x, PAPER_Y, PAPER_W, PAPER_H, 'co_ring_in.png', 'FF0A84FF', 26, picked)
    body += p.surface(left - 2, top - 2, w + 4, h + 4, 'co_screen.png', 'ff8e8e93', 17)
    body += p.surface(left, top, w, h, 'co_screen.png', 'ff000000' if key == 'dark' else 'fff2f2f7', 17)
    if key == 'auto':
        body += p.image(left, top, w, h, p.MEDIA + 'co_half.png', 'ff000000')
    body += p.label(x, PAPER_Y + 98, PAPER_W, 42, name, 'wd_body', p.WHITE, 'center', PLAIN)
    body += p.surface(x - 6, PAPER_Y - 6, PAPER_W + 12, PAPER_H + 12, 'co_ring.png', 'FFFFFFFF', 29, '<visible>Control.HasFocus(%d)</visible>' % ident)
    return body + _button(ident, x, PAPER_Y, PAPER_W, PAPER_H, up=lc.FIRST + ACROSS + (0, 2, 3)[n], down=lc.RESET, left=ident - 1 if n else ident, right=ident + 1 if n < 2 else ident)


def _shot():
    """The app in small: the page you are on, Play, the chosen season, the stars and a link wear the colour."""
    x, y = 28, 28
    out = p.surface(0, 0, RIGHT_W, SHOT_H, 'round_s.png', TINT('co.card'), 26)
    out += p.surface(x, y, ART_W, 80, 'pill_80.png', TINT('co.raise'), 40)
    tab = (ART_W - 16) // 4
    out += p.surface(x + 8, y + 8, tab, 64, 'pill_64.png', TINT('co.pill'), 32)
    for n, name in enumerate(('Home', 'Movies', 'Sports', 'TV')):
        out += p.label(x + 8 + n * tab, y + 8, tab, 64, '[B]%s[/B]' % name, 'wd_caption', TINT('co.pillword') if not n else TINT('co.ink'), 'center', PLAIN)
    y += 80 + 20
    out += p.image(x, y, ART_W, ART_H, p.MEDIA + 'co_art.png', TINT('co.raise'))
    out += p.image(x, y, ART_W, ART_H, TINT('co.art'), aspect='>scale', diffuse=p.MEDIA + 'co_art.png', background=True)
    out += p.label(x + 24, y + ART_H - 66, ART_W - 48, 50, '[B]%s[/B]' % TINT('co.title'), 'wd_button', 'ffffffff', 'left', PLAIN + '<visible>!String.IsEmpty(Window.Property(co.art))</visible>')
    out += p.label(x + 24, y + ART_H - 66, ART_W - 48, 50, '[B]%s[/B]' % TINT('co.title'), 'wd_button', TINT('co.ink'), 'left', PLAIN + '<visible>String.IsEmpty(Window.Property(co.art))</visible>')      # no picture yet: the words stand on the card
    y += ART_H + 22
    half = (ART_W - 20) // 2
    out += p.surface(x, y, half, 84, 'pill_84.png', TINT('co.fill'), 42) + p.surface(x + half + 20, y, half, 84, 'pill_84.png', TINT('co.raise'), 42)
    out += p.icon(x + half // 2 - 74, y + 26, 32, p.MEDIA + 'play.png', TINT('co.word')) + p.label(x + half // 2 - 26, y, 200, 84, '[B]Play[/B]', 'wd_button', TINT('co.word'), 'left', PLAIN)
    out += p.label(x + half + 20, y, half, 84, '[B]Info[/B]', 'wd_button', TINT('co.ink'), 'center', PLAIN)
    y += 84 + 20
    for n, name in enumerate(('Season 1', 'Season 2')):
        out += p.surface(x + n * 210, y, 190, 60, 'pill_60.png', TINT('co.fill') if not n else TINT('co.raise'), 30)
        out += p.label(x + n * 210, y, 190, 60, '[B]%s[/B]' % name, 'wd_caption', TINT('co.word') if not n else TINT('co.ink'), 'center', PLAIN)
    y += 60 + 20
    out += p.icon(x + 4, y + 9, 28, 'star.png', TINT('co.text')) + p.label(x + 42, y, 120, 46, '[B]8.4[/B]', 'wd_caption', TINT('co.text'), 'left', PLAIN)
    out += p.label(x + ART_W - 330, y, 300, 46, '[B]See all[/B]', 'wd_caption', TINT('co.text'), 'right', PLAIN) + p.icon(x + ART_W - 24, y + 14, 18, 'chevron-right.png', TINT('co.text'))
    return '<control type="group"><left>%d</left><top>%d</top><width>%d</width><height>%d</height>%s</control>' % (RIGHT_X, GRID_Y, RIGHT_W, SHOT_H, out)


def page():
    body = p.image(0, 0, W, H, p.MEDIA + 'white.png', p.BG)
    body += _caption(M, 'COLOUR') + ''.join(_colour(n) for n in range(len(lc.COLOURS)))
    body += _caption(M, 'LIGHT OR DARK', PAPER_TOP) + ''.join(_paper(n) for n in range(len(lc.look_paper.CHOICES)))
    body += p.label(M + 16, HINT_Y, LEFT_W - 32, 34, 'Automatic follows your phone or computer.', 'wd_caption', p.GREY, 'left', PLAIN)
    body += p.surface(M, RESET_Y, LEFT_W, RESET_H, 'sp_both.png', p.SURFACE, setpage.CARD_R) + white_ring(lc.RESET, M, RESET_Y, LEFT_W, RESET_H, 'both')
    body += p.label(M, RESET_Y, LEFT_W, RESET_H, '[B]Reset to defaults[/B]', 'wd_button', p.WHITE, 'center', PLAIN)
    body += _button(lc.RESET, M, RESET_Y, LEFT_W, RESET_H, up=lc.PAPER, down=lc.RESET, left=lc.RESET, right=lc.RESET)
    body += _caption(RIGHT_X, 'WHAT CHANGES') + _shot()
    body += p.label(RIGHT_X + 16, GRID_Y + SHOT_H + 20, RIGHT_W - 32, 76, 'Your colour goes on the page you are on, Play, the chosen season, stars and links.', 'wd_caption', p.GREY, 'left',
                    '<wrapmultiline>true</wrapmultiline><aligny>top</aligny>' + PLAIN)
    body += setpage.back_button(lc.FIRST, lc.FIRST) + p.label(setpage.TITLE_X, 26, 1500, 81, '[B]Colour[/B]', 'wd_v12_head', p.WHITE, 'left', PLAIN)
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- %s, the Colour page (board v1.7/look-02) -->\n<window type="dialog"><defaultcontrol always="true">%d</defaultcontrol>'
            '<animation effect="fade" start="0" end="100" time="160">WindowOpen</animation><animation effect="fade" start="100" end="0" time="120">WindowClose</animation>'
            '<controls>%s</controls></window>\n' % (p.MARKER, lc.FIRST + 5, body))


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
