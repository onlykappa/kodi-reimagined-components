"""iPads: the app turns as the iPad is held, and its pages come from the folder for that direction. iPhones stay upright (Sir, 2026-12-31: tablets come with 1.5).

The same rules as Android's android_turn.py, with the same built-in ReimaginedTurn (migration/ios-portrait/ipad_turn.py): `free` lets the iPad turn, `sideways` and `upright`
say which folder the pages come from now. A Kodi without it knows no such command, and the app stays upright. While a film plays the screen belongs to the film.

Nothing happens as long as the package has no pages for a tablet held sideways (FOLDER)."""
from pathlib import Path

import tablet as tablet_size

FOLDER = 'tablet'           # in the skin, beside `portrait` and `1080i`
FIELD = 'Portrait.SearchBar'       # native_ui.py: '1' says that Apple's own text field stands on the Search page, and the page then hides its own title and box
LOOK, STEADY = .5, 3        # seconds between two looks; so many the same, then the iPad has come to rest
BUSY = 'Player.HasVideo | System.HasActiveModalDialog | Window.IsActive(startup)'      # a reload would close what the person has open


def sideways(xbmc):
    """How the screen stands, or None when Kodi does not say."""
    try:
        return int(xbmc.getInfoLabel('System.ScreenWidth')) > int(xbmc.getInfoLabel('System.ScreenHeight'))
    except ValueError:
        return None


def is_ipad():
    """The machine's own name. Not Kodi's System.Platform question: Android's packer rewrites that one in every shared file, and both loops would run there."""
    return tablet_size.machine().startswith('iPad')


def run(xbmc, skin, wait, ready, log, tablet=None):
    """A thread of the service, until Kodi ends. ready(): the set-up is over."""
    if not is_ipad():
        return                              # Android has its own, an iPhone stays upright
    if tablet is None:
        import portrait
        tablet = portrait.TABLET
    if not tablet or not (Path(skin) / FOLDER / 'Home.xml').is_file():
        return
    while not ready():
        if wait(1):
            return
    xbmc.executebuiltin('ReimaginedTurn(free)')
    pages, other, field = False, 0, ''
    while not wait(LOOK):
        now = sideways(xbmc)
        other = other + 1 if now is not None and now != pages and not xbmc.getCondVisibility(BUSY) else 0
        if other >= STEADY:
            pages, other = now, 0
            log('iPad: turned, the pages are loaded %s' % ('sideways' if pages else 'upright'))
            # Apple's field is for the upright page only (searchbar.py): sideways the page needs its own box again (simulator run 53126196191: no title, nothing to type in)
            if pages:
                field = xbmc.getInfoLabel('Window(Home).Property(%s)' % FIELD)
                xbmc.executebuiltin('ClearProperty(%s,home)' % FIELD)
            elif field:
                xbmc.executebuiltin('SetProperty(%s,%s,home)' % (FIELD, field))
            xbmc.executebuiltin('ReimaginedTurn(%s)' % ('sideways' if pages else 'upright'), True)
            xbmc.executebuiltin('ReloadSkin()')
