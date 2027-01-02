"""Windows-only Start page (IOSStartPage.xml), board v1.7/custom-08 (40 Design/Boards/v1.7/custom-08-start-page-mockups.html, approved by Sir 2027-01-01), drawn at the board's own
1920 x 1080: what opens when the app starts on the left, one press each, and a small picture of that page on the right which follows the tick.

service.kodi.windows.bootstrap/start_page.py fills it. Rows carry ListItem properties: key, default ('1': "(default)" under the name), chosen ('1': the blue check), opens (the words under
the picture). The picture is the person's own: st.<page>.title / .art / .w<n> / .p<n> are what Home, Movies and TV showed last (page_memory.py). Without them, and on pages that are not
made of posters, the same shapes stand there in grey. st.shows and st.opens: the page with the tick.
"""
from pathlib import Path
import re
import sys
sys.path.append(str(Path(__file__).resolve().parents[3] / 'scripts'))
import shared_files

sys.path.insert(0, str(shared_files.LIB))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import portrait as p
import menuorder

NAME = 'IOSStartPage.xml'
W, H = 1920, 1080
LIST, RESET, RESET_GROUP, BACK = 9300, 9310, 9311, 9001
X0, ROW_W, ROW_H, GAP, OVER = 80, 600, 102, 12, 12      # OVER: the room the row you are on needs, a little bigger than the others
LIST_Y, ITEM = 204, 114                                  # seven rows (Live TV in the list) and the reset end at 1066
SHOT_X, SHOT_Y, SHOT_W, SHOT_H = 750, 136, 1090, 727     # 3 : 2
INK, FILL, BLUE, SOFT = 'FF000000', 'FF1F1F1F', 'FF0A84FF', 'B3FFFFFF'
TABS = (('home', 'Home'), ('movies', 'Movies'), ('live', 'Live'), ('sports', 'Sports'), ('tv', 'TV'), ('library', 'Library'), ('search', 'Search'))
PICTURED = ('home', 'movies', 'tv')
CARDS, POSTERS = 5, 7
KEY = 'Window.Property(st.shows)'      # the page with the tick, not the row one is on: "Pick Movies and the picture changes with it" (board)
SHOWS = lambda key: 'String.IsEqual(%s,%s)' % (KEY, key)
PLAIN = '<scroll>false</scroll>'


def when(condition, inner, x=0, y=0, w=W, h=H):
    return '<control type="group"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><visible>%s</visible>%s</control>' % (x, y, w, h, condition, inner)


def _item(focused):
    here = 'Control.HasFocus(%d)' % LIST
    x, y = OVER, (ITEM - ROW_H) // 2
    line = '!String.IsEmpty(ListItem.Property(default))'
    words = lambda ink, grey: (
        when(line, p.label(x + 36, y + 10, 440, 50, '[B]$INFO[ListItem.Label][/B]', 'wd_v12_title', ink, 'left', PLAIN) +
             p.label(x + 36, y + 58, 440, 32, '(default)', 'wd_v12_small', grey, 'left', PLAIN), w=ROW_W + 2 * OVER, h=ITEM) +
        p.label(x + 36, y, 460, ROW_H, '[B]$INFO[ListItem.Label][/B]', 'wd_v12_title', ink, 'left', PLAIN + '<visible>!%s</visible>' % line))
    check = when("String.IsEqual(ListItem.Property(chosen),1)", p.surface(x + ROW_W - 36 - 46, y + 28, 46, 46, CORNER % 23, BLUE) +
                 p.icon(x + ROW_W - 36 - 46 + 10, y + 38, 26, 'check.png', p.WHITE), w=ROW_W + 2 * OVER, h=ITEM)
    rest = p.surface(x, y, ROW_W, ROW_H, 'round_s.png', FILL, 26) + words(p.WHITE, p.GREY)
    if not focused:
        return rest + check
    on = p.surface(x - 9, y - 3, ROW_W + 18, ROW_H + 6, 'round_s.png', p.WHITE, 26) + words(INK, '80000000')
    return when(here, on, w=ROW_W + 2 * OVER, h=ITEM) + when('!' + here, rest, w=ROW_W + 2 * OVER, h=ITEM) + check


CORNER = 'sp_r%d.png'      # a white circle of that radius: cut at its radius it is the corner of a card of any size (round_s.png has one corner only, 26)


def _grey(x, y, w, h):
    return p.surface(x, y, w, h, CORNER % 14, 'FF1C1C1E', 14)


def _art(prop, x, y, w, h, mask):
    return _grey(x, y, w, h) + p.image(x, y, w, h, '$INFO[Window.Property(%s)]' % prop, aspect='>scale', diffuse=p.MEDIA + mask, background=True)


