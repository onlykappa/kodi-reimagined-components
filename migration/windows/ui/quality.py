"""Windows: the quality card, All sources and Opening (boards v1.7 custom-07 and custom-11, approved by Sir on 2027-01-01).

The page shared with Stream or Download (playpage.py): the poster stands still and the right side has one row for each quality, with the picture and the sound its file has and its size. The best fit
is the green row. "All sources" (only with the Streaming switch on) lists every file. After a tap the chosen row stays, the others go, and the circle turns until the picture is there.
Keeps the shared contract (pages.stream_quality_sheet): rows 9801 to 9804 (4K, 1080p, 720p, SD), Cancel 9811 (9813 while one is opening), a tap beside them 9812, the place of a download 9814, the
messages of cardmessages.py, and the window properties stream_quality.Sheet.props fills. Windows only: All sources 9815, its list 9850, filters 9851 to 9855, its Back 9856, and the three
buttons when no file of a quality opened: 9861 Try again, 9862 Choose another quality, 9863 Cancel.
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
import cardmessages as cm
import playpage as pp
from cardmessages import empty, has, is_, prop

CANCEL, OUTSIDE, BUSY_CANCEL, CHANGE, ALL = 9811, 9812, 9813, 9814, 9815
LIST, FILTERS, LIST_BACK, BAR = 9850, (9851, 9852, 9853, 9854, 9855), 9856, 9857
AGAIN, OTHER, STOP = 9861, 9862, 9863
GREEN = p.GREEN
# The board's tops, with the button All sources; without it everything above it stands 46 lower and everything under it 46 higher.
TITLE, FIRST, STEP, ROW_H, MORE, LAST, FOOT, CLOSER = 63, 246, 132, 118, 794, 886, 984, 46
OPEN_TITLE, OPEN_ROW, CIRCLE, WORDS, OPEN_LAST, NEXT = 165, 348, 528, 722, 839, 24      # opening; a next version: the upper part NEXT higher, Cancel NEXT lower
MOVE = 280      # ms: the chosen row goes to its place
CARD, BUSY = empty('msg'), has('busy')
NO_MORE = empty('more')


def row(n):
    """One quality: its name, what the file's own name says about picture and sound, its size."""
    q, top, ident = 'q.%d.' % n, FIRST + (n - 1) * STEP, 9800 + n
    best, chosen = pp.both(is_(q + 'kind', 'best'), empty('next')), has(q + 'on')
    here = pp.both(pp.remote(ident), pp.no(BUSY))
    info = lambda key: 'Window().Property(%s%s)' % (q, key)

    def words(ink, soft, cond):
        return pp.group(0, 0, pp.WIDE, ROW_H, pp.label(44, 0, 220, ROW_H, prop(q + 'label'), 'wd_page', ink) + pp.line_marks(274, ROW_H, info('mw'), info('mi'), ink) +
                        pp.label(pp.WIDE - 44 - 520, 0, 520, ROW_H, prop(q + 'size'), 'wd_v12_tip', soft, 'right'), cond, pp.dimmed(has(q + 'off'), 38))
    up = [('', ident - 1)] if n > 1 else []
    down = [('', ident + 1)] if n < 4 else [(NO_MORE, CANCEL), ('', ALL)]
    body = (pp.group(0, 0, pp.WIDE, ROW_H, pp.face(0, 0, pp.WIDE, ROW_H, 26, here, GREEN, scale=1.035, gap=3, always=True), best) +
            pp.group(0, 0, pp.WIDE, ROW_H, pp.face(0, 0, pp.WIDE, ROW_H, 26, here, pp.GLASS_MORE, scale=1.035, gap=3, shade=False), pp.no(best)) +
            words(pp.BLACK, pp.part('BF', pp.BLACK), best) + words(p.WHITE, pp.SOFT, pp.no(best)) + pp.touch(ident, 0, 0, pp.WIDE, ROW_H, pp.nav(up=up, down=down), pp.no(BUSY)))
    goes = pp.both(BUSY, pp.no(chosen))
    return pp.group(pp.X, top, pp.WIDE, ROW_H, body, extra=pp.fade(goes, 180) + pp.slide(70, 0, goes, 220) + pp.slide(0, OPEN_ROW - top, pp.both(BUSY, chosen, has('more')), MOVE) +
                    pp.slide(0, OPEN_ROW - CLOSER - top, pp.both(BUSY, chosen, NO_MORE), MOVE) + pp.slide(0, -NEXT, has('next'), MOVE))


