"""Windows-only: the movie page of Version 1.7 (approved board detail-01-movie-and-show) and the parts the show page shares with it.

title.py puts this page on Kodi's video information window for the app's own films, seasons and episodes; an outside add-on's item keeps the page it has there.
Controls: Play 8 (Kodi's own: it closes the page and plays), Download 8101, Watched 8102, Favourite 8103, Back 9001. Rows: row_id(place, key) below.

The order of the parts under the title (Info page settings, ui/infopage.py) is kept in four skin strings, one per place. A row is therefore drawn once per place and only
the one whose turn it is shows: Kodi asks nothing for a hidden list.
"""
from pathlib import Path
import sys
sys.path.append(str(Path(__file__).resolve().parents[3] / 'scripts'))
import shared_files

sys.path.insert(0, str(shared_files.LIB))
import portrait as p
import focusring
import lookcolour
from reimagined_wordsui import X, maybe

W, H = 1920, 1080
GLASS, GLASS_ROW = '1CFFFFFF', '0DFFFFFF'      # the board's see-through buttons and rows
SOFT, FAINT = 'B8FFFFFF', '80FFFFFF'           # the line under a title, the role under a name
TEXT = 'D0FFFFFF'
RED, BLUE_TEXT, BLUE_LINE = p.BELL_RED, 'FF6CB6FF', '330A84FF'
# (name, file, size). Written into Font.xml by install_fonts: home.py writes its own list again in a test copy and leaves these alone.
FONTS = [('dt_title', 'Inter-Bold.ttf', 70), ('dt_title_long', 'Inter-Bold.ttf', 50), ('dt_title_most', 'Inter-Bold.ttf', 36), ('dt_meta', 'Inter-Regular.ttf', 28), ('dt_plot', 'Inter-Regular.ttf', 26),
         ('dt_button', 'Inter-Bold.ttf', 26), ('dt_half', 'Inter-Bold.ttf', 22), ('dt_head', 'Inter-Bold.ttf', 30), ('dt_name', 'Inter-Bold.ttf', 18), ('dt_role', 'Inter-Regular.ttf', 16),
         ('dt_show', 'Inter-Bold.ttf', 48), ('dt_show_long', 'Inter-Bold.ttf', 34), ('dt_side_meta', 'Inter-Regular.ttf', 21), ('dt_side_plot', 'Inter-Regular.ttf', 19), ('dt_side_button', 'Inter-Bold.ttf', 23),
         ('dt_side_half', 'Inter-Bold.ttf', 20), ('dt_next', 'Inter-Bold.ttf', 18), ('dt_pill', 'Inter-Bold.ttf', 22), ('dt_episode', 'Inter-Bold.ttf', 28), ('dt_small', 'Inter-Regular.ttf', 20),
         ('dt_story', 'Inter-Regular.ttf', 18), ('dt_big', 'Inter-Bold.ttf', 40)]
LINESPACING = {'dt_plot': '1.33', 'dt_side_plot': '1.31', 'dt_story': '1.27'}      # 42, 30 and 28 px a line, as the board

# ---- the parts and their order
KEYS = ('cast', 'crew', 'similar', 'videos')                       # the board's order, and the one a new install has
PLACE = 'Kodi.InfoPage.Place%d'                                    # skin strings 1..4: the key of the part that stands there; empty = KEYS
OFF = {key: next(r[3] for r in p.INFO_ROWS if r[0] == key) for key in KEYS}      # skin switches: set = the part is off
MOVIE_ROWS = 5201


def at_place(place, key):
    """True when the part `key` stands at `place` (0..3)."""
    string = 'Skin.String(%s)' % (PLACE % (place + 1))
    chosen = 'String.IsEqual(%s,%s)' % (string, key)
    return '[%s | String.IsEmpty(%s)]' % (chosen, string) if KEYS[place] == key else chosen


def row_id(place, key, first=MOVIE_ROWS):
    return first + 10 * place + KEYS.index(key)


