"""Windows-only: Settings, Customisation, Video controls (Version 1.7, approved board custom-10): the choices on the left, and on the right the screen a person sees while watching, which
changes at every press. The script is video_controls.py; the page asks the same skin settings as the player (ui/player.py), so the example can not say anything else.

What the example shows goes by the row the keys were on last: the two rows of a show an episode, the two "when paused" rows the paused film, all others a movie."""
from pathlib import Path
import sys
sys.path.append(str(Path(__file__).resolve().parents[3] / 'scripts'))
import shared_files

sys.path.insert(0, str(shared_files.LIB))
sys.path.append(str(Path(__file__).resolve().parents[1] / 'service.kodi.windows.bootstrap'))
import portrait as p
import focusring
import video_controls as v
from reimagined_wordsui import maybe

NAME = v.WINDOW
BACK, SKIP, HIDE, ROW, RESET = v.BACK, v.SKIP_ID, v.HIDE_ID, v.ROW, v.RESET_ID
LEFT, WIDTH, TOP = 44, 664, 57
SKIP_Y, HIDE_Y, ROWS_Y, STEP, HIGH, PICK_H = TOP + 124, TOP + 228, TOP + 332, 79, 72, 94
EX_X, EX_Y, EX_W, EX_H = 752, 192, 1120, 630
BLUE, GREY, DIM, BLACK = 'FF0A84FF', 'FF8E8E93', '99FFFFFF', 'FF000000'
FONTS = [('vc_title', 'Inter-Bold.ttf', 56), ('vc_sub', 'Inter-Regular.ttf', 26), ('vc_row', 'Inter-Bold.ttf', 27), ('vc_pick', 'Inter-Regular.ttf', 25), ('vc_pick_on', 'Inter-Bold.ttf', 25),
         ('vc_small', 'Inter-Regular.ttf', 15), ('vc_lock', 'Inter-Regular.ttf', 21), ('vc_reset', 'Inter-Regular.ttf', 24), ('vc_caption', 'Inter-Regular.ttf', 29),
         ('vc_film', 'Inter-Bold.ttf', 31), ('vc_word', 'Inter-Bold.ttf', 23), ('vc_ten', 'Inter-Bold.ttf', 20)]
STILL = '<scroll>false</scroll>'
HIDE_NOW = 'Skin.String(%s)' % v.HIDE
LAST = len(v.SWITCHES) - 1
EPISODE_ROWS, PAUSED_ROWS = (v.NO_NEXT, v.NO_INTRO), (v.NO_ART, v.NO_TEXT)


def when(condition):
    return '<visible>%s</visible>' % condition


def hide_is(seconds):
    return 'String.IsEqual(%s,%s)' % (HIDE_NOW, seconds) if seconds != '0' else '[String.IsEmpty(%s) | String.IsEqual(%s,0)]' % (HIDE_NOW, HIDE_NOW)


def off(name):
    return 'Skin.HasSetting(%s)' % name


SKIP_CHOICES = [('%s s' % (s or 10), v.skip_is(s), ['Skin.SetString(%s,%s)' % (v.SKIP, s) if s else 'Skin.Reset(%s)' % v.SKIP], 80) for s in v.SKIPS]
HIDE_CHOICES = [('%s s' % s if s != '0' else maybe('Never'), hide_is(s), ['Skin.SetString(%s,%s)' % (v.HIDE, s)], 80 if s != '0' else 100) for s in v.HIDES]


def into(base, choices, way):
    """The moves that land on the choice that is ticked; on the first one when none is."""
    return ''.join('<on%s condition="%s">%d</on%s>' % (way, state, base + n, way) for n, (_, state, _, _) in enumerate(choices)) + (
        '<on%s condition="![%s]">%d</on%s>' % (way, ' | '.join(state for _, state, _, _ in choices), base, way))


