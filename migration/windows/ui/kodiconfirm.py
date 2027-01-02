"""Windows-only: every plain question, message and progress box of Kodi (1080i/Dialog_DialogConfirm.xml) as the app's one card: OK, Yes / No, three answers, and progress
with its Cancel. The card is Version 1.2 board addon-windows-03-questions (approved 2026-12-23); the owner asked for it on the other boxes too the same day ("this is poor"). Since 1.7 in the look of board v1.7/error-01-all-messages: larger letters, a white pill first and grey ones, the white ring where the remote is, red only on Close, Cancel and Delete.
Kodi fills and runs the window, so its controls stay: 1 the title, 9 the words, 10 11 12 its buttons, 20 the bar. 10-12 are hidden buttons that hand the focus to ours.

The card grows with the words (six lines, then they scroll), the number of buttons Kodi shows and the bar. Buttons stand under each other. A question with three answers also gets Close: Action(Back), the press a remote's Back sends, so Kodi records "no answer".
Not possible here: the board's countdown line. Kodi closes a timed question by itself but tells a skin neither the time left nor that there is a timer.

While the app's peer card is up (KodiIOS.PeerCardUp, peer_window.Progress) Elementum's own progress box, this same window, is not drawn; the peer card's Stop goes through 9990.
"""
from pathlib import Path
import sys
sys.path.append(str(Path(__file__).resolve().parents[3] / 'scripts'))
import shared_files

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(shared_files.LIB))
sys.path.insert(0, str(HERE))
import portrait as p
import confirmsheet
import messageparts as mp

FILE = 'Dialog_DialogConfirm.xml'
START, END = '    <include name="DialogConfirm">', '    <!-- Items -->'
PEER = 'Window(home).Property(KodiIOS.PeerCardUp)'
W, PAD, LINE, LINES = confirmsheet.W, confirmsheet.PAD, confirmsheet.BODY_H, 6      # the app's own pop-up (confirmsheet.py)
IN = W - 2 * PAD
TEXT, BTN, GAP, SPACE = 136, confirmsheet.BT, confirmsheet.GAP, 36      # the words' top, a button, the gap between two, the gap above the first
RING = confirmsheet.RING_GAP + confirmsheet.RING      # how far the white ring stands out of a button
BAR_H, BAR_ROOM = 10, 46                        # the bar and the room it takes above the buttons
TITLE_ID, WORDS_ID, BAR, LIST, PROBE = 1, 9, 20, 9000, 9130
YES, NO, CUSTOM, CLOSE = 9121, 9120, 9122, 9123
OURS = ((YES, 11), (NO, 10), (CUSTOM, 12))      # top to bottom, with Kodi's own button behind each
BLUE, CARD, INK = 'FF0A84FF', p.SURFACE, mp.SOFT
RED_WORDS = (222, 15067, 117)      # Kodi's own Cancel, Close and Delete, in the language chosen

ON = lambda kodi: '[Control.IsVisible(%d) + Control.IsEnabled(%d)]' % (kodi, kodi)
PROGRESS = 'Control.IsVisible(%d)' % BAR
THREE = 'Control.IsVisible(12) + !' + PROGRESS


def exactly(count, idents):
    """Kodi shows exactly this many of these buttons."""
    from itertools import combinations
    ways = [' + '.join(('' if i in on else '!') + ON(i) for i in idents) for on in combinations(idents, count)]
    return ways[0] if len(ways) == 1 else '[%s]' % ' | '.join('[%s]' % way for way in ways)


# (when, how many buttons stand in the card, with the bar); one of them is true at any time
SHAPES = ([(THREE, 4, False)] + [('![%s] + !%s + %s' % (THREE, PROGRESS, exactly(n, (10, 11))), n, False) for n in range(3)] +
          [('%s + %s' % (PROGRESS, exactly(n, (10, 11, 12))), n, True) for n in range(4)])


def foot(buttons, bar):
    return (BAR_ROOM if bar else 0) + (buttons * BTN + (buttons - 1) * GAP if buttons else 0) + PAD


def height(lines, buttons, bar=False):
    return TEXT + lines * LINE + SPACE + foot(buttons, bar)


TALLEST = max(foot(b, bar) for _, b, bar in SHAPES)
FULL = TEXT + LINES * LINE + SPACE + TALLEST


def fits(n):
    """The words take n lines. A see-through copy of them, k lines tall, drives the page bar PROBE + k, and Kodi hides a page bar that has one page (showonepage false):
    the bar is visible only when the words need more than k lines."""
    more, less = 'Control.IsVisible(%d)' % (PROBE + n - 1), '!Control.IsVisible(%d)' % (PROBE + n)
    return less if n == 1 else more if n == LINES else more + ' + ' + less


