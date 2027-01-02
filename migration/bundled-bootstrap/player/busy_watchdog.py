"""A modal busy dialog that stays up with nothing to wait for is closed (owner, 2026-11-20: "the loading circle keeps loading and it makes it so i
cant scroll or do anything").

Build 616's log: Crew's "busydialognocancel" (raised by the background source search) covered the Home screen and every tap landed on it
(`Click at ... in DialogBusy.xml ... control 0 (not handled)`, `Activate of window refused because there are active modal dialogs`). The search now
closes the dialog itself (sports_crew_routes.listing); this is the safety net for any other add-on that raises it and never lowers it: if it has been
visible for GRACE seconds while no video is opening or playing, it is closed. Nothing here ever closes the busy dialog of a video that is opening.
"""
import time

GRACE = 2.5   # seconds a busy dialog may stay up before it is closed
LOADING_GRACE = 20.0   # ... while a plugin page is still loading its items (owner, build 1339 log 42a46ac1: the first tap on a show at app start, TMDb Helper cold, lost its loading circle after 3 s and showed a black page with only Back)
PLAY_GRACE = 30.0      # ... while Kodi itself waits for the script of a Play and nothing has opened over the circle yet: the card needs up to 7 s on a slow phone. Back ends it at any time
NAMES = ('busydialognocancel', 'busydialog')


def kodi_waits(see):
    """Kodi's own circle is up (it waits for a script, and takes its circle away when that is over) and a circle is still what is on top: no card and no message has opened. Without Kodi's own,
    a circle on top is one an add-on left behind. `see`: getCondVisibility."""
    return bool(see('Window.IsActive(busydialog) + Window.IsModalDialogTopmost(busydialog) | Window.IsActive(busydialog) + Window.IsModalDialogTopmost(busydialognocancel)'))


class Watchdog:
    def __init__(self, visible, active_video, close, log=lambda text: None, clock=time.monotonic, loading=lambda: False, waited_for=lambda: False):
        self.waited_for = waited_for
        self.visible, self.active_video, self.close, self.log, self.clock, self.loading = visible, active_video, close, log, clock, loading
        self.since = {}   # dialog name -> when it was first seen up

    def tick(self):
        """One look; returns the names closed."""
        now = self.clock()
        closed = []
        busy_video = False
        try:
            busy_video = bool(self.active_video())
        except Exception:
            busy_video = False
        for name in NAMES:
            try:
                up = bool(self.visible(name))
            except Exception:
                up = False
            if not up or busy_video:
                self.since.pop(name, None)
                continue
            first = self.since.setdefault(name, now)
            try:
                wait = PLAY_GRACE if self.waited_for() else LOADING_GRACE if self.loading() else GRACE
            except Exception:
                wait = GRACE
            if now - first >= wait:
                self.close(name)
                self.log('busy: closed %s after %.0f s with nothing to wait for' % (name, now - first))
                self.since.pop(name, None)
                closed.append(name)
        return closed


def watch(visible, active_video, close, wait, log=lambda text: None, every=0.5, loading=lambda: False, waited_for=lambda: False):
    dog = Watchdog(visible, active_video, close, log, loading=loading, waited_for=waited_for)
    while not wait(every):
        try:
            dog.tick()
        except Exception as error:
            log('busy: watchdog failed (%s)' % type(error).__name__)
