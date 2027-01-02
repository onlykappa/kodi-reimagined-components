"""Movies and TV rows load in the background, not with the stop refresh (owner 2026-12-15: after a stream, Home's rows took about 15 s to fill).

Kodi reloads every Home row when playback stops, 0.4 s each, 9 or 10 of them for the Movies and TV tabs that are not showing. The skin gives those rows no source unless Portrait.Seen.<tab> is
set on Home (windows/ui/home.py, lazy_tab_rows). This watcher clears the marks when a video starts, so the stop refresh has nothing hidden to load, and sets them again a few seconds after Home
has filled, one tab at a time, so the tabs are ready before they are tapped. The tab's own button sets its mark too. Compatible with Kodi's embedded Python 3.8."""
import json
import os
import re
import time

TABS = ('movies', 'tv')
QUIET = 6.0           # seconds Home has been filled and idle before the first tab loads
GAP = 8.0             # seconds between one tab's load and the next
POLL = 0.5
COLLECT = 'Portrait.Collect'       # = ui/home.py COLLECT
COLLECT_AT = (1.0, 5.0, 12.0, 25.0)   # seconds after Home's first poster row filled
COLLECT_FOR = 1.0
LISTED = 'KodiIOS.ContinueListed'     # = ios_continue.LISTED
CONTINUE_ROW = 5001
ANSWER_WAIT, ANSWER_FOR = 40.0, 3.0   # seconds: how long the first answer is waited for, and how long the row is let in for it at most

ROWS = {'home': range(5001, 5032), 'movies': range(15001, 15032), 'tv': range(25001, 25032)}      # = ui/home.py, the rows of each tab: Continue Watching and the 30 a person can have
HERO = {'home': 4000, 'movies': 14000, 'tv': 24000}
OPENING = 'KodiWindows.Opening'       # = give_way.PROPERTY
LOOK, LOOK_LATER, EARLY = 0.5, 1.0, 60.0     # seconds between two looks of first_tabs, in its first minute and after it
QUICK = 0.1           # and while a tab's lists are on their way, if KEPT knows which
SETTLED = 1.5         # seconds without one more filled row: the tab's lists are in (Kodi fetches three at a time, up to a second apart)
KEPT = 'tab-rows.json'      # the rows that filled at the last start. With them the last row ends the wait at once: SETTLED and the slow looks were 4 of the 10 s until TV was filled (2027-01-01)
TAB_LIMIT = 15.0      # seconds one tab may hold up the next, and Home the first of them
_first = [False]      # first_tabs is at work: step() leaves the marks to it


def mark(xbmc, tab):
    return xbmc.getInfoLabel('Window(Home).Property(Portrait.Seen.%s)' % tab) == '1'


def shown_tab(xbmc):
    """The one of Home's three pages that is on the screen. The app may open on Movies or TV (Start page): then Home's own rows stay empty until somebody goes there."""
    tab = xbmc.getInfoLabel('Window(Home).Property(Portrait.Tab)')
    return tab if tab in TABS else 'home'


def home_filled(xbmc):
    """Any row of Home past Continue Watching and the two library rows has something. Only the fourth row was asked until 2027-01-01: with an empty row moved there, or one that itself waits
    behind the previews, nobody let Continue Watching in when Home was drawn again, and it was gone until the next start."""
    return any(int(xbmc.getInfoLabel('Container(%d).NumItems' % ident) or 0) > 0 for ident in list(ROWS['home'])[3:])


def posters_there(xbmc, tab):
    if tab == 'home':
        return home_filled(xbmc)
    return any(xbmc.getCondVisibility('Integer.IsGreater(Container(%d).NumItems,0)' % ident) for ident in list(ROWS[tab])[2:])      # past Continue Watching and the library row


