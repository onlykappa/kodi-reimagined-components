"""Windows-only show page: what is on it and where its lists come from. How it looks is showpage.py (Version 1.7, board detail-01-movie-and-show).

The shared page (portrait.video_nav, MyVideoNav.xml) is a phone column. It is read as it is generated (nothing in it is edited): Play 9002 and Download 9003 keep the shared actions and
visibility, the season menu 9005 its actions, the lists 50 / 60 / 52 their content, ids and navigation. Everything else in the page (generic list 51, poster grid 53, Back 9001) stays as
column.py placed it.
"""
from copy import deepcopy
from pathlib import Path
import sys
import xml.etree.ElementTree as ET
sys.path.append(str(Path(__file__).resolve().parents[3] / 'scripts'))
import shared_files

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(shared_files.LIB))
sys.path.insert(0, str(HERE))
import portrait as p
import title
import moviepage
import showpage
from reimagined_wordsui import X as word

W, H = 1920, 1080
ROW_H = showpage.ROW_H


def parse(xml):
    return ET.fromstring('<root>%s</root>' % xml)


def find(root, ident):
    for node in root.iter('control'):
        if node.get('id') == str(ident):
            return node
    raise KeyError(ident)


def clicks(button):
    """The shared button's actions: (condition, action) pairs."""
    return [(n.get('condition') or '', n.text) for n in button.findall('onclick')]


def either_play(shared):
    """The phone has two Play buttons, half a row beside Download (9002) and a whole row when there is none (9008). The PC draws one, so it shows whenever either would: with only the
    first one's rule, a show with no Download (nobody signed in, P2P off) had no Play at all, in 1.3 too (page check, 2026-12-27)."""
    return ' | '.join('[%s]' % find(shared, ident).findtext('visible') for ident in (9002, 9008))


def variables():
    """Windows-only variables for this page (Includes_WindowsShow.xml): the season pills and count, and the rows under the episodes ask TMDb Helper by the show's id."""
    out = ('<variable name="Windows_Season_Chip"><value condition="String.IsEqual(ListItem.Season,0)">%s</value><value condition="!String.IsEmpty(ListItem.Season)">$INFO[ListItem.Season,%s ,]</value><value>$INFO[ListItem.Label]</value></variable>' % (word('Specials'), word('Season')))
    # Seasons 1, 2, 3... are counted, as on the phone: the list's own number has Specials and Groups in it (Breaking Bad said 7). Only "1 Season" is the PC's own.
    one = 'Container.Content(seasons) + Integer.IsEqual(Container(50).ListItemAbsolute(0).Season,1) + !Integer.IsEqual(Container(50).ListItemAbsolute(1).Season,2)'
    out += ('<variable name="Windows_Show_Seasons"><value condition="%s">  \u00b7  1 %s</value><value>$VAR[Portrait_Show_Seasons,  \u00b7  ]</value></variable>' % (one, word('Season')))
    out += showpage.variables()
    tmdb = 'plugin://plugin.video.themoviedb.helper/?info=%s&amp;tmdb_type=tv&amp;tmdb_id=$INFO[Container(50).ListItem.Property(tvshow.tmdb_id)]'
    for key, info in SHOW_ROWS:
        out += ('<variable name="Windows_Show_%s"><value condition="!Skin.HasSetting(%s) + !String.IsEmpty(Container(50).ListItem.Property(tvshow.tmdb_id)) + System.HasAddon(plugin.video.themoviedb.helper)">%s</value><value></value></variable>'
                % (key, title_setting(key), tmdb % info))
    out += ('<include name="%s"><type>panel</type><orientation>horizontal</orientation>%s</include>'
            % (FINGER_LIST, ''.join('<%s condition="%s">%d</%s>' % (way, HELD, NOWHERE, way) for way in ('onup', 'ondown'))))
    return '<?xml version="1.0" encoding="UTF-8"?>\n<includes>%s</includes>\n' % out


# The rows under the episodes, as on the movie page (approved board 4): the shared Info rows, asked for by the show.
SHOW_ROWS = (('cast', 'cast'), ('crew', 'crew'), ('similar', 'recommendations'), ('videos', 'videos'))
SHOW_ID = 5301


def title_setting(key):
    return next(r[3] for r in p.INFO_ROWS if r[0] == key)


# The keys are somewhere in the moving page, or it stands scrolled: the rows below may be in sight.
AWAY_FROM_TOP = '![%s] | !String.IsEmpty(Window(videos).Property(KodiWinSlid))' % ' | '.join('Control.HasFocus(%d)' % i for i in showpage.SIDE_IDS + (61, showpage.SEASON))


FETCH_ID = 9531          # 9531 + n: an off-screen copy of row SHOW_ID + n (row_fetchers)