COLLECTION = MOVIE_ROWS + 40                                       # a film's collection comes last and has no switch


def row_ids(first=MOVIE_ROWS):
    return [[row_id(place, key, first) for key in KEYS] for place in range(len(KEYS))]


def ready(ident):
    """True when the row `ident` is the one that stands at its place and has something in it (Control.IsVisible would not do: a hidden group round a list does not count there)."""
    place, at = divmod((ident - MOVIE_ROWS) % 100, 10)
    return ('%s + ' % at_place(place, KEYS[at]) if place < len(KEYS) else '') + 'Integer.IsGreater(Container(%d).NumItems,0)' % ident


def way(tag, idents, end=''):
    return ''.join('<%s condition="%s">%d</%s>' % (tag, ready(i), i, tag) for i in idents) + end


# ---- shared parts
def pill(ident, x, y, w, h, text, sign, clicks, font='dt_button', primary=False, extra='', glyph_size=28, glyph_color='', shown=''):
    """A button as the board has it: white or see-through, its glyph and words together in the middle, the app's white ring round it while it is chosen."""
    color = 'FF000000' if primary else p.WHITE
    tex = '<texture%s border="%d" colordiffuse="%s">%spill_%d.png</texture%s>'
    faces = ''.join(tex % (kind, h // 2, 'FFFFFFFF' if primary else GLASS, p.MEDIA, h, kind) for kind in ('focus', 'nofocus'))
    onclick = ''.join('<onclick%s>%s</onclick>' % (' condition="%s"' % p.e(c) if c else '', p.e(a)) for c, a in clicks)
    face = ('<control type="button" id="%d"><left>0</left><top>0</top><width>%d</width><height>%d</height><label></label>%s%s%s</control>' % (ident, w, h, faces, onclick, extra) +
            '<control type="grouplist"><left>20</left><top>0</top><width>%d</width><height>%d</height><orientation>horizontal</orientation><align>center</align><itemgap>14</itemgap>'
            '<usecontrolcoords>true</usecontrolcoords>' % (w - 40, h) +
            p.icon(0, (h - glyph_size) // 2, glyph_size, sign, glyph_color or color) +
            '<control type="label"><width max="%d">auto</width><height>%d</height><font>%s</font><textcolor>%s</textcolor><aligny>center</aligny><label>%s</label><scroll>false</scroll></control></control>'
            % (w - 40 - glyph_size - 14, h, font, color, p.e(text)))
    return ('<control type="group"><left>%d</left><top>%d</top><width>%d</width><height>%d</height>%s' % (x, y, w, h, '<visible>%s</visible>' % p.e(shown) if shown else '') +
            (lookcolour.lit(face) if primary else face) +      # Play wears the chosen colour (board v1.7/look-02)
            focusring.image(0, 0, w, h, h // 2, ident, True) + '</control>')


def back(ident, nav, close=''):
    """The round Back at the board's place."""
    return ('<control type="group"><left>44</left><top>40</top><width>64</width><height>64</height>'
            '<control type="button" id="%d"><left>0</left><top>0</top><width>64</width><height>64</height><label></label>'
            '<texturefocus colordiffuse="%s">%spill_64.png</texturefocus><texturenofocus colordiffuse="%s">%spill_64.png</texturenofocus><onclick>%s</onclick>%s</control>'
            % (ident, '00FFFFFF', p.MEDIA, '00FFFFFF', p.MEDIA, close or 'Back', nav) + back_face(ident) + '</control>')


def back_face(ident):
    """What Back looks like, in a place of 64 x 64."""
    return (p.surface(0, 0, 64, 64, 'pill_64.png', '1FFFFFFF', 32) +
            p.icon(18, 18, 28, 'chevron-left.png', p.WHITE, '<visible>!Control.HasFocus(%d)</visible>' % ident) + p.icon(18, 18, 28, 'chevron-left.png', p.ACCENT, '<visible>Control.HasFocus(%d)</visible>' % ident) +
            focusring.image(0, 0, 64, 64, 32, ident, True))


def arrow(ident, x, y, enabled, many, sign, target, action, size=52):
    """A round arrow beside a row that does not fit: for the mouse and a finger, the keys walk the row itself."""
    nav = ''.join('<%s>%d</%s>' % (way, target, way) for way in ('onup', 'ondown', 'onleft', 'onright'))
    return ('<control type="group"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><visible>%s</visible>' % (x, y, size, size, many) +
            '<animation effect="fade" start="100" end="30" time="0" condition="!%s">Conditional</animation>' % enabled +
            '<control type="button" id="%d"><left>0</left><top>0</top><width>%d</width><height>%d</height><label></label><texturefocus colordiffuse="40FFFFFF">%savatar_s.png</texturefocus>'
            '<texturenofocus colordiffuse="%s">%savatar_s.png</texturenofocus><enable>%s</enable><onclick>SetFocus(%d)</onclick><onclick>Action(%s)</onclick>%s</control>'
            % (ident, size, size, p.MEDIA, GLASS, p.MEDIA, enabled, target, action, nav) + p.icon((size - 22) // 2, (size - 22) // 2, 22, sign, p.WHITE) + '</control>')


# The soft picture behind both pages: page_wash.py makes it (a page never waits for it). `For` names the picture it was made from, so a page never shows another title's.
WASH, WASH_FOR = 'Window(Home).Property(KodiWin.Wash)', 'Window(Home).Property(KodiWin.WashFor)'


def wash(*arts):
    """arts: the pictures it may have been made from, as info names."""
    mine = '[%s]' % ' | '.join('String.IsEqual(%s,%s)' % (WASH_FOR, art) for art in arts)
    return (p.image(0, 0, W, H, p.MEDIA + 'white.png', p.BG) + p.image(0, 0, W, H, p.MEDIA + 'dt_plain.png') +
            p.image(0, 0, W, H, '$INFO[%s]' % WASH, p.WHITE, '<fadetime>250</fadetime><visible>!String.IsEmpty(%s) + %s</visible>'
                    '<animation effect="fade" start="0" end="100" time="250">Visible</animation>' % (WASH, mine), '>stretch', background=True))


def poster(x, y, w, h, art, mask, extra='', fallback=''):
    """The big poster with its shadow; a quiet card with the name while there is none."""
    s = 60
    return (p.image(x - s, y - s + 24, w + 2 * s, h + 2 * s, p.MEDIA + 'dt_shadow.png', 'B0000000', extra, border=96) +
            p.image(x, y, w, h, p.MEDIA + 'white.png', 'FF3A3A3C', extra, diffuse=p.MEDIA + mask) + fallback +
            p.image(x, y, w, h, art, p.WHITE, extra, ' scalediffuse="false">scale', p.MEDIA + mask, background=True))


CARD_W, CARD_H, CARD_TOP = 160, 230, 50      # a person or a poster; the cards' top under their heading
PAD = 12                                     # room for the ring inside a list's item
VIDEO_W = 2 * CARD_W + 25 + 1
ROW_H = CARD_TOP + CARD_H + 10 + 26 + 24 + 40
OPENS = {'videos': lambda ident: __import__('trailer').opens(ident), 'cast': lambda ident: __import__('person').opens(ident, 'cast'), 'crew': lambda ident: __import__('person').opens(ident, 'crew')}
EMPTY_ICON = 'String.IsEmpty(ListItem.Art(poster)) + String.IsEmpty(ListItem.Art(thumb)) + !String.IsEmpty(ListItem.Icon) + !String.StartsWith(ListItem.Icon,Default)'


def card_row(ident, key, heading, source, x, width, gap, shown, nav, height=ROW_H, heading_font='dt_head', ahead='', drawn=''):
    """One part: its heading, then whole cards from x on. The group keeps its place while the row loads (Kodi loads no hidden list).
    ahead: more that makes it keep its place; drawn: when the list itself is drawn."""
    people, video = key in ('cast', 'crew'), key == 'videos'
    w, step = (VIDEO_W if video else CARD_W), (VIDEO_W if video else CARD_W) + gap
    seen = (width + gap) // step
    mask = p.MEDIA + ('dt_video.png' if video else 'dt_card.png')
    item_h = PAD + CARD_H + 10 + 26 + 24
    fill = ' aligny="top" scalediffuse="false">scale' if people else ' scalediffuse="false">scale'

    def item(focused):
        out = p.image(PAD, PAD, w, CARD_H, p.MEDIA + 'white.png', p.SURFACE, diffuse=mask)
        if people:
            out += p.image(PAD, PAD + 35, w, w, p.MEDIA + 'show_person.png', p.WHITE)
        out += p.image(PAD, PAD, w, CARD_H, '$INFO[ListItem.Art(%s)]' % ('thumb' if video else 'poster'), p.WHITE, '', fill, mask, background=True)
        if not video:
            out += p.image(PAD, PAD, w, CARD_H, '$INFO[ListItem.Art(thumb)]', p.WHITE, '<visible>String.IsEmpty(ListItem.Art(poster))</visible>', fill, mask, background=True)
        if people:
            out += p.image(PAD, PAD, w, CARD_H, '$INFO[ListItem.Icon]', p.WHITE, '<visible>%s</visible>' % EMPTY_ICON, fill, mask, background=True)
        if focused:
            out += focusring.image(PAD, PAD, w, CARD_H, 18, ident, True)
        y, wide = PAD + CARD_H + 10, step
        out += p.label(PAD - (wide - w) // 2, y, wide, 26, '$INFO[ListItem.Label]', 'dt_name', p.WHITE, 'center')
        if people:
            out += p.label(PAD - (wide - w) // 2, y + 26, wide, 24, '$INFO[ListItem.Label2]', 'dt_role', FAINT, 'center')
        return out
    there = 'Integer.IsGreater(Container(%d).NumItems,0) + !Container(%d).IsUpdating' % (ident, ident)
    opens = OPENS[key](ident) if key in OPENS else ''
    left, right = ('Container(%d).Has%s' % (ident, side) for side in ('Previous', 'Next'))
    arrows = ''.join(arrow(ident * 10 + n, x + width - 52 - 64 * (1 - n), -4, '[%s + %s]' % (there, way), '%s + [%s | %s]' % (there, left, right), glyph, ident, action)
                     for n, (way, glyph, action) in enumerate(((left, 'chevron-left.png', 'pageup'), (right, 'chevron-right.png', 'pagedown'))))
    # Still on its way: its name and empty cards stand where it will be, so Down that does nothing yet explains itself. Nothing in it moves, so nothing is drawn again for it.
    coming = ('<control type="group"><visible>![%s]</visible>' % there + p.label(x, 0, width, 40, maybe(heading), heading_font, FAINT, 'left') +
              ''.join(p.image(x + n * step, CARD_TOP, w, CARD_H, p.MEDIA + 'white.png', '12FFFFFF', diffuse=mask) for n in range(seen)) + '</control>')
    return ('<control type="group"><visible>[Integer.IsGreater(Container(%d).NumItems,0) | Container(%d).IsUpdating%s] + %s</visible><height>%d</height>' % (ident, ident, ahead, shown, height) + coming +
            p.label(x, 0, width, 40, maybe(heading), heading_font, p.WHITE, 'left', '<visible>%s</visible>' % there) +
            '<control type="list" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><orientation>horizontal</orientation>'
            # A kept page would show the last title's people while this one's load: drawn clear, not hidden (Kodi loads no hidden list).
            '<animation effect="fade" start="100" end="0" time="0" condition="Container(%d).IsUpdating">Conditional</animation>'
            '%s%s<scrolltime tween="cubic" easing="out">300</scrolltime><itemlayout width="%d" height="%d">%s</itemlayout><focusedlayout width="%d" height="%d">%s</focusedlayout>'
            '<content target="videos">$VAR[%s]</content>%s</control>%s</control>'
            % (ident, x - PAD, CARD_TOP - PAD, step * seen, item_h, ident, nav, opens, step, item_h, item(False), step, item_h, item(True), source, '<visible>%s</visible>' % drawn if drawn else '', arrows))


# ---- the film page
LEFT, TEXT_X, TEXT_W = 325, 805, 790
BUTTONS_X, BUTTONS_W = TEXT_X + 115, 560
POSTER_TOP, POSTER_H, TEXT_TOP = 66, 600, 84
ROWS_TOP = 700
BAR = 5190
TITLE_H, META_H, PLOT_H, BUTTONS_H = 92, 50, 126, 258
LONG = 'Window(Home).Property(KodiWin.LongTitle)'      # page_wash.py: the title of this page needs two lines


def space(height):
    return '<control type="image"><width>10</width><height>%d</height><texture /></control>' % height


def facts():
    """★ 6.5  2026 · 2h 32m · Science Fiction, Action."""
    return ('[B][COLOR %s]$INFO[ListItem.Rating,★ ,   ][/COLOR][/B]' % p.GREEN + '$INFO[ListItem.Year]$VAR[Windows_Movie_Length,  ·  ]$INFO[ListItem.Genre,  ·  ]')


def variables():
    """2h 32m, 2h, 45m. ListItem.Duration(h) is 0 for a short film."""
    film = '!String.IsEmpty(ListItem.Duration(mins)) + !Integer.IsEqual(ListItem.Duration(mins),0)'
    return ('<variable name="Windows_Movie_Length"><value condition="%s + Integer.IsGreater(ListItem.Duration(h),0) + Integer.IsGreater(ListItem.Duration(m),0)">$INFO[ListItem.Duration(h),,h] $INFO[ListItem.Duration(m),,m]</value>'
            '<value condition="%s + Integer.IsGreater(ListItem.Duration(h),0)">$INFO[ListItem.Duration(h),,h]</value><value condition="%s">$INFO[ListItem.Duration(mins),,m]</value><value></value></variable>' % (film, film, film))


def rested():
    """TMDb Helper answers one question at a time, so the parts below the fold wait for the first one, the only one in sight (measured 2027-01-01: Starring came 7 to 14 s after the
    page because six questions stood in line with it). When the first part has nothing to show, page_wash.py says when to go on."""
    first = ' | '.join('[Integer.IsGreater(Container(%d).NumItems,0) + !Container(%d).IsUpdating]' % (i, i) for i in row_ids()[0])
    # A tablet held sideways has these pages without the service: there nobody says so, and the parts load together.
    return '[%s | String.IsEqual(ListItem.FolderPath,Window(Home).Property(KodiWin.RowsFor)) | String.IsEmpty(Window(Home).Property(KodiWin.RowsKept))]' % first


def page(shown, film, download, favourite, download_shown, start):
    """The whole page as one list that scrolls: poster and words beside it, then the parts. shown: for whom; film: true for a film (only it can be downloaded from here)."""
    first = way('ondown', [i for place in row_ids() for i in place] + [COLLECTION])
    has = '%s + %s' % (film, download_shown)
    up = '<onup>9001</onup>'
    play = pill(8, 20, 10, BUTTONS_W, 76, X('Play'), p.MEDIA + 'play.png', [('', 'noop')], primary=True,
                extra=up + '<ondown condition="%s">8101</ondown><ondown>8102</ondown><onleft>9001</onleft>' % p.e(has) + start)
    down = pill(8101, 20, 10, BUTTONS_W, 76, X('Download'), 'download.png', [('', download)], extra='<onup>8</onup><ondown>8102</ondown><onleft>9001</onleft>', shown=has)
    half, lift = (BUTTONS_W - 14) // 2, '<onup condition="%s">8101</onup><onup>8</onup>' % p.e(has)
    seen = 'Integer.IsGreater(ListItem.PlayCount,0)'
    watched = pill(8102, 0, 0, half, 68, X('Watched'), 'check.png', [('', 'Action(ToggleWatched)')], 'dt_half', extra=lift + first + '<onleft>9001</onleft><onright>8103</onright>', glyph_size=24)
    watched = watched.replace(p.icon(0, 22, 24, 'check.png', p.WHITE), p.icon(0, 22, 24, 'check.png', p.WHITE, '<visible>!%s</visible>' % seen) + p.icon(0, 22, 24, 'circle-check.png', p.GREEN, '<visible>%s</visible>' % seen))
    star = pill(8103, half + 14, 0, half, 68, maybe('Favourite'), 'star.png', [('', favourite)], 'dt_half', extra=lift + first + '<onleft>8102</onleft>', glyph_size=24)
    # A list cuts off what stands outside it: the buttons stand 20 in and 10 down (Kodi counts the 10 with each one), which leaves room for the ring.
    buttons = ('<control type="group"><height>%d</height><control type="grouplist"><left>%d</left><top>0</top><width>%d</width><height>%d</height><orientation>vertical</orientation><itemgap>4</itemgap>'
               '<usecontrolcoords>true</usecontrolcoords>%s%s<control type="group"><left>20</left><top>10</top><width>%d</width><height>68</height>%s%s</control></control></control>'
               % (BUTTONS_H, BUTTONS_X - 20, BUTTONS_W + 40, BUTTONS_H + 14, play, down, BUTTONS_W, watched, star))
    name = '$INFO[ListItem.Title]'
    title = lambda font, when, height: ('<control type="textbox"><left>%d</left><width>%d</width><height>%d</height><font>%s</font><textcolor>%s</textcolor><aligny>center</aligny><label>%s</label><visible>%s</visible></control>'
                                        % (TEXT_X, TEXT_W, height, font, p.WHITE, name, when))
    words = (title('dt_title', 'String.IsEmpty(%s)' % LONG, TITLE_H) + title('dt_title_long', 'String.IsEqual(%s,1)' % LONG, 128) + title('dt_title_most', 'String.IsEqual(%s,2)' % LONG, 132) +
             p.label(TEXT_X, 0, TEXT_W, META_H, facts(), 'dt_meta', SOFT, 'left', '<scroll>false</scroll>') + space(18) +
             '<control type="textbox" id="4"><left>%d</left><width>760</width><height>%d</height><font>dt_plot</font><textcolor>%s</textcolor><label>$INFO[ListItem.Plot]</label>'
             '<autoscroll delay="8000" time="2200" repeat="8000">true</autoscroll></control>' % (TEXT_X, PLOT_H, TEXT) + space(20) + buttons)
    used = TEXT_TOP + TITLE_H + META_H + 18 + PLOT_H + 20 + BUTTONS_H
    rows = ''
    ids = row_ids()
    everyone = [i for place in ids for i in place] + [COLLECTION]
    for place in range(len(KEYS)):
        before = [i for earlier in ids[:place][::-1] for i in earlier]
        after = [i for later in ids[place + 1:] for i in later] + [COLLECTION]
        for key in KEYS:
            heading = next(r[1] for r in p.INFO_ROWS if r[0] == key)
            rows += card_row(row_id(place, key), key, heading, 'Portrait_Info_%s' % key, LEFT, 1270, 25, p.e('%s + %s' % (shown, at_place(place, key)) + (' + ' + rested() if place else '')),
                             way('onup', before, '<onup>8102</onup>') + way('ondown', after))
    rows += card_row(COLLECTION, 'collection', 'Collection', 'Portrait_Info_collection', LEFT, 1270, 25, p.e('%s + %s' % (shown, rested())), way('onup', everyone[:-1][::-1], '<onup>8102</onup>'))
    art = '$INFO[ListItem.Art(poster)]'
    name_card = ('<control type="textbox"><left>%d</left><top>200</top><width>%d</width><height>200</height><font>dt_head</font><align>center</align><aligny>center</aligny><textcolor>%s</textcolor><label>%s</label>'
                 '<visible>String.IsEmpty(ListItem.Art(poster))</visible></control>' % (LEFT + 30, 340, p.WHITE, name))
    return ('<control type="grouplist" id="5110"><left>0</left><top>0</top><width>%d</width><bottom>0</bottom><orientation>vertical</orientation><itemgap>0</itemgap>'
            '<usecontrolcoords>true</usecontrolcoords><scrolltime tween="cubic" easing="out">250</scrolltime><pagecontrol>%d</pagecontrol><visible>%s</visible>' % (W, BAR, p.e(shown)) +
            space(POSTER_TOP) + '<control type="group"><height>%d</height>%s</control>' % (POSTER_H, poster(LEFT, 0, 400, POSTER_H, art, 'dt_poster.png', fallback=name_card)) +
            space(TEXT_TOP - POSTER_TOP - POSTER_H) + words + space(ROWS_TOP - used) + rows + space(40) + '</control>' + __import__('home').scrollbar(BAR, 40, 0, p.e(shown)))


# ---- what the pages need in the skin
def plain(x, y, w=240, h=135):
    """The board's plain background: a soft grey light from the upper right, for a title without a picture."""
    dx, dy = (x + .5 - .7 * w) / (1.2 * w), (y + .5) / h
    far = min((dx * dx + dy * dy) ** .5 / .7, 1)
    shade = int(58 * (1 - far))
    return (shade, shade, min(shade + (2 if shade else 0), 255), 255)


def shadow(x, y, size=200, edge=60):
    """A soft shadow to stretch between its corners."""
    half = size / 2.0
    dx, dy = max(abs(x + .5 - half) - (half - 2 * edge), 0), max(abs(y + .5 - half) - (half - 2 * edge), 0)
    deep = max(1 - (dx * dx + dy * dy) ** .5 / (2 * edge), 0)
    return (255, 255, 255, int(255 * min(1, deep * 1.6) ** 2))


def pictures():
    return {'dt_plain.png': p.png(240, 135, plain), 'dt_shadow.png': p.png(200, 200, shadow), 'dt_poster.png': p.rounded(400, 600, 28), 'dt_side.png': p.rounded(272, 408, 28),
            'dt_card.png': p.rounded(CARD_W, CARD_H, 18), 'dt_video.png': p.rounded(VIDEO_W, CARD_H, 18), 'dt_still.png': p.rounded(248, 138, 16),
            **__import__('showpage').pictures()}


def install_fonts(skin):
    import column
    import re
    target = Path(skin) / '1080i' / 'Font.xml'
    if not target.exists():      # a skin folder made for a test
        return []
    text = target.read_text(encoding='utf-8')
    missing = [f for f in FONTS if '<name>%s</name>' % f[0] not in text]
    if missing:
        column.add_fonts(target, [(name, file, str(size)) for name, file, size in missing])
        text = target.read_text(encoding='utf-8')
        for name, value in LINESPACING.items():
            text = re.sub(r'(<font>(?:(?!</font>).)*<name>%s</name>(?:(?!</font>).)*?)(</font>)' % name, lambda m: m[1] + '<linespacing>%s</linespacing>' % value + m[2], text, flags=re.S)
        target.write_text(text, encoding='utf-8')
    return [f[0] for f in missing]


def install(skin):
    media = Path(skin) / 'extras' / 'portrait'
    media.mkdir(parents=True, exist_ok=True)
    for name, data in pictures().items():
        (media / name).write_bytes(data)
    return install_fonts(skin)