def pick(y, name, base, choices, up, down):
    """A name with its choices beside it, one of them white with the blue tick."""
    right = WIDTH - 14 - sum(c[3] for c in choices) - 6 * (len(choices) - 1)
    out = (p.surface(0, 0, WIDTH, PICK_H, 'vc_22.png', '12FFFFFF', 22) +
           '<control type="label"><left>28</left><top>0</top><width>%d</width><height>%d</height><font>vc_row</font><textcolor>FFFFFFFF</textcolor><aligny>center</aligny><wrapmultiline>true</wrapmultiline>'
           '<label>%s</label></control>' % (right - 34, PICK_H, name))
    x = right
    for n, (text, state, actions, w) in enumerate(choices):
        face = p.surface(0, 0, w, 72, 'vc_18.png', p.WHITE, 18, when(state))
        shift = -9 if n == 0 else 0      # the small "default" stands under the first
        for on, font, colour in ((state, 'vc_pick_on', BLACK), ('!' + state, 'vc_pick', p.WHITE)):
            face += p.label(0, shift, w, 72, text, font, colour, 'center', STILL + when(on))
        if n == 0:
            face += p.label(0, 44, w, 20, maybe('default', 'choice'), 'vc_small', GREY, 'center', STILL)
        face += ('<control type="button" id="%d"><left>0</left><top>0</top><width>%d</width><height>72</height><label></label><texturefocus /><texturenofocus />%s<onleft>%d</onleft><onright>%d</onright>%s%s</control>'
                 % (base + n, w, ''.join('<onclick>%s</onclick>' % a for a in actions), base + n - 1 if n else BACK, base + min(n + 1, len(choices) - 1), up, down))
        face += focusring.image(0, 0, w, 72, 18, base + n, True)
        face += ('<control type="group"><left>%d</left><top>-6</top><width>28</width><height>28</height>%s%s%s</control>'
                 % (w - 24, when(state), p.surface(0, 0, 28, 28, 'close_disc.png', BLUE), p.icon(-1, -1, 30, 'check.png', p.WHITE)))
        out += '<control type="group"><left>%d</left><top>11</top><width>%d</width><height>72</height>%s</control>' % (x, w, face)
        x += w + 6
    return '<control type="group"><left>%d</left><top>%d</top><width>%d</width><height>%d</height>%s</control>' % (LEFT, y, WIDTH, PICK_H, out)


def row(n):
    name, setting = v.SWITCHES[n]
    ident, mine = ROW + n, 'Control.HasFocus(%d)' % (ROW + n)
    out = p.surface(0, 0, WIDTH, HIGH, 'vc_20.png', '12FFFFFF', 20, when('!' + mine)) + p.surface(-10, -1, WIDTH + 20, HIGH + 2, 'vc_20.png', p.WHITE, 20, when(mine))
    for seen, colour, x, sx in (('!' + mine, p.WHITE, 28, WIDTH - 98), (mine, BLACK, 18, WIDTH - 90)):
        out += p.label(x, 0, WIDTH - 140, HIGH, maybe(name), 'vc_row', colour, 'left', STILL + when(seen))
        for on, back, knob in (('!' + off(setting), p.GREEN, 36), (off(setting), 'FF48484A', 4)):
            out += p.surface(sx, 14, 76, 44, 'vc_switch.png', back, 22, when('%s + %s' % (seen, on))) + p.surface(sx + knob, 18, 36, 36, 'close_disc.png', p.WHITE, 0, when('%s + %s' % (seen, on)))
    up = '<onup>%d</onup>' % (ident - 1) if n else into(HIDE, HIDE_CHOICES, 'up')
    out += ('<control type="button" id="%d"><left>-10</left><top>0</top><width>%d</width><height>%d</height><label></label><texturefocus /><texturenofocus /><onclick>Skin.ToggleSetting(%s)</onclick>'
            '%s<ondown>%d</ondown><onleft>%d</onleft><onright>%d</onright></control>' % (ident, WIDTH + 20, HIGH, setting, up, ident + 1 if n < LAST else RESET, BACK, ident))
    return '<control type="group"><left>%d</left><top>%d</top><width>%d</width><height>%d</height>%s</control>' % (LEFT, ROWS_Y + n * STEP, WIDTH, HIGH, out)