def titled():
    """The title, in every state of the card."""
    lower = pp.slide(0, CLOSER, NO_MORE)
    return pp.group(0, 0, pp.W, pp.H, pp.heading(prop, TITLE), pp.both(pp.no(is_('msg', 'text')), pp.no(is_('msg', 'list')), pp.no(is_('view', 'all'))),
                    lower + pp.slide(0, OPEN_TITLE - TITLE, pp.both(BUSY, has('more')), MOVE) + pp.slide(0, OPEN_TITLE - CLOSER - TITLE, pp.both(BUSY, NO_MORE), MOVE) +
                    pp.slide(0, -NEXT, has('next'), MOVE) + pp.slide(0, 184 - TITLE, pp.both(pp.no(CARD), has('more'))) + pp.slide(0, 184 - CLOSER - TITLE, pp.both(pp.no(CARD), NO_MORE)))


def card_state():
    rows = pp.group(0, 0, pp.W, pp.H, ''.join(row(n) for n in (1, 2, 3, 4)), extra=pp.slide(0, CLOSER, NO_MORE))
    said = lambda state: pp.both(has('say'), is_('say_state', state))
    line = (pp.label(pp.X, FOOT, pp.WIDE, 34, prop('note'), 'wd_v12_small', pp.FAINT, 'center', empty('say')) +
            pp.label(pp.X, FOOT, pp.WIDE, 38, prop('say'), 'wd_s_label', p.WHITE, 'center', said('warn')) +
            '<control type="grouplist"><left>%d</left><top>%d</top><width>%d</width><height>39</height><orientation>horizontal</orientation><align>center</align><itemgap>14</itemgap>'
            '<usecontrolcoords>true</usecontrolcoords>%s<control type="group"><width>28</width><height>39</height>%s</control><control type="label"><width>auto</width><height>39</height>'
            '<font>wd_s_label</font><textcolor>%s</textcolor><aligny>center</aligny><label>%s</label>%s</control></control>'
            % (pp.X, FOOT, pp.WIDE, pp.vis(said('busy')), pp.circle(0, 5, 28), p.WHITE, prop('say'), pp.ONE_LINE))
    change = (pp.picture(pp.MIDDLE - 360, FOOT - 8, 720, 50, 'pl_r25.png', pp.GLASS_MORE, pp.both(pp.remote(CHANGE), has('save')), 25) +
              pp.touch(CHANGE, pp.MIDDLE - 360, FOOT - 8, 720, 50, pp.nav(up=[('', CANCEL)]), has('save')))
    above = [(NO_MORE, 9804), ('', ALL)]
    foot = pp.group(0, 0, pp.W, pp.H,
                    pp.capsule(ALL, MORE, 'All sources', pp.remote(ALL), pp.nav(up=[('', 9804)], down=[('', CANCEL)]), p.WHITE, pp.GLASS_MORE, cond=has('more')) +
                    pp.cancel(CANCEL, LAST, pp.remote(CANCEL), pp.nav(up=above, down=[(has('save'), CHANGE), ('', 'noop')])) + change + line,
                    pp.no(BUSY), pp.slide(0, -CLOSER, NO_MORE))
    words = pp.part('99', p.WHITE)
    opening = pp.group(0, 0, pp.W, pp.H,
                       pp.group(0, 0, pp.W, pp.H, pp.circle(pp.MIDDLE - 80, CIRCLE, 160, small=False) +
                                pp.label(pp.X, WORDS, pp.WIDE, 62, prop('busy_word'), 'wd_p2p_head', align='center', cond=empty('next')) +
                                pp.label(pp.X, WORDS, pp.WIDE, 62, 'Trying the next version', 'wd_p2p_head', align='center', cond=has('next')) +
                                pp.label(pp.X, WORDS + 66, pp.WIDE, 40, prop('next.line'), 'wd_v12_text', words, 'center', has('next')), extra=pp.slide(0, -NEXT, has('next'), MOVE)) +
                       pp.cancel(BUSY_CANCEL, OPEN_LAST, pp.remote(BUSY_CANCEL), pp.nav(), 480, move=pp.slide(0, NEXT, has('next'), MOVE)),
                       BUSY, '<animation effect="fade" start="0" end="100" time="220" delay="60">Visible</animation>')
    return pp.group(0, 0, pp.W, pp.H, rows + foot + opening, pp.both(CARD, pp.no(is_('view', 'all'))))