TEXTURES = dict(mp.pictures(BTN, confirmsheet.RING_GAP, confirmsheet.RING), **{'cf_card.png': lambda: p.rounded(128, 128, confirmsheet.R), 'cf_bar.png': lambda: p.rounded(16, BAR_H, BAR_H / 2)})


def _visible(cond, extra=''):
    return '<visible%s>%s</visible>' % (extra, cond)


def _moves(ident):
    """Up and Down walk the buttons that are there, round and round; Left and Right stay."""
    there = [(ours, ON(kodi)) for ours, kodi in OURS] + [(CLOSE, THREE)]
    at = [ours for ours, _ in there].index(ident)
    after, before = there[at + 1:] + there[:at], there[:at][::-1] + there[at + 1:][::-1]
    walk = lambda way, others: ''.join('<on%s condition="%s">%d</on%s>' % (way, cond, ours, way) for ours, cond in others) + '<on%s>noop</on%s>' % (way, way)
    return walk('up', before) + walk('down', after) + '<onleft>noop</onleft><onright>noop</onright>'


def _button(ident, label, click, cond, first, red):
    """A press goes to Kodi's own button. late: Kodi hands over the focus before it has worked out what is visible."""
    return mp.pill(ident, RING, RING, IN, BTN, label, 'wd_msg_btn', first, red, '<onclick>%s</onclick>' % click + _moves(ident), confirmsheet.RING_GAP, confirmsheet.RING, cond, late=True) + '\n'


def _slide(dy, cond):
    return '<animation effect="slide" start="0,0" end="0,%d" time="0" condition="%s">Conditional</animation>\n' % (dy, cond) if dy else ''


def _words(tall, ident='', colour=INK, label='$INFO[Control.GetLabel(%d)]' % WORDS_ID, extra=''):
    return ('<control type="textbox"%s><left>%d</left><top>%d</top><width>%d</width><height>%d</height><font>wd_msg_text</font><textcolor>%s</textcolor><align>center</align>'
            '<label>%s</label>%s</control>\n' % (' id="%d"' % ident if ident else '', PAD, TEXT, IN, tall, colour, label, extra))


