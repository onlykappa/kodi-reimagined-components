"""A season opens on the episode you are at (Version 1.7, board detail-01-movie-and-show: "the white row is where you are", and Play says "Play S1 E2"). It replaces the rule of
2026-12-17 that every season opens on its first row: the name, the poster and Play now stay beside the episodes, so nothing is scrolled away.

The episode you are at: the one another device or Favourites says you stopped in (KodiIOS.ShowContinue*), else the first that was begun and not finished, else the first not watched;
a season that is all watched, or has nothing out yet, starts at its first. Written for the page (ui/showpage.py AT): KodiWin.At.For (the list's folder), Row, Season, Episode, Path and Resume.
After a film (page_place.py gives season, row and ring back, KodiPage.Place is set until then) the names are written anew, so Play says the right episode, but no row is chosen and Row is
empty: the page stays where it is. Once more a little later: the watched mark can come after the page.
A downloaded show says itself what comes next, so nothing is written for it.

run(stay=True) is for a phone: the names only, never a row chosen, Row always empty.

Acts once per list (folder and row count), never while the list has the keys. Not with Control.Move: on a page opened by a finger the list is a sideways panel (ui/show.py
finger_lists), where that moves columns. Also splits the bell's line for the blue "Next" (left and right). Logs numbers only. Python 3.8.
"""
import time

LIST, SEASON_LIST = 60, 52
LIMIT = 400
AT = 'KodiWin.At.%s'
NEXT = 'KodiIOS.Bell.Next'
BACK_SOON = 'KodiPage.Place'
MARKS_LATE = 20      # looks, five seconds


def where(rows, going_on=None):
    """(the row's number from 0, whether it was begun). rows: (season, episode, play count, per cent played, not out yet) as Kodi says them; going_on: (season, episode) to go on with."""
    for index, row in enumerate(rows):
        if going_on and going_on == (row[0], row[1]):
            return index, True
    out = [(index, row) for index, row in enumerate(rows) if not row[4]]
    new = [(index, row) for index, row in out if str(row[2] or '0').strip() in ('0', '')]
    for index, row in new:
        if str(row[3] or '0').strip() not in ('0', ''):
            return index, True
    return (new[0][0] if new else 0), False


def select(listing, row):
    import xbmcgui
    window = xbmcgui.Window(10025)      # kept until the call is done: a dropped Window takes its controls along
    window.getControl(listing).selectItem(row)


def home():
    import xbmcgui
    return xbmcgui.Window(10000)


def next_line(text):
    """('Next: Season 7 \u00b7 Episode 1', 'Fri 15 Jan') of the bell's one line."""
    what, dot, when = (text or '').rpartition(' \u00b7 ')
    return (what, when) if dot else (text or '', '')


def look(xbmc, window, listing, done, select, log, stay=False):
    """One look at an open list. Returns what it has done by now. stay: after a film; the names only."""
    try:
        rows = int(xbmc.getInfoLabel('Container(%d).NumItems' % listing) or 0)
    except ValueError:
        rows = 0
    if rows <= 0 or xbmc.getCondVisibility('Container(%d).IsUpdating' % listing):
        return done
    folder = xbmc.getInfoLabel('Container(%d).FolderPath' % listing)
    key = (listing, folder, rows)
    if key == done:
        return done
    if xbmc.getCondVisibility('String.IsEqual(Container.Property(KodiIOS.DownloadedShow),true)'):
        window.clearProperty(AT % 'For')
        return key
    item = lambda index, what: xbmc.getInfoLabel('Container(%d).ListItemAbsolute(%d).%s' % (listing, index, what))
    got = [(item(i, 'Season'), item(i, 'Episode'), item(i, 'PlayCount'), item(i, 'PercentPlayed'), item(i, 'Property(KodiWin.Airs)')) for i in range(min(rows, LIMIT))]
    going_on = None
    if item(0, 'Property(tvshow.tmdb_id)') and item(0, 'Property(tvshow.tmdb_id)') == window.getProperty('KodiIOS.ShowContinueTmdb'):
        going_on = window.getProperty('KodiIOS.ShowContinueSeason'), window.getProperty('KodiIOS.ShowContinueEpisode')
    index, begun = where(got, going_on if going_on and all(going_on) else None)
    for name, value in (('Row', '' if stay else str(index + 1)), ('Season', got[index][0]), ('Episode', got[index][1]), ('Path', item(index, 'FileNameAndPath')), ('Resume', '1' if begun else ''), ('For', folder)):
        window.setProperty(AT % name, value)
    if stay:
        return key
    log('Kodi Windows episodes: %d rows, opened on row %d%s' % (rows, index + 1, ' (begun)' if begun else ''))
    if xbmc.getInfoLabel('Container(%d).CurrentItem' % listing) != str(index + 1) and not xbmc.getCondVisibility('Control.HasFocus(%d)' % listing):
        select(listing, index)
    return key


def run(xbmc, monitor, log, clock=time.monotonic, select=select, home=home, stay=False):
    """Never raises. Looks four times a second."""
    done, said, window, film, later = None, None, home(), False, 0
    while not monitor.waitForAbort(0.25):
        try:
            if not xbmc.getCondVisibility('Window.IsActive(videos)'):
                film = (bool(window.getProperty(BACK_SOON)) or xbmc.getCondVisibility('Window.IsActive(fullscreenvideo) | Window.IsActive(videoosd)')) and (film or done is not None)
                later = 0
                if not film:
                    done = None      # another visit may find another episode watched
                continue
            if film and window.getProperty(BACK_SOON):
                continue
            line = window.getProperty(NEXT)
            if line != said:
                said = line
                window.setProperty('KodiWin.NextWhat', next_line(line)[0])
                window.setProperty('KodiWin.NextWhen', next_line(line)[1])
            listing = LIST if xbmc.getCondVisibility('Container.Content(seasons)') else SEASON_LIST if xbmc.getCondVisibility('Container.Content(episodes)') else 0
            if listing:
                later -= 1 if later else 0
                if film or later == 1:
                    before = done
                    done = look(xbmc, window, listing, None, select, log, True) or before
                    if film and done is not before:
                        film, later = False, MARKS_LATE
                    continue
                done = look(xbmc, window, listing, done, select, log, stay)
        except Exception as error:
            log('Kodi Windows episodes: ' + type(error).__name__)
            monitor.waitForAbort(5)
