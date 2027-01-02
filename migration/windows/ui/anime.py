"""Windows-only: the anime page (Kodi Reimagined 1.7, board anime-01, approved by Sir 2027-01-01 "yeah thats awesome!!").

Home's own parts at Home's own sizes: the big picture, the card and poster rows, their arrows and rings. Two windows with the same page:
    IOSAnime.xml      a tab of its own, heading "Anime"
    IOSAnimeTV.xml    inside TV, heading "TV", with the small Shows / Anime switch over the title
start/anime.py (bootstrap) opens one of them and fills it. Window properties: state (load, ok, none), hero.title / line / plot / fanart. The rows are lists
of the script's own items, so the page comes up whole instead of row by row; ids below.

The menu (home.TABS) is not changed here: with an 'anime' tab in it top_nav marks it, without one no tab is marked on the first window."""
from pathlib import Path
import importlib.util
import re
import sys
import xml.etree.ElementTree as ET
sys.path.append(str(Path(__file__).resolve().parents[3] / 'scripts'))
import shared_files

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(shared_files.LIB))
sys.path.insert(0, str(HERE))
import portrait as p
from reimagined_wordsui import maybe as X            # the new words come with scripts/words-1.7-anime.json; until then the English stands there
import focusring
import loadingcard
import wheel

OWN, INSIDE = 'IOSAnime.xml', 'IOSAnimeTV.xml'
COLUMN, BAR, PLAY, INFO, AGAIN = 9000, 9900, 4001, 4002, 4010
SHOWS, ANIME = 4020, 4021                       # the switch; the same pair +10 while nothing is listed yet
WATCHING, NEW, POPULAR, SEASON, KINDS = 5001, 5002, 5003, 5004, 5005
ROWS = ((WATCHING, 'Continue Watching', True), (NEW, 'New episodes', True), (POPULAR, 'Popular', False), (SEASON, 'This season', False))
TOP, M = 120, 72
KIND_W, KIND_H, KIND_STEP, KIND_RING = 276, 155, 300, 6      # six beside each other fill the 1776 between the margins
IS = lambda state: 'String.IsEqual(Window().Property(state),%s)' % state
HERO = lambda key: '$INFO[Window().Property(hero.%s)]' % key


