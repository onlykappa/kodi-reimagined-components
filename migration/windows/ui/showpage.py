"""Windows-only: how the show page of Version 1.7 looks (approved board detail-01-movie-and-show). show.py puts these parts on the page and keeps its lists.

Left, and it stays: poster, name, facts, plot, Play, Download, Favourite, Upcoming, the blue Next line. Right, and it moves as one page (service page_scroll.py): the season pills, the
episodes, then the parts of the info page. The white row is where you are. Upcoming shows the episodes to come in the right half, with the two switches for this show.
Ids: Back 9001, Play 9002, Download 9003, Favourite 9111 (9113 when it has the line alone), Upcoming 9112, Next 9007, pills 61, season of an episodes page 9005, the chosen row's
round button 9121, the switches 9131 and 9132.
"""
from pathlib import Path
import sys
sys.path.append(str(Path(__file__).resolve().parents[3] / 'scripts'))
import shared_files

sys.path.insert(0, str(shared_files.LIB))
import portrait as p
import focusring
import lookcolour
import loadingcard
import moviepage as m
from reimagined_wordsui import X, maybe

SIDE_X, SIDE_W = 150, 460
RIGHT, RIGHT_W = 700, 1140
EDGE = 10                                         # the lists start this much further left: room for the ring
PILLS_TOP, PILL_H, PILL_W, PILL_STEP, PILLS_SEEN = 52, 52, 156, 168, 6
LIST_TOP, ROW_H, CHOSEN_MORE = 120, 182, 26       # a row with its gap, and how much taller the white one is (service page_scroll.py and episode_fit.py)
CARD_TOP, CARD_H = 6, 170
PLAY, DOWNLOAD, FAVOURITE, UPCOMING, FAVOURITE_WIDE, NEXT, CHIPS, SEASON, ROW_BUTTON, ALERT, AUTO = 9002, 9003, 9111, 9112, 9113, 9007, 61, 9005, 9121, 9131, 9132
SIDE_IDS = (9001, PLAY, DOWNLOAD, FAVOURITE, UPCOMING, FAVOURITE_WIDE, NEXT)
PILL_LEFT, PILL_RIGHT = 6197, 6198

SEASONS, EPISODES = 'Container.Content(seasons)', 'Container.Content(episodes)'
OPEN = '!String.IsEmpty(Window(videos).Property(KodiWinUpcoming))'          # the right half shows the episodes to come
AIRS = 'ListItem.Property(KodiWin.Airs)'                                     # showcache.py: "Fri 8 Jan" on an episode that is not out yet
OUT_YET = 'String.IsEmpty(%s)' % AIRS
SEEN = 'Integer.IsGreater(ListItem.PlayCount,0)'
AT = 'Window(Home).Property(KodiWin.At.%s)'                                  # episode_start.py: the episode you are at, in the list whose folder is At.For
AT_60, AT_52 = ('%s + String.IsEqual(Container(%d).FolderPath,%s) + !String.IsEmpty(%s)' % (c, i, AT % 'For', AT % 'Path') for c, i in ((SEASONS, 60), (EPISODES, 52)))
HAS_AT = '[%s] | [%s]' % (AT_60, AT_52)
BELL = 'Window(Home).Property(KodiIOS.Bell.%s)'
WAITING = '!String.IsEmpty(%s)' % (BELL % 'Wait')
GOLD_LINE = '2EFFC93C'


def variables():
    """Play S1 E2, or Resume S1 E2 in the middle of one; the show's own poster, never the season's."""
    name = ' S$INFO[%s] E$INFO[%s]' % (AT % 'Season', AT % 'Episode')
    return ('<variable name="Windows_Show_Play_Label"><value condition="[%s] + !String.IsEmpty(%s)">%s%s</value><value condition="%s">%s%s</value><value>$VAR[Portrait_Show_Play_Label]</value></variable>'
            % (HAS_AT, AT % 'Resume', X('Resume'), name, HAS_AT, X('Play'), name) +
            # the board writes it where a show has no genre: with one the line is full
            '<variable name="Windows_Show_Airing"><value condition="String.IsEqual(ListItem.Status,Returning Series) + String.IsEmpty(ListItem.Genre) + String.IsEmpty(Container.ListItem.Genre)">%s</value><value></value></variable>' % maybe('Still airing') +
            '<variable name="Windows_Show_Poster">' + ''.join('<value condition="!String.IsEmpty(%s)">$INFO[%s]</value>' % (a, a) for a in (
                'ListItem.Art(tvshow.poster)', 'Container.Art(tvshow.poster)', 'ListItem.Art(poster)', 'Container.Art(poster)')) + '<value></value></variable>')


