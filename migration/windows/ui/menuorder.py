"""The order of the PC's menu as the pages are drawn (boards v1.7/anime-02 and anime-03b). Each button keeps its number on every page; only its place changes: it slides there from the usual one,
and Left and Right ask who stands beside it. service.kodi.windows.bootstrap/menu_order.py keeps the order and says what the skin strings mean."""
from pathlib import Path
import importlib.util

_up = Path(__file__).resolve().parents[1]      # migration/windows, or in the app the add-on itself (home_rows.py draws Home there)
_spec = importlib.util.spec_from_file_location('windows_menu_order', next(f for f in (_up / 'service.kodi.windows.bootstrap/menu_order.py', _up / 'menu_order.py') if f.is_file()))
mo = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mo)

THINGS = mo.THINGS
TAB_W, GAP = 150, 4
STEP = TAB_W + GAP
WIDTH = len(THINGS) * STEP - GAP
LEFT0 = (1920 - WIDTH) // 2
IDS = {'home': 0, 'movies': 1, 'live': 2, 'tv': 3, 'library': 4, 'search': 5, 'sports': 6}      # what is added to 101 on Home and to 9301 elsewhere (home.TABS)
ON = {'sports': '!Skin.HasSetting(Portrait.TabOff.sports)', 'live': 'Skin.HasSetting(Portrait.TabOff.sports)'}      # one of the two is always there
BELL = 9207
BOTH = '[Skin.HasSetting(%s) + Skin.HasSetting(%s)]' % (mo.SIDE, mo.BOTH)      # the menu at the side with Live and Sports in it


def thing(key):
    return 'pick' if key in ON else key


def _is(name, text, usual):
    said = 'String.IsEqual(Skin.String(%s),%s)' % (name, text)
    return '[String.IsEmpty(Skin.String(%s)) | %s]' % (name, said) if usual else said


def targets(base, which):
    """[(extra condition, id)] of the button: the pick is one of two."""
    return [(' + ' + ON[key], base + IDS[key]) for key in ON] if which == 'pick' else [('', base + IDS[which])]


def slides(key):
    """The button's way from its usual place to the one it has."""
    me, out = thing(key), ''
    for n in range(len(THINGS)):
        far = (n - THINGS.index(me)) * STEP
        if far:
            out += '<animation effect="slide" start="0,0" end="%d,0" time="0" condition="%s">Conditional</animation>' % (far, _is(mo.PLACE % me, n + 1, False))
    return out


def left(key):
    return LEFT0 + THINGS.index(thing(key)) * STEP


def sideways(base, key, before=None, after=BELL):
    """<onleft> and <onright> of a button; `before` and `after`: what stands beside the first and the last one."""
    me, out = thing(key), ''
    for tag, name, step, end in (('onleft', mo.LEFT, -1, before), ('onright', mo.RIGHT, 1, after)):
        at = THINGS.index(me) + step
        usual = THINGS[at] if 0 <= at < len(THINGS) else 'end'
        for other in THINGS + ('end',):
            if other == me or other == 'end' and not end:
                continue
            for more, ident in ([('', end)] if other == 'end' else targets(base, other)):
                out += '<%s condition="%s">%s</%s>' % (tag, _is(name % me, other, other == usual) + more, ident, tag)
    return out


def at_end(base, last=True):
    """[(condition, id)] of the button that stands last (or first): where the bell's Left, or Back's Right, goes."""
    place, usual = (len(THINGS), THINGS[-1]) if last else (1, THINGS[0])
    return [(_is(mo.PLACE % which, place, which == usual) + more, ident) for which in THINGS for more, ident in targets(base, which)]
