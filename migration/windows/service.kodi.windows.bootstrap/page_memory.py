"""What the Start page needs to know (board v1.7/custom-08, Version 1.7): which page was open last ("Where you left off"), and what Home, Movies and TV show, so the page's small
picture is the person's own and no film pictures are in the package. It only reads what Kodi already has on the screen: nothing is asked from the internet.
Compatible with Kodi's embedded Python 3.8."""
import json
import os

import set_extra

NAME = 'page-memory.json'
POLL = 1.5
STOOD = 3              # looks in a row a page must stand before it counts: passing through Home on the way out is not "where you left off"
AGAIN = 1200           # looks until a page's pictures are read again (30 minutes)
CARDS = 7
LAYOUT_CARDS = 9       # posters a row shows in the Layout page's pictures
# The lists of ui/home.py: the big picture, Continue Watching, and the poster rows under it.
LISTS = {'home': (4000, 5001, range(5002, 5012)), 'movies': (14000, 15001, range(15002, 15013)), 'tv': (24000, 25001, range(25002, 25013))}
OVER = (('live', 'Window.IsVisible(IOSLive.xml)'), ('sports', 'Window.IsVisible(IOSSports.xml)'), ('library', 'Window.IsActive(1103)'))


def page_now(kodi):
    """The main page on top ('home' included), None while it is anything else (a film page, Settings, a video, a question)."""
    see = kodi.getCondVisibility
    if see('Player.HasVideo'):
        return None
    for key, here in OVER:
        if see(here):
            return key
    if see('Window.IsActive(home) + !System.HasActiveModalDialog'):
        tab = kodi.getInfoLabel('Window(Home).Property(Portrait.Tab)')
        return tab if tab in ('movies', 'tv') else 'home'
    return None


def keep_last(kodi, page):
    """Writes the page down, only while 'Where you left off' is chosen and only when it changed."""
    if kodi.getInfoLabel('Skin.String(%s)' % set_extra.OPEN_ON) != 'last' or kodi.getInfoLabel('Skin.String(%s)' % set_extra.LAST) == page:
        return False
    kodi.executebuiltin('Skin.SetString(%s,%s)' % (set_extra.LAST, page))
    return True


def _cards(kodi, ident, arts):
    out = []
    for n in range(CARDS):
        item = 'Container(%d).ListItemAbsolute(%d)' % (ident, n)
        name = kodi.getInfoLabel(item + '.Label')
        art = next((a for a in (kodi.getInfoLabel('%s.Art(%s)' % (item, kind)) for kind in arts) if a), '')
        if name and art:
            out.append({'name': name, 'art': art})
    return out


def _facts(kodi, item):
    left = kodi.getInfoLabel(item + '.Property(KodiIOS.Left)')
    return left or '  ·  '.join(text for text in (kodi.getInfoLabel('%s.%s' % (item, part)) for part in ('Genre', 'Year', 'MPAA')) if text)


def _rows(kodi, watching, rows):
    """The first two rows that have something, for the small pictures of the Layout page: their posters, and what Shift tells of the first one."""
    out = []
    for ident in (watching,) + tuple(rows):
        cards = []
        for n in range(LAYOUT_CARDS):
            item = 'Container(%d).ListItemAbsolute(%d)' % (ident, n)
            art = lambda *kinds: next((a for a in (kodi.getInfoLabel('%s.Art(%s)' % (item, kind)) for kind in kinds) if a), '')
            if not kodi.getInfoLabel(item + '.Label'):
                break
            cards.append({'poster': art('poster', 'tvshow.poster'), 'wide': art('landscape', 'fanart') if ident == watching else ''})
        if cards:
            item = 'Container(%d).ListItemAbsolute(0)' % ident
            out.append({'id': ident, 'wide': ident == watching, 'cards': cards, 'title': kodi.getInfoLabel(item + '.Label'), 'facts': _facts(kodi, item), 'plot': kodi.getInfoLabel(item + '.Plot'),
                        'art': next((a for a in (kodi.getInfoLabel('%s.Art(%s)' % (item, kind)) for kind in ('fanart', 'tvshow.fanart', 'landscape')) if a), '')})
        if len(out) == 2:
            break
    return out


def look(kodi, page):
    """{'title', 'art', 'wide': [...], 'posters': [...]} of the page on screen; None while its big picture is not there yet."""
    hero, watching, rows = LISTS[page]
    art = kodi.getInfoLabel('Container(%d).ListItem.Art(fanart)' % hero)
    if not art:
        return None
    posters = []
    for ident in rows:
        posters = _cards(kodi, ident, ('poster',))
        if len(posters) >= 4:
            break
    item = 'Container(%d).ListItem' % hero
    more = {'facts': _facts(kodi, item), 'plot': kodi.getInfoLabel(item + '.Plot'), 'rows': _rows(kodi, watching, rows)} if page == 'home' else {}
    return {**more, 'title': kodi.getInfoLabel('Container(%d).ListItem.Label' % hero), 'art': art, 'wide': _cards(kodi, watching, ('landscape', 'fanart')), 'posters': posters}


def load(folder):
    try:
        with open(os.path.join(folder, NAME), encoding='utf-8') as file:
            data = json.load(file)
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def save(folder, page, seen):
    data = load(folder)
    if data.get(page) == seen:
        return False
    data[page] = seen
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, NAME)
    with open(path + '.tmp', 'w', encoding='utf-8') as file:
        json.dump(data, file, ensure_ascii=False)
    os.replace(path + '.tmp', path)
    return True


def step(kodi, folder, state):
    page = page_now(kodi)
    state['stood'] = state.get('stood', 0) + 1 if page and page == state.get('page') else 1
    state['page'] = page
    state['n'] = state.get('n', 0) + 1
    if not page or state['stood'] < STOOD:
        return
    keep_last(kodi, page)
    if page in LISTS and state['n'] >= state.get(page, 0):
        seen = look(kodi, page)
        if seen:
            save(folder, page, seen)
            state[page] = state['n'] + (AGAIN if seen['posters'] else 10)      # rows still on their way: again soon


def run(kodi, monitor, folder, log):
    state = {}
    while not monitor.waitForAbort(POLL):
        try:
            step(kodi, folder, state)
        except Exception as error:
            log('Kodi Windows page memory: %s' % type(error).__name__)
            if monitor.waitForAbort(60):
                return
