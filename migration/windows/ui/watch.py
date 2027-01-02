"""Windows: "How would you like to get it?", the page after Play (board v1.7 watch-01, approved by Sir on 2027-01-01).

The page shared with the quality card and Opening (playpage.py): the poster stands still, the right side holds Stream and Download as two big rows, how many sources there are, and the red Cancel.
Keeps the shared contract (pages.watch_get_sheet): Stream 9821, Download 9822, Cancel 9811, a tap beside them 9812, and the window properties watch_get.props fills (title, ts its size, sub,
poster, glow, head, foot, foot_state busy|ready). Windows only: 9823 plays a finished download (property `have`), and Stream then stands under it.
"""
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
import playpage as pp

STREAM, DOWNLOAD, CANCEL, OUTSIDE, COPY = 9821, 9822, 9811, 9812, 9823
TITLE, HEAD, FIRST, SECOND, FOUND, LAST = 152, 335, 410, 592, 782, 851      # the board's tops
ROW_H, STEP = 164, SECOND - FIRST
HAVE, ONE = '!String.IsEmpty(Window().Property(have))', p.DOWNLOAD_ONE_SHOWN
NO_FOOT = 39      # no line about the sources: what stands above Cancel sits this much lower, so the page stays in the middle


def prop(key):
    return '$INFO[Window().Property(%s)]' % key


def state(value):
    return 'String.IsEqual(Window().Property(foot_state),%s)' % value


