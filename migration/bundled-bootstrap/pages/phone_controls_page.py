"""portrait/IOSPhoneVideoControls.xml: Settings, Customisation, Video Controls on a phone and an upright tablet (Version 1.7, approved board custom-10, "Phones"): the screen a person sees
while watching stays on top, the choices move under it, and every press shows there at once. What is kept is phone_controls.py; the script is video_controls_page.py.

The example stands still on purpose: the page is longer than a phone, and a switch at its end would change something out of sight. Its TV sign is the player's own (Android has another).
Window property vc.shows: 'paused' after one of the two "when paused" rows, otherwise an episode as on the board. The words texts() gives are put in by the script: a page can not add a sign to
a translated word, nor ask for one with a context."""
import re

import phone_controls as v
import player_osd
from links_phone_parts import BLACK, CARD, GREY, WHITE, Kit, is_, prop, see
from reimagined_words import t

WINDOW = 'IOSPhoneVideoControls.xml'
BACK, LIST, SKIP, HIDE, ROW, RESET = 9001, 9300, 9910, 9914, 9920, 9950
PAUSED_ROWS = tuple(ROW + n for n, (_, setting) in enumerate(v.SWITCHES) if setting in (v.NO_ART, v.NO_TEXT))
TOP, HIGH = 200, 547                                # the example: 16 to 9, across the page
BLOCK, CHOICE_Y, CHOICE, ROW_H, GAP, ROW_GAP = 261, 110, 125, 151, 20, 16
BLUE, GREEN, LIGHT = 'FF0A84FF', 'FF30D158', 'FFE5E5EA'
PAUSED, WATCHING = is_('vc.shows', 'paused'), '!' + is_('vc.shows', 'paused')
HIDE_NOW = 'Skin.String(OSD_Timeout)'
SCREEN = 'vc_phone_screen.png'


def texts():
    """{window property: words}"""
    return {'vc.default': t('default', 'choice'), 'vc.next': t('Next Episode') + '  \u203a', 'vc.intro': t('Skip intro') + '  \u203a', 'vc.show': t('Example Show') + ' \u00b7 S1 E2'}


def hide_is(seconds):
    return 'String.IsEqual(%s,%s)' % (HIDE_NOW, seconds) if seconds != '0' else '[String.IsEmpty(%s) | String.IsEqual(%s,0)]' % (HIDE_NOW, HIDE_NOW)


SKIP_CHOICES = [('%s s' % (s or 10), v.skip_is(s), 'Skin.SetString(%s,%s)' % (v.SKIP, s) if s else 'Skin.Reset(%s)' % v.SKIP) for s in v.SKIPS]
HIDE_CHOICES = [('%s s' % s if s != '0' else 'Never', hide_is(s), 'Skin.SetString(%s,%s)' % (v.HIDE, s)) for s in v.HIDES]


def press(k, ident, x, y, w, h, actions, moves, border=44):
    """k.press with what it does and where the arrow keys go."""
    more = ''.join('<onclick>%s</onclick>' % k.p.e(a) for a in actions) + ''.join('<on%s>%d</on%s>' % (way, to, way) for way, to in moves)
    return k.press(ident, x, y, w, h, border=border).replace('</control>', more + '</control>')


def block(k, name, base, choices, up, down):
    """A name with its choices under it, across the whole width; the chosen one is white with a blue tick."""
    inset, count = 33, len(choices)
    w = (k.w - 2 * inset - (count - 1) * 10) // count
    out = k.card(k.x, 0, k.w, BLOCK, CARD) + k.text(k.x + 46, 26, k.w - 92, 72, name, 'p_set1', WHITE)
    for n, (words, state, action) in enumerate(choices):
        x = k.x + inset + n * (w + 10)
        out += k.pic(x, CHOICE_Y, w, CHOICE, 'card43.png', WHITE, state, 43)
        up_a_little = 18 if n == 0 else 0           # the small word stands under the first
        for seen, font, ink in ((state, 'p_tile', BLACK), ('!' + state, 'p_sub', WHITE)):
            out += k.text(x, CHOICE_Y - up_a_little, w, CHOICE, words, font, ink, 'center', seen)
        if n == 0:
            out += k.text(x, CHOICE_Y + 68, w, 42, prop('vc.default'), 'p_cap', 'FF8E8E93', 'center')
        out += press(k, base + n, x, CHOICE_Y, w, CHOICE, [action], (('up', up), ('down', down), ('left', base + max(n - 1, 0)), ('right', base + min(n + 1, count - 1))))
        out += ('<control type="group"><left>%d</left><top>%d</top>%s' % (x + w - 38, CHOICE_Y - 19, see(state)) + k.pic(0, 0, 50, 50, 'avatar_s.png', BLUE) + k.p.icon(5, 5, 40, 'check.png', WHITE) + '</control>')
    return part(k, BLOCK, out)


