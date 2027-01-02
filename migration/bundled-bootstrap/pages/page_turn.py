"""A tablet turned while one of our own pages is open. The page was drawn for the other direction and came out squashed, its title cut in half, until the person closed it.

Kodi lays a page out again only with the whole skin (the text sizes belong to the folder), and that closes every open page. So the page steps aside for a moment: it sees the turn, notes its
ring and closes; the turn loop (android_turn.py, tablet_turn.py) loads the pages for the new direction at once instead of waiting until the tablet rests; the page opens again at its place.

The loop says which pages are loaded (PAGES). It runs on tablets only: on every other device PAGES is empty and nothing here runs."""
from pathlib import Path
import threading
import uuid

PAGES = 'KodiIOS.Turn.Pages'        # Home window: 'sideways' or 'upright', set by the turn loop once its pages are loaded
ASK = 'KodiIOS.Turn.Ask'            # Home window: a page has stepped aside, load the other pages now
MARK = 'kodiios.turn'               # on the page itself, another one for every page: who is on top
LOOK, STEADY, LONGEST = .2, 2, 5    # seconds between two looks; so many the same; how long a page waits for the other pages


def held(xbmc):
    """'sideways' or 'upright', as the screen stands now; '' when Kodi does not say."""
    try:
        return 'sideways' if int(xbmc.getInfoLabel('System.ScreenWidth')) > int(xbmc.getInfoLabel('System.ScreenHeight')) else 'upright'
    except ValueError:
        return ''


def wide(xbmcgui):
    """For a page that opens again: whether the sideways pages are the ones loaded. Not how the screen stands: when the other pages did not come, the page is still the one it was."""
    return xbmcgui.Window(10000).getProperty(PAGES) == 'sideways'


def rows_at_start(xbmc, log):
    """From both turn loops, so on tablets only. An update brings the package's sideways Home back: where this person once had rows of their own, it is looked at and drawn again (tablet_home.py)."""
    try:
        import rows_editor
        import xbmcvfs
        profile = Path(xbmcvfs.translatePath('special://profile/'))
        own = [rows_editor.DEFAULTS % one for _, _, one in rows_editor.TABS] + ['addon_data/service.kodi.windows.bootstrap/home-rows.json']
        if any((profile / name).is_file() for name in own):
            xbmc.executebuiltin('RunScript(service.kodi.windows.bootstrap,home_rows,start)')
    except Exception as error:      # the tablet turns all the same
        log('Tablet rows not looked through: %s %s' % (type(error).__name__, str(error)[:120]))


def watch(xbmc, xbmcgui, monitor, page):
    """From the page's first onInit. Starts nothing where no turn loop runs. A turn sets page.turned and page.at, and closes the page."""
    if not xbmcgui.Window(10000).getProperty(PAGES):
        return None
    _mark(page)
    thread = threading.Thread(target=_watch, args=(xbmc, xbmcgui, monitor, page), daemon=True)
    thread.start()
    return thread


def free(xbmc, xbmcgui):
    """Before a page opens: whether it may step aside later. Every page under it must be able to as well, or the other pages cannot be loaded and this one would be gone for LONGEST."""
    return bool(xbmcgui.Window(10000).getProperty(PAGES)) and (not xbmc.getCondVisibility('System.HasActiveModalDialog') or bool(_on_top(xbmc)))


def each(xbmc, xbmcgui, make):
    """A page that only shows something: `for page in each(xbmc, xbmcgui, make): page.doModal()`. Once, and once more after every turn, with the ring where it was.
    make(last): a new page; last is the one that has just stepped aside (None at first), for what else it should keep.
    A page whose rows have other numbers sideways may have leaving(), called just before it steps aside, and spot(), the number for the ring (or None) once the new one has drawn itself.
    A page that fills a list on a click has hold, a lock its click takes: it never steps aside in the middle, and a click that comes too late finds page.turned. The rows are gone by then."""
    last, may = None, free(xbmc, xbmcgui)
    monitor = xbmc.Monitor() if may else None
    while True:
        page = make(last)
        page.gone = page.turned = False
        if may or last:
            _follow(xbmc, xbmcgui, monitor, page, getattr(last, 'at', None), may)
        yield page
        page.gone = True
        if not page.turned:
            return
        came = over(xbmc, xbmcgui, monitor)
        if not came:
            return
        may, last = came == 'right', page


def _follow(xbmc, xbmcgui, monitor, page, ring, may):
    """The page's first onInit also puts the ring back and, if it may step aside, starts the look-out."""
    own, done = page.onInit, []
    page.at = ring

    def first():
        _mark(page)         # before it draws itself: a page opened over it at once asks for this
        own()
        if done:                            # Kodi calls it again when a page over this one closes
            return
        done.append(1)
        place = page.spot() if hasattr(page, 'spot') else ring
        if place:
            try:
                page.setFocusId(place)
            except RuntimeError:            # the row is not there any more
                pass
        if may:
            watch(xbmc, xbmcgui, monitor, page)
    page.onInit = first


def _mark(page):
    page.mark = getattr(page, 'mark', '') or uuid.uuid4().hex
    page.setProperty(MARK, page.mark)


def _on_top(xbmc):
    """The mark of the page that lies over everything; '' when it is none of these. Kodi reads it from the window in front itself: a page of ours opened by its number could close under it, which
    ends Kodi (test_closed_pages.py)."""
    return xbmc.getInfoLabel('Window.Property(%s)' % MARK)


def _watch(xbmc, xbmcgui, monitor, page):
    home, other = xbmcgui.Window(10000), 0
    while not page.gone and not monitor.waitForAbort(LOOK):
        now = held(xbmc)
        turned = now and now != home.getProperty(PAGES) and not xbmc.getCondVisibility('Player.HasVideo') and _on_top(xbmc) == page.mark     # the screen of a film belongs to the film
        other = other + 1 if turned else 0
        if other < STEADY and not (other and home.getProperty(ASK)) or page.gone:       # the page over this one has stepped aside already: at once
            continue
        hold = getattr(page, 'hold', None) or threading.Lock()
        if not hold.acquire(False):
            continue
        try:
            try:
                page.at = page.getFocusId()
            except RuntimeError:            # nothing has the ring
                pass
            if hasattr(page, 'leaving'):
                page.leaving()
            page.turned = True
            home.setProperty(ASK, '1')
            page.close()
        finally:
            hold.release()
        return


def over(xbmc, xbmcgui, monitor):
    """After the page has closed for a turn: wait for the pages of the direction the tablet is held in now. 'right': they are there. 'late': they did not come, the page opens as it was and
    does not step aside a second time. '': Kodi ends."""
    home = xbmcgui.Window(10000)
    for _ in range(int(LONGEST / .05)):
        if not home.getProperty(ASK) and home.getProperty(PAGES) == held(xbmc):
            return 'right'
        if monitor.waitForAbort(.05):
            return ''
    home.clearProperty(ASK)
    return 'late'