def step(xbmc, state, now):
    """One poll. Returns the commands to run (builtins) and updates state."""
    playing = xbmc.getCondVisibility('Player.HasVideo')
    out = []
    if playing:
        state['quiet_since'] = None
        for tab in TABS:
            if mark(xbmc, tab):
                out.append('ClearProperty(Portrait.Seen.%s,home)' % tab)
        state['last_set'] = 0.0
        return out
    if xbmc.getCondVisibility('Window.IsActive(home)'):
        shown = xbmc.getInfoLabel('Window(Home).Property(Portrait.Tab)')
        if shown in TABS and not mark(xbmc, shown):
            # PC 2026-12-18: a live game played from the TV tab and stopped there; the tab came back with its preview pictures over empty lists (nothing could be
            # tapped) and stayed so, because only its button or the background reload below sets the mark again. The tab on screen reloads at once.
            state['last_set'] = now
            return ['SetProperty(Portrait.Seen.%s,1,home)' % shown]
    # Items, not 'not IsUpdating': on the same PC Container(5004) had its 21 items and still reported updating minutes after the stop, so this never went on.
    filled = xbmc.getCondVisibility('Window.IsActive(home)') and home_filled(xbmc)
    if not filled:
        state['quiet_since'] = None
        return out
    if state.get('quiet_since') is None:
        state['quiet_since'] = now
    if _first[0] or now - state['quiet_since'] < QUIET or now - state.get('last_set', 0.0) < GAP:
        return out
    for tab in TABS:
        if not mark(xbmc, tab):
            state['last_set'] = now
            out.append('SetProperty(Portrait.Seen.%s,1,home)' % tab)
            break
    return out


def collect(xbmc, state, now, worth):
    """Continue Watching (and the library rows) empty after a start: they are hidden while the previews are drawn, and Kodi hands a list its answer only while its row is
    processed (ui/home.py, above_preview). The page that is on the screen is looked at, and each page gets its own turns. A few times after it filled, rows still waiting for an answer are let in for a second: one frame is enough when the answer is there.
    A second only, because a waiting row holds its room and pushes the posters down. `worth()`: is there anything such a row could show. Returns the commands to run."""
    if state.get('collect_until') is not None:
        if now < state['collect_until']:
            return []
        state['collect_until'] = None
        return ['ClearProperty(%s,home)' % COLLECT]
    tab = shown_tab(xbmc)
    filled = xbmc.getCondVisibility('Window.IsActive(home)') and not xbmc.getCondVisibility('Player.HasVideo') and posters_there(xbmc, tab)
    if not filled or state.setdefault('collect_tab', tab) != tab:
        state['collect_tab'] = tab
        state['collect_since'], state['collected'] = None, 0
        return []
    if state.get('collect_since') is None:
        state['collect_since'], state['collected'] = now, 0
    done = state['collected']
    if done >= len(COLLECT_AT) or now - state['collect_since'] < COLLECT_AT[done]:
        return []
    state['collected'] = done + 1
    if not worth():
        return []
    state['collect_until'] = now + COLLECT_FOR
    return ['SetProperty(%s,1,home)' % COLLECT]


def first_answer(xbmc, monitor, log, clock=time.monotonic):
    """Home's Continue Watching at the start of Kodi, in a thread of its own from the moment the previews are drawn. The list is ready 2 to 6 s after Home opens, but the row is hidden behind
    the previews (ui/home.py, above_preview) and collect() first lets it in a second after all of set-up: the row came 10 to 16 s after Home, long after every other row (laptop, 2026-12-31).
    The list says when it is ready (LISTED), so a row still on its way never holds its room and pushes the posters down."""
    if shown_tab(xbmc) != 'home':
        return False            # the app opened on Movies or TV: Home's row is not drawn, and collect() lets that page's own row in
    number = 'Container(%d).NumItems' % CONTINUE_ROW
    end = clock() + ANSWER_WAIT
    while not xbmc.getInfoLabel('Window(Home).Property(%s)' % LISTED):
        if clock() >= end or monitor.waitForAbort(0.1):
            return False
    if xbmc.getInfoLabel('Window(Home).Property(%s)' % LISTED) == '0' or int(xbmc.getInfoLabel(number) or 0) > 0:
        return False            # nothing to show, or the row got it before the previews hid it
    xbmc.executebuiltin('SetProperty(%s,1,home)' % COLLECT)
    try:
        end = clock() + ANSWER_FOR
        while int(xbmc.getInfoLabel(number) or 0) <= 0 and clock() < end:
            if monitor.waitForAbort(0.1):
                break
        there = int(xbmc.getInfoLabel(number) or 0) > 0
    finally:
        xbmc.executebuiltin('ClearProperty(%s,home)' % COLLECT)
    log('Kodi Windows tab rows: Continue Watching %s' % ('let in as soon as its list was ready' if there else 'not there yet, later rounds try again'))
    return there


