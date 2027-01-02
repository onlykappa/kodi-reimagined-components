"""The menu of the PC: six buttons, which one stands third, and their order (boards v1.7/anime-02, anime-03 and anime-03b, approved by Sir 2027-01-01). Compatible with Kodi's embedded
Python 3.8; migration/windows/ui/menuorder.py reads the names from here when the pages are built.

Home, Movies, TV, Library and Search are always on. The sixth is the person's pick: Sports (a new app) or Live, one of them always on. Anime joins PICKS once its page exists: no switch for a page
that is not there. The pick is kept in the switches the app already has (Portrait.TabOff.sports and .live), so what reads those (Sports' loading ahead, the Start page) needs nothing new.
The order is kept as skin strings, which the drawn menu reads by itself: the place of each button and its neighbours, so Left and Right follow. Nothing is stored for the usual order.
"""
THINGS = ('home', 'movies', 'pick', 'tv', 'library', 'search')      # the usual order
NAMES = {'home': 'Home', 'movies': 'Movies', 'tv': 'TV', 'library': 'Library', 'search': 'Search'}
PICKS = (('live', 'Live', 'Channels and the TV guide'), ('sports', 'Sports', 'Games, scores and replays'))
FRESH = 'sports'
SIDE_FIRST = ('search', 'home', 'movies', 'pick', 'tv', 'library')      # the usual order of the menu at the side (board v1.7/custom-03)
SIDE, BOTH = 'Reimagined.MenuSide', 'Reimagined.SideBoth'      # skin settings: the menu stands at the side (layout_page.py); there Live and Sports are both on
PLACE, LEFT, RIGHT = 'Reimagined.MenuPlace.%s', 'Reimagined.MenuLeft.%s', 'Reimagined.MenuRight.%s'      # 1 to 6; the neighbour, 'end' where there is none
OFF = 'Portrait.TabOff.%s'
SYNC = 'RunScript(service.kodi.ios.bootstrap,tabs_sync)'


def at_side(kodi):
    return bool(kodi.getCondVisibility('Skin.HasSetting(Reimagined.MenuSide)'))      # written out, for scripts/skin_setting_names.py


def usual_order(kodi):
    return SIDE_FIRST if at_side(kodi) else THINGS


def strings(order, first=THINGS):
    """{skin string: text} of an order; every text is '' for the usual one (`first`)."""
    usual = tuple(order) == tuple(first)
    out = {}
    for n, thing in enumerate(order):
        out[PLACE % thing] = '' if usual else str(n + 1)
        out[LEFT % thing] = '' if usual else order[n - 1] if n else 'end'
        out[RIGHT % thing] = '' if usual else order[n + 1] if n + 1 < len(order) else 'end'
    return out


def read(kodi):
    places = {thing: kodi.getInfoLabel('Skin.String(%s)' % (PLACE % thing)) for thing in THINGS}
    if sorted(places.values()) != [str(n + 1) for n in range(len(THINGS))]:      # nothing stored, or not whole
        return list(usual_order(kodi))
    return sorted(THINGS, key=lambda thing: places[thing])


def write(kodi, order, before=None):
    """Stores the order. `before`: the order written last, when the skin may not have taken it in yet."""
    first = usual_order(kodi)
    old = strings(before, first) if before else {name: kodi.getInfoLabel('Skin.String(%s)' % name) for name in strings(THINGS)}
    for name, text in strings(order, first).items():
        if old[name] != text:
            kodi.executebuiltin('Skin.SetString(%s,%s)' % (name, text) if text else 'Skin.Reset(%s)' % name)


def moved(order, thing, to):
    """The order with this button at place `to` (from 0), the others closing up."""
    rest = [other for other in order if other != thing]
    return rest[:to] + [thing] + rest[to:]


def _off(kodi, key):
    return bool(kodi.getCondVisibility('Skin.HasSetting(%s)' % (OFF % key)))


def pick(kodi):
    """The third button: Live only when Sports is switched off and Live is not."""
    return 'live' if _off(kodi, 'sports') and not _off(kodi, 'live') else FRESH


def pick_name(key):
    return next(name for other, name, _ in PICKS if other == key)


def set_pick(kodi, key):
    """This one on, the others off. True when something changed."""
    changed = False
    for other, _, _ in PICKS:
        if _off(kodi, other) != (other != key):
            kodi.executebuiltin('Skin.%s(%s)' % ('Reset' if other == key else 'SetBool', OFF % other))
            changed = True
    if changed:
        kodi.executebuiltin(SYNC)
    return changed


def picks(kodi):
    """The pages of PICKS that are in the menu: one on top, one or both at the side."""
    both = at_side(kodi) and kodi.getCondVisibility('Skin.HasSetting(Reimagined.SideBoth)')
    return [key for key, _, _ in PICKS] if both else [pick(kodi)]


def press_pick(kodi, key, on):
    """A switch of the Menu page was pressed; `on`: what is in the menu now. -> what is in it then. On top one goes as the other comes; at the side they are free, but one always stays."""
    if not at_side(kodi):
        set_pick(kodi, key)
        return [key]
    left = [k for k in on if k != key] if key in on else [k for k, _, _ in PICKS if k in on or k == key]
    if not left:
        return list(on)
    kodi.executebuiltin('Skin.%s(%s)' % ('SetBool' if len(left) > 1 else 'Reset', BOTH))
    if len(left) == 1:
        set_pick(kodi, left[0])
    return left


def settle(kodi):
    """An app that had seven buttons, or Movies or TV switched off, gets the six (at a start)."""
    for key in ('movies', 'tv'):
        if _off(kodi, key):
            kodi.executebuiltin('Skin.Reset(%s)' % (OFF % key))
    return set_pick(kodi, pick(kodi))


def reset(kodi):
    write(kodi, list(usual_order(kodi)))
    kodi.executebuiltin('Skin.Reset(%s)' % BOTH)
    set_pick(kodi, FRESH)


def start(kodi, monitor, log):
    """Once Home is up: the skin's settings can be read then."""
    while not kodi.getCondVisibility('Window.IsVisible(home)'):
        if monitor.waitForAbort(1):
            return
    import layout_page
    layout_page.tell_skin(kodi)
    if settle(kodi):
        log('menu: six buttons, third is %s' % pick(kodi))