def row(k, n):
    name, setting = v.SWITCHES[n]
    on, ident, right = '!' + v.off(setting), ROW + n, k.x + k.w - 33
    out = (k.card(k.x, 0, k.w, ROW_H, CARD) + k.text(k.x + 46, 0, k.w - 46 - 33 - 144 - 16, ROW_H, name, 'p_set1', WHITE) +
           k.pic(right - 144, 43, 144, 64, 'toggle_on.png', WHITE, on) + k.pic(right - 144, 43, 144, 64, 'toggle_off.png', WHITE, v.off(setting)))
    return part(k, ROW_H, out + press(k, ident, k.x, 0, k.w, ROW_H, ['Skin.ToggleSetting(%s)' % setting],
                                      (('up', ident - 1 if n else HIDE), ('down', ident + 1 if n < len(v.SWITCHES) - 1 else RESET))))


def part(k, high, inner):
    return '<control type="group"><width>%d</width><height>%d</height>%s</control>' % (k.p.WIDTH, high, inner)


def words_in_a_row(x, y, w, h, parts, gap=0, condition=''):
    """Words beside each other, each as wide as it is in its language. parts: (words, font, colour, condition)."""
    return ('<control type="grouplist"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><orientation>horizontal</orientation><itemgap>%d</itemgap>%s%s</control>' % (x, y, w, h, gap, see(condition), ''.join(
        '<control type="label"><width>auto</width><height>%d</height><font>%s</font><textcolor>%s</textcolor><aligny>center</aligny><label>%s</label>%s</control>' % (h, font, colour, text, see(seen))
        for text, font, colour, seen in parts)))


def tv_sign():
    """The picture on the player's Play on TV button."""
    found = re.search(r'<control type="button" id="7102">.*?</control><control type="image">.*?<texture[^>]*>([^<]+)</texture>', player_osd.window(), re.S)
    return found.group(1)