class Filling(object):
    """Whether a tab's lists are in: its hero and some row have cards, and no further row got any for SETTLED seconds."""
    def __init__(self, xbmc, tab, known=()):
        self.xbmc, self.tab, self.filled, self.since = xbmc, tab, set(), None
        self.known = set(known) - {CONTINUE_ROW}       # Continue Watching is let in by first_answer, in its own time

    def look(self, now):
        more = {ident for ident in [HERO[self.tab]] + list(ROWS[self.tab])
                if ident not in self.filled and self.xbmc.getCondVisibility('Integer.IsGreater(Container(%d).NumItems,0)' % ident)}
        if more or self.since is None:
            self.filled, self.since = self.filled | more, now

    def done(self, now):
        return self.settled(now) or len(self.known) > 1 and self.known <= self.filled

    def settled(self, now):
        self.look(now)
        return len(self.filled) > 1 and HERO[self.tab] in self.filled and now - self.since >= SETTLED


def free(xbmc):
    """Nobody waits for a page: Home is open and nothing lies on it. Behind another page Kodi fetches no list of Home at all (HOME PC 2026-12-31: marked there, asked for once Home was back)."""
    return not xbmc.getInfoLabel('Window(Home).Property(%s)' % OPENING) and bool(xbmc.getCondVisibility('Window.IsActive(home) + !System.HasActiveModalDialog'))


def kept_rows(path):
    """{tab: the rows that filled at the last start}, {} when there is no such note."""
    try:
        with open(path, encoding='utf-8') as handle:
            data = json.load(handle)
        return {tab: [n for n in data[tab] if n == HERO[tab] or n in ROWS[tab]] for tab in ROWS if isinstance(data.get(tab), list)}
    except Exception:
        return {}


def note_rows(xbmc, monitor, path, filling, clock=time.monotonic):
    """Once all three tabs went quiet: which rows filled, for the next start. Nobody waits for this. Not when a video starts meanwhile: it empties the tabs."""
    end = clock() + TAB_LIMIT
    while not monitor.waitForAbort(LOOK) and not xbmc.getCondVisibility('Player.HasVideo'):
        now = clock()
        quiet = [one.settled(now) for one in filling.values()]
        if not all(quiet) and now < end:
            continue
        before = kept_rows(path)
        rows = dict(before, **{tab: sorted(one.filled) for tab, one in filling.items() if one.settled(now)})
        if rows != before:
            try:
                os.makedirs(os.path.dirname(path), exist_ok=True)
                with open(path + '.new', 'w', encoding='utf-8') as handle:
                    json.dump(rows, handle)
                os.replace(path + '.new', path)
            except OSError:
                pass
        return


def first_tabs(xbmc, monitor, log, clock=time.monotonic, kept=''):
    """After the start of Kodi, in a thread of its own: Home's rows first, then the Movies tab, then TV, so both are ready before they are tapped (owner 2026-12-18) and a page that is opened
    meanwhile has Kodi for itself: what Kodi was asked for it does not take back, so never more than one tab is on its way. A tab that is tapped first marks itself (ui/home.py) and the
    other one waits for it. Ends when both are marked, or when a video starts: step() does the rest."""
    known = kept_rows(kept) if kept else {}
    began, filling, asked = clock(), {tab: Filling(xbmc, tab, known.get(tab, ())) for tab in ROWS}, {}
    _first[0] = True
    try:
        while not monitor.waitForAbort(LOOK_LATER if clock() - began >= EARLY else QUICK if known else LOOK):
            if xbmc.getCondVisibility('Player.HasVideo'):
                return
            now = clock()
            if 'home' not in asked:
                if shown_tab(xbmc) == 'home' and not filling['home'].done(now) and now - began < TAB_LIMIT:
                    continue
                asked['home'] = now
            waiting = False
            for tab in TABS:
                if mark(xbmc, tab):
                    asked.setdefault(tab, now)
                    done = filling[tab].done(now)
                    if not filling[tab].filled and not xbmc.getCondVisibility('Window.IsActive(home)'):
                        asked[tab] = now      # tapped and left again: its lists come once Home is back, and the next tab does not join them then
                    waiting = waiting or not done and now - asked[tab] < TAB_LIMIT
            left = [tab for tab in TABS if tab not in asked]
            if not left:
                break
            if waiting or not free(xbmc):
                continue
            asked[left[0]] = now
            xbmc.executebuiltin('SetProperty(Portrait.Seen.%s,1,home)' % left[0], True)
            log('Kodi Windows tab rows: %s loads, %.1f s after the start' % (left[0], now - began))
        else:
            return
    finally:
        _first[0] = False
    if kept:
        note_rows(xbmc, monitor, kept, filling, clock)


