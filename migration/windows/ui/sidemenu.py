"""The menu at the side (Settings > Customisation > Layout, board v1.7/custom-03): a narrow rail of icons at the left; going left opens it with the names, and the page moves over.

The buttons are those of the top bar with the same ids (101 to 107 on Home, 9301 to 9307 elsewhere), and so are the bell, Settings and Exit at the foot (9207, 9206, 9209): whatever asks for one of
them finds it in both kinds of menu. Search stands first until the person arranged an order on the Menu page; then theirs counts (menu_order.py, the same skin strings the top bar reads).
There is room here for Live and Sports together: Reimagined.SideBoth puts the second one under the first. A button that is not there takes no room.
Each button has a twin over the names (TWIN + its number), only while the menu is open: one button as wide as the names would lie over the page while it is closed."""
import home
import menuorder
import portrait as p

WIDE, OPEN = 114, 402
MOVE = OPEN - WIDE                       # how far the page goes when the menu opens
TOP, ROW, GAP, FOOT_ROW, FOOT_END = 162, 84, 15, 72, 36
STEP = ROW + GAP
BOTH = 'Skin.HasSetting(%s)' % menuorder.mo.BOTH
FIRST = menuorder.mo.SIDE_FIRST
PAIR = ('live', 'sports')
TWIN = 9220
FOOT = (9207, 9206, 9209)                # bell, Settings, Exit
INK, HERE, FOOT_INK = 'FFC7C7CC', p.ACCENT, 'FF98989D'      # the page one is on: the app's blue, or the colour a person chose (lookcolour.py)
PLAIN = '<scroll>false</scroll>'
SHUT = 'Window(Home).Property(Portrait.MenuShut)'      # right after a start the ring is on the page's own button: the menu stays narrow until somebody goes into it
RAISE = 60                               # with Live and Sports both on the buttons begin higher, or the last one touches the foot
ARRANGED = '!String.IsEmpty(Skin.String(%s))' % (menuorder.mo.PLACE % 'home')
GLYPH = {'search': 'magnifying-glass.png'}
NOTICE = 'Window(Home).Property(Notices.%s)'


def _place(thing, *places):
    return '[%s]' % ' | '.join('String.IsEqual(Skin.String(%s),%d)' % (menuorder.mo.PLACE % thing, n) for n in places)


def on(key):
    """When this button is there ('' : always)."""
    return '[%s | %s]' % (menuorder.ON[key], BOTH) if key in PAIR else ''


def slides(key):
    """From its place in the board's order to the one it has now."""
    me = menuorder.thing(key)
    usual, out = FIRST.index(me), ''
    move = lambda far, when: '<animation effect="slide" start="0,0" end="0,%d" time="0" condition="%s">Conditional</animation>' % (far * STEP, when) if far else ''
    for n in range(len(FIRST)):
        out += move(n - usual, _place(me, n + 1))
    if key == PAIR[1]:
        out += move(1, BOTH)
    elif me != 'pick':      # one lower when the pair before it is two
        before = ['%s + %s' % (_place(me, n), _place('pick', *range(1, n))) for n in range(2, len(FIRST) + 1)]
        if usual > FIRST.index('pick'):
            before.append('!' + ARRANGED)
        out += move(1, '%s + [%s]' % (BOTH, ' | '.join('[%s]' % b for b in before)))
    return out


def _ways(ids, key, foot):
    """Up and Down. A button that is not there hands the arrow on to the next one, as Kodi does."""
    me, out = menuorder.thing(key), ''
    enter = lambda thing, down: ids[thing] if thing != 'pick' else ids[PAIR[0] if down else PAIR[1]]
    for tag, name, step in (('onup', menuorder.mo.LEFT, -1), ('ondown', menuorder.mo.RIGHT, 1)):
        down = step > 0
        if key in PAIR and (key == PAIR[0]) == down:
            out += '<%s>%d</%s>' % (tag, ids[PAIR[1 if down else 0]], tag)
            continue
        at = FIRST.index(me) + step
        end = foot[0] if down else ids[key]
        out += '<%s condition="!%s">%d</%s>' % (tag, ARRANGED, enter(FIRST[at], down) if 0 <= at < len(FIRST) else end, tag)
        for other in FIRST + ('end',):
            if other != me:
                out += '<%s condition="String.IsEqual(Skin.String(%s),%s)">%d</%s>' % (tag, name % me, other, end if other == 'end' else enter(other, down), tag)
    return out


def _last(ids):
    """Up from the bell: the last button above it."""
    usual = menuorder.thing(FIRST[-1])
    out = '<onup condition="!%s">%d</onup>' % (ARRANGED, ids[usual])
    return out + ''.join('<onup condition="%s">%d</onup>' % (_place(thing, len(FIRST)), ids[PAIR[1]] if thing == 'pick' else ids[thing]) for thing in FIRST)


def _focus(ident):
    return 'Control.HasFocus(%d) | Control.HasFocus(%d)' % (ident, twin(ident))


def twin(ident):
    return TWIN + ident % 100 if ident // 10 not in (920, 925) else TWIN + 10 + ident % 10


def opened(ids, foot=FOOT):
    return 'String.IsEmpty(%s) + [%s]' % (SHUT, ' | '.join(_focus(i) for i in list(ids.values()) + list(foot)))


