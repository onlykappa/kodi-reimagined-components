"""The exit card, once at a time: on a TV Back opens it from Home, and Back is pressed in a hurry."""
import time

ASKED, COMES = 'KodiTV.ExitAsked', 3      # seconds the card may take to come


def once(show, home=None, now=time.time):
    """Show the card, unless it was asked for a moment ago. -> whether it was shown."""
    if home is None:
        import xbmcgui
        home = xbmcgui.Window(10000)
    try:
        since = now() - float(home.getProperty(ASKED) or 0)
    except ValueError:
        since = COMES
    if 0 <= since < COMES:
        return False
    home.setProperty(ASKED, str(now()))
    try:
        show()
    finally:
        home.clearProperty(ASKED)
    return True
