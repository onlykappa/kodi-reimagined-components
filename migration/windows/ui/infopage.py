"""Windows-only: Settings, Customisation, Info page (Version 1.7, approved board custom-09-info-page): what a movie or show page lists under its title, and in which
order, with an example page beside it that changes at every press. The script is info_page.py (RunScript(service.kodi.windows.bootstrap,info_page)).

Window properties it writes: ip.<n>.key (which part stands at place n), ip.<n>.name, ip.<n>.on, ip.tab (movie or show). A part that is off is not in the example.
Ids: Back 9900, rows 9920 + n, their arrows 9930 + n (up) and 9940 + n (down), Reset 9950, the two pages of the example 9951 and 9952.
"""
from pathlib import Path
import sys
sys.path.append(str(Path(__file__).resolve().parents[3] / 'scripts'))
import shared_files

sys.path.insert(0, str(shared_files.LIB))
import portrait as p
import focusring
import moviepage as m
from reimagined_wordsui import X, maybe

NAME = 'IOSWinInfoPage.xml'
BACK, ROW, UP, DOWN, RESET, MOVIE, SHOW = 9900, 9920, 9930, 9940, 9950, 9951, 9952
PLACES = range(len(m.KEYS))
LEFT, WIDTH, ROWS_TOP, STEP, HIGH = 60, 690, 340, 113, 102
EX_X, EX_Y, EX_W = 810, 133, 1050
FONTS = [('dt_ex', 'Inter-Regular.ttf', 13), ('dt_ex_bold', 'Inter-Bold.ttf', 15), ('dt_ex_title', 'Inter-Bold.ttf', 40), ('dt_page', 'Inter-Bold.ttf', 62), ('dt_row', 'Inter-Bold.ttf', 34)]
INK, GREY = 'FF3A3A3C', '99FFFFFF'


def prop(name):
    return 'Window.Property(ip.%s)' % name


def near(n):
    """The row is chosen: the keys are on it or on one of its arrows."""
    return '[%s]' % ' | '.join('Control.HasFocus(%d)' % (base + n) for base in (ROW, UP, DOWN))


def row(n):
    x, y, mine = LEFT, ROWS_TOP + n * STEP, near(n)
    last = PLACES[-1]
    on = '!String.IsEmpty(%s)' % prop('%d.on' % n)
    ways = lambda base: ('<onup>%d</onup><ondown>%d</ondown>' % (ROW + n - 1 if n else BACK, ROW + n + 1 if n < last else RESET))
    sx = WIDTH - 32 - 96
    face = (p.surface(0, 0, WIDTH, HIGH, 'round_s.png', p.SURFACE, 26, '<visible>!%s</visible>' % mine) + p.surface(-10, -2, WIDTH + 20, HIGH + 4, 'round_s.png', p.WHITE, 26, '<visible>%s</visible>' % mine))
    for when, colour, shift in (('!' + mine, p.WHITE, 36), (mine, 'FF000000', 26)):
        face += p.label(shift, 0, 360, HIGH, '$INFO[%s]' % prop('%d.name' % n), 'dt_row', colour, 'left', '<scroll>false</scroll><visible>%s</visible>' % when)
    face += (p.surface(sx, 23, 96, 56, 'pill_56.png', p.GREEN, 28, '<visible>%s</visible>' % on) + p.surface(sx, 23, 96, 56, 'pill_56.png', 'FF48484A', 28, '<visible>!%s</visible>' % on) +
             p.surface(sx + 44, 27, 48, 48, 'pill_48.png', p.WHITE, 24, '<visible>%s</visible>' % on) + p.surface(sx + 4, 27, 48, 48, 'pill_48.png', p.WHITE, 24, '<visible>!%s</visible>' % on))
    face += ('<control type="button" id="%d"><left>-10</left><top>0</top><width>%d</width><height>%d</height><label></label><texturefocus /><texturenofocus />%s<onleft>%d</onleft><onright>%d</onright></control>'
             % (ROW + n, WIDTH + 20, HIGH, ways(ROW), BACK, UP + n))
    face += focusring.image(-10, -2, WIDTH + 20, HIGH + 4, 26, ROW + n, True)
    for base, px, glyph, before, after, end in ((UP, sx - 24 - 68 - 22 - 68, 'chevron-up.png', ROW, DOWN, n == 0), (DOWN, sx - 24 - 68, 'chevron-down.png', UP, 0, n == last)):
        arrow = ('<control type="button" id="%d"><left>0</left><top>0</top><width>68</width><height>68</height><label></label><texturefocus colordiffuse="FFD1D1D6">%savatar_s.png</texturefocus>'
                 '<texturenofocus colordiffuse="FFE5E5EA">%savatar_s.png</texturenofocus>%s<onleft>%d</onleft><onright>%d</onright></control>'
                 % (base + n, p.MEDIA, p.MEDIA, ways(base), before + n, after + n if after else MOVIE) +
                 p.icon(-1, -1, 70, glyph, '40000000' if end else 'FF000000') + p.image(-5, -5, 78, 78, p.MEDIA + 'dt_round.png', 'FF000000', '<visible>Control.HasFocus(%d)</visible>' % (base + n)))
        face += '<control type="group"><left>%d</left><top>17</top><width>68</width><height>68</height><visible>%s | Control.HasFocus(%d)</visible>%s</control>' % (px, mine, ROW + n, arrow)
    return '<control type="group"><left>%d</left><top>%d</top><width>%d</width><height>%d</height>%s</control>' % (x, y, WIDTH, HIGH, face)


