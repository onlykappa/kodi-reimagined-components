"""On a TV the last thing used is always the remote, so a text box opens with the on-screen keys (ui/keyboard12.py reads this property). In place of the PC's, which asks Windows."""

PROPERTY = 'KodiWindows.Controller'


def run(xbmc, xbmcgui, monitor, log, windows=None):
    xbmcgui.Window(10000).setProperty(PROPERTY, '1')
