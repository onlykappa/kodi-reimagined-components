# SPDX-License-Identifier: GPL-2.0-or-later
"""The show page follows the remote.

The page is one long group that Kodi does not scroll by itself: on the PC input_feel.py moves it, in the same thread family that reads the Windows mouse, and that is not on a TV.
Here is the same page (page_scroll.Page, input_feel.page_look and PageDraw) with only the keys. And it keeps the remote's place: when the episodes load again under a selected
episode, Kodi drops the selection to the first button of the page; it is put back on that episode."""
import time

LISTS = (60, 52)        # the episodes, with and without season chips
FIRST = (9001, 9002)    # Play: where Kodi drops a selection whose list is empty
WAIT = 15.0             # s a lost place is kept for a list that is still loading
VIEW = 1080


class Place:
    """Up from the second episode or lower leads to the one above it, never to Play, and an empty list has no episode to leave. So such a jump was not meant by the person."""

    def __init__(self):
        self.lost = None        # (path, list, item, until)

    def look(self, path, before, after, now, count=1):
        """`count`: how many episodes the page holds now."""
        if before and after and after[0] in FIRST and before[0] in LISTS and (before[1] > 1 or not count):
            self.lost = (path, before[0], max(1, before[1]), now + WAIT)
        elif self.lost and (after is None or after[0] not in FIRST or self.lost[0] != path or now > self.lost[3]):
            self.lost = None

    def back(self, count):
        """(list, item) to select again, once the list holds that episode."""
        if self.lost and count >= self.lost[2]:
            return self.lost[1:3]
        return None


def run(xbmc, monitor, log):
    import xbmcgui
    import input_feel
    import page_scroll
    page, hover, state, place = page_scroll.Page(), page_scroll.Hover(), {}, Place()
    draw, looked, last, on, failed = None, 0.0, time.monotonic(), False, False
    while not monitor.waitForAbort(.012 if on and page.offset != page.target else .05):
        try:
            now = time.monotonic()
            step, last = min(now - last, .05), now
            if now - looked > .08:
                looked, on = now, False
                if xbmc.getCondVisibility('Window.IsActive(videos)'):
                    path, before = page.path, page.seen
                    on = input_feel.page_look(xbmc, state, page, hover, (0, 0), now, False, VIEW)
                    if on and state.get('show'):
                        before = before if path == page.path else None
                        count = lambda ident: int(xbmc.getInfoLabel('Container(%d).NumItems' % ident) or 0)
                        place.look(page.path, before, page.seen, now, count(before[0]) if before and before != page.seen and before[0] in LISTS else 1)
                        want = place.lost and place.back(count(place.lost[1]))
                        if want and xbmc.getCondVisibility('Control.IsVisible(%d)' % want[0]):
                            place.lost = None
                            xbmc.executebuiltin('SetFocus(%d,%d,absolute)' % (want[0], want[1] - 1))
                            log('Kodi TV: the remote is back on episode %d' % want[1])
                else:
                    draw, place.lost = None, None
                    if not xbmc.getCondVisibility('Window.IsActive(fullscreenvideo) | Window.IsActive(videoosd)'):
                        page.path = None              # left the page: the next one opens at its top
            if on:
                page.ease(step)
                draw = draw or input_feel.PageDraw(xbmcgui.Window(10025))
                draw.draw(page)
        except Exception as error:
            draw, on = None, False
            if not failed:
                failed = True
                log('Kodi TV: show page %s' % type(error).__name__)