# Owner 2026-12-20 (#196, Game of Thrones after another show: episodes 5.6 s): list 60 still held the show before's episodes while it loaded, so the fetchers started
# at once and queued ahead of the episodes on TMDb Helper's one interpreter. They wait until list 60 has finished updating too.
FETCH_AFTER = 'Container.Content(seasons) + Integer.IsGreater(Container(60).NumItems,0) + !Container(60).IsUpdating'


def row_fetchers():
    """PC 2026-12-18 (Squid Game, C.I.D.: Starring, Crew, More Like This and Videos held 0 items on every show): a row is shown only when it has items or is
    loading, and Kodi does not process a hidden list, so a row that starts empty (the show's TMDb id arrives after the page opens) never fetched. These 1 x 1
    lists sit off screen outside the page's scroller, always processed while a show page is open, with the same sources; a row is shown once its copy has
    items, and then fetches its own (TMDb Helper answers it from its cache)."""
    # Owner 2026-12-20 (#193, The Office: episodes 13-28 s after opening): TMDb Helper runs one call at a time (reuselanguageinvoker), and these four full builds
    # started together with the episode list, so its quick saved-season call waited behind them; show_watch then fetched the season itself and reloaded the page.
    # They start once the episodes are there.
    out = []
    for n, (key, _) in enumerate(SHOW_ROWS):
        out.append(ET.fromstring(('<control type="list" id="%d"><left>-60</left><top>-60</top><width>1</width><height>1</height><visible>' + FETCH_AFTER + '</visible>'
                                 '<itemlayout width="1" height="1" /><focusedlayout width="1" height="1" /><content target="videos">$VAR[Windows_Show_%s]</content></control>')
                                 % (FETCH_ID + n, key)))
    return out


# The cards of Home's rows (home.py) and their white rings: (picture width, height, one card's step, cards in view, row height).
ROW_LOOK = {'people': (210, 210, 261, 7, 390), 'posters': (234, 351, 257, 7, 514), 'videos': (336, 189, 360, 5, 350)}
RING = 10


def ring_picture(w, h, radius):
    """The white ring round a picked picture of w x h with these corners: 4 clear, then 6 white, outside the picture."""
    W2, H2 = w + 2 * RING, h + 2 * RING

    def alpha(x, y):
        r = radius + RING
        dx, dy = max(r - (x + .5), (x + .5) - (W2 - r), 0), max(r - (y + .5), (y + .5) - (H2 - r), 0)
        inside = r - (dx * dx + dy * dy) ** .5 if dx or dy else min(x + .5, y + .5, W2 - x - .5, H2 - y - .5)
        return (255, 255, 255, int(255 * max(0, min(1, inside + .5, 6.5 - inside))))
    return p.png(W2, H2, alpha)