def example(k):
    p, w = k.p, k.w
    icon = lambda x, y, size, name, seen='', extra='': p.icon(x - size // 2, y - size // 2, size, name, WHITE, see(seen) + extra)
    slide = '<animation effect="slide" end="78,0" time="0" condition="%s">Conditional</animation>' % v.off(v.NO_SPEED)
    mask = p.MEDIA + 'thumb_mask.png'
    top = (icon(52, 49, 50, 'chevron-left.png') +
           k.text(109, 25, 440, 48, prop('vc.next'), 'p_tab', WHITE, cond='!' + v.off(v.NO_NEXT)) +
           icon(609, 49, 50, 'gear.png', '!' + v.off(v.NO_PICTURE), slide) + icon(687, 49, 50, 'gauge-high.png', '!' + v.off(v.NO_SPEED)) + icon(765, 49, 50, 'file-waveform.png') +
           icon(843, 49, 50, 'closed-captioning.png') + icon(921, 51, 40, tv_sign()))
    middle = icon(w // 2, 271, 72, 'pause.png')
    for x, flip in ((251, False), (w - 251, True)):
        middle += p.icon(x - 36, 235, 72, p.MEDIA + 'skip_arrow.png').replace('<texture ', '<texture flipx="true" ' if flip else '<texture ')
        middle += ''.join(k.text(x - 50, 236, 100, 72, '$NUMBER[%s]' % (s or 10), 'p_tab', WHITE, 'center', v.skip_is(s)) for s in v.SKIPS)
    intro = ('<control type="grouplist"><left>%d</left><top>356</top><width>500</width><height>56</height><orientation>horizontal</orientation><align>right</align>%s'
             '<control type="button"><width>auto</width><height>56</height><font>p_tab</font><align>center</align><aligny>center</aligny><textoffsetx>26</textoffsetx><label>%s</label>'
             '<textcolor>%s</textcolor><disabledcolor>%s</disabledcolor><enable>false</enable><texturefocus border="28">%spill_56.png</texturefocus><texturenofocus border="28">%spill_56.png</texturenofocus>'
             '</control></control>' % (w - 34 - 500, see('!' + v.off(v.NO_INTRO)), prop('vc.intro'), BLACK, BLACK, p.MEDIA, p.MEDIA))
    foot = (k.text(34, 421, 740, 48, prop('vc.show'), 'p_tab', WHITE) +
            k.pic(34, 476, 776, 8, 'dot.png', '40FFFFFF', '', 4) + k.pic(34, 476, 290, 8, 'dot.png', WHITE, '', 4) + k.pic(313, 469, 22, 22, 'dot.png', WHITE) +
            k.text(w - 34 - 124, 456, 124, 48, '-1:12:40', 'p_cap', LIGHT, 'right') +
            words_in_a_row(34, 490, 850, 48, (('Info', 'p_tab', WHITE, ''), ('Continue Watching', 'p_tab', WHITE, '!' + v.off(v.NO_CONTINUE))), 38))
    art = k.group_at(34, 250, k.card(0, 0, 286, 161, 'FF8E8E93') + k.text(0, 0, 286, 161, 'Artwork', 'p_tile', WHITE, 'center'), '!' + v.off(v.NO_ART))
    paused = (icon(w // 2, 220, 84, 'play.png') + art + k.text(34, 428, 860, 48, 'Example Film', 'p_tile', WHITE) +
              words_in_a_row(34, 482, 900, 44, (('[B]\u2605 0.0[/B]', 'p_cap', GREEN, ''), ('A short description of the movie shows here.', 'p_cap', LIGHT, '')), 20, '!' + v.off(v.NO_TEXT)))
    return k.group_at(k.x, TOP, p.image(0, 0, w, HIGH, p.MEDIA + SCREEN, WHITE, diffuse=mask) +
                      k.group_at(0, 0, p.image(0, 0, w, HIGH, p.MEDIA + 'white.png', '66000000', diffuse=mask) + top + middle + intro + foot, WATCHING) + k.group_at(0, 0, paused, PAUSED))


class Page(Kit):
    def group_at(self, x, y, inner, condition=''):
        return '<control type="group"><left>%d</left><top>%d</top>%s%s</control>' % (x, y, see(condition), inner)


def page(p):
    k, space = Page(p), lambda h: '<control type="image"><width>1</width><height>%d</height><texture /></control>' % h
    last = ROW + len(v.SWITCHES) - 1
    reset = k.text(k.x, 0, k.w, 120, 'Reset to defaults', 'p_sub', GREY, 'center') + press(k, RESET, k.x + 186, 0, k.w - 372, 120, v.RESET, (('up', last),))
    parts = [block(k, 'Skip by', SKIP, SKIP_CHOICES, BACK, HIDE), block(k, 'Hide buttons after', HIDE, HIDE_CHOICES, SKIP, ROW)]
    rows = [row(k, n) for n in range(len(v.SWITCHES))]
    listed = space(GAP) + space(GAP).join(parts) + space(GAP) + space(ROW_GAP).join(rows) + part(k, 120, reset) + space(100)
    top = TOP + HIGH + 4
    scrolls = ('<control type="grouplist" id="%d"><left>0</left><top>%d</top><width>%d</width><bottom>0</bottom><orientation>vertical</orientation><itemgap>0</itemgap>'
               '<usecontrolcoords>true</usecontrolcoords><scrolltime tween="cubic" easing="out">200</scrolltime>%s</control>' % (LIST, top, p.WIDTH, listed))
    return k.window(scrolls + example(k) + k.heading('Video Controls'), SKIP, 'Video Controls (board v1.7/custom-10), drawn by phone_controls_page.py')


def screen(p, w=32, h=18):
    """The grey film behind the example, darker to the lower right. Small: Kodi makes the shades between."""
    stops = ((0, 0x7c, 0x7c, 0x80), (.55, 0x48, 0x48, 0x4a), (1, 0x2c, 0x2c, 0x2e))

    def pixel(x, y):
        at = (x + y) / float(w + h - 2)
        (a, *low), (b, *high) = next(pair for pair in zip(stops, stops[1:]) if at <= pair[1][0])
        return tuple(int(one + (two - one) * (at - a) / (b - a)) for one, two in zip(low, high)) + (255,)
    return p.png(w, h, pixel)


def files(p):
    """{relative path: bytes} for pages.files."""
    return {p.FOLDER + '/' + WINDOW: page(p).encode(), 'extras/portrait/' + SCREEN: screen(p)}