# ---- the left side
def _wrapped(xml, height, shown=''):
    return '<control type="group"><height>%d</height>%s%s</control>' % (height, '<visible>%s</visible>' % p.e(shown) if shown else '', xml)


def go(tag, *ways):
    """(condition, id) pairs; the first that holds is taken."""
    return ''.join('<%s%s>%d</%s>' % (tag, ' condition="%s"' % p.e(c) if c else '', i, tag) for c, i in ways)


RIGHTWARD = ((OPEN, ALERT), ('Control.IsVisible(60) + Integer.IsGreater(Container(60).NumItems,0)', 60), ('Control.IsVisible(52)', 52), ('Control.IsVisible(61)', CHIPS))


def side(play_clicks, play_shown, download_clicks, download_shown, favourite, upcoming, bell_shown, fresh):
    """play_clicks and the others: (condition, action) pairs, as portrait.pill_button takes them."""
    x, w, half = 60, SIDE_W, (SIDE_W - 14) // 2
    name = '$VAR[Portrait_Show_Title]'
    long = 'Window(Home).Property(KodiWin.LongShow)'
    words = lambda font, height, when: ('<control type="textbox"><left>%d</left><width>%d</width><height>%d</height><font>%s</font><align>center</align><aligny>center</aligny><textcolor>%s</textcolor>'
                                        '<label>%s</label><visible>%s</visible>%s</control>' % (x, w, height, font, p.WHITE, name, when, fresh))
    poster = '$VAR[Windows_Show_Poster]'
    card = ('<control type="textbox"><left>%d</left><top>120</top><width>232</width><height>168</height><font>dt_head</font><align>center</align><aligny>center</aligny><textcolor>%s</textcolor><label>%s</label>'
            '<visible>String.IsEmpty(ListItem.Art(tvshow.poster)) + String.IsEmpty(ListItem.Art(poster))</visible>%s</control>' % (x + 94 + 20, p.WHITE, name, fresh))
    facts = ('[B][COLOR %s]$VAR[Portrait_Show_Rating,\u2605 ,   ][/COLOR][/B]$VAR[Portrait_Show_Year]$VAR[Windows_Show_Seasons]$VAR[Portrait_Show_Genres,  \u00b7  ]$VAR[Windows_Show_Airing,  \u00b7  ]' % p.GREEN)
    below_play = ((download_shown, DOWNLOAD), (bell_shown, FAVOURITE), ('', FAVOURITE_WIDE))
    above_half = ((download_shown, DOWNLOAD), ('', PLAY))
    next_shown = '%s + !String.IsEmpty(%s)' % (bell_shown, BELL % 'Next')
    right = go('onright', *RIGHTWARD)
    fonts = dict(font='dt_side_button', glyph_size=26)
    out = (m.space(40) + _wrapped(m.poster(x + 94, 0, 272, 408, poster, 'dt_side.png', fresh, card), 408) + m.space(28) +
           words('dt_show', 66, 'String.IsEmpty(%s)' % long) + words('dt_show_long', 94, '!String.IsEmpty(%s)' % long) +
           p.label(x, 0, w, 30, facts, 'dt_side_meta', m.SOFT, 'center', '<scroll>false</scroll>' + fresh) + m.space(12) +
           '<control type="textbox"><left>%d</left><width>%d</width><height>62</height><font>dt_side_plot</font><align>center</align><textcolor>%s</textcolor><label>$VAR[Portrait_Show_Plot]</label>'
           '<autoscroll delay="8000" time="2200" repeat="8000">true</autoscroll>%s</control>' % (x, w, m.TEXT, fresh) + m.space(20) +
           _wrapped(m.pill(PLAY, x, 0, w, 64, '$VAR[Windows_Show_Play_Label]', p.MEDIA + 'play.png', play_clicks, primary=True,
                           extra='<onup>9001</onup>' + go('ondown', *below_play) + right + '<onleft>9001</onleft>', **fonts), 78, play_shown) +
           _wrapped(m.pill(DOWNLOAD, x, 0, w, 64, X('Download'), 'download.png', download_clicks,
                           extra='<onup>%d</onup>' % PLAY + go('ondown', *below_play[1:]) + right + '<onleft>9001</onleft>', **fonts), 78, download_shown))
    small = dict(font='dt_side_half', glyph_size=22)
    down = go('ondown', (next_shown, NEXT))
    star = [('', favourite)]
    dot = p.image(half - 34, 15, 13, 13, p.MEDIA + 'avatar_s.png', m.RED, '<visible>!String.IsEmpty(%s)</visible>' % (BELL % 'Dot'), '>keep')
    bell = m.pill(UPCOMING, x + half + 14, 0, half, 60, maybe('Upcoming'), 'bell.png', [('', upcoming)], extra=go('onup', *above_half) + down + '<onleft>%d</onleft>' % FAVOURITE + right, **small)
    bell = bell[:-len('</control>')] + dot + '</control>'
    out += (_wrapped(m.pill(FAVOURITE, x, 0, half, 60, maybe('Favourite'), 'star.png', star, extra=go('onup', *above_half) + down + '<onleft>9001</onleft><onright>%d</onright>' % UPCOMING, **small) + bell,
                     74, bell_shown) +
            _wrapped(m.pill(FAVOURITE_WIDE, x, 0, w, 60, maybe('Favourite'), 'star.png', star, extra=go('onup', *above_half) + right + '<onleft>9001</onleft>', **small), 74, '![%s]' % bell_shown))
    line = ''
    for when, back, colour in (('!' + WAITING, m.BLUE_LINE, m.BLUE_TEXT), (WAITING, GOLD_LINE, p.BELL_GOLD)):
        line += '<control type="group"><visible>%s</visible>%s%s%s</control>' % (when, p.surface(x, 0, w, 56, 'round_s.png', back, 20),
                 p.label(x + 22, 0, 290, 56, '$INFO[Window(Home).Property(KodiWin.NextWhat)]', 'dt_next', colour, 'left', '<scroll>false</scroll>'),
                 p.label(x + w - 22 - 180, 0, 180, 56, '$INFO[Window(Home).Property(KodiWin.NextWhen),, \u203a]', 'dt_next', colour, 'right', '<scroll>false</scroll>'))
    line += ('<control type="button" id="%d"><left>%d</left><top>0</top><width>%d</width><height>56</height><label></label><texturefocus /><texturenofocus /><onclick>%s</onclick>'
             '<onup>%d</onup>%s<onleft>9001</onleft></control>' % (NEXT, x, w, p.e(upcoming), FAVOURITE, right)) + focusring.image(x, 0, w, 56, 18, NEXT, True)
    out += _wrapped(line, 66, next_shown)
    return ('<control type="grouplist" id="9890"><left>%d</left><top>0</top><width>%d</width><height>1076</height><orientation>vertical</orientation><itemgap>0</itemgap><usecontrolcoords>true</usecontrolcoords>%s</control>'
            % (SIDE_X - x, w + 2 * x, out))