def row_pictures():
    """The white rings round the picked card and the figure for a person with no photo."""
    def person(x, y):
        head = 24 - ((x + .5 - 105) ** 2 + (y + .5 - 84) ** 2) ** .5
        body = min(48 - ((x + .5 - 105) ** 2 + ((y + .5 - 164) * 1.25) ** 2) ** .5, 158 - y)
        edge = max(min(1, 4 - abs(head - 3), 1), min(1, 4 - abs(body - 3), 1), 0)
        return (142, 142, 147, int(200 * edge))
    out = {'show_ring_%s.png' % kind: ring_picture(w, h, w // 2 if kind == 'people' else 20) for kind, (w, h, _, _, _) in ROW_LOOK.items()}
    out['show_person.png'] = p.png(210, 210, person)
    return out


def below():
    """Starring, Crew, More Like This, Videos & Trailers under the episodes, on the show's page only: one row for every place a part can stand at (moviepage.PLACE), its own ids 5301 +.

    Kodi draws every child of a group on every frame, also far below the screen, and the page's one bar must not change length. So a row takes up its
    place as soon as it loads (or its fetcher does) and only its cards are left out of drawing while the keys are beside the unmoved page."""
    out, ids = [ET.fromstring(moviepage.space(BELOW_GAP))], moviepage.row_ids(SHOW_ID)
    for place in range(len(ids)):
        for key in moviepage.KEYS:
            ident = moviepage.row_id(place, key, SHOW_ID)
            fetch = FETCH_ID + [k for k, _ in SHOW_ROWS].index(key)
            nav = (moviepage.way('onup', [i for earlier in ids[:place][::-1] for i in earlier], '<onup>60</onup>') + moviepage.way('ondown', [i for later in ids[place + 1:] for i in later]) +
                   '<onleft>%d</onleft>' % showpage.PLAY)
            heading = next(r[1] for r in p.INFO_ROWS if r[0] == key)
            out.append(ET.fromstring(moviepage.card_row(
                ident, key, heading, 'Windows_Show_%s' % key, showpage.RIGHT, showpage.RIGHT_W, 30, p.e('Container.Content(seasons) + ' + moviepage.at_place(place, key)), nav,
                ahead=' | Integer.IsGreater(Container(%d).NumItems,0) | Container(%d).IsUpdating' % (fetch, fetch),
                drawn='%s | Integer.IsEqual(Container(%d).NumItems,0) | Container(%d).IsUpdating' % (AWAY_FROM_TOP, ident, ident))))
    return out


# Owner (real mouse, 2026-12-18): a show page showed the PREVIOUS show's picture for a moment. The page is kept in memory (MyVideoNav,
# KEEP_IN_MEMORY) and Kodi keeps drawing the old listing while it fetches the new one (Container.IsUpdating), so the art, the title and the
# plot of the show before are shown until the new show arrives. They are drawn clear until the new listing is there, then fade in: a
# conditional animation, not <visible>, because the plot sits in the page's grouplist and a hidden child would move everything under it.
FRESH = '<animation effect="fade" start="100" end="0" time="150" condition="Container.IsUpdating">Conditional</animation>'


FAVOURITE = ('RunScript(service.kodi.windows.bootstrap,favourite,$ESCINFO[ListItem.TVShowTitle,title=],'
             '$ESCINFO[Container.FolderPath,path=],$ESCINFO[ListItem.Art(tvshow.poster),thumb=])')
COMING = ('RunScript(service.kodi.windows.bootstrap,upcoming,open,tmdb=$INFO[Window(Home).Property(KodiIOS.Bell.Tmdb)],$ESCINFO[ListItem.TVShowTitle,title=])')
CHIP_ID = showpage.CHIPS
BACK_X = 4            # Back's ring is 96 wide from 6 right of here: whole on the screen with air (it was cut by the left edge)
CHIP_LIMIT = 80      # season chips a show can have (long-running shows have dozens of seasons)
# A chip names its season by its place in the whole row (CurrentItem). Its place on the screen (Position) picked another season once either list had scrolled.
CHIP_PICK = ''.join('<onclick condition="Integer.IsEqual(Container(%d).CurrentItem,%d)">SetFocus(50,%d,absolute)</onclick>' % (CHIP_ID, n + 1, n) for n in range(CHIP_LIMIT))
BODY_GROUP = 9561
ROWS_GROUP = 9562    # the rows under the episodes (episode_fit.ROWS_AT)
BODY_HEIGHT = 400000   # never scrolls: taller than any season and every row under it
LIST_TOP, BELOW_GAP = showpage.LIST_TOP, 20


def restyle_list(node):
    """A shared episode list keeps its id, content and navigation; the rows become wide."""
    for tag in ('itemlayout', 'focusedlayout'):
        for old in node.findall(tag):
            node.remove(old)
    node.find('left').text = '0'
    node.find('width').text = str(showpage.RIGHT_W + 2 * showpage.EDGE)
    # The right-click menu is a dialog and cannot read this row: the row says where it is, so the menu opens beside it and the row keeps its rim (board 3).
    ident = node.get('id')
    for text in ('SetProperty(Portrait.MenuRow,%s,home)' % ident, 'SetProperty(Portrait.MenuWide,2,home)', 'ClearProperty(Portrait.MenuShow,home)'):
        ET.SubElement(node, 'onfocus').text = text
    for tag, focused in (('itemlayout', False), ('focusedlayout', True)):
        layout = ET.fromstring('<%s height="%d">%s</%s>' % (tag, ROW_H + (showpage.CHOSEN_MORE if focused else 0), showpage.episode(focused, int(ident)), tag))
        node.append(layout)


# The episode rows of the show before were drawn for 3 to 5 s under the next show's title (PC 2026-12-12: The Simpsons under Orange Is the New Black): the list is held back while its
# rows name a different show from the seasons row. Empty on either side shows the rows as before.
SAME_SHOW = ('String.IsEmpty(Container(50).ListItem.TVShowTitle) | String.IsEmpty(Container(%d).ListItem.TVShowTitle) | '
             'String.IsEqual(Container(50).ListItem.TVShowTitle,Container(%d).ListItem.TVShowTitle)')


# The episodes' address: the season's folder. show_watch adds a number when the list stayed empty, which makes Kodi ask for it again where it is.
EPISODES_FROM = '$INFO[Container(50).ListItem.FolderPath]$INFO[Window(videos).Property(KodiWinReload),&amp;reload=,]'


def left_side(shared):
    """Poster, name, buttons: beside the page that moves, never part of it."""
    play, download = find(shared, showpage.PLAY), find(shared, showpage.DOWNLOAD)
    # The episode you are at (episode_start.py) when it is known; else, and on a downloaded show, what the shared button does.
    at = [('%s' % rule, 'PlayMedia($ESCINFO[%s])' % (showpage.AT % 'Path')) for rule in (showpage.AT_60, showpage.AT_52)]
    rest = [(' + '.join('[%s]' % c for c in (when, '![%s]' % showpage.HAS_AT) if c), action) for when, action in clicks(play)]
    shown = find(shared, 9900).findtext('visible')
    group = ET.fromstring('<control type="group"><left>-420</left><top>0</top><width>%d</width><bottom>0</bottom><visible>%s</visible>%s%s</control>' % (W, p.e(shown), showpage.side(
        at + rest, either_play(shared), clicks(download), download.findtext('visible'), FAVOURITE, COMING, p.bell_shown(), FRESH), showpage.coming()))
    sync = next((n.text for n in play.findall('onfocus')), None)      # the shared Play asks for the show's state when it is reached
    if sync:
        ET.SubElement(find(group, showpage.PLAY), 'onfocus').text = sync
    return group


def season_menu(shared, page):
    """The pill of a season opened as its own page keeps the shared season menu (9005)."""
    for item in find(shared, showpage.SEASON).findall('onclick'):
        find(page, showpage.SEASON).append(deepcopy(item))


def show_list(shared_page):
    """The page that takes the shared vertical scroller's place (same id, same visibility): the right column. One group the service moves (page_scroll): the season pills, then a
    grouplist too tall ever to scroll that stacks every episode (episode_fit.py sets the height) and the rows below. Its height is also why the mouse reaches a row that is partly
    below the screen: a grouplist only passes the mouse to a child wholly inside its own box."""
    shared = shared_page
    old = find(shared, 9900)
    page = ET.Element('control', {'type': 'group', 'id': '9900'})
    for tag, text in (('left', '-420'), ('top', '0'), ('width', str(W)), ('bottom', '0')):
        ET.SubElement(page, tag).text = text
    page.append(deepcopy(old.find('visible')))
    page.append(ET.fromstring(showpage.ASIDE))
    page.extend(parse(showpage.pills(CHIP_PICK, SAME_SHOW % (CHIP_ID, CHIP_ID), '$INFO[Container.FolderPath]')))
    season_menu(shared, page)
    wide = showpage.RIGHT_W + 2 * showpage.EDGE
    lists = ET.Element('control', {'type': 'grouplist', 'id': str(BODY_GROUP)})
    for tag, text in (('left', str(showpage.RIGHT - showpage.EDGE)), ('top', str(LIST_TOP)), ('width', str(wide)), ('height', str(BODY_HEIGHT)), ('orientation', 'vertical'), ('itemgap', '0'),
                      ('usecontrolcoords', 'true')):
        ET.SubElement(lists, tag).text = text
    for ident in (50, 60, 52):
        node = deepcopy(find(old, ident))
        if ident == 50:
            # The phone's own season list: it feeds the episodes and takes the season chips' clicks, but is never seen on the PC, where its pills lay over Back (page check,
            # 2026-12-27; in 1.3 too). Off the screen rather than hidden: hidden, it would stop being the page's view.
            node.find('left').text = str(-2 * W)
            for tag in ('onup', 'ondown'):     # unseen, so a key pressed while the page still loads must lead to something with a ring
                for o in node.findall(tag):
                    node.remove(o)
            node.append(ET.fromstring('<onup>9001</onup>'))
            node.append(ET.fromstring('<ondown condition="Control.IsVisible(60)">60</ondown>'))
            node.append(ET.fromstring('<ondown>9002</ondown>'))
        if ident != 50:
            restyle_list(node)
            node.find('height').text = str(BODY_HEIGHT)   # so tall it never scrolls by itself: Kodi counts its rows per page once (episode_fit.py)
            # Keep the provider container alive while its old rows belong to
            # another show. Hiding the container also stops its dynamic content
            # from updating, leaving a blank list until show_watch navigates away.
            # Hide only the rendered rows; the container can fetch the new season.
            for layout in (node.find('itemlayout'), node.find('focusedlayout')):
                guard = ET.Element('control', {'type': 'group'})
                ET.SubElement(guard, 'visible').text = SAME_SHOW % (int(ident), int(ident))
                guard.extend(list(layout))
                for child in list(layout):
                    layout.remove(child)
                layout.append(guard)
            if ident == 60:
                # Owner 2026-12-18 (C.I.D. opened with Squid Game's episodes): while the page's listing is still the show before (Container.IsUpdating) the season row
                # names that show too, so SAME_SHOW passes; then the new season's rows take a few seconds (1547 for C.I.D.) while Kodi keeps the old ones
                # (Container(60).IsUpdating). The list is drawn clear for both, not hidden: hiding it would move the page and stop its content updating.
                node.append(ET.fromstring('<animation effect="fade" start="100" end="0" time="150" condition="Container.IsUpdating | Container(60).IsUpdating">Conditional</animation>'))
            for tag in ('onup', 'ondown', 'onleft', 'onright'):
                for o in node.findall(tag):
                    node.remove(o)
            # Up from the first episode: the season pills. Down from the last: the first row below that has something in it. Left: the buttons. Right: the white row's round button.
            down = moviepage.way('ondown', [i for place in moviepage.row_ids(SHOW_ID) for i in place]) if ident == 60 else ''
            node.extend(parse('<onup>%d</onup>%s<onleft>%d</onleft><onright condition="Control.IsVisible(9120)">%d</onright>'
                              % (CHIP_ID if ident == 60 else showpage.SEASON, down, showpage.PLAY, showpage.ROW_BUTTON)))
        if ident == 60:
            node.find('content').text = EPISODES_FROM.replace('&amp;', '&')
            # PC 2026-12-18 (Squid Game: Down on the last episode threw the page back to its top): a grouplist rewrites the Up / Down of each DIRECT child to
            # its neighbours when the page loads (Kodi CGUIControlGroupList::AddControl), so list 60's own Up / Down became 50 and 52, two view lists, and
            # Kodi sends focus on a view list to the season list 50 (the 'focus left on the hidden season list' rescues). Inside a group the list keeps them;
            # the grouplist spaces the page by the group's height, which episode_fit sets with the list's.
            group = ET.Element('control', {'type': 'group', 'id': str(EPISODES_GROUP)})
            for tag, text in (('left', '0'), ('top', '0'), ('width', str(wide)), ('height', str(ROW_H * 4))):
                ET.SubElement(group, tag).text = text
            group.append(deepcopy(node.find('visible')))
            group.append(node)
            node = group
        (page if ident == 50 else lists).append(node)
    page.append(lists)
    # The rows sit in their own group ON TOP of the episodes, moved under the last one by episode_fit. Inside the grouplist the episode list, laid out 400000 high, took every
    # click and hover meant for them (seen in Kodi 2026-12-26: a pointer on a poster or an arrow focused list 60). Until it is placed it waits far below the screen.
    layer = ET.Element('control', {'type': 'group', 'id': str(ROWS_GROUP)})      # a plain group: Kodi's Python getControl does not know grouplists (RuntimeError)
    for tag, text in (('left', '0'), ('top', str(BODY_HEIGHT)), ('width', str(W)), ('height', str(BODY_HEIGHT))):
        ET.SubElement(layer, tag).text = text
    rows = ET.SubElement(layer, 'control', {'type': 'grouplist'})
    for tag, text in (('left', '0'), ('top', '0'), ('width', str(W)), ('height', str(BODY_HEIGHT)), ('orientation', 'vertical'), ('itemgap', '0'), ('usecontrolcoords', 'true')):
        ET.SubElement(rows, tag).text = text
    rows.extend(below())
    page.append(layer)
    page.append(ET.fromstring(showpage.row_button(COMING)))
    return page


def below_heights():
    """How tall each row under the episodes is, from the generated rows themselves."""
    return [int(node.findtext('height')) for node in below() if node.get('type') == 'group']

BARS = ((9900, 9990), (51, 9991), (53, 9992))     # (scrolling control, its scroll bar)
# Owner 2026-12-20 (#194, "it like has 2 of them", "we need one main bar"): e06479e6 swapped in the episode list's own bar whenever an episode had focus, and with the
# trackpad focus lands on the episodes and leaves them all the time, so two bars of different length traded places. One bar: the page's, sized by the whole page,
# hidden while a show is still loading so it never jumps in sight.
# Owner 2026-12-20 (#196, "the drag bar still changes sizes when i open a show ... not nearly as bad"): the page still grew after the bar appeared, when episode_fit sized
# the episode block (every 0.5 s). The bar waits for episode_fit's mark for this list. Owner 2026-12-20 ("drag bar missing at start"): waiting for the rows below as well
# kept it away for seconds on a slow TMDb answer; the rows keep their place while they load (late_rows), so the bar does not wait for them.
FITTED = '[String.IsEqual(Window(videos).Property(KodiWinFitted),Container(60).FolderPath) | String.IsEqual(Window(videos).Property(KodiWinFitted),Container(52).FolderPath)]'
# List 60 counts on the show page only: on a season's own page it is hidden, and a hidden list may say for good that it is updating (small Kodi, 2027-01-01: a season of 3
# episodes opened after a show of 120 had no bar, 5 of 5).
PAGE_BAR_SETTLED = ' + !Container.IsUpdating + [!Container.Content(seasons) | !Container(60).IsUpdating] + ' + FITTED
# Owner 2026-12-15 ("one smooth page"): the episodes are one tall list inside the page's scroller, so the page scrolls as a whole (title block, season chips, every episode) and the bar
# follows the page. A list that scrolled inside the page left the title block and the bar separate from the episodes.
EPISODES_GROUP = 9560   # the group round list 60 (episode_fit.WRAP)


def pin_to_canvas(node):
    """Owner 2026-12-21 (3:2 laptop, "focus the remaining 3:2 stuff"): on the 1280 canvas the show page stopped 200 units above the bottom. The page, its holder, its bar and
    the mouse door end at the canvas bottom instead of a fixed 1080 (ui/screenshape.py: on 16:9 nothing changes)."""
    height = node.find('height')
    if height is not None and height.text == str(H) and (node.findtext('top') or '0') == '0':
        node.remove(height)
        ET.SubElement(node, 'bottom').text = '0'


def scroll_bar(ident, visible, extra=''):
    """A slim vertical bar at the right edge, as on Home and the other wide pages (home.scrollbar): the mouse drags or clicks it, the wheel scrolls the list it is linked to."""
    tex = lambda tag, colour: '<%s colordiffuse="%s">%swhite.png</%s>' % (tag, colour, p.MEDIA, tag)
    return ET.fromstring('<control type="scrollbar" id="%d"><left>1902</left><top>130</top><width>10</width><bottom>10</bottom>%s%s%s<textureslidernib /><textureslidernibfocus />'
                         '<orientation>vertical</orientation><showonepage>false</showonepage><visible>%s</visible>%s</control>'
                         % (ident, tex('texturesliderbackground', '12FFFFFF'), tex('texturesliderbar', '55FFFFFF'), tex('texturesliderbarfocus', 'CCFFFFFF'), visible.replace('&', '&amp;'), extra))


def add_bars(root):
    """Item C (owner 2026-12-14: "a scroll bar for fluid scrolling"): the show page (episodes), the plain list 51 (search results, Library lists) and the poster grid 53 (genre grid,
    results) each get a bar bound to them with `pagecontrol`, shown with the control, and a smooth scroll time. Returns how many were added."""
    holder, added = root.find('controls'), 0
    for target, bar in BARS:
        node = next((n for n in root.iter('control') if n.get('id') == str(target)), None)
        if node is None or holder is None or any(n.get('id') == str(bar) for n in root.iter('control')):
            continue
        visible = node.findtext('visible') or 'true'
        if target == 9900:                    # the show page is not a scroller: its bar is a picture the service sizes and drags (page_scroll)
            # Board settings-21 (ui/scrollbars.py restyle_one): 18 wide with round ends on a faint track; 8 clear on each side of the picture.
            for ident, top, height, colour in ((0, 40, None, '1AFFFFFF'), (bar, 40, 120, '73FFFFFF')):
                size = '<bottom>10</bottom>' if height is None else '<height>%d</height>' % height
                part = ET.fromstring('<control type="image"><left>1886</left><top>%d</top><width>34</width>%s<texture colordiffuse="%s" border="8,9,8,9">special://skin/extras/portrait/bar_18.png</texture>'
                                     '<animation effect="fade" start="0" end="100" time="200">Visible</animation></control>' % (top, size, colour))
                if ident:
                    part.set('id', str(ident))
                ET.SubElement(part, 'visible').text = '[%s]%s + !String.IsEmpty(Window(videos).Property(KodiWinLong)) + !%s' % (visible, PAGE_BAR_SETTLED, showpage.OPEN)
                holder.append(part)
            added += 1
            continue
        for old in node.findall('pagecontrol'):
            node.remove(old)
        ET.SubElement(node, 'pagecontrol').text = str(bar)
        if node.find('scrolltime') is None:
            ET.SubElement(node, 'scrolltime', {'tween': 'cubic', 'easing': 'out'}).text = '300'
        holder.append(scroll_bar(bar, visible))
        added += 1
    return added


WASH_ART = ('ListItem.Art(tvshow.fanart)', 'ListItem.Art(fanart)', 'Container.Art(tvshow.fanart)', 'Container.Art(fanart)')      # page_wash.py SHOW_ART


def add_cover(root, scroller):
    """Covers the show scroller while a page left scrolled down settles. Once only: a page that already has the cover is left alone."""
    if any(n.text == 'ClearProperty(KodiWinSettled,videos)' for n in root.findall('onload')):
        return
    # The bounce (owner 2026-12-17, repro with 100 ms screenshots: Naruto opened showing episodes 16-20, then slid up to the title): the page is kept in memory and its scroller keeps the
    # offset it had when the person left it, until the alarms above move focus to Back and Play. When the page was left scrolled down (not on the title block) it is covered
    # until showtop has moved focus and the scroll has finished (KodiWinSettled); a page left on its title block, or coming back from the player, is never covered. A 5 s alarm lifts the cover
    # even if the script never runs.
    title = ' | '.join('Control.HasFocus(%d)' % i for i in showpage.SIDE_IDS + (CHIP_ID,))
    ET.SubElement(root, 'onload').text = 'ClearProperty(KodiWinSettled,videos)'
    # Back from the player no script runs, so the cover is lifted here. Its own "not from the player" test below is true again by the time the page draws: the page was
    # black for the whole 5 s after every video (photographed, 2026-12-27).
    ET.SubElement(root, 'onload', {'condition': 'Window.Previous(fullscreenvideo) | Window.Previous(videoosd)'}).text = 'SetProperty(KodiWinSettled,1,videos)'
    ET.SubElement(root, 'onload').text = 'AlarmClock(KodiWinSettle,SetProperty(KodiWinSettled,1,videos),00:05,silent)'
    ET.SubElement(root, 'onunload', {'condition': title}).text = 'ClearProperty(KodiWinStale,videos)'
    ET.SubElement(root, 'onunload', {'condition': '![%s]' % title}).text = 'SetProperty(KodiWinStale,1,videos)'
    # The page's own background over the scroller, shown by the same condition. (A zero-length fade animation was tried first on the Test Build: it covered the page but never lifted.)
    cond = '!String.IsEmpty(Window(videos).Property(KodiWinStale)) + String.IsEmpty(Window(videos).Property(KodiWinSettled)) + !Window.Previous(fullscreenvideo) + !Window.Previous(videoosd)'
    cover = ET.fromstring('<control type="group"><left>-420</left><top>0</top><width>%d</width><bottom>0</bottom><visible>[%s] + %s</visible>%s</control>'
                          % (W, p.e(scroller.findtext('visible')), cond, moviepage.wash(*WASH_ART)))
    for parent in root.iter():
        if scroller in list(parent):
            parent.insert(list(parent).index(scroller) + 1, cover)
            break


def place(page_xml):
    """The column.py-placed MyVideoNav page with its show scroller replaced by the wide show page."""
    root = ET.fromstring(page_xml)
    column = None
    for node in root.iter('control'):
        for child in list(node):
            if child.tag == 'control' and child.get('id') == '9900':
                column, old = node, child
    if column is None:
        raise ValueError('The show scroller 9900 is missing from the generated page')
    pin_to_canvas(column)
    new = show_list(column)
    # PC hot-edit (round 5): the grouplist only scrolls to Play when focus MOVES INTO it from outside; a SetFocus made while the page loads does not scroll it, and Kodi
    # puts focus on the episode list after the folder has loaded. So at 3 s focus goes to Back (outside the list), at 4 s to Play: the page jumps to its title block.
    for text in ('AlarmClock(KodiWinTopA,RunScript(service.kodi.windows.bootstrap,showfocus,9001),00:03,silent)', 'AlarmClock(KodiWinTopB,RunScript(service.kodi.windows.bootstrap,showfocus,9002),00:04,silent)',
                 'RunScript(service.kodi.windows.bootstrap,showtop)'):   # the script waits for the page to load: from Home it loads after 4 s (PC 2026-12-12)
        # Item E (log 2026-12-14 08:22:04: focus 52, 9002, 52, 9002 in 2.4 s): the window loads again when a video stops, and these ran again 3 and 4 s later over the person's own focus.
        # They are for opening the page only, so they are skipped when the page comes back from the player.
        ET.SubElement(root, 'onload', {'condition': '!Window.Previous(fullscreenvideo) + !Window.Previous(videoosd)'}).text = text
    for name in ('KodiWinSlid', 'KodiWinUpcoming'):
        ET.SubElement(root, 'onload', {'condition': '!Window.Previous(fullscreenvideo) + !Window.Previous(videoosd)'}).text = 'ClearProperty(%s,videos)' % name
    is_show = new.findtext('visible')
    # The window-level fade at the top drew a black bar over the first episode row: it is for the plain lists and the poster grid.
    for holder in root.iter():
        for child in list(holder):
            if child.tag == 'control' and child.get('type') == 'image' and 'fade_down.png' in (child.findtext('texture') or '') and child.find('visible') is None:
                ET.SubElement(child, 'visible').text = '![%s]' % is_show
    for node in root.iter('control'):                      # Back: at the page's left edge, not inside the phone column; on a show at the board's place
        if node.get('type') == 'group' and any(c.get('id') == '9001' for c in node.findall('control')):
            node.find('left').text = str(BACK_X - 420)
            find(node, 9001).extend(parse(showpage.go('onright', *showpage.RIGHTWARD)))
            for image in [c for c in node.findall('control') if c.get('type') == 'image']:      # the bare arrow is the plain lists'
                seen = image.find('visible')
                if seen is None:
                    ET.SubElement(image, 'visible').text = '![%s]' % is_show
                else:
                    seen.text = '[%s] + ![%s]' % (seen.text, is_show)
            # the movie page's round one, at the board's 44, 40
            node.append(ET.fromstring('<control type="group"><left>%d</left><top>%d</top><width>64</width><height>64</height><visible>%s</visible>%s</control>'
                                      % (44 - BACK_X, 40 - int(node.findtext('top')), p.e(is_show), moviepage.back_face(9001))))
    for image in column.findall('control'):      # the phone page's own black ground would cover the soft picture
        if image.get('type') == 'image' and image.findtext('texture', '').endswith('white.png') and image.find('visible') is None:
            ET.SubElement(image, 'visible').text = '![%s]' % is_show
    drop_phone_bell(root)
    side = left_side(column)
    column[list(column).index(old)] = new
    add_cover(root, new)
    column.insert(list(column).index(new) + 2, side)
    backdrop = '<control type="group"><visible>%s</visible>%s</control>' % (p.e(is_show), moviepage.wash(*WASH_ART))
    root.find('controls').insert(list(root.find('controls')).index(next(n for n in root.find('controls') if column in n.iter())), ET.fromstring(backdrop))
    clear_plain_list(root)
    root.find('controls').extend(row_fetchers())
    add_bars(root)
    return ET.tostring(root, encoding='unicode')


def drop_phone_bell(root):
    """The phone's bell (9004, top right) goes: the PC has its own beside Download, so a show with something to come showed two (HOME PC, 2027-01-01)."""
    for holder in root.iter():
        for group in list(holder):
            if group.tag == 'control' and group.get('type') == 'group' and any(c.get('id') == '9004' for c in group.findall('control')):
                holder.remove(group)


# Sir 2026-12-26: a show's listing that Kodi holds without its kind drew the skin's plain list ("Season 1, Season 2") after Stop. show_watch.py asks for it again; meanwhile the
# plain list is drawn clear (not hidden: it keeps the focus, so Back still works), and it is drawn again if the listing cannot be put right (KodiWinBare).
BARE = ('String.IsEqual(Container.PluginName,plugin.video.themoviedb.helper) + [String.Contains(Container.FolderPath,info=seasons) | String.Contains(Container.FolderPath,info=episodes)]'
        ' + String.IsEmpty(Window(videos).Property(KodiWinBare))')


def clear_plain_list(root):
    ET.SubElement(find(root, 51), 'animation', {'effect': 'fade', 'start': '100', 'end': '0', 'time': '0', 'condition': BARE}).text = 'Conditional'


# Touch, 1.6: Kodi gives a list that runs down every swipe along it, and the two episode lists are too tall to move, so a finger on an episode did nothing (made-up finger,
# 2027-01-01). A panel of one column looks the same and keeps only sideways swipes: up and down reaches input_feel.py, which scrolls the page. But in a panel a held arrow key
# does not speed up, so only a page opened after a finger was used (input_feel.FingerMark) is a panel; for mouse, keys and remote it is the same list as ever. Kodi asks the
# condition each time the window opens and takes the first type and orientation it finds.
# At its ends a panel also asks its ways out at every repeat of a held key and ran on, from the last episode to the first and up to the title. While a key is held
# (input_feel.HeldArrow) the first way out Kodi finds leads to a control that is not there, and the ring stays, as on the list.
FINGER = 'String.IsEqual(Window(home).Property(Windows.Finger),1)'
FINGER_LIST = 'Windows_Finger_List'
HELD = 'String.IsEqual(Window(home).Property(Windows.KeyHeld),1)'
NOWHERE = 9599


def finger_lists(skin):
    """The build's last word on this page: every other step looks for these two by their type. Returns their ids."""
    target = Path(skin) / '1080i' / 'MyVideoNav.xml'
    tree, done = ET.parse(target), []
    for node in tree.getroot().iter('control'):
        if node.get('id') in ('60', '52') and node.get('type') == 'list':
            kind = ET.Element('type')
            kind.text = node.attrib.pop('type')
            either = ET.Element('include', {'condition': FINGER})
            either.text = FINGER_LIST
            node.insert(0, kind)
            node.insert(0, either)
            done.append(node.get('id'))
    if sorted(done) != ['52', '60']:
        raise ValueError('MyVideoNav.xml changed: episode lists found %s' % done)
    tree.write(target, encoding='utf-8', xml_declaration=True)
    return done


def install(skin):
    skin = Path(skin)
    target = skin / '1080i' / 'MyVideoNav.xml'
    if not target.is_file():
        raise ValueError('Place the shared MyVideoNav page first (column.install)')
    target.write_text(place(target.read_text(encoding='utf-8')), encoding='utf-8')
    media = skin / 'extras' / 'portrait'
    media.mkdir(parents=True, exist_ok=True)
    moviepage.install(skin)
    (media / title.RING).write_bytes(title.ring_picture())
    for name, data in row_pictures().items():
        (media / name).write_bytes(data)
    (skin / '1080i' / 'Includes_WindowsShow.xml').write_text(variables(), encoding='utf-8')
    includes = ET.parse(skin / '1080i' / 'Includes.xml')
    root = includes.getroot()
    if not any(n.tag == 'include' and n.get('file') == 'Includes_WindowsShow.xml' for n in root):
        root.insert(0, ET.Element('include', {'file': 'Includes_WindowsShow.xml'}))
        includes.write(skin / '1080i' / 'Includes.xml', encoding='utf-8', xml_declaration=True)
    return ['MyVideoNav.xml']
