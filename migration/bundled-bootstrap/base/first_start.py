"""The pages of the first start (welcome, the list of sign-ins, You're all set), and the "Getting Kodi ready" cover under them.

Kodi can take a page away behind its script's back: Dialog.Close(all), the last resort of a sign-in that has no code sheet to close. The script then waits in doModal() for ever. On the PC and
the TV the cover waited for that script, so it came back over every page until Kodi was started again (Apple TV in the simulator, GitHub run 53261207072).

onboarding.py notes the page it has Kodi show (shown). sheet() runs the pages and looks for that one. As long as it is there, under a sign-in card or behind the browser, a person may take all
the time there is; and with no page noted (between two pages, while a language is fetched) nothing is counted either. Only when the noted page itself is gone and nobody is on a card of a
sign-in does the start go on without it. Nothing of Kodi is imported here."""
import contextlib
import threading

PAGE, OPEN = 'KodiIOS.OnboardingPage', 'KodiIOS.OnboardingOpen'      # on Home; the second is onboarding.py's own
COVER = 'IOSGettingReady.xml'
STEP, GONE, NEVER_CAME = 0.5, 10.0, 60.0      # seconds: between two looks; a page that was there is gone; one that never came at all


@contextlib.contextmanager
def shown(home, page):
    before = home.getProperty(PAGE)
    home.setProperty(PAGE, page)
    try:
        yield
    finally:
        if before:
            home.setProperty(PAGE, before)      # a page over another one: that one is waited for again
        else:
            home.clearProperty(PAGE)


def nothing_on_top(xbmc):
    """No page, no card and no keyboard: only the cover, or nothing at all."""
    return not xbmc.getCondVisibility('System.HasActiveModalDialog') or xbmc.getInfoLabel('Window.Property(xmlfile)').replace('\\', '/').rsplit('/', 1)[-1] == COVER


def sheet(run, xbmc, home, monitor, log):
    """Run the first start's pages. -> True when they came to their own end, False when they were taken away or Kodi closes. Should a page still come after that, it comes over Home."""
    work = threading.Thread(target=run, name='kodi-first-start', daemon=True)
    work.start()
    seen, gone = '', 0.0
    while work.is_alive():
        if monitor.waitForAbort(STEP):
            return False
        page = home.getProperty(PAGE)
        if page and xbmc.getCondVisibility('Window.IsActive(%s)' % page):
            seen, gone = page, 0.0
        elif page and nothing_on_top(xbmc):
            gone += STEP
        else:
            gone = 0.0
        if gone >= (GONE if page == seen else NEVER_CAME) and work.is_alive():
            home.clearProperty(PAGE)
            home.clearProperty(OPEN)      # or Settings could not open the list again before the next start
            log('Kodi first start: %s was taken away; the start goes on without it' % page)
            return False
    return True