def _bar():
    """The top bar of the small page: its name, the tabs with this page's own in blue, and the three round buttons."""
    out, width, x = '', 76, 0
    names, count = dict(TABS), len(menuorder.THINGS)
    left = (SHOT_W - width * count) // 2
    out += p.surface(left - 6, 12, width * count + 12, 38, CORNER % 19, 'FF1C1C1E', 19)
    for key in menuorder.IDS:                # the six of the real menu, in the usual order
        name, x = names[key], left + menuorder.THINGS.index(menuorder.thing(key)) * width
        out += '<control type="group">%s' % ('<visible>%s</visible>' % menuorder.ON[key] if key in menuorder.ON else '')
        out += p.surface(x, 15, width, 32, CORNER % 16, 'FF2C2C2E', 16, '<visible>%s</visible>' % SHOWS(key))
        out += p.label(x, 15, width, 32, name, 'wd_s_name', p.WHITE, 'center', PLAIN + '<visible>!%s</visible>' % SHOWS(key)) + p.label(x, 15, width, 32, name, 'wd_s_name', BLUE, 'center', PLAIN + '<visible>%s</visible>' % SHOWS(key)) + '</control>'
    for key, name in TABS[:-1]:
        out += p.label(32, 12, 200, 38, '[B]%s[/B]' % name, 'wd_s_chip', p.WHITE, 'left', PLAIN + '<visible>%s</visible>' % SHOWS(key))
    for n, glyph in enumerate(('power.png', 'gear.png', 'bell.png')):
        x = SHOT_W - 32 - 38 - n * 46
        out += p.surface(x, 12, 38, 38, CORNER % 19, 'FF1C1C1E') + p.icon(x + 5, 17, 28, glyph, p.WHITE)
    return out