def left():
    text = '<control type="group"><left>%d</left><top>180</top>' % LEFT
    out = (text + p.label(64, 0, 620, 84, maybe('Info page'), 'dt_page', p.WHITE) + p.icon(-13, 3, 80, 'chevron-left.png', p.WHITE) +
           '<control type="button" id="%d"><left>-8</left><top>8</top><width>68</width><height>68</height><label></label><texturefocus /><texturenofocus /><ondown>%d</ondown><onright>%d</onright></control>' % (BACK, ROW, MOVIE) +
           focusring.image(-8, 8, 68, 68, 34, BACK, True) + p.label(6, 92, WIDTH, 40, maybe('What a movie or show page lists, top to bottom.'), 'dt_meta', GREY, 'left', '<scroll>false</scroll>') + '</control>')
    out += ''.join(row(n) for n in PLACES)
    y = ROWS_TOP + len(PLACES) * STEP
    out += p.label(LEFT, y + 6, WIDTH, 40, maybe('Episodes always show.'), 'dt_plot', GREY, 'center')
    out += ('<control type="group"><left>%d</left><top>%d</top><width>400</width><height>64</height>' % (LEFT + (WIDTH - 400) // 2, y + 62) +
            '<control type="button" id="%d"><left>0</left><top>0</top><width>400</width><height>64</height><font>dt_plot</font><align>center</align><aligny>center</aligny><label>%s</label>'
            '<textcolor>%s</textcolor><focusedcolor>FFFFFFFF</focusedcolor><texturefocus /><texturenofocus /><onup>%d</onup><onright>%d</onright><onleft>%d</onleft></control>'
            % (RESET, maybe('Reset to defaults'), 'B3FFFFFF', ROW + PLACES[-1], MOVIE, BACK) + focusring.image(0, 0, 400, 64, 32, RESET, True) + '</control>')
    return out


def tabs():
    x, out = 1118, ''
    out += p.surface(x, 48, 436, 68, 'pill_68.png', p.SURFACE, 34)
    for n, (ident, text, key) in enumerate(((MOVIE, maybe('Movie page'), 'movie'), (SHOW, maybe('Show page'), 'show'))):
        on = 'String.IsEqual(%s,%s)' % (prop('tab'), key)
        left_ = x + 8 + n * 212
        out += ('<control type="group"><left>%d</left><top>56</top>' % left_ + p.surface(0, 0, 208, 52, 'pill_52.png', p.WHITE, 26, '<visible>%s</visible>' % on) +
                p.label(0, 0, 208, 52, text, 'dt_pill', 'FF000000', 'center', '<scroll>false</scroll><visible>%s</visible>' % on) + p.label(0, 0, 208, 52, text, 'dt_pill', GREY, 'center', '<scroll>false</scroll><visible>!%s</visible>' % on) +
                '<control type="button" id="%d"><left>0</left><top>0</top><width>208</width><height>52</height><label></label><texturefocus /><texturenofocus /><onleft>%d</onleft><onright>%d</onright><ondown>%d</ondown></control>'
                % (ident, MOVIE if n else ROW, SHOW, ROW) + focusring.image(0, 0, 208, 52, 26, ident, True) + '</control>')
    return out


# ---- the example page: the new movie and show page, drawn small. Nothing in it is a real title.
def block(x, y, w, h, colour=INK, radius=10, extra=''):
    return p.surface(x, y, w, h, 'dt_ex.png', colour, radius, extra)


def button(x, y, w, text, primary=False, h=40, glyph=''):
    out = p.surface(x, y, w, h, 'pill_40.png', p.WHITE if primary else '2EFFFFFF', 20) if h == 40 else p.surface(x, y, w, h, 'pill_36.png', '2EFFFFFF', 18)
    return out + p.label(x + 6, y, w - 12, h, ('\u25b6  ' if glyph else '') + text, 'dt_ex_bold', 'FF000000' if primary else p.WHITE, 'center', '<scroll>false</scroll>')


WHO = {'cast': [maybe('Actor')] * 7, 'crew': [maybe('Director'), maybe('Writer'), maybe('Producer'), X('Music')], 'similar': [maybe('Movie')] * 7, 'videos': [maybe('Trailer'), maybe('Teaser'), maybe('Clip')]}
PART_H = 156


def part(key, heading, x, step, w, seen):
    """A heading and its cards."""
    out = p.label(x, 0, 500, 24, heading, 'dt_ex_bold', p.WHITE)
    wide = key == 'videos'
    for n, text in enumerate(WHO[key][:3 if wide else seen]):
        cw, cx = (2 * step - (step - w), x + n * 2 * step) if wide else (w, x + n * step)
        out += block(cx, 28, cw, 98) + (p.icon(cx + cw // 2 - 13, 64, 26, p.MEDIA + 'play.png', p.WHITE) if wide else '') + p.label(cx - 8, 128, cw + 16, 18, text, 'dt_ex', p.WHITE, 'center', '<scroll>false</scroll>')
    return out


def parts(x, step, w, seen):
    """Every part at every place; only the one that stands there, and is on, takes up room."""
    out = ''
    for n in PLACES:
        for key in m.KEYS:
            heading = maybe(next(r[1] for r in p.INFO_ROWS if r[0] == key))
            out += ('<control type="group"><height>%d</height><visible>String.IsEqual(%s,%s) + !String.IsEmpty(%s)</visible>%s</control>' % (PART_H, prop('%d.key' % n), key, prop('%d.on' % n), part(key, heading, x, step, w, seen)))
    return out


def poster(x, y, w, h, text):
    return (p.image(x, y, w, h, p.MEDIA + 'dt_ex_poster.png', p.WHITE) +
            '<control type="textbox"><left>%d</left><top>%d</top><width>%d</width><height>80</height><font>dt_half</font><align>center</align><aligny>center</aligny><textcolor>FFFFFFFF</textcolor><label>%s</label></control>'
            % (x + 36, y + h // 2 - 40, w - 72, text))      # narrow: two words stand on two lines


def rated(text):
    return '[B][COLOR %s]\u2605 0.0[/COLOR][/B]   %s' % (p.GREEN, text)


def example():
    small_back = p.surface(24, 20, 40, 40, 'pill_40.png', '33FFFFFF', 20) + p.icon(35, 31, 18, 'chevron-left.png', p.WHITE)
    story = maybe('The story shows here, so you can see where it sits on the page.')
    film, serial = maybe('Example Film'), maybe('Example Show')
    dot = ' \u00b7 '
    x, t, w = 166, 395, 330
    movie = (poster(x, 24, 186, 278, film) + p.label(t, 22, 600, 54, film, 'dt_ex_title', p.WHITE) + p.label(t, 78, 600, 22, rated(dot.join((maybe('Year'), maybe('Length'), maybe('Genre')))), 'dt_ex', GREY) +
             p.label(t, 106, 620, 22, story, 'dt_ex', p.WHITE) + button(t + 80, 138, w, X('Play'), True, glyph='play') + button(t + 80, 186, w, X('Download')) +
             button(t + 80, 234, 161, X('Watched'), h=36) + button(t + 80 + 169, 234, 161, maybe('Favourite'), h=36))
    movie_list = ('<control type="grouplist"><left>0</left><top>310</top><width>%d</width><bottom>0</bottom><orientation>vertical</orientation><itemgap>0</itemgap><usecontrolcoords>true</usecontrolcoords>%s</control>'
                  % (EX_W, parts(x, 106, 88, 7)))
    sx, sw = 58, 266
    side = (poster(sx + 50, 34, 166, 248, serial) + p.label(sx - 30, 290, sw + 60, 40, serial, 'dt_button', p.WHITE, 'center') + p.label(sx, 330, sw, 22, rated(maybe('Year') + dot + maybe('2 seasons')), 'dt_ex', GREY, 'center') +
            button(sx, 360, sw, X('Play') + ' S1 E1', True, glyph='play') + button(sx, 408, sw, X('Download')) + button(sx, 456, 129, maybe('Favourite'), h=36) + button(sx + 137, 456, 129, maybe('Upcoming'), h=36) +
            block(sx, 500, sw, 36, m.BLUE_LINE) + p.label(sx + 8, 500, sw - 16, 36, maybe('Next: Season 2 \u00b7 Episode 1') + '  \u203a', 'dt_ex_bold', m.BLUE_TEXT, 'center', '<scroll>false</scroll>'))
    rx, rw = 360, 655
    row_ = lambda n, y, h: (block(rx, y, rw, h, p.WHITE if n == 1 else '1AFFFFFF', 14 if n != 1 else 14) + block(rx + 10, y + (h - 56) // 2, 112, 56) +
                            p.label(rx + 138, y + h // 2 - 24, 400, 24, X('Episode') + ' %d' % n, 'dt_ex_bold', 'FF000000' if n == 1 else p.WHITE) +
                            p.label(rx + 138, y + h // 2 + 2, 400, 20, maybe('What happens in it shows here.'), 'dt_ex', '99000000' if n == 1 else GREY))
    season = lambda n, px: p.surface(px, 0, 96, 30, 'pill_30.png', p.WHITE if n == 1 else '2EFFFFFF', 15) + p.label(px, 0, 96, 30, X('Season') + ' %d' % n, 'dt_ex', 'FF000000' if n == 1 else p.WHITE, 'center')
    episodes = '<control type="group"><height>276</height>%s%s%s%s%s</control>' % (season(1, rx), season(2, rx + 104), row_(1, 38, 78), row_(2, 124, 68), row_(3, 200, 68))
    show_list = ('<control type="grouplist"><left>0</left><top>26</top><width>%d</width><bottom>0</bottom><orientation>vertical</orientation><itemgap>0</itemgap><usecontrolcoords>true</usecontrolcoords>%s%s</control>'
                 % (EX_W, episodes, parts(rx, 94, 86, 7)))
    page = lambda key, xml: '<control type="group"><left>0</left><top>0</top><width>%d</width><bottom>0</bottom><visible>String.IsEqual(%s,%s)</visible>%s</control>' % (EX_W, prop('tab'), key, xml)
    return ('<control type="group"><left>%d</left><top>%d</top><width>%d</width><bottom>46</bottom>' % (EX_X, EX_Y, EX_W) +
            '<control type="image"><left>0</left><top>0</top><width>%d</width><height>560</height><texture>%sdt_ex_page.png</texture></control>' % (EX_W, p.MEDIA) + small_back +
            page('movie', movie + movie_list) + page('show', side + show_list) +
            '<control type="image"><left>0</left><width>%d</width><height>120</height><bottom>0</bottom><texture colordiffuse="FF000000">%sfade_up.png</texture></control></control>' % (EX_W, p.MEDIA))


def xml():
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- Info page settings (board custom-09) -->\n<window type="dialog"><defaultcontrol always="true">%d</defaultcontrol>'
            '<animation effect="fade" start="0" end="100" time="180">WindowOpen</animation><controls>' % ROW +
            '<control type="image"><left>0</left><top>0</top><width>1920</width><bottom>0</bottom><texture colordiffuse="%s">%swhite.png</texture></control>' % (p.BG, p.MEDIA) +
            left() + tabs() + example() + '</controls></window>\n')


def pictures():
    def page(x, y, w=263, h=140):
        """The example's own ground: round corners, soft grey from above, gone at its foot."""
        edge = p.coverage(x, y, w, h * 2, 9) if hasattr(p, 'coverage') else 1
        dx, dy = (x + .5 - .7 * w) / (1.2 * w), (y + .5) / h
        shade = int(84 * (1 - min((dx * dx + dy * dy) ** .5 / .9, 1)))
        return (shade, shade, shade, int(255 * edge))

    def sheet(x, y, w=186, h=278):
        light = int(142 - 62 * (.35 * x / w + .65 * y / h))
        return (light, light, light + 3, int(255 * p.coverage(x, y, w, h, 14)))
    return {'dt_ex.png': p.rounded(40, 40, 10), 'dt_ex_page.png': p.png(263, 140, page), 'dt_ex_poster.png': p.png(186, 278, sheet)}


def install(skin):
    import column
    skin = Path(skin)
    media = skin / 'extras' / 'portrait'
    media.mkdir(parents=True, exist_ok=True)
    for name, data in dict(m.pictures(), **pictures()).items():
        (media / name).write_bytes(data)
    m.install_fonts(skin)
    font = skin / '1080i' / 'Font.xml'
    missing = [(n, f, str(s)) for n, f, s in FONTS if '<name>%s</name>' % n not in font.read_text(encoding='utf-8')]
    if missing:
        column.add_fonts(font, missing)
    (skin / '1080i' / NAME).write_text(xml(), encoding='utf-8')
    return [NAME]
