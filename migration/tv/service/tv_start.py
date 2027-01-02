"""The first start on a TV. Two things that went wrong in Apple's simulator (GitHub run 53261207072):

* A window that Kodi takes away by itself (Dialog.Close(all), a sign-in's last resort) leaves its script waiting in doModal() for ever. The "Getting Kodi ready" cover waited for that script and
  came back over every page. sheet() notices that the first-run pages are gone and lets the start go on.
* The skin's own settings were still on their way from tv_profile when the service compared them. steady() tries again; what is right by then is passed over."""
import threading

COVER = 'IOSGettingReady.xml'
SHOWN, OPEN = 'KodiIOS.WelcomeShown', 'KodiIOS.OnboardingOpen'      # set by onboarding.py
STEP = 0.5


def nothing_there(xbmc):
    """No page of the first run and no sign-in is on top: only the cover, or nothing at all."""
    return not xbmc.getCondVisibility('System.HasActiveModalDialog') or xbmc.getInfoLabel('Window.Property(xmlfile)').replace('\\', '/').rsplit('/', 1)[-1] == COVER


def sheet(run, xbmc, home, monitor, log, limit=10.0):
    """The first-run pages (run) to their end, or until they have been gone for `limit` seconds. Between two of them there is a moment without any, hence the seconds; should a page still come
    later, it comes over Home. -> whether they came to their own end."""
    work = threading.Thread(target=run, name='kodi-tv-first-run', daemon=True)
    work.start()
    gone = 0.0
    while work.is_alive():
        if monitor.waitForAbort(STEP):
            return False
        gone = gone + STEP if home.getProperty(SHOWN) and nothing_there(xbmc) else 0.0
        if gone >= limit and work.is_alive():
            home.clearProperty(OPEN)      # or Settings could not open "Finish setting up" until the next start
            log('Kodi TV: the first-run pages were taken away; the start goes on without them')
            return False
    return True


def steady(run, monitor, log, tries=3, pause=2.0):
    for left in range(tries - 1, -1, -1):
        try:
            return run()
        except RuntimeError as error:
            if not left or monitor.waitForAbort(pause):
                raise
            log('Kodi TV: once more: %s' % error)