def _load(name):
    spec = importlib.util.spec_from_file_location('windows_anime_' + name, HERE / (name + '.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


home = _load('home')


def star(size=90, line=4.0):
    """The board's four-pointed star, drawn as a line."""
    points = [(12, 3), (14.4, 9.6), (21, 12), (14.4, 14.4), (12, 21), (9.6, 14.4), (3, 12), (9.6, 9.6)]
    points = [(x * size / 24.0, y * size / 24.0) for x, y in points]

    def away(x, y, a, b):
        dx, dy = b[0] - a[0], b[1] - a[1]
        t = max(0, min(1, ((x - a[0]) * dx + (y - a[1]) * dy) / (dx * dx + dy * dy)))
        return ((x - a[0] - t * dx) ** 2 + (y - a[1] - t * dy) ** 2) ** .5

    def dot(x, y):
        near = min(away(x + .5, y + .5, a, b) for a, b in zip(points, points[1:] + points[:1]))
        return (255, 255, 255, int(255 * max(0, min(1, line / 2 - near + .5))))
    return p.png(size, size, dot)


def switch(ident, x, y, up, down):
    """Shows / Anime: Anime is the page this is, Shows goes back to the TV page (the script does it)."""
    out = p.surface(x, y, 314, 66, 'pill_72.png', 'E81C1C1E', 33) + p.surface(x + 157, y + 5, 152, 56, 'pill_56.png', 'FF48484A', 28)
    for index, (name, colour) in enumerate((('Shows', p.GREY), ('Anime', p.WHITE))):
        left, number = x + 5 + 152 * index, ident + index
        out += ('<control type="button" id="%d"><left>%d</left><top>%d</top><width>152</width><height>56</height><label></label><texturefocus /><texturenofocus />'
                '<onclick>noop</onclick>%s%s<onleft>%d</onleft><onright>%d</onright></control>' % (number, left, y + 5, up, down, ident, ident + 1))
        out += p.label(left, y + 5, 152, 56, '[B]%s[/B]' % X(name), 'wd_button', colour, 'center', '<scroll>false</scroll>') + focusring.image(left, y + 5, 152, 56, 28, number)
    return out


def filled(xml):
    """A list the script fills: without the source Home's lists have."""
    return re.sub(r'<content target="[^"]*"></content>', '', xml)


def new_card(focused=False, ident=None):
    """A card with the blue NEW on what came out today."""
    x, y = home.LOOK[True][4] + 12, home.ROW_PIC + 12
    shown = '<visible>!String.IsEmpty(ListItem.Property(new))</visible>'
    return (home.card(focused, ident) + p.image(x, y, 70, 34, p.MEDIA + 'anime_new.png', p.ACCENT, shown) +
            p.label(x, y, 70, 34, X('NEW'), 'wd_s_chip', p.WHITE, 'center', '<scroll>false</scroll>' + shown))


def poster_card(focused, ident):
    """Home's poster on a grey card of its size, for a row or a picture that has not come yet."""
    w, h, _, _, x, _ = home.LOOK[False]
    return p.image(x, home.ROW_PIC, w, h, p.MEDIA + 'white.png', p.SURFACE, diffuse=p.MEDIA + 'poster_mask.png') + home.row_item(ident, False)(focused)


def kind_tile(focused, ident):
    x, y = KIND_RING, KIND_RING
    out = p.image(x, y, KIND_W, KIND_H, p.MEDIA + 'white.png', p.SURFACE, diffuse=p.MEDIA + 'thumb_mask.png')
    out += p.image(x, y, KIND_W, KIND_H, '$INFO[ListItem.Art(landscape)]', aspect='>scale', diffuse=p.MEDIA + 'thumb_mask.png', background=True)
    out += p.image(x, y, KIND_W, KIND_H, p.MEDIA + 'anime_shade.png', diffuse=p.MEDIA + 'thumb_mask.png')
    out += p.label(x + 16, y + KIND_H - 48, KIND_W - 32, 40, '[B]$INFO[ListItem.Label][/B]', 'wd_button', p.WHITE, 'left')
    if focused:
        out += p.image(0, 0, KIND_W + 12, KIND_H + 12, p.MEDIA + 'anime_kind_ring.png', p.WHITE, '<visible>Control.HasFocus(%d)</visible>' % ident)
    return out


def to(tag, idents, end):
    """Up or Down to the nearest row that has something in it."""
    return ''.join('<%s condition="%s">%d</%s>' % (tag, home.seen(i), i, tag) for i in idents) + '<%s>%d</%s>' % (tag, end, tag)


def named_row(ident, title):
    """The row's name. The third row holds this week's most watched on Simkl, whose rule is that its name says so, or TMDb's popular ones until those are there."""
    if ident != POPULAR:
        return home.label(M, 0, 1200, 52, X(title), 'wd_heading')
    return ''.join('<control type="group"><visible>%sString.IsEmpty(Window.Property(trending))</visible>%s</control>' % (sign, home.label(M, 0, 1200, 52, X(name), 'wd_heading'))
                   for sign, name in (('!', 'Trending on Simkl'), ('', title)))


def rows():
    out, idents = '', [row[0] for row in ROWS] + [KINDS]
    for place, (ident, title, wide) in enumerate(ROWS):
        w, h, step, count, pad, room = home.LOOK[wide]
        up, down = to('onup', idents[:place][::-1], PLAY), to('ondown', idents[place + 1:], ident)
        item = (lambda focused, i=ident: new_card(focused, i)) if ident == NEW else home.row_item(ident, wide) if wide else (lambda focused, i=ident: poster_card(focused, i))
        named = ident == WATCHING
        height = 280 if wide else room - home.ROW_LIST
        out += ('<control type="group"><left>0</left><top>0</top><width>1920</width><height>%d</height><visible allowhiddenfocus="true">%s</visible>' % (room, home.seen(ident)) +
                named_row(ident, title) +
                filled(home.content(ident, home.ROW_LEFT - pad, home.ROW_LIST, step * count, height, '', step, height, item, up, (home.name_keys(ident) if named else '') + down)) +
                home.arrows(ident) + (home.name_buttons(ident, up, down) if named else '') + '</control>')
    kinds = lambda focused: kind_tile(focused, KINDS)
    out += ('<control type="group"><left>0</left><top>0</top><width>1920</width><height>%d</height>' % (home.ROW_LIST + KIND_H + 32) + home.label(M, 0, 1200, 52, X('Kinds'), 'wd_heading') +
            filled(home.content(KINDS, M - KIND_RING, home.ROW_LIST + home.ROW_PIC - KIND_RING, 6 * KIND_STEP, KIND_H + 12, '', KIND_STEP, KIND_H + 12, kinds, to('onup', idents[:-1][::-1], PLAY), KINDS)) + '</control>')
    return out


def hero(inside, tab):
    """The big picture of Home. Inside TV the switch stands over the title, and the rest moves down by its height."""
    y = 62 if inside else 0
    up = '<onup>%d</onup>' % (ANIME if inside else tab) if inside else home.keyup(tab, PLAY)
    down = to('ondown', [row[0] for row in ROWS], KINDS)
    art = p.image(home.HERO_X, 0, 1920 - home.HERO_X, home.HERO_H, HERO('fanart'), aspect='>scale', background=True)
    art += p.image(home.HERO_X, 0, 510, home.HERO_H, 'special://skin/extras/windows/hero_left.png')
    art += p.image(1652, 0, 268, home.HERO_H, 'special://skin/extras/windows/hero_right.png')
    art += p.image(0, home.HERO_H - 180, 1920, 180, p.MEDIA + 'hero_fade.png')
    top = switch(SHOWS, M, 8, home.keyup(tab, ANIME), '<ondown>%d</ondown>' % PLAY) if inside else ''
    title, line, plot, buttons = (72, 158, 206, 330) if inside else (50, 144, 204, 320)
    return ('<control type="group"><left>0</left><top>0</top><width>1920</width><height>%d</height>' % home.HERO_H + art + top +
            home.label(M, title, 1500, 90, HERO('title'), 'wd_title') + home.label(M, line, 1000, 42, HERO('line'), color=p.GREY) +
            p.textbox(M, plot, 700, 100, HERO('plot'), 'wd_body', p.GREY) +
            home.button(PLAY, M, buttons, 240, X('Play'), 'noop', True, up + '<onright>%d</onright>' % INFO + down, glyph=p.MEDIA + 'play.png') +
            home.button(INFO, 330, buttons, 240, X('Info'), 'noop', extra=up + '<onleft>%d</onleft>' % PLAY + down, glyph='circle-info.png') +
            focusring.image(M, buttons, 240, 72, 36, PLAY, True) + focusring.image(330, buttons, 240, 72, 36, INFO, True) + '</control>')


def waiting(inside):
    """Grey blocks where the page will be, and the ring with "Loading anime…" over them."""
    y = TOP + (66 if inside else 20)
    block = lambda x, top, w, h: p.surface(x, top, w, h, 'round_s.png', p.SURFACE, 12)
    out = block(M, y + 30, 620, 60) + block(M, y + 112, 420, 26) + block(M, y + 160, 680, 70) + block(M, y + 258, 240, 72) + block(M + 258, y + 258, 180, 72)
    out += block(M, 590, 260, 34) + ''.join(block(M + 360 * n, 658, 336, 189) for n in range(5))
    out += block(M, 918, 260, 34) + ''.join(block(M + 257 * n, 986, 234, 94) for n in range(7))
    return out + loadingcard.spinner(W_MID - 190, 500, 48, True) + home.label(W_MID - 124, 496, 400, 56, '[B]%s[/B]' % X('Loading anime\u2026'), 'wd_button')


W_MID = 960


def nothing(tab, switched):
    out = p.image(W_MID - 45, 400, 90, 90, p.MEDIA + 'anime_star.png', p.GREY)
    out += p.label(W_MID - 600, 510, 1200, 60, X('No anime found'), 'wd_heading', p.WHITE, 'center') + p.label(W_MID - 600, 568, 1200, 50, X('Check your internet, then try again.'), 'wd_body', p.GREY, 'center')
    up = '<onup>%d</onup>' % (switched or tab)
    return out + home.button(AGAIN, W_MID - 140, 650, 280, X('Try again'), 'noop', True, up) + focusring.image(W_MID - 140, 650, 280, 72, 36, AGAIN, True)


def xml(inside=False, portrait_home=None):
    header = _load('header')
    key = 'tv' if inside else 'anime'
    places = {name: place for place, name, _, _ in home.TABS}
    tab = home.NAV_BASE + places.get(key, places['tv'])
    nav = ET.fromstring('<g>%s</g>' % home.top_nav(key, COLUMN))
    rings = header.rings(portrait_home, COLUMN, home.NAV_BASE + home.TABS[-1][0]) if portrait_home else []
    early = SHOWS + 10
    for node in list(nav.iter('control')) + [ring for group in rings for ring in group.iter('control')]:      # Down from the menu: what the page shows just now
        for down in node.findall('ondown'):
            if down.text == str(COLUMN):
                node.remove(down)
                for state, target in (('none', early + 1 if inside else AGAIN), ('load', early + 1 if inside else None), ('ok', ANIME if inside else PLAY)):
                    if target:
                        ET.SubElement(node, 'ondown', condition=IS(state)).text = str(target)
    body = p.image(0, 0, 1920, 1080, p.MEDIA + 'white.png', p.BG)
    body += '<control type="group"><visible>%s</visible>%s</control>' % (IS('load'), waiting(inside))
    body += '<control type="group"><visible>%s</visible>%s</control>' % (IS('none'), nothing(tab, early + 1 if inside else 0))
    if inside:
        again = '<ondown condition="%s">%d</ondown>' % (IS('none'), AGAIN)
        body += '<control type="group"><visible>!%s</visible>%s</control>' % (IS('ok'), switch(early, M, TOP + 8, '<onup>%d</onup>' % tab, again))
    body += ('<control type="grouplist" id="%d"><left>0</left><top>%d</top><width>1920</width><bottom>0</bottom><orientation>vertical</orientation><itemgap>20</itemgap>'
             '<usecontrolcoords>true</usecontrolcoords><scrolltime tween="cubic" easing="out">220</scrolltime><pagecontrol>%d</pagecontrol><visible>%s</visible>%s%s</control>'
             % (COLUMN, TOP, BAR, IS('ok'), hero(inside, tab), rows()))
    body += home.scrollbar(BAR, 130, None, IS('ok'))
    body += p.image(0, 0, 1920, TOP, p.MEDIA + 'white.png', p.BG) + home.label(M, 25, 300, 70, X('TV') if inside else X('Anime'), 'wd_heading')
    body += ''.join(ET.tostring(node, encoding='unicode') for node in list(nav) + rings)
    # A kind is being asked for; Back ends it. On a dark round plate: it stands over pictures.
    body += ('<control type="group"><visible>!String.IsEmpty(Window.Property(opening))</visible>' + p.image(W_MID - 80, 460, 160, 160, p.MEDIA + 'avatar_s.png', p.SURFACE) +
             loadingcard.spinner(W_MID - 48, 492, 96) + '</control>')
    # The wheel is Up and Down here as on Home, and the same off-screen button brings a lost choice back to the page (wheel.py).
    body += wheel.anchor(tab, [(IS('ok'), COLUMN)])
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<window><defaultcontrol always="true">%d</defaultcontrol><controls>%s</controls></window>' % (wheel.ANCHOR, body))


def install(skin):
    skin = Path(skin)
    shared = skin / 'portrait' / 'Home.xml'
    shared = shared.read_text(encoding='utf-8') if shared.is_file() else None
    for name, inside in ((OWN, False), (INSIDE, True)):
        text = xml(inside, shared)
        ET.fromstring(text.encode('utf-8'))
        (skin / '1080i' / name).write_text(text, encoding='utf-8')
    media = skin / 'extras/portrait'
    (media / 'anime_star.png').write_bytes(star())
    (media / 'anime_shade.png').write_bytes(p.png(8, 64, lambda x, y: (0, 0, 0, int(221 * max(0, (y - 19) / 44.0)))))
    (media / 'anime_new.png').write_bytes(p.png(140, 68, lambda x, y: (255, 255, 255, int(255 * max(0, min(1, 34 - ((max(34 - x, x - 105, 0)) ** 2 + (y - 33.5) ** 2) ** .5))))))
    (media / 'anime_kind_ring.png').write_bytes(p.outline(KIND_W + 12, KIND_H + 12, 20, 4))
    return [OWN, INSIDE]