def _row(ident, h, glyph, size, name, font, ink, here, opens, clicks, ways, extra='', more=''):
    chosen, now = '[%s]' % _focus(ident), '[%s]' % here if here else ''
    plain = '![%s]' % chosen + (' + !%s' % now if now else '')
    out = ''.join(p.surface(15, 0, w - 30, h, 'rw_card.png', 'FFFFFFFF', 24, '<visible>%s + %s</visible>' % (chosen, when)) for w, when in ((OPEN, '[%s]' % opens), (WIDE, '![%s]' % opens)))
    shades = [('FF000000', chosen), (ink, plain)] + ([(HERE, '!%s + %s' % (chosen, now))] if now else [])
    for shade, when in shades:
        out += p.icon(35, (h - size) // 2, size, glyph, shade, '<visible>%s</visible>' % when)
        out += p.label(105, 0, OPEN - 135, h, '[B]%s[/B]' % name if font == 'wd_v12_opt' else name, font, p.WHITE if shade == ink else shade, 'left', PLAIN + '<visible>[%s] + %s</visible>' % (opens, when))
    for number, x, w, when in ((ident, 0, WIDE, ''), (twin(ident), WIDE, OPEN - WIDE, '<visible>%s</visible>' % opens)):
        out += ('<control type="button" id="%d"><left>%d</left><top>0</top><width>%d</width><height>%d</height><label></label><texturefocus /><texturenofocus />%s%s%s%s</control>'
                % (number, x, w, h, when, extra, clicks, ways))
    return out + more


def rail(ids, here, actions, into, back='', foot=FOOT):
    """ids: {key: number}; here: {key: when one is on that page}; actions: {key: [(condition, builtin)]}; into: the <onright> lines that lead to the page; back: <onback> lines."""
    opens = opened(ids, foot)
    bell, gear, leave = foot
    out = p.image(0, 0, WIDE, 1080, p.MEDIA + 'white.png', 'FF121214', '<visible>![%s]</visible>' % opens) + p.image(0, 0, OPEN, 1080, p.MEDIA + 'white.png', 'FF121214', '<visible>%s</visible>' % opens)
    click = lambda steps: ''.join('<onclick%s>%s</onclick>' % (' condition="%s"' % when if when else '', p.e(what)) for when, what in steps)
    names = {key: (title, glyph) for _, key, title, glyph in home.TABS}
    buttons = ''
    for key in [k for thing in FIRST for k in (PAIR if thing == 'pick' else (thing,))]:
        title, glyph = names[key]
        seen = '<visible>%s</visible>' % on(key) if on(key) else ''
        wake = '' if here.get(key) and foot == FOOT else '<onfocus>ClearProperty(Portrait.MenuShut,home)</onfocus>'
        buttons += ('<control type="group"><left>0</left><top>%d</top><width>%d</width><height>%d</height>%s%s%s</control>'
                % (TOP + FIRST.index(menuorder.thing(key)) * STEP, OPEN, ROW, seen, slides(key),
                   _row(ids[key], ROW, GLYPH.get(key, glyph), 45, home.maybe(title), 'wd_v12_opt', INK, here.get(key, ''), opens, click(actions[key]), _ways(ids, key, foot) + into + back,
                        wake + ('<enable>%s</enable>' % on(key) if on(key) else ''))))
    out += ('<control type="group"><left>0</left><top>0</top><width>%d</width><height>1080</height><animation effect="slide" start="0,0" end="0,-%d" time="0" condition="%s">Conditional</animation>%s</control>'
            % (OPEN, RAISE, BOTH, buttons))
    count = '!String.IsEmpty(%s)' % (NOTICE % 'Count')
    needs = '!String.IsEmpty(%s)' % (NOTICE % 'Needs')
    active = '!String.IsEmpty(%s)' % (NOTICE % 'Active')
    badge = ''.join('<control type="group"><left>58</left><top>6</top><visible>%s</visible>%s%s</control>' % (when, p.image(0, 0, 32, 32, p.MEDIA + 'dot.png', tint), p.label(
        0, 0, 32, 32, '$INFO[%s]' % (NOTICE % name), 'wd_s_chip', p.WHITE, 'center', PLAIN)) for name, tint, when in (
            ('Count', 'FF0A84FF', '%s + %s + !%s' % (active, count, needs)), ('Needs', 'FFFF453A', needs)))
    dot = p.image(60, 12, 20, 20, p.MEDIA + 'dot.png', 'FFFF453A', '<visible>!String.IsEmpty(Window(Home).Property(KodiIOS.SetupDot))</visible>')
    import header
    last = ((bell, 'bell.png', 'Notifications', p.NOTICES, _last(ids) + '<ondown>%d</ondown>' % gear, badge), (gear, 'gear.png', 'Settings', p.SETTINGS, '<onup>%d</onup><ondown>%d</ondown>' % (bell, leave), dot),
            (leave, 'power.png', 'Exit', header.EXIT_ACTION, '<onup>%d</onup><ondown>%d</ondown>' % (gear, leave), ''))
    for n, (ident, glyph, name, action, ways, more) in enumerate(last):
        out += ('<control type="group"><left>0</left><top>%d</top><width>%d</width><height>%d</height>%s</control>'
                % (1080 - FOOT_END - (len(last) - n) * FOOT_ROW, OPEN, FOOT_ROW, _row(ident, FOOT_ROW, glyph, 39, home.X(name), 'wd_v12_tip', FOOT_INK, '', opens, click([('', action)]), ways + into + back, '', more)))
    return '<control type="group"><left>0</left><top>0</top><width>%d</width><height>1080</height>%s</control>' % (OPEN, out)


def moved(body, ids, left=0, foot=FOOT):
    """What stands beside the menu: `left` from the edge, and over by MOVE while the menu is open."""
    return ('<control type="group"><left>%d</left><top>0</top><width>1920</width><height>1080</height><animation effect="slide" start="0,0" end="%d,0" time="180" tween="cubic" easing="out" condition="%s">'
            'Conditional</animation>%s</control>' % (left, MOVE, opened(ids, foot), body))