def left():
    to_skip, to_hide = into(SKIP, SKIP_CHOICES, 'down'), into(HIDE, HIDE_CHOICES, 'down')
    out = ('<control type="group"><left>%d</left><top>%d</top>' % (LEFT, TOP) + p.icon(-16, 2, 60, 'chevron-left.png', p.WHITE) + p.label(46, 0, WIDTH - 46, 64, maybe('Video controls'), 'vc_title', p.WHITE, 'left', STILL) +
           '<control type="button" id="%d"><left>-16</left><top>2</top><width>60</width><height>60</height><label></label><texturefocus /><texturenofocus />%s<onright>%d</onright></control>' % (BACK, to_skip, SKIP) +
           focusring.image(-16, 2, 60, 60, 30, BACK, True) + p.label(0, 68, WIDTH, 38, maybe('What shows while you watch.'), 'vc_sub', DIM, 'left', STILL) + '</control>')
    out += pick(SKIP_Y, maybe('Skip by'), SKIP, SKIP_CHOICES, '<onup>%d</onup>' % BACK, to_hide)
    out += pick(HIDE_Y, maybe('Hide buttons after'), HIDE, HIDE_CHOICES, into(SKIP, SKIP_CHOICES, 'up'), '<ondown>%d</ondown>' % ROW)
    out += ''.join(row(n) for n in range(len(v.SWITCHES)))
    y = ROWS_Y + LAST * STEP + HIGH
    out += p.label(LEFT, y + 12, WIDTH, 31, maybe('Close, play, sound, subtitles and AirPlay always show.'), 'vc_lock', GREY, 'center', STILL)
    out += ('<control type="group"><left>%d</left><top>%d</top><width>400</width><height>44</height>' % (LEFT + (WIDTH - 400) // 2, y + 48) +
            '<control type="button" id="%d"><left>0</left><top>0</top><width>400</width><height>44</height><font>vc_reset</font><align>center</align><aligny>center</aligny><label>%s</label><textcolor>%s</textcolor>'
            '<focusedcolor>FFFFFFFF</focusedcolor><texturefocus /><texturenofocus />%s<onup>%d</onup><onleft>%d</onleft></control>'
            % (RESET, maybe('Reset to defaults'), GREY, ''.join('<onclick>%s</onclick>' % a for a in v.RESET), ROW + LAST, BACK) + focusring.image(0, 0, 400, 44, 22, RESET, True) + '</control>')
    return out


# ---- the example: the player's own pictures, nothing in it is a real title
def rows_of(names):
    return ' | '.join('Control.HasFocus(%d)' % (ROW + n) for n, (_, setting) in enumerate(v.SWITCHES) if setting in names)


PAUSED, EPISODE = '[%s]' % rows_of(PAUSED_ROWS), '[%s]' % rows_of(EPISODE_ROWS)
MOVIE = '![%s | %s]' % (PAUSED, EPISODE)
CHANGED = '[!%s | !%s | %s]' % (v.skip_is(''), hide_is(v.HIDE_FRESH), ' | '.join(off(s) for _, s in v.SWITCHES[:5]))


def words(text, font, colour=p.WHITE, h=32):
    """A label as wide as its words, for a row of them."""
    return '<control type="label"><width>auto</width><height>%d</height><font>%s</font><textcolor>%s</textcolor><aligny>center</aligny><label>%s</label>%s</control>' % (h, font, colour, text, STILL)


def example():
    right = EX_W - 40
    icon = lambda x, y, size, name, extra='': p.icon(x, y, size, name, p.WHITE, extra)
    gone = '<animation effect="slide" end="90,0" time="0" condition="%s">Conditional</animation>' % off(v.NO_SPEED)
    top = (icon(36, 30, 54, 'chevron-left.png') + p.label(126, 30, 420, 54, maybe('Next Episode') + '  \u203a', 'vc_word', p.WHITE, 'left', STILL + when('%s + !%s' % (EPISODE, off(v.NO_NEXT)))) +
           icon(right - 406, 30, 54, 'gear.png', when('!' + off(v.NO_PICTURE)) + gone) + icon(right - 316, 30, 54, 'gauge-high.png', when('!' + off(v.NO_SPEED))) +
           icon(right - 226, 30, 54, 'file-waveform.png') + icon(right - 136, 30, 54, 'closed-captioning.png') + icon(right - 46, 34, 46, p.MEDIA + 'airplay.png'))
    arrow = lambda x, flip: icon(x, 274, 76, p.MEDIA + 'skip_arrow.png').replace('<texture ', '<texture flipx="true" ' if flip else '<texture ')
    ten = lambda x: ''.join(p.label(x, 274, 76, 76, '$NUMBER[%s]' % (s or 10), 'vc_ten', p.WHITE, 'center', STILL + when(v.skip_is(s))) for s in v.SKIPS)
    middle = arrow(252, False) + ten(252) + icon(518, 270, 84, 'pause.png') + arrow(784, True) + ten(784)
    intro = ('<control type="grouplist"><left>%d</left><top>420</top><width>500</width><height>58</height><orientation>horizontal</orientation><align>right</align>%s'
             '<control type="button"><width>auto</width><height>58</height><font>vc_word</font><align>center</align><aligny>center</aligny><textoffsetx>30</textoffsetx><label>%s</label>'
             '<textcolor>%s</textcolor><disabledcolor>%s</disabledcolor><enable>false</enable><texturefocus border="29" colordiffuse="FFFFFFFF">%spill_58.png</texturefocus>'
             '<texturenofocus border="29" colordiffuse="FFFFFFFF">%spill_58.png</texturenofocus></control></control>'
             % (right - 500, when('%s + !%s' % (EPISODE, off(v.NO_INTRO))), maybe('Skip intro') + '  \u203a', BLACK, BLACK, p.MEDIA, p.MEDIA))
    film, serial = maybe('Example Film'), maybe('Example Show')
    foot = (p.label(40, 490, 900, 45, film, 'vc_film', p.WHITE, 'left', STILL + when('!' + EPISODE)) + p.label(40, 490, 900, 45, serial + ' \u00b7 S1 E2', 'vc_film', p.WHITE, 'left', STILL + when(EPISODE)) +
            p.surface(40, 547, 910, 7, 'vc_bar.png', '40FFFFFF', 3) + p.surface(40, 547, 328, 7, 'vc_bar.png', p.WHITE, 3) + p.surface(367, 540, 21, 21, 'close_disc.png', p.WHITE) +
            p.label(right - 160, 520, 160, 32, '-1:12:40', 'vc_lock', 'FFE5E5EA', 'right', STILL) +
            '<control type="grouplist"><left>40</left><top>574</top><width>900</width><height>32</height><orientation>horizontal</orientation><itemgap>44</itemgap>%s%s</control>'
            % (words(maybe('Info'), 'vc_word'), words(maybe('Continue Watching'), 'vc_word').replace('</control>', when('!' + off(v.NO_CONTINUE)) + '</control>')))
    paused = (icon(518, 270, 84, 'play.png') + '<control type="group"><left>40</left><top>292</top><width>330</width><height>186</height>%s' % when('!' + off(v.NO_ART)) +
              p.image(0, 0, 330, 186, p.MEDIA + 'vc_art.png') + p.label(0, 0, 330, 186, maybe('Artwork'), 'vc_row', p.WHITE, 'center', STILL) + '</control>' +
              p.label(40, 506, 900, 45, film, 'vc_film', p.WHITE, 'left', STILL) +
              p.label(40, 563, 1040, 32, '[B][COLOR %s]\u2605 0.0[/COLOR][/B]  %s' % (p.GREEN, maybe('A short description of the movie shows here.')), 'vc_lock', 'FFE5E5EA', 'left', STILL + when('!' + off(v.NO_TEXT))))
    group = lambda seen, xml: '<control type="group"><left>0</left><top>0</top><width>%d</width><height>%d</height>%s%s</control>' % (EX_W, EX_H, when(seen), xml)
    out = ('<control type="group"><left>%d</left><top>%d</top><width>%d</width><height>700</height>' % (EX_X, EX_Y, EX_W) + p.image(0, 0, EX_W, EX_H, p.MEDIA + 'vc_screen.png') +
           group('!' + PAUSED, p.surface(2, 2, EX_W - 4, EX_H - 4, 'vc_24.png', '66000000', 24) + top + middle + intro + foot) + group(PAUSED, paused))
    for text, seen in (('While watching a movie', '%s + !%s' % (MOVIE, CHANGED)), ('Only what you use', '%s + %s' % (MOVIE, CHANGED)), ('While watching an episode', EPISODE), ('Paused', PAUSED)):
        out += p.label(0, EX_H + 24, EX_W, 42, maybe(text), 'vc_caption', 'B3FFFFFF', 'center', STILL + when(seen))
    return out + '</control>'


def xml():
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- Video controls (board custom-10) -->\n<window type="dialog"><defaultcontrol always="true">%d</defaultcontrol>'
            '<animation effect="fade" start="0" end="100" time="180">WindowOpen</animation><controls>' % SKIP +
            '<control type="image"><left>0</left><top>0</top><width>1920</width><bottom>0</bottom><texture colordiffuse="%s">%swhite.png</texture></control>' % (p.BG, p.MEDIA) +
            left() + example() + '</controls></window>\n')


