"""A show page keeps its place while a film or a card is in front of it: the season, the chosen episode and the ring.

Fault (Android rig, run 53272381487): after an episode and Stop the page jumped up to the season buttons. Kodi empties the page's lists while a film plays. Back on the page it wants to give
the ring to a list that has no rows yet ("Control 60 ... asked to focus, but it can't"), takes the seasons instead, and the chosen row starts again at the first.

While the page is in front and its episodes are there, its place is noted. After a film the place is given back, in this order: the season, the episode once the rows are there (a slow answer
is waited for, up to WAIT), then the ring. It ends at once when the person has gone somewhere themselves: the ring is on something Kodi never picks alone, or another season was chosen after
the page's own was there. After a card (Back from an episode's details) the lists are still full, so nothing is touched. Another page, or Home in between, forgets the place.

For every device: run(xbmc, monitor, log) on a thread of its own. The ids are those of the show page on all of them (50 seasons, 60 episodes, 52 the episodes of a season opened by itself).
Window(Home) property KodiPage.Place is set from leaving the page until the place is back: whoever else chooses a row or moves the ring on this page waits while it is there.
Logs numbers only. Python 3.8."""
import time

AWAY = 'KodiPage.Place'
SEASONS, EPISODES, ALONE = 50, 60, 52
PAGE = 'Window.IsActive(videos)'
CARD = 'System.HasActiveModalDialog'
FILM = 'Window.IsActive(fullscreenvideo) | Window.IsActive(videoosd)'
KODIS_OWN = (0, SEASONS, 61, EPISODES, ALONE, 9005)      # where the ring lands without anybody: nothing, the seasons, the season buttons, the lists, the season of a page of its own
WAIT = 60.0          # s for the rows to come back
STEADY = 1.0         # s the place has to hold: Kodi may load the lists a second time right after a film
AGAIN = .5           # s between two tries to put something right
LIMIT = 400          # rows looked through for an episode


def plain(path):
    """The page's address without the number that only makes Kodi ask again (show_watch.py)."""
    import re
    return re.sub(r'&reload=\d*', '', path or '')