def ended_state():
    """No file of a quality opened, or nothing was found at all (then only Cancel stands under it)."""
    box = (pp.picture(pp.X, 367, pp.WIDE, 235, 'pl_r28.png', pp.GLASS, border=28) + pp.label(pp.X + 30, 418, pp.WIDE - 60, 72, prop('msg.h'), 'wd_v12_head', align='center') +
           pp.label(pp.X + 30, 498, pp.WIDE - 60, 44, prop('msg.b'), 'wd_v12_tip', pp.SOFT, 'center'))
    again, other = has('msg.b1'), has('msg.b2')
    buttons = (pp.capsule(AGAIN, 636, prop('msg.b1'), pp.remote(AGAIN), pp.nav(down=[(other, OTHER), ('', STOP)]), p.WHITE, pp.GLASS_MORE, 480, cond=again) +
               pp.capsule(OTHER, 728, prop('msg.b2'), pp.remote(OTHER), pp.nav(up=[('', AGAIN)], down=[('', STOP)]), p.WHITE, pp.GLASS_MORE, 480, cond=other) +
               pp.cancel(STOP, 820, pp.remote(STOP), pp.nav(up=[(other, OTHER), (again, AGAIN), ('', 'noop')]), 480,
                         move=pp.slide(0, -92, empty('msg.b2')) + pp.slide(0, -92, empty('msg.b1'))))
    return pp.group(0, 0, pp.W, pp.H, box + buttons, is_('msg', 'ended'))


# ---- All sources ---------------------------------------------------------------------------------------------------------------------------------------

LINE_X, LINE_W, LINE_TOP, LINE_GAP = 130, 1660, 202, 10      # the board's list
EDGE = 30                                                    # room round a row for its shadow, inside the list
MARKS_AT = 230                                               # where a row's marks begin
CHIPS = (('All', 106), ('4K', 112), ('1080p', 162), ('720p', 144), ('SD', 108))


def source(focused):
    """One file. The one the remote is on is white, a little higher, and says the file's own name."""
    h = 142 if focused else 112
    ink, soft = (pp.BLACK, pp.SOFT_DARK) if focused else (p.WHITE, pp.part('8C', p.WHITE))
    x, y, end = EDGE, 12, EDGE + LINE_W - 40
    out = ((pp.picture(x - 72, y - 38, LINE_W + 144, h + 120, 'pl_under.png', border=70) + pp.picture(x - 12, y - 1, LINE_W + 24, h + 2, 'pl_r24.png', p.WHITE, border=24)) if focused else
           pp.picture(x, y, LINE_W, h, 'pl_r24.png', pp.part('12', p.WHITE), border=24))
    line_y, line_h = (y + 24, 50) if focused else (y, h)
    out += pp.label(x + 40, y, 180, h, '$INFO[ListItem.Label]', 'wd_v12_title', ink)
    out += pp.marks(x + MARKS_AT, line_y, line_h, 'ListItem.Property(mk)', 'ListItem.Property(mi)', ink)
    out += pp.label(x + MARKS_AT, line_y, 1000, line_h, '$INFO[ListItem.Property(note)]', 'wd_v12_small', soft)
    if focused:
        out += pp.label(x + MARKS_AT, y + 80, 1040, 36, '$INFO[ListItem.Property(file)]', 'wd_caption', soft)
    top = y + (h - 76) // 2
    out += pp.label(end - 400, top, 400, 45, '$INFO[ListItem.Label2]', 'wd_heading', ink, 'right')
    out += pp.label(end - 400, top + 44, 400, 32, '$INFO[ListItem.Property(who)]', 'wd_caption', soft, 'right')
    return out