def _poster_page(key):
    """Home, Movies or TV: the big picture, Continue Watching and a row of posters, as the person saw them last."""
    hero_x, hero_y, hero_w, hero_h = 320, 62, SHOT_W - 320 - 4, 262
    out = p.image(hero_x, hero_y, hero_w, hero_h, '$INFO[Window.Property(st.%s.art)]' % key, aspect='>scale', background=True)
    out += p.image(hero_x, hero_y, 290, hero_h, 'special://skin/extras/windows/hero_left.png') + p.image(hero_x, hero_y + hero_h - 100, hero_w, 100, p.MEDIA + 'hero_fade.png')
    none = '<visible>String.IsEmpty(Window.Property(st.%s.art))</visible>' % key
    out += p.surface(hero_x, hero_y + 10, hero_w - 30, hero_h - 30, CORNER % 20, 'FF1C1C1E', 20, none)
    out += p.label(32, 96, 560, 54, '[B]$INFO[Window.Property(st.%s.title)][/B]' % key, 'wd_heading', p.WHITE, 'left', PLAIN)
    out += p.surface(32, 250, 136, 42, CORNER % 21, p.WHITE, 21) + p.label(32, 250, 136, 42, '[B]Play[/B]' if key != 'tv' else '[B]Open[/B]', 'wd_s_chip', INK, 'center', PLAIN)
    out += p.surface(180, 250, 136, 42, CORNER % 21, 'FF2C2C2E', 21) + p.label(180, 250, 136, 42, '[B]Info[/B]', 'wd_s_chip', p.WHITE, 'center', PLAIN)
    gap, room = 14, SHOT_W - 64
    w = (room - (CARDS - 1) * gap) // CARDS
    out += p.label(32, 330, 400, 30, '[B]Continue Watching[/B]', 'wd_s_chip', p.WHITE, 'left', PLAIN)
    out += ''.join(_art('st.%s.w%d' % (key, n), 32 + n * (w + gap), 364, w, w * 9 // 16, 'thumb_mask.png') for n in range(CARDS))
    w = (room - (POSTERS - 1) * gap) // POSTERS
    return when(SHOWS(key), out + ''.join(_art('st.%s.p%d' % (key, n), 32 + n * (w + gap), 502, w, w * 3 // 2, 'poster_mask.png') for n in range(POSTERS)), w=SHOT_W, h=SHOT_H)


def _shape_page(key):
    """Sports, Live and Library: the page's own arrangement in grey."""
    room, gap = SHOT_W - 64, 14
    def row(y, count, h):
        w = (room - (count - 1) * gap) // count
        return ''.join(_grey(32 + n * (w + gap), y, w, h) for n in range(count))
    shapes = {'sports': row(84, 2, 196) + row(300, 4, 120) + row(440, 4, 120) + row(580, 4, 120),
              'live': row(84, 1, 236) + ''.join(row(340 + n * 74, 1, 60) for n in range(5)),
              'library': row(84, 7, 205) + row(305, 7, 205) + row(526, 7, 180)}
    return when(SHOWS(key), shapes[key], w=SHOT_W, h=SHOT_H)


def page():
    shot = p.surface(0, 0, SHOT_W, SHOT_H, CORNER % 30, '33FFFFFF', 30) + p.surface(2, 2, SHOT_W - 4, SHOT_H - 4, CORNER % 28, INK, 28)
    shot += _bar() + ''.join(_poster_page(key) for key in PICTURED) + ''.join(_shape_page(key) for key in ('sports', 'live', 'library'))
    body = p.image(0, 0, W, H, p.MEDIA + 'white.png', p.BG)
    focus = '<visible>Control.HasFocus(%d)</visible>' % BACK
    body += p.surface(X0 - 22, 44, 76, 76, 'pill_76.png', p.WHITE, 38, focus) + p.surface(X0 - 16, 50, 64, 64, 'pill_64.png', 'FF3A3A3C', 32, focus)
    body += ('<control type="button" id="%d"><left>%d</left><top>30</top><width>100</width><height>100</height><label></label><texturefocus /><texturenofocus />'
             '<onup>%d</onup><ondown>%d</ondown><onleft>%d</onleft><onright>%d</onright></control>' % (BACK, X0 - 34, BACK, LIST, BACK, LIST))
    body += p.label(X0 - 22, 41, 76, 76, '[B]\u2039[/B]', 'wd_title', p.WHITE, 'center', PLAIN)
    body += p.label(X0 + 56, 40, 620, 84, '[B]Start page[/B]', 'wd_title', p.WHITE, 'left', PLAIN)
    body += p.label(X0, 130, 660, 44, 'What opens when you start the app.', 'wd_v12_tip', '99FFFFFF', 'left', PLAIN)
    width = ROW_W + 2 * OVER
    body += ('<control type="list" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><orientation>vertical</orientation><itemgap>0</itemgap><scrolltime>0</scrolltime>'
             '<onup>%d</onup><ondown>%d</ondown><onleft>%d</onleft><onright>%d</onright>'
             '<itemlayout width="%d" height="%d">%s</itemlayout><focusedlayout width="%d" height="%d">%s</focusedlayout></control>'
             % (LIST, X0 - OVER, LIST_Y, width, 7 * ITEM, BACK, RESET, LIST, LIST, width, ITEM, _item(False), width, ITEM, _item(True)))
    hot, cold = '<visible>Control.HasFocus(%d)</visible>' % RESET, '<visible>!Control.HasFocus(%d)</visible>' % RESET
    text = '[B]Reset to defaults[/B]'
    body += ('<control type="group" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>62</height>' % (RESET_GROUP, X0, LIST_Y + 7 * ITEM + 6, ROW_W) +
             p.surface(100, 0, ROW_W - 200, 58, 'pill_58.png', p.WHITE, 29, hot) + p.label(0, 0, ROW_W, 58, text, 'wd_v12_tip', INK, 'center', PLAIN + hot) + p.label(0, 0, ROW_W, 58, text, 'wd_v12_tip', p.GREY, 'center', PLAIN + cold) +
             '<control type="button" id="%d"><left>0</left><top>0</top><width>%d</width><height>62</height><label></label><texturefocus /><texturenofocus />'
             '<onup>%d</onup><ondown>%d</ondown><onleft>%d</onleft><onright>%d</onright></control></control>' % (RESET, ROW_W, LIST, RESET, RESET, RESET))
    body += '<control type="group"><left>%d</left><top>%d</top><width>%d</width><height>%d</height>%s</control>' % (SHOT_X, SHOT_Y, SHOT_W, SHOT_H, shot)
    body += p.label(SHOT_X, SHOT_Y + SHOT_H + 24, SHOT_W, 48, '$INFO[Window.Property(st.opens)]', 'wd_v12_body', SOFT, 'center', PLAIN)
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- %s, Start page (board v1.7/custom-08) -->\n<window type="dialog"><defaultcontrol always="true">%d</defaultcontrol>'
            '<animation effect="fade" start="0" end="100" time="160">WindowOpen</animation><animation effect="fade" start="100" end="0" time="120">WindowClose</animation>'
            '<controls>%s</controls></window>\n' % (p.MARKER, BACK, body))      # the list is empty until the script fills it: Kodi cannot focus it at the start


def install(skin):
    for radius in sorted({int(r) for r in re.findall(r'sp_r(\d+)\.png', page())}):
        picture = Path(skin) / 'extras/portrait' / (CORNER % radius)
        picture.parent.mkdir(parents=True, exist_ok=True)
        picture.write_bytes(p.rounded(2 * radius, 2 * radius, radius))
    target, text = Path(skin) / '1080i' / NAME, page()
    if target.is_file() and target.read_text(encoding='utf-8') == text:
        return []
    target.write_text(text, encoding='utf-8')
    return [NAME]