class Place:
    def __init__(self, xbmc, home, log):
        self.xbmc, self.home, self.log = xbmc, home, log
        self.kept = None            # path, listing, season, row (from 1), episode, ring, ring_row
        self.film = self.away = False
        self.since = self.right = self.tried = None
        self.season_seen = False
        self.other = 0

    # ---- what Kodi says
    def yes(self, condition):
        return bool(self.xbmc.getCondVisibility(condition))

    def text(self, label):
        return self.xbmc.getInfoLabel(label) or ''

    def number(self, label):
        try:
            return int(self.text(label) or 0)
        except ValueError:
            return 0

    def listing(self):
        return EPISODES if self.yes('Container.Content(seasons)') else ALONE if self.yes('Container.Content(episodes)') else 0

    def rows(self, listing):
        """Rows that can be chosen now; 0 while they are on their way."""
        if not self.yes('Control.IsVisible(%d) + !Container(%d).IsUpdating' % (listing, listing)):
            return 0
        return self.number('Container(%d).NumItems' % listing)

    def season(self):
        return self.text('Container(%d).ListItem.Season' % SEASONS)

    # ---- noting it
    def note(self):
        listing = self.listing()
        if not listing or not self.rows(listing):
            return
        ring = self.number('System.CurrentControlID')
        if not ring or ring == SEASONS:
            return            # Kodi is between two places
        self.kept = {'path': plain(self.text('Container.FolderPath')), 'listing': listing, 'season': self.season() if listing == EPISODES else '',
                     'row': self.number('Container(%d).CurrentItem' % listing), 'episode': self.text('Container(%d).ListItem.Episode' % listing),
                     'ring': ring, 'ring_row': self.number('Container(%d).CurrentItem' % ring)}

    # ---- giving it back
    def leave(self):
        self.away = True
        self.since = self.right = self.tried = None
        self.season_seen = False
        self.home.setProperty(AWAY, '1')

    def end(self, word=''):
        if word and self.film:
            self.log('Kodi show page place: ' + word)
        self.film = self.away = False
        self.home.clearProperty(AWAY)

    def row(self, rows):
        """Where the episode stands now, from 1; the old number when it is not there any more."""
        kept, listing = self.kept, self.kept['listing']
        at = lambda n: self.text('Container(%d).ListItemAbsolute(%d).Episode' % (listing, n - 1))
        if not kept['episode'] or (kept['row'] <= rows and at(kept['row']) == kept['episode']):
            return min(max(kept['row'], 1), rows)
        return next((n for n in range(1, min(rows, LIMIT) + 1) if at(n) == kept['episode']), min(max(kept['row'], 1), rows))

    def focus(self, control, row=0):
        self.xbmc.executebuiltin('SetFocus(%d,%d,absolute)' % (control, row - 1) if row else 'SetFocus(%d)' % control)

    def back(self, now):
        """One look on the page again. True while there is something to wait for."""
        kept, ring = self.kept, self.number('System.CurrentControlID')
        self.since = now if self.since is None else self.since
        if now - self.since > WAIT:
            return self.end('the episodes did not come back')
        path = plain(self.text('Container.FolderPath'))
        if path and path != kept['path']:
            return self.end('another page')
        if ring not in KODIS_OWN and ring != kept['ring']:
            return self.end('the person went on')
        listing = kept['listing']
        ready = self.tried is None or now - self.tried >= AGAIN
        if kept['season']:
            season = self.season()
            if not season:
                self.right = None
                return True
            if season != kept['season']:
                if self.season_seen:
                    return self.end('another season was chosen')
                if ready:
                    count = self.number('Container(%d).NumItems' % SEASONS)
                    number = next((n for n in range(count) if self.text('Container(%d).ListItemAbsolute(%d).Season' % (SEASONS, n)) == kept['season']), None)
                    if number is None:
                        return self.end('the season is not there any more')
                    self.tried = now
                    self.focus(SEASONS, number + 1)
                self.right = None
                return True
            self.season_seen = True
        rows = self.rows(listing)
        if not rows:
            self.right = None
            return True
        row = self.row(rows)
        if self.number('Container(%d).CurrentItem' % listing) != row:
            if self.right is not None and ring == listing:
                return self.end('the person went on')
            if ready:
                self.tried = now
                self.focus(listing, row)
            return True
        if ring != kept['ring']:
            if self.right is not None:
                return self.end('the person went on')      # it was there already
            if kept['ring'] != listing and not self.yes('Control.IsVisible(%d)' % kept['ring']):
                return True
            if ready:
                self.tried = now
                self.focus(kept['ring'], 0 if kept['ring'] == listing else kept['ring_row'])
            return True
        self.right = now if self.right is None else self.right
        if now - self.right < STEADY:
            return True
        return self.end('row %d of %d, ring on %d, after %.1f s' % (row, rows, ring, self.right - self.since))

    def look(self, now):
        """One look. -> True when the next should come soon."""
        page, film = self.yes(PAGE), self.yes(FILM)
        if film:
            self.other = 0
            if self.kept:
                self.film = True
                self.leave()
            return False
        if not page:
            self.other += 1
            if self.other >= 3 and (self.kept or self.away):      # not the moment between the film and the page
                self.kept = None
                self.end()
            return self.away
        self.other = 0
        if self.yes(CARD):
            if not self.film:
                return False      # the lists stay as they are behind a card
            self.since = self.right = None      # a card right after the film: the page's time has not begun
            return True
        if self.away:
            return bool(self.back(now))
        self.note()
        return False


def run(xbmc, monitor, log, clock=time.monotonic, home=None):
    """For the life of Kodi. Never raises. Four looks a second, ten while the place is given back."""
    if home is None:
        import xbmcgui
        home = xbmcgui.Window(10000)
    place, soon = Place(xbmc, home, log), False
    while not monitor.waitForAbort(.1 if soon else .25):
        try:
            soon = place.look(clock())
        except Exception as error:      # noqa: BLE001
            log('Kodi show page place: ' + type(error).__name__)
            place.kept = None
            place.end()
            soon = False
            if monitor.waitForAbort(5):
                return