def card():
    sizes = range(1, LINES + 1)
    still = '<autoscroll>false</autoscroll>'
    out = ''.join('<control type="image"><left>0</left><top>0</top><width>%d</width><height>%d</height><texture border="56" colordiffuse="%s">%scf_card.png</texture>%s</control>\n'
                  % (W, height(n, b, bar), CARD, p.MEDIA, _visible(fits(n)) + _visible(cond)) for n in sizes for cond, b, bar in SHAPES)
    out += ('<control type="label" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>70</height><font>wd_msg_title</font><textcolor>00FFFFFF</textcolor>'
            '<align>center</align><aligny>center</aligny><label></label></control>\n' % (TITLE_ID, PAD, confirmsheet.TOP - 8, IN))
    out += p.label(PAD, confirmsheet.TOP - 8, IN, 70, '[B]$INFO[Control.GetLabel(%d)][/B]' % TITLE_ID, 'wd_msg_title', p.WHITE, 'center', '<scroll>true</scroll>')
    out += _words(LINE, WORDS_ID, '00000000', '', still)        # Kodi's own text box: read by the ones below, and Kodi reads its words only while it is on screen
    for k in range(1, LINES):
        out += _words(k * LINE + 16, PROBE + 10 + k, '00000000', extra='<pagecontrol>%d</pagecontrol>' % (PROBE + k) + still)
        out += ('<control type="scrollbar" id="%d"><left>0</left><top>0</top><width>1</width><height>%d</height><texturesliderbackground /><texturesliderbar />'
                '<texturesliderbarfocus /><orientation>vertical</orientation><showonepage>false</showonepage></control>\n' % (PROBE + k, LINE))
    for n in sizes:
        roll = '<autoscroll delay="4000" time="2000" repeat="6000">true</autoscroll>' if n == LINES else still
        out += _words(n * LINE + (16 if n < LINES else 0), extra=roll + _visible(fits(n)))
    bar = ('<control type="progress" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><info>System.Progressbar</info>'
           '<texturebg colordiffuse="FF3A3A3C" border="5">%scf_bar.png</texturebg><midtexture colordiffuse="%s" border="5">%scf_bar.png</midtexture></control>\n'
           % (BAR, PAD + 60, 4, IN - 120, BAR_H, p.MEDIA, BLUE, p.MEDIA))
    red = lambda kodi: '[%s]' % ' | '.join('String.IsEqual(Control.GetLabel(%d),$LOCALIZE[%d])' % (kodi, word) for word in RED_WORDS)
    first = {YES: ON(11), NO: '!' + ON(11), CUSTOM: 'false'}      # the white one: Yes, or the only button
    buttons = ''.join(_button(ours, '$INFO[Control.GetLabel(%d)]' % kodi, 'SendClick(%d)' % kodi, ON(kodi), '[%s + !%s]' % (first[ours], PROGRESS), red(kodi)) for ours, kodi in OURS)
    buttons += _button(CLOSE, '$LOCALIZE[15067]', 'Action(Back)', THREE, False, 'true')
    buttons = ('<control type="grouplist" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><orientation>vertical</orientation><itemgap>%d</itemgap>'
               '<onup>%d</onup><ondown>%d</ondown>%s%s</control>\n' % (LIST, PAD - RING, -RING, IN + 2 * RING, 4 * BTN + 3 * GAP + 2 * RING, GAP - 2 * RING, LIST, LIST,
                                                                    _slide(BAR_ROOM, PROGRESS), buttons))
    out += ('<control type="group"><left>0</left><top>%d</top><width>%d</width><height>%d</height>\n%s%s%s</control>\n'
            % (TEXT + LINES * LINE + SPACE, W, TALLEST, ''.join(_slide((n - LINES) * LINE, fits(n)) for n in sizes), bar, buttons))
    middle = ''.join(_slide((LINES - n) * LINE // 2, fits(n)) for n in sizes) + ''.join(_slide((TALLEST - foot(b, bar)) // 2, cond) for cond, b, bar in SHAPES)
    return ('<control type="group"><centerleft>50%%</centerleft><centertop>50%%</centertop><width>%d</width><height>%d</height>\n<include>Animation_BounceIn_Dialog</include>\n'
            '<control type="group">\n%s%s</control>\n</control>\n' % (W, FULL, middle, out))


def include():
    hidden = ''.join('<include content="Object_Hidden_Button"><param name="id">%d</param><onfocus>SetFocus(%d)</onfocus></include>\n' % (kodi, ours) for ours, kodi in OURS)
    small = '!String.IsEmpty(Window(home).Property(KodiIOS.PeerSmall))'
    def under(ident, top, width, height, prop, condition, says):
        return ('<control type="button" id="%d"><description>%s</description><visible>!String.IsEmpty(%s) + %s</visible>'
                '<centerleft>50%%</centerleft><top>%d</top><width>%d</width><height>%d</height><texturefocus /><texturenofocus /><onclick>SetProperty(%s,1,home)</onclick>'
                '<onup>9988</onup><ondown>9990</ondown></control>\n' % (ident, says, PEER, condition, top, width, height, prop))
    link = '!String.IsEmpty(Window(home).Property(IOSTorrent.Link))'      # the places are peercard.py's: the card is 738 high round the middle (540), in a small window 1.5 times as large
    stop = (under(9990, 787, 240, 72, 'KodiIOS.PeerStop', '![%s]' % small, 'The peer card\'s Stop pill sits under this box: its click goes through here') +
            under(9989, 822, 360, 108, 'KodiIOS.PeerStop', small, 'The same in a small window') +
            under(9988, 725, 708, 48, 'KodiIOS.PeerAnother', '![%s] + %s' % (small, link), 'And its Try another stream') +
            under(9987, 729, 1062, 72, 'KodiIOS.PeerAnother', '%s + %s' % (small, link), 'The same in a small window'))
    dim = ('<control type="image"><left>-1000</left><top>-1000</top><width>4000</width><height>4000</height><texture colordiffuse="C7000000">%swhite.png</texture></control>\n' % p.MEDIA)
    return ('%s\n%s%s<control type="group">\n<visible>String.IsEmpty(%s)</visible>\n%s%s</control>\n    </include>\n\n' % (START, hidden, stop, PEER, dim, card()))


def place(text):
    if text.count(START) != 1 or text.count(END) != 1:
        raise ValueError(FILE + ': the skin\'s own question box was not found')
    return text[:text.index(START)] + include() + text[text.index(END):]


def install(skin):
    media, target, done = Path(skin) / 'extras' / 'portrait', Path(skin) / '1080i' / FILE, []
    media.mkdir(parents=True, exist_ok=True)
    for name, draw in TEXTURES.items():
        data = draw()
        if not (media / name).is_file() or (media / name).read_bytes() != data:
            (media / name).write_bytes(data)
            done.append(name)
    mp.add_fonts(target.parent / 'Font.xml', confirmsheet.FONTS)
    old = target.read_text(encoding='utf-8')
    new = place(old)
    if new != old:
        target.write_text(new, encoding='utf-8', newline='')
        done.append(FILE)
    return done