def all_state():
    back_on = pp.remote(LIST_BACK)
    head = (pp.picture(LINE_X - 26, 56, 500, 80, 'pl_o24_4.png', p.WHITE, back_on, 33) + pp.label(LINE_X, 60, 60, 72, '\u2039', 'wd_title') + pp.label(LINE_X + 57, 60, 850, 72, 'All sources', 'wd_title') +
            pp.label(LINE_X, 130, 960, 42, prop('list.sub'), 'wd_v12_tip', pp.SOFT) + pp.touch(LIST_BACK, LINE_X - 26, 56, 500, 110, pp.nav(right=[('', FILTERS[0])], down=[('', LIST)])))
    wide = sum(w for _, w in CHIPS) + 4 * (len(CHIPS) - 1) + 12
    x = LINE_X + LINE_W - wide
    chips = pp.picture(x, 101, wide, 72, 'pl_r36.png', pp.GLASS, border=36)
    x += 6
    for n, (name, w) in enumerate(CHIPS):
        ident, on = FILTERS[n], is_('filter', str(n))
        chips += pp.group(x, 107, w, 60, pp.picture(0, 0, w, 60, 'pl_r30.png', p.WHITE, on, 30) + pp.picture(-9, -9, w + 18, 78, 'pl_o30_4.png', p.WHITE, pp.remote(ident), 39) +
                          pp.label(0, 0, w, 60, name, 'wd_s_label', pp.BLACK, 'center', on) + pp.label(0, 0, w, 60, name, 'wd_s_label', pp.part('B3', p.WHITE), 'center', pp.no(on)) +
                          pp.touch(ident, 0, 0, w, 60, pp.nav(left=[('', FILTERS[n - 1] if n else LIST_BACK)], right=[('', FILTERS[n + 1])] if n + 1 < len(CHIPS) else [], down=[('', LIST)])),
                          extra=pp.dimmed(pp.both(has('filter.%d.off' % n), pp.no(on)), 38))
        x += w + 4
    step = 112 + LINE_GAP
    high = 7 * step + 26      # room for six rows with the chosen one among them (a seventh needs 30): the next one is drawn under the fade at the foot, the chosen one never is
    files = ('<control type="list" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height>%s<orientation>vertical</orientation><pagecontrol>%d</pagecontrol>'
             '<scrolltime tween="cubic" easing="out">200</scrolltime><itemlayout width="%d" height="%d">%s</itemlayout><focusedlayout width="%d" height="%d" condition="%s">%s</focusedlayout>'
             '<focusedlayout width="%d" height="%d">%s</focusedlayout></control>'      # the remote is on a filter: no row looks chosen
             % (LIST, LINE_X - EDGE, LINE_TOP - 12, LINE_W + 2 * EDGE, high, pp.nav(up=[('', FILTERS[0])], left=[('', LIST_BACK)]), BAR,      # no way to the thin bar: it has no ring, it is for the mouse and the finger
               
                LINE_W + 2 * EDGE, step, source(False), LINE_W + 2 * EDGE, step + 30, pp.remote(LIST, BAR), source(True), LINE_W + 2 * EDGE, step, source(False)))
    bar = ('<control type="scrollbar" id="%d"><left>1860</left><top>230</top><width>8</width><height>810</height><texturesliderbackground border="4" colordiffuse="%s">%spl_r4.png</texturesliderbackground>'
           '<texturesliderbar border="4" colordiffuse="%s">%spl_r4.png</texturesliderbar><texturesliderbarfocus border="4" colordiffuse="%s">%spl_r4.png</texturesliderbarfocus>'
           '<showonepage>false</showonepage><orientation>vertical</orientation>%s</control>'
           % (BAR, pp.part('1A', p.WHITE), p.MEDIA, pp.part('8C', p.WHITE), p.MEDIA, p.WHITE, p.MEDIA, pp.nav(left=[('', LIST)])))
    foot = pp.picture(0, pp.H - 120, pp.W, 120, 'pl_foot.png', pp.BLACK)
    return pp.group(0, 0, pp.W, pp.H, head + chips + files + foot + bar, is_('view', 'all'), '<animation effect="fade" start="0" end="100" time="180">Visible</animation>')


# Owner 2026-12-21 (3:2, 1280 canvas): the card sat near the top. The page goes in a group centred on the canvas; the colours behind it and the outside tap stay full-canvas. No change on 16:9.
CENTRED = '<control type="group"><left>0</left><centertop>50%%</centertop><width>%d</width><height>%d</height>' % (pp.W, pp.H)


def centred(body):
    return CENTRED + body + '</control>'


def quality_xml():
    # The pointer can leave the focus beside the rows: any arrow goes back to the first button of what the card shows.
    back = [(is_('view', 'all'), LIST), (is_('msg', 'text'), 9821), (is_('msg', 'list'), 9831), (is_('msg', 'ended'), STOP), (BUSY, BUSY_CANCEL), ('', 9801)]
    outside = pp.touch(OUTSIDE, 0, 0, pp.W, pp.H, pp.nav(up=back, down=back, left=back, right=back))
    anim = '<animation effect="fade" start="100" end="0" time="160">WindowClose</animation>'
    told = pp.group(0, 0, pp.W, pp.H, cm.message_state() + cm.list_state())      # with the title in their own small line
    body = (pp.behind(prop('glow'), is_('view', 'all')) + outside +
            centred(pp.group(0, 0, pp.W, pp.H, pp.frame(prop), pp.no(is_('view', 'all'))) + titled() + card_state() + ended_state() + told + all_state()))
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<window type="dialog"><defaultcontrol always="true">9801</defaultcontrol><controls>'
            '<control type="group">%s%s</control></controls></window>\n') % (anim, body)


def install(skin):
    skin = Path(skin)
    target = skin / '1080i'
    if not target.is_dir():
        raise ValueError('Stage the generated application skin first')
    page = quality_xml()
    cm.install(skin)
    pp.furnish(skin, page)
    (target / 'IOSStreamQuality.xml').write_text(page, encoding='utf-8')
    return ['IOSStreamQuality.xml']