def _slope(x, y, w, h, *stops):
    """The colour at this point of a fall from the top left to the bottom right. stops: (where, r, g, b)."""
    at = (x + y) / (w + h)
    for (a, *low), (b, *high) in zip(stops, stops[1:]):
        if at <= b:
            part = (at - a) / (b - a)
            return tuple(int(lo + (hi - lo) * part) for lo, hi in zip(low, high))
    return tuple(stops[-1][1:])


def pictures():
    w, h = EX_W // 2, EX_H // 2

    def screen(x, y):
        edge, inner = p.coverage(x, y, w, h, 13), p.coverage(x, y, w, h, 12, 1)
        tone = _slope(x, y, w, h, (0, 0x7c, 0x7c, 0x80), (.55, 0x48, 0x48, 0x4a), (1, 0x2c, 0x2c, 0x2e))
        return tuple(int(c * inner + 31 * (1 - inner)) for c in tone) + (int(255 * edge),)      # the hairline round it: white at 12 % over black

    def art(x, y):
        return _slope(x, y, 330, 186, (0, 0xae, 0xae, 0xb2), (1, 0x63, 0x63, 0x66)) + (int(255 * p.coverage(x, y, 330, 186, 18)),)
    made = {'vc_%d.png' % r: p.rounded(2 * r + 8, 2 * r + 8, r) for r in (18, 20, 22, 24)}
    return dict(made, **{'vc_screen.png': p.png(w, h, screen), 'vc_art.png': p.png(330, 186, art), 'vc_switch.png': p.rounded(76, 44, 22), 'vc_bar.png': p.rounded(24, 7, 3.5)})


def install(skin):
    import column
    skin = Path(skin)
    media = skin / 'extras' / 'portrait'
    media.mkdir(parents=True, exist_ok=True)
    for name, data in pictures().items():
        (media / name).write_bytes(data)
    font = skin / '1080i' / 'Font.xml'
    text = font.read_text(encoding='utf-8')
    missing = [(n, f, str(s)) for n, f, s in FONTS if '<name>%s</name>' % n not in text]
    if missing:
        column.add_fonts(font, missing)
    (skin / '1080i' / NAME).write_text(xml(), encoding='utf-8')
    return [NAME]