def row(y, name, line, glyph, size, on, ident=0, ways='', cond='', move='', turning=False):
    """One big choice: a disc with its sign, its name and what it does. `size`: of the picture file, whose own edges are empty. `turning`: pressed, the circle turns on it."""
    def inside(ink, soft, disc, when):
        sign = pp.circle(64, 60, 44, p.WHITE, when) if turning else p.icon(86 - size // 2, 82 - size // 2, size, glyph, p.WHITE, pp.vis(when) if when else '')
        return (pp.picture(44, 40, 84, 84, 'close_disc.png', disc, when) + sign +
                pp.label(164, 33, pp.WIDE - 200, 56, name, 'wd_lh_head', ink, cond=when) + pp.label(164, 92, pp.WIDE - 200, 40, line, 'wd_v12_text', soft, cond=when))
    body = pp.face(0, 0, pp.WIDE, ROW_H, 30, on, p.WHITE, scale=1.025)
    still = '' if on == 'true' else pp.no(on)
    body += inside(pp.BLACK, pp.SOFT_DARK, pp.BLACK, '' if on == 'true' else on)
    if still:
        body += inside(p.WHITE, pp.SOFT, pp.GLASS_MORE, still)
    return pp.group(pp.X, y, pp.WIDE, ROW_H, body + (pp.touch(ident, 0, 0, pp.WIDE, ROW_H, ways) if ident else ''), cond, move)


PLAY, SAVE = (p.MEDIA + 'play.png', 43), (p.ICONS + 'download.png', 76)
STREAM_ROW = ('Stream', 'Watch it now') + PLAY
DOWNLOAD_ROW = ('Download', 'Keep it to watch any time') + SAVE


def found():
    """The line under the rows: still looking, or how many there are. Centred with its sign, whatever its length."""
    def line(sign, cond):
        return ('<control type="grouplist"><left>%d</left><top>%d</top><width>%d</width><height>39</height><orientation>horizontal</orientation><align>center</align><itemgap>14</itemgap>'
                '<usecontrolcoords>true</usecontrolcoords>%s%s<control type="label"><width>auto</width><height>39</height><font>wd_s_label</font><textcolor>%s</textcolor><aligny>center</aligny>'
                '<label>%s</label>%s</control></control>' % (pp.X, FOUND, pp.WIDE, pp.vis(cond), sign, p.WHITE, prop('foot'), pp.ONE_LINE))
    tick = '<control type="group"><width>28</width><height>39</height>%s</control>' % p.icon(-17, -12, 62, 'check.png', p.GREEN)
    turn = '<control type="group"><width>28</width><height>39</height>%s</control>' % pp.circle(0, 5, 28)
    return line(turn, state('busy')) + line(tick, state('ready'))


def watch_xml():
    moved = pp.slide(0, STEP // 2, pp.both(pp.no(ONE), pp.no(HAVE)))      # no debrid service and P2P off: no Download (Sir, 2026-12-24), and the rest closes up round the middle
    lower = pp.slide(0, NO_FOOT, 'String.IsEmpty(Window().Property(foot_state))')
    up = pp.slide(0, -STEP // 2, pp.both(pp.no(ONE), pp.no(HAVE))) + pp.slide(0, -NO_FOOT + 9, 'String.IsEmpty(Window().Property(foot_state))')
    first = pp.both(pp.remote(STREAM, OUTSIDE), pp.no(HAVE))
    body = (pp.group(0, 0, pp.W, pp.H, pp.heading(prop, TITLE) + pp.label(pp.X, HEAD, pp.WIDE, 53, prop('head'), 'wd_tab'), extra=moved + lower) +
            pp.group(0, 0, pp.W, pp.H,
                     row(FIRST, 'Play your download', 'Your saved copy', *PLAY, on=pp.remote(COPY, OUTSIDE), ident=COPY, ways=pp.nav(down=[('', STREAM)]), cond=HAVE) +
                     pp.group(0, 0, pp.W, pp.H, row(SECOND, 'Stream', 'Watch it online instead', *PLAY, on=pp.remote(STREAM)), HAVE) +
                     pp.group(0, 0, pp.W, pp.H, row(FIRST, *STREAM_ROW, on=first), pp.no(HAVE)) +
                     pp.group(pp.X, FIRST, pp.WIDE, ROW_H, pp.touch(STREAM, 0, 0, pp.WIDE, ROW_H, pp.nav(up=[(HAVE, COPY), ('', 'noop')], down=[(pp.both(ONE, pp.no(HAVE)), DOWNLOAD), ('', CANCEL)])),
                              extra=pp.slide(0, STEP, HAVE)) +
                     row(SECOND, *DOWNLOAD_ROW, on=pp.remote(DOWNLOAD), ident=DOWNLOAD, ways=pp.nav(up=[('', STREAM)], down=[('', CANCEL)]), cond=pp.both(ONE, pp.no(HAVE))), extra=moved + lower) +
            pp.group(0, 0, pp.W, pp.H, found() + pp.cancel(CANCEL, LAST, pp.remote(CANCEL), pp.nav(up=[(pp.both(ONE, pp.no(HAVE)), DOWNLOAD), ('', STREAM)])), extra=up))
    anim = ('<animation effect="fade" start="0" end="100" time="200">WindowOpen</animation>'
            '<animation effect="fade" start="100" end="0" time="160" condition="String.IsEmpty(Window.Property(instant))">WindowClose</animation>')
    back = [(HAVE, COPY), ('', STREAM)]      # the pointer can leave the focus beside the rows: any arrow goes back to the first
    outside = pp.touch(OUTSIDE, 0, 0, pp.W, pp.H, pp.nav(up=back, down=back, left=back, right=back))
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<window type="dialog"><defaultcontrol always="true">%d</defaultcontrol><controls><control type="group">%s%s%s%s</control></controls></window>\n'
            % (STREAM, anim, pp.behind(prop('glow')), outside, centred(pp.frame(prop) + body)))


def centred(body):
    """A canvas that is taller than 1080 (3:2, 4:3) has the page in its middle; the colours behind it fill the screen."""
    return '<control type="group"><left>0</left><centertop>50%%</centertop><width>%d</width><height>%d</height>%s</control>' % (pp.W, pp.H, body)


HOLD = '!String.IsEmpty(Window(home).Property(KodiIOS.WatchHold)) + !String.IsEmpty(Window(home).Property(KodiIOS.BusyHold))'     # pages.busy_dialog: the hand-over after Stream (start of its condition)
SHEET = ' + String.IsEmpty(Window(home).Property(KodiIOS.SheetHolds))'    # pages.busy_dialog adds this: nothing is drawn while the quality card holds the screen
HEAD_WORDS = 'How would you like to get it?'
HELD = {'title': 'Title', 'sub': 'Sub', 'poster': 'Poster', 'glow': 'Glow', 'ts': 'Size'}


def held(key):
    return '$INFO[Window(home).Property(KodiIOS.WatchHold.%s)]' % HELD[key]


def hold_xml(visible=HOLD + SHEET):
    """The same page while the quality card is on its way (`KodiIOS.WatchHold`; the board's second screen): the circle turns on the row that was pressed and the other one is dim, so a second press
    is not asked for (Sir, 2026-12-21). Drawn by the loading dialog from the hold's own Home properties; nothing in it takes the remote or a tap (a quick second OK on Stream would land on
    Cancel), so Cancel is dim too; Back stops the play as before. `visible` is the
    shared dialog's own condition (it also says "not while the quality card is there")."""
    was = lambda which: 'String.IsEqual(Window(home).Property(KodiIOS.WatchHold.Row),%s)' % which
    looking = ('Finding sources\u2026', 'Then you pick the quality') + PLAY
    dim = '<animation effect="fade" start="100" end="38" time="0" condition="true">Conditional</animation>'
    gone = pp.no(ONE)
    rows = (pp.group(0, 0, pp.W, pp.H, row(FIRST, *looking, on='true', turning=True) + row(SECOND, *DOWNLOAD_ROW, on='false', cond=ONE, move=dim), pp.no(was('download'))) +
            pp.group(0, 0, pp.W, pp.H, row(FIRST, *STREAM_ROW, on='false', move=dim) + row(SECOND, *looking, on='true', turning=True), was('download')))
    body = (pp.group(0, 0, pp.W, pp.H, pp.heading(held, TITLE) + pp.label(pp.X, HEAD, pp.WIDE, 53, HEAD_WORDS, 'wd_tab') + rows, extra=pp.slide(0, STEP // 2, gone)) +
            pp.group(0, 0, pp.W, pp.H, pp.cancel(0, LAST, 'false', '', move=dim), extra=pp.slide(0, -STEP // 2, gone)))
    return '<control type="group">%s%s%s</control>' % (pp.vis(visible.replace('&', '&amp;')), pp.behind(held('glow')), centred(pp.frame(held) + body))


def patch_busy(target):
    """Replaces the portrait hand-over card inside 1080i/DialogBusy.xml (the group visible while KodiIOS.WatchHold is set) with the wide one. Returns True when it was found."""
    path = Path(target) / 'DialogBusy.xml'
    if not path.is_file():
        return False
    tree = ET.parse(path)
    root = tree.getroot()
    for parent in root.iter():
        for child in list(parent):
            if child.tag == 'control' and child.get('type') == 'group' and (child.findtext('visible') or '').strip().startswith(HOLD):
                position = list(parent).index(child)
                parent.remove(child)
                parent.insert(position, ET.fromstring(hold_xml((child.findtext('visible') or '').strip())))
                tree.write(path, encoding='utf-8', xml_declaration=True)
                return True
    return False


LIVE_RING = 'String.IsEmpty(Window(home).Property(KodiIOS.LiveRing))'


# Kodi itself says whether our loading card is on screen (Advisor ruling 1: never two loaders). A property of ours stayed set when a script died with the card open,
# and the busy circle was then hidden until Kodi restarted.
CARD_UP = '!Window.IsVisible(IOSLoading.xml)'


def _hide_while(target, condition):
    path = Path(target) / 'DialogBusy.xml'
    if not path.is_file():
        return False
    tree = ET.parse(path)
    group = tree.getroot().find('controls/control')
    if group is None or group.get('type') != 'group' or any(condition in (v.text or '') for v in group.findall('visible')):
        return False
    group.insert(0, ET.fromstring('<visible>%s</visible>' % condition))
    tree.write(path, encoding='utf-8', xml_declaration=True)
    return True


def hide_for_live_ring(target):
    """Kodi's own busy spinner (DialogBusy) opens with the player; while the Live opening ring is up it is hidden, so there is one loader, not two. Returns True when it changed the file."""
    return _hide_while(target, LIVE_RING)


def hide_for_card(target):
    """The same while our loading card (popups-03) is up: the plain circle waits behind it, so there is one loader, not two. Returns True when it changed the file."""
    return _hide_while(target, CARD_UP)


def install(skin):
    skin = Path(skin)
    target = skin / '1080i'
    if not target.is_dir():
        raise ValueError('Stage the generated application skin first')
    page = watch_xml()
    (target / 'IOSWatchGet.xml').write_text(page, encoding='utf-8')
    pp.furnish(skin, page + hold_xml())
    return ['IOSWatchGet.xml'] + (['DialogBusy.xml (hand-over card)'] if patch_busy(target) else []) + (['DialogBusy.xml (hidden under the live ring)'] if hide_for_live_ring(target) else []) + (['DialogBusy.xml (hidden under the loading card)'] if hide_for_card(target) else [])