def something_to_show(xbmc):
    """The saved Continue Watching list has titles, or the library has any."""
    if xbmc.getCondVisibility('Library.HasContent(Movies)') or xbmc.getCondVisibility('Library.HasContent(TVShows)'):
        return True
    try:
        import json
        import xbmcvfs
        if any(name.endswith('.json') for name in xbmcvfs.listdir('special://profile/addon_data/service.kodi.ios.bootstrap/row-lists/')[1]):      # New Episodes, Recommended, Trending
            return True
        with open(xbmcvfs.translatePath('special://profile/addon_data/plugin.video.kodi.ios.watch/continue.json'), encoding='utf-8') as handle:
            return bool(json.load(handle).get('items'))
    except Exception:
        return False


NEWEST_FIRST = re.compile(r'action=(?:continue|here)\b')      # Continue Watching (Home, Movies, TV) and the Local library row
SETTLE = 3.0          # seconds a row is looked after once its first card changed: Kodi moves the cursor a moment after the cards


def newest_first(page):
    """The ids of the rows on Home whose newest card comes first, from the page's own text."""
    out, ident = [], None
    for list_id, address in re.findall(r'<control type="list" id="(\d+)">|<content[^>]*>([^<]*)</content>', page):
        if list_id:
            ident = int(list_id)
        elif ident and NEWEST_FIRST.search(address):
            out.append(ident)
            ident = None
    return out


def front(xbmc, state, now, rows):
    """A new card came first in a row: the row goes back to its beginning. Kodi keeps a row's cursor on the card it was on, so after a film was watched Continue Watching stood one card
    along and the film just watched was off the screen (tester, 2026-12-31). Never while the ring is in the row, and a row somebody moved stays there as long as its first card is the
    same one. Returns the commands to run."""
    if not xbmc.getCondVisibility('Window.IsActive(home) + !System.HasActiveModalDialog'):
        return []
    out, seen = [], state.setdefault('first', {})
    for row in rows:
        first = tuple(xbmc.getInfoLabel('Container(%d).ListItemAbsolute(0).%s' % (row, what)) for what in ('FileNameAndPath', 'Label'))
        if not any(first):      # empty, or its cards are on the way: nothing to compare with
            continue
        was, until = seen.get(row, (first, 0.0))
        if first != was:
            until = now + SETTLE
        if xbmc.getCondVisibility('Control.HasFocus(%d)' % row):
            until = 0.0
        seen[row] = (first, until)
        at = int(xbmc.getInfoLabel('Container(%d).CurrentItem' % row) or 1) if now < until else 1
        if at > 1:
            out.append('Control.Move(%d,%d)' % (row, 1 - at))
    return out


def home_rows(xbmc):
    try:
        import xbmcvfs
        with open(xbmcvfs.translatePath('special://skin/1080i/Home.xml'), encoding='utf-8') as handle:
            return newest_first(handle.read())
    except Exception:
        return []


def run(xbmc, monitor, log):
    state = {}
    rows = home_rows(xbmc)
    while not monitor.abortRequested():
        try:
            for command in step(xbmc, state, time.monotonic()):
                xbmc.executebuiltin(command)
                log('Kodi Windows tab rows: %s' % command.split('(')[0] + ' ' + command.split('.')[-1].split(',')[0])
            for command in collect(xbmc, state, time.monotonic(), lambda: something_to_show(xbmc)):
                xbmc.executebuiltin(command)
            for command in front(xbmc, state, time.monotonic(), rows):
                xbmc.executebuiltin(command)
                log('Kodi Windows tab rows: a new first card, %s' % command)
        except Exception:
            pass
        if monitor.waitForAbort(POLL):
            return