# ---- the season pills
def pills(pick, same_show, source):
    """One pill a season; more than fit: round arrows at both ends (mouse and finger; the keys walk the pills themselves)."""
    on = '[String.IsEqual(ListItem.Season,Container(50).ListItem.Season) + !String.IsEmpty(ListItem.Season)]'
    short = '!String.IsEmpty(ListItem.Property(KodiIOS.ChipShort))'
    words = lambda colour, when: ''.join(p.label(6, 0, PILL_W - 12, PILL_H, '$VAR[Windows_Season_Chip]', font, colour, 'center', '<scroll>false</scroll><visible>%s + %s</visible>' % (when, rule))
                                         for font, rule in (('dt_pill', '!' + short), ('dt_story', short)))

    def chip(focused):
        return ('<control type="group"><left>%d</left><top>%d</top><visible>String.IsEqual(ListItem.DBType,season) + [%s]</visible>' % (EDGE, EDGE, same_show) +
                lookcolour.lit(p.surface(0, 0, PILL_W, PILL_H, 'pill_%d.png' % PILL_H, p.WHITE, PILL_H // 2, '<visible>%s</visible>' % on)) +
                p.surface(0, 0, PILL_W, PILL_H, 'pill_%d.png' % PILL_H, m.GLASS, PILL_H // 2, '<visible>!%s</visible>' % on) + lookcolour.lit(words('FF000000', on)) + words(p.WHITE, '!' + on) +
                (focusring.image(0, 0, PILL_W, PILL_H, PILL_H // 2, CHIPS, True) if focused else '') + '</control>')
    many = '[Container(%d).HasNext | Container(%d).HasPrevious]' % (CHIPS, CHIPS)
    high = PILL_H + 2 * EDGE
    out = ('<control type="list" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><orientation>horizontal</orientation>'
           '<animation effect="slide" end="64,0" time="0" condition="%s">Conditional</animation>'
           '<onup>9001</onup><ondown>60</ondown><onleft>%d</onleft><scrolltime tween="cubic" easing="out">250</scrolltime><visible>%s</visible>%s<onclick>SetFocus(%d)</onclick>'
           '<itemlayout width="%d" height="%d">%s</itemlayout><focusedlayout width="%d" height="%d">%s</focusedlayout><content target="videos">%s</content></control>'
           % (CHIPS, RIGHT - EDGE, PILLS_TOP - EDGE, PILLS_SEEN * PILL_STEP, high, many, PLAY, SEASONS, pick, CHIPS, PILL_STEP, high, chip(False), PILL_STEP, high, chip(True), source))
    for ident, x, glyph, ready, action in ((PILL_LEFT, RIGHT, 'chevron-left.png', 'Container(%d).HasPrevious' % CHIPS, 'pageup'),
                                           (PILL_RIGHT, RIGHT + 64 + PILLS_SEEN * PILL_STEP, 'chevron-right.png', 'Container(%d).HasNext' % CHIPS, 'pagedown')):
        out += m.arrow(ident, x, PILLS_TOP, ready, many, glyph, CHIPS, action)
    # A season opened as its own page: the one white pill; a press opens the list of seasons.
    text = '$VAR[Portrait_Season_Short]'
    out += ('<control type="group"><left>%d</left><top>%d</top><visible>%s</visible>' % (RIGHT, PILLS_TOP, EPISODES) + lookcolour.lit(p.surface(0, 0, PILL_W, PILL_H, 'pill_%d.png' % PILL_H, p.WHITE, PILL_H // 2) +
            p.label(6, 0, PILL_W - 12, PILL_H, text, 'dt_pill', 'FF000000', 'center', '<scroll>false</scroll>')) +
            '<control type="button" id="%d"><left>0</left><top>0</top><width>%d</width><height>%d</height><label></label><texturefocus /><texturenofocus /></control>' % (SEASON, PILL_W, PILL_H) +
            focusring.image(0, 0, PILL_W, PILL_H, PILL_H // 2, SEASON, True) + '</control>')
    return out


# ---- the episodes
ROW_BUTTON_X, ROW_BUTTON_Y = EDGE + RIGHT_W - 24 - 66, CARD_TOP + 65


def may_download(listing):
    """True when the chosen episode can be downloaded from here."""
    return ('!%s + String.StartsWith(Container(%d).ListItem.FileNameAndPath,plugin://plugin.video.themoviedb.helper/) + %s%s'
            % (p.DOWNLOADED_SHOW, listing, p.engine_needed(), p.DOWNLOAD_ONE_SHOWN))


def episode(focused, ident):
    """A row; focused = the white one, where you are (it stays white while the keys are elsewhere)."""
    tall = CARD_H + (CHOSEN_MORE if focused else 0)
    ink, soft = ('FF000000', 'A0000000') if focused else (p.WHITE, '99FFFFFF')
    tx, ty = EDGE + 18, CARD_TOP + (tall - 138) // 2
    x = tx + 248 + 30
    wide = EDGE + RIGHT_W - 24 - x
    room = wide - 66 - 20
    back = p.surface(EDGE, CARD_TOP, RIGHT_W, tall, 'round_s.png', p.WHITE if focused else m.GLASS_ROW, 26)
    if focused:
        back = p.image(EDGE - 60, CARD_TOP - 44, RIGHT_W + 120, tall + 120, p.MEDIA + 'dt_shadow.png', '66000000', border=96) + back
    still = (p.image(tx, ty, 248, 138, p.MEDIA + 'white.png', 'FF3A3A3C', diffuse=p.MEDIA + 'dt_still.png') +
             p.image(tx, ty, 248, 138, '$VAR[Portrait_Thumb]', p.WHITE, '', ' scalediffuse="false">scale', p.MEDIA + 'dt_still.png', background=True) +
             '<control type="group"><left>%d</left><top>%d</top><visible>!Skin.HasSetting(Indicator.DisableWatched) + %s</visible>' % (tx + 248 - 10 - 34, ty + 10, SEEN) +
             p.image(0, 0, 34, 34, p.MEDIA + 'avatar_s.png', p.GREEN) + p.icon(8, 8, 18, 'check.png', p.WHITE) + '</control>' +
             p.progress_bar(tx + 12, ty + 138 - 17, 224, visible='!Skin.HasSetting(Indicator.DisableProgress) + ListItem.IsResumable'))
    name = '$INFO[ListItem.Episode,,. ]$INFO[ListItem.Title]'
    facts = '$INFO[ListItem.Duration(mins),,m]$INFO[ListItem.Premiered,  \u00b7  ]$INFO[ListItem.Property(KodiWin.New),  \u00b7  ]$INFO[ListItem.Property(KodiIOS.EpisodeNote),  \u00b7  ]'
    small = lambda top, when='': (
        p.label(x, top, room, 30, facts, 'dt_small', soft, 'left', '<scroll>false</scroll><visible>%s + ![%s]%s</visible>' % (OUT_YET, p.SHOW_CONTINUE, when)) +
        p.label(x, top, room, 30, facts + '$INFO[Window(Home).Property(KodiIOS.ShowContinueLeft),  \u00b7  ]', 'dt_small', soft, 'left', '<scroll>false</scroll><visible>%s + %s%s</visible>' % (OUT_YET, p.SHOW_CONTINUE, when)) +
        p.label(x, top, room, 30, maybe('Airs') + ' $INFO[%s]' % AIRS, 'dt_small', soft, 'left', '<scroll>false</scroll><visible>!%s%s</visible>' % (OUT_YET, when)))
    middle = CARD_TOP + tall // 2
    if focused:
        plot, none = '!String.IsEmpty(ListItem.Plot)', 'String.IsEmpty(ListItem.Plot)'
        words = (p.label(x, CARD_TOP + 28, room, 40, name, 'dt_episode', ink, 'left', '<scroll>false</scroll><visible>%s</visible>' % plot) + small(CARD_TOP + 70, ' + ' + plot) +
                 '<control type="textbox"><left>%d</left><top>%d</top><width>%d</width><height>58</height><font>dt_story</font><textcolor>C0000000</textcolor><label>$INFO[ListItem.Plot]</label>'
                 '<autoscroll delay="3000" time="2500" repeat="4000">Control.HasFocus(%d)</autoscroll></control>' % (x, CARD_TOP + 108, room, ident) +
                 p.label(x, middle - 40, room, 40, name, 'dt_episode', ink, 'left', '<scroll>false</scroll><visible>%s</visible>' % none) + small(middle + 4, ' + ' + none))
        circle = lambda glyph, when: '<control type="group"><visible>%s</visible>%s%s</control>' % (
            p.e(when), p.surface(ROW_BUTTON_X, ROW_BUTTON_Y, 66, 66, 'avatar_s.png', '14000000'), p.icon(ROW_BUTTON_X + 20, ROW_BUTTON_Y + 20, 26, glyph, 'FF000000'))
        words += circle('download.png', OUT_YET + ' + ' + may_download(ident)) + circle('bell.png', '!' + OUT_YET)
    else:
        words = p.label(x, middle - 40, room, 40, name, 'dt_episode', ink, 'left', '<scroll>false</scroll>') + small(middle + 4)
        words += ('<control type="group"><visible>!%s</visible>' % OUT_YET + p.surface(ROW_BUTTON_X, CARD_TOP + 52, 66, 66, 'avatar_s.png', m.GLASS) +
                  p.icon(ROW_BUTTON_X + 21, CARD_TOP + 52 + 21, 24, 'bell.png', p.WHITE) + '</control>')
    dim = '' if focused else '<animation effect="fade" start="48" end="48" time="0" condition="!%s">Conditional</animation>' % OUT_YET
    ring = focusring.image(EDGE, CARD_TOP, RIGHT_W, tall, 26, ident, True) if focused else ''
    return '<control type="group"><visible>String.IsEqual(ListItem.DBType,episode)</visible>%s%s%s%s%s</control>' % (dim, back, still, words, ring)


def row_button(upcoming):
    """The round button on the white row: the row draws it, this is the part that is pressed. input_feel.py keeps it on the row."""
    clicks, shown = '', []
    for listing, when in ((60, SEASONS), (52, EPISODES)):
        item = 'Container(%d).ListItem' % listing
        out = 'String.IsEmpty(%s.Property(KodiWin.Airs))' % item
        get = ('RunScript(service.kodi.ios.bootstrap,download,kind=episode,tmdb=$INFO[{0}.Property(tvshow.tmdb_id)],tvshow.tmdb_id=$INFO[{0}.Property(tvshow.tmdb_id)],season=$INFO[{0}.Season],'
               'episode=$INFO[{0}.Episode],$ESCINFO[{0}.TVShowTitle,title=],year=$INFO[{0}.Year])').format(item)
        clicks += '<onclick condition="%s">%s</onclick><onclick condition="%s">%s</onclick>' % (p.e('%s + %s' % (when, out)), p.e(get), p.e('%s + !%s' % (when, out)), p.e(upcoming))
        shown.append('[%s + Integer.IsGreater(Container(%d).NumItems,0) + [!%s | [%s]]]' % (when, listing, out, may_download(listing)))
    back = ''.join(go(tag, (SEASONS, 60), ('', 52)) for tag in ('onup', 'ondown', 'onleft'))
    return ('<control type="group" id="9120"><left>%d</left><top>%d</top><width>66</width><height>66</height><visible>%s</visible>'
            '<control type="button" id="%d"><left>0</left><top>0</top><width>66</width><height>66</height><label></label><texturefocus /><texturenofocus />%s%s</control>'
            % (RIGHT - EDGE + ROW_BUTTON_X, LIST_TOP + ROW_BUTTON_Y, p.e(' | '.join(shown)), ROW_BUTTON, clicks, back) +
            # black on the white row, where a white ring would not show
            p.image(-5, -5, 76, 76, p.MEDIA + 'dt_round.png', 'FF000000', '<visible>Control.HasFocus(%d)</visible>' % ROW_BUTTON) + '</control>')


# ---- the episodes to come
UP = 'Window(Home).Property(KodiWin.Up.%s)'          # the service's upcoming.py
UP_ROWS = 4
LOOKING = '!String.IsEmpty(%s)' % (UP % 'Busy')      # TMDb has not answered yet: the circle turns


def coming():
    """Board "Future episodes": the next episodes, then Alert me and Add to downloads automatically for this show."""
    x = EDGE
    out = m.space(46) + p.label(x, 0, RIGHT_W, 56, maybe('Upcoming episodes'), 'dt_big', p.WHITE) + m.space(14)
    out += _wrapped(p.surface(x, 0, RIGHT_W, 150, 'round_s.png', m.GLASS_ROW, 26) + loadingcard.spinner(x + RIGHT_W // 2 - 32, 43, 64, small=True), 162, LOOKING)
    for n in range(UP_ROWS):
        get = lambda key: '$INFO[%s]' % (UP % ('%d.%s' % (n + 1, key)))
        ink, soft = ('FF000000', 'A0000000') if n == 0 else (p.WHITE, '99FFFFFF')
        row = ((p.image(x - 60, -40, RIGHT_W + 120, 124 + 120, p.MEDIA + 'dt_shadow.png', '66000000', border=96) if n == 0 else '') +
               p.surface(x, 0, RIGHT_W, 124, 'round_s.png', p.WHITE if n == 0 else m.GLASS_ROW, 26) +
               p.label(x + 24, 22, 104, 50, get('day'), 'dt_big', ink, 'center') + p.label(x + 24, 72, 104, 28, get('month'), 'dt_small', ink, 'center') +
               p.label(x + 150, 24, 700, 42, get('title'), 'dt_episode', ink, 'left', '<scroll>false</scroll>') + p.label(x + 150, 68, 700, 32, get('sub'), 'dt_small', soft, 'left', '<scroll>false</scroll>') +
               p.label(x + RIGHT_W - 30 - 260, 0, 260, 124, get('chip'), 'dt_half', 'FF0A84FF', 'right', '<scroll>false</scroll>'))
        out += _wrapped(row, 136, '!String.IsEmpty(%s)' % (UP % ('%d.title' % (n + 1))))
    none = (p.surface(x, 0, RIGHT_W, 150, 'round_s.png', m.GLASS_ROW, 26) + p.label(x + 30, 22, RIGHT_W - 60, 42, '$INFO[%s]' % (UP % 'WaitTitle'), 'dt_episode', p.WHITE, 'left', '<scroll>false</scroll>') +
            '<control type="textbox"><left>%d</left><top>70</top><width>%d</width><height>60</height><font>dt_small</font><textcolor>99FFFFFF</textcolor><label>$INFO[%s]</label></control>' % (x + 30, RIGHT_W - 60, UP % 'WaitBody'))
    out += _wrapped(none, 162, '!String.IsEmpty(%s)' % (UP % 'WaitTitle'))
    out += m.space(20) + _wrapped(p.label(x, 0, RIGHT_W, 44, maybe('Follow this show'), 'dt_head', p.WHITE), 58, 'String.IsEmpty(%s)' % (UP % 'Busy'))
    for ident, key, title, text, up, down in ((ALERT, 'Alert', maybe('Alert me'), maybe('A notification when an episode comes out'), ALERT, AUTO),
                                              (AUTO, 'Auto', maybe('Add to downloads automatically'), maybe('New episodes download when they are out'), ALERT, AUTO)):
        on = '!String.IsEmpty(%s)' % (UP % key)
        sx = x + RIGHT_W - 30 - 96
        row = (p.surface(x, 0, RIGHT_W, 120, 'round_s.png', m.GLASS_ROW, 26) + p.label(x + 30, 20, 900, 42, title, 'dt_episode', p.WHITE) + p.label(x + 30, 64, 900, 32, text, 'dt_small', '99FFFFFF') +
               p.surface(sx, 32, 96, 56, 'pill_56.png', p.GREEN, 28, '<visible>%s</visible>' % on) + p.surface(sx, 32, 96, 56, 'pill_56.png', '33FFFFFF', 28, '<visible>!%s</visible>' % on) +
               p.surface(sx + 44, 36, 48, 48, 'pill_48.png', p.WHITE, 24, '<visible>%s</visible>' % on) + p.surface(sx + 4, 36, 48, 48, 'pill_48.png', p.WHITE, 24, '<visible>!%s</visible>' % on) +
               '<control type="button" id="%d"><left>%d</left><top>0</top><width>%d</width><height>120</height><label></label><texturefocus /><texturenofocus />'
               '<onclick>RunScript(service.kodi.windows.bootstrap,upcoming,%s)</onclick><onup>%d</onup><ondown>%d</ondown><onleft>%d</onleft>'
               '<onback>SetFocus(%d)</onback><onback>ClearProperty(KodiWinUpcoming,videos)</onback></control>' % (ident, x, RIGHT_W, key.lower(), up, down, UPCOMING, UPCOMING) +
               focusring.image(x, 0, RIGHT_W, 120, 26, ident, True))
        out += _wrapped(row, 132, 'String.IsEmpty(%s)' % (UP % 'Busy'))
    return ('<control type="grouplist" id="9130"><left>%d</left><top>0</top><width>%d</width><height>1076</height><orientation>vertical</orientation><itemgap>0</itemgap><usecontrolcoords>true</usecontrolcoords>'
            '<visible>%s + [%s | %s]</visible>%s</control>' % (RIGHT - EDGE, RIGHT_W + 2 * EDGE, OPEN, SEASONS, EPISODES, out))


ASIDE = '<animation effect="slide" end="8000,0" time="0" condition="%s">Conditional</animation>' % OPEN      # moved away, not hidden: the lists in it stay the page's own. Far: the phone's season list is parked 3840 to the left


def pictures():
    def ring(x, y):
        far = ((x + .5 - 38) ** 2 + (y + .5 - 38) ** 2) ** .5
        return (255, 255, 255, int(255 * max(0, min(1, 38 - far, far - 33))))
    return {'dt_round.png': p.png(76, 76, ring)}
