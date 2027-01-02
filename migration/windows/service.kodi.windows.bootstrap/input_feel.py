"""Gentler trackpad scrolling and working touch swipes on Windows (owner, 2880 x 1920 laptop with a precision trackpad and a touchscreen, 2026-12-19).

Why the page jumped: keymaps/desktop.xml maps the wheel to Up / Down, so every wheel message Kodi receives moves the selection one row. A precision touchpad sends
dozens of small messages (a few units each; a mouse notch is 120) per swipe, and Kodi (WinEventsWin32 WM_MOUSEWHEEL) turns each one into a whole notch whatever its size.

Why touch did nothing: Kodi 21.3 for Windows has no touch input of its own beyond WM_GESTURE (it imports SetGestureConfig and GetGestureInfo, not the WM_TOUCH or
WM_POINTER calls), and a finger on the screen arrives as an emulated left mouse drag. A dragged mouse moves nothing on a skin page. Kodi's own touchscreen.xml
(pan / swipe) is never reached for a single finger.

Both are fixed from one low level mouse hook (WH_MOUSE_LL) that runs on a thread inside Kodi and only acts while Kodi is the foreground window:
  * wheel: a real notch (|delta| >= 120, a mouse) passes untouched. The small deltas of a touchpad are added up and one notch passes per STEP units, and no
    faster than one per MIN_GAP ms.
  * touch (emulated mouse events marked with the touch signature): the finger down is held back. A tap is replayed as a click, a drag past SLOP pixels becomes
    a continuous vertical pan on Home or directional steps elsewhere. Touches that start at the right edge (scroll bar), in a dialog or in a
    full screen video are passed through unchanged, so sliders and the scroll bar still drag.
The decision logic is plain Python (WheelFilter, TouchSwipe) and tested on the host; the hook plumbing only runs on Windows. Compatible with Python 3.8.
"""
import os
import queue
import page_scroll
import touch_scroll
import time

WHEEL_DELTA = 120
STEP = 300            # touchpad units that make one row (a mouse notch is 120)
MIN_GAP = 110         # ms between two touchpad rows
SLOP = 14             # pixels a finger moves before it is a drag, not a tap
DRAG_ROWS = 0.12      # one row per this fraction of the screen height of drag
EDGE = 0.045          # the right edge strip (scroll bar) keeps real dragging
SIGNATURE = 0xFF515700
TOUCH_BIT = 0x80
INJECTED = 0x01


class WheelFilter:
    """Passes real notches and one notch per STEP of touchpad movement."""

    def __init__(self, step=STEP, gap=MIN_GAP):
        self.step, self.gap = step, gap
        self.acc = 0
        self.last = -10 ** 9

    def feed(self, delta, now):
        """True when this wheel message should reach Kodi. `now` is in milliseconds."""
        if abs(delta) >= WHEEL_DELTA:
            self.acc = 0
            self.last = now
            return True
        if self.acc and (delta > 0) != (self.acc > 0):
            self.acc = 0
        self.acc += delta
        if abs(self.acc) >= self.step and now - self.last >= self.gap:
            self.acc = 0
            self.last = now
            return True
        return False


class TouchSwipe:
    """One finger as a tap or a drag. Methods return what the hook does: 'pass' (let the event through), 'swallow', or ('click', x, y) after a tap.
    Actions for a drag are put in `out` (a list) as 'Up' / 'Down' / 'Left' / 'Right'."""

    def __init__(self, out, slop=SLOP):
        self.out, self.slop = out, slop
        self.state = 'idle'       # idle | held | drag | passing | cancelled
        self.x0 = self.y0 = 0
        self.ax = self.ay = 0
        self.axis = None
        self.step = 160
        self.continuous = False
        self.pos = None           # where the finger is, from a move of this touch; forgotten when it lifts
        self.waiting = None       # press() without a position yet: (step, blocked, right_limit)
        self.begun = None         # where an up or down drag began, until taken() hands it on

    def track(self, x, y):
        """The button messages of a finger carry a stale position (real log: always the same point); the move just before the down has the real one."""
        self.pos = (x, y)

    def press(self, step, blocked, right_limit=None):
        """A finger down at the last tracked position. `right_limit`: x from which the touch is a scroll bar drag and passes through.
        With no position yet (no move came before the down), the first move says where the finger is: the last touch's place must never stand in for it."""
        if self.pos is None:
            self.state, self.waiting = 'fresh', (step, blocked, right_limit)
            return 'swallow'
        x, y = self.pos
        edge = right_limit is not None and x > right_limit
        return self.down(x, y, step, blocked, edge)

    def down(self, x, y, step, blocked, edge=False):
        if edge:
            self.state = 'passing'
            return 'pass'
        if blocked:
            # Owner 2026-12-21 ("touch does not work for play, pause or back"; "I have to tap Stream twice"): in a video and in a dialog the finger used to pass straight to Kodi,
            # but the button messages Windows makes from a finger carry a stale position (see track), so Kodi clicked where the pointer last was: the controls closed instead of
            # pausing, and the Stream card took the second tap. The finger is held: a tap is replayed as a click where it touched, and a drag (the seek bar, a slider) presses
            # there and then passes through, so dragging still works.
            self.state = 'held_pass'
            self.x0, self.y0 = x, y
            return 'swallow'
        self.state = 'held'
        self.x0, self.y0, self.ax, self.ay = x, y, x, y
        self.axis = None
        self.step = max(24, step)
        return 'swallow'

    def move(self, x, y):
        self.track(x, y)
        if self.state == 'fresh':
            return self.press(*self.waiting)
        if self.state == 'passing':
            return 'pass'
        if self.state == 'held_pass':
            if max(abs(x - self.x0), abs(y - self.y0)) < self.slop:
                return 'swallow'
            self.state = 'pass_drag'
            return ('press', self.x0, self.y0)
        if self.state == 'pass_drag':
            return 'pass'
        if self.state not in ('held', 'drag'):
            return 'swallow'
        if self.state == 'held':
            dx, dy = x - self.x0, y - self.y0
            if max(abs(dx), abs(dy)) < self.slop:
                return 'swallow'
            self.state = 'drag'
            self.axis = 'v' if abs(dy) >= abs(dx) else 'h'
            self.ax, self.ay = self.x0, self.y0
            if self.axis == 'v' and not self.continuous:
                self.begun = ('point', self.x0, self.y0)
        if self.axis == 'v' and self.continuous:
            return 'swallow'
        if self.axis == 'v':
            while abs(y - self.ay) >= self.step:
                up = y < self.ay      # finger up = content up = the selection goes down
                self.out.append('Down' if up else 'Up')
                self.ay += -self.step if up else self.step
        else:
            while abs(x - self.ax) >= self.step:
                left = x < self.ax
                self.out.append('Right' if left else 'Left')
                self.ax += -self.step if left else self.step
        return 'swallow'

    def taken(self):
        """What the drag asks for, in order, each thing once: first the place where it began, then its steps."""
        items, self.begun = ([self.begun] if self.begun else []) + self.out[:], None
        del self.out[:]
        return items

    def up(self):
        state, self.state = self.state, 'idle'
        last, self.pos = self.pos, None
        if state == 'passing':
            return 'pass'
        if state in ('held', 'held_pass'):
            return ('click', self.x0, self.y0)
        if state == 'pass_drag':
            return ('release', last[0], last[1])
        return 'swallow'

    def right_down(self):
        """A long press. Windows turns it into a right click as the finger lifts, mostly without a press before it, and that click carries the pointer's old place (made-up
        finger, 2027-01-01: another row lit up, or none): it is swallowed and one right click is made where the finger is."""
        if self.state in ('held', 'held_pass'):
            at = (self.x0, self.y0)
        else:
            at = self.pos if self.state in ('idle', 'fresh') else None
        self.state = 'cancelled'
        return ('menu',) + tuple(at) if at else 'swallow'

    def right_up(self):
        self.state, self.pos = 'idle', None
        return 'swallow'


# keymaps/desktop.xml: here a right click is Kodi's own, and one that lands on no row means Back. Everywhere else it asks what has the focus for its menu.
RIGHT_CLICK_IS_KODIS = '[Window.IsActive(home) | Window.IsActive(videos) | Window.IsActive(1103) | Window.IsActive(1105)] + !System.HasModalDialog'


def menu_there(xbmc):
    """With the pointer where the finger was: whether a right click there can only open a menu. Kodi names the control under the pointer, or none."""
    if not xbmc.getCondVisibility(RIGHT_CLICK_IS_KODIS):
        return True
    lit = xbmc.getInfoLabel('System.CurrentControlID')   # nothing lit: Container(0) would be the page's own list on the video pages
    return bool(lit and xbmc.getInfoLabel('Container(%s).NumItems' % lit))


def open_menu(xbmc, nudge, press, sleep):
    """The right click of a long press, with the pointer already there. Asked twice whether a row is under it: on a page with nothing lit focus_rescue.py lights a row
    by itself, but never twice within five seconds, and every move of the pointer puts out what is not under it. A list a finger has touched no longer selects the row
    under the pointer, so Kodi's right click may only select it: then, and only then, the menu is asked for by its own
    command (a second click so soon is a double click to Kodi, and that means nothing for the right button)."""
    def row():
        return xbmc.getInfoLabel('Container(%s).CurrentItem' % (xbmc.getInfoLabel('System.CurrentControlID') or 0))
    for _ in range(2):
        nudge()
        sleep(0.12)
        if not menu_there(xbmc):
            return
    before = row()
    press()
    for _ in range(12):   # the row was seen to change 0.15 to 0.25 s after the click
        sleep(0.05)
        if not xbmc.getCondVisibility(RIGHT_CLICK_IS_KODIS) or not menu_there(xbmc):
            return   # the menu is open
        if row() != before:
            xbmc.executebuiltin('Action(ContextMenu)')
            return


FINGER = 'Windows.Finger'      # ui/show.py FINGER: the show page opened while this is set lets a finger swipe over its episodes
FINGER_KEPT = 'Window.IsActive(videos) | Window.IsActive(fullscreenvideo) | Player.HasVideo'
KEYS = (0x08, 0x09, 0x0D, 0x1B, 0x20) + tuple(range(0x21, 0x29)) + (0xA6,)      # Backspace, Tab, Enter, Esc, Space, page keys and arrows, Back on a remote


class FingerMark:
    """Whether the last hand on Kodi was a finger. Told to the skin only while no show page is open and no film plays: a page that is open, or comes back after its film, stays
    what it was. Without a touch screen it is told once, at the start (a mark may be left from before this service was started again), and then costs nothing."""

    def __init__(self):
        self.want, self.told, self.stale = False, None, False

    def finger(self):
        self.stale = self.stale or not self.want      # the keys pressed before the finger came do not count
        self.want = True

    def hand(self):
        """A mouse, a trackpad or a key. True when that is news."""
        news, self.want = self.want, False
        return news

    def keys(self, pressed):
        """`pressed`: asks Windows for the keys pressed since the last time. Only asked after a finger."""
        if not self.want:
            return False
        down, stale = pressed(), self.stale
        self.stale = False
        return bool(down and not stale and self.hand())

    def settle(self, kept, tell):
        if self.want != self.told and not kept():
            self.told = self.want
            tell(self.told)


HELD = 'Windows.KeyHeld'      # ui/show.py HELD: an arrow key is held down, so the ends of the finger page's episodes are ends
ARROWS = (0x26, 0x28)


class HeldArrow:
    """Whether Up or Down is held, for the finger page only. Two looks in a row (0.2 s): a short press is none, and Windows repeats a held key after 0.25 s at the earliest."""

    def __init__(self):
        self.looks, self.told = 0, False

    def look(self, finger_page, down, tell):
        self.looks = self.looks + 1 if finger_page and down() else 0
        held = self.looks > 1
        if held != self.told:
            self.told = held
            tell(held)


WHEEL_NOW = 'Windows.WheelNow'   # Window(Home) property: set while a wheel notch or a touch swipe may still arrive as Up / Down, so Up from the top of Home stays put (ui/home.keyup); the arrow key goes to the tabs
WHEEL_HOLD = 0.6
SCROLL_LOOK = .4              # s between two looks at which window is open while a page scrolls (under touch_scroll's .5 s: an older look drops a stroke)
AFTER_HAND = .6      # s after the last wheel message, swipe or bar drag before a focus change may move the show page again
ROWS_THERE = [page_scroll.row_there(place) for place in range(4)]
SHOW_OPEN = 'Window.IsActive(videos) + [Container.Content(seasons) | Container.Content(episodes)]'


def page_look(xbmc, state, page, hover, position, now, hand, view):
    """One look at the show page (page_scroll): what is on it, then whether a key moved the focus. The focus is read first and the pointer is the newer of the two, so a
    hover is never taken for a key. `hand`: the page or the bar is being moved by hand. Returns True on a show page."""
    if not xbmc.getCondVisibility(SHOW_OPEN):
        state['show'] = False
        return False
    number = lambda label: int(xbmc.getInfoLabel(label) or 0)
    focus = number('System.CurrentControlID')
    listing = 60 if xbmc.getCondVisibility('Control.IsVisible(60)') else 52
    below = [xbmc.getCondVisibility(there) for there in ROWS_THERE]
    page.measure(xbmc.getInfoLabel('Container.FolderPath').split('&reload=')[0], number('Container(%d).NumItems' % listing), below, view, hand)
    held = hand or now - state.get('hand_at', -10) < AFTER_HAND
    row = number('Container(%d).CurrentItem' % listing)
    state['row'] = row
    at = xbmc.getInfoLabel('Window(Home).Property(KodiWin.At.For)'), number('Window(Home).Property(KodiWin.At.Row)')      # no row: back from a film, the page stays where it is
    if at[0] and at[1] and at != page.begun and at[0] == xbmc.getInfoLabel('Container(%d).FolderPath' % listing):
        page.begin(at)
    page.follow(focus, row, below, held or hover.look(position, now, False))
    state['show'] = not xbmc.getCondVisibility('System.HasModalDialog | System.HasActiveModalDialog')
    return True


class PageDraw:
    """Puts the page and its bar where the offset says, with as few calls into Kodi as that takes: each one waits for Kodi's drawing lock, up to a frame (measured
    2026-12-26: 10 to 16 frames a second while the graphics chip and the main thread were idle). The two controls are kept while the window stays open, and only what
    changed is set. While the page moves by hand the bar follows every few steps only, unless the hand is on the bar."""
    BAR_EVERY = 6

    def __init__(self, window):
        self.window = window
        self.page, self.bar, self.button = (window.getControl(ident) for ident in (9900, 9990, page_scroll.BUTTON))
        self.was, self.steps, self.spent = {}, 0, {}

    def call(self, name, key, value, run, *args):
        if self.was.get(key) == value:
            return
        began = time.perf_counter()
        run(*args)
        self.spent.setdefault(name, []).append(time.perf_counter() - began)
        self.was[key] = value

    def draw(self, page, moving=False, row=1):
        offset = int(round(page.offset))
        self.call('page', 'page', offset, self.page.setPosition, -420, -offset)
        self.call('button', 'row', row, self.button.setPosition, page_scroll.BUTTON_X, page_scroll.BUTTON_Y + (max(row, 1) - 1) * page_scroll.ROW_H)
        self.steps = self.steps + 1 if moving else 0
        if moving and self.steps % self.BAR_EVERY:
            return
        top, height = page.thumb()
        self.call('bar', 'top', top, self.bar.setPosition, 1886, top)
        self.call('size', 'height', height, self.bar.setHeight, height)
        for name, key, value in (('long', 'KodiWinLong', bool(page.limit)), ('slid', 'KodiWinSlid', page.offset > 100)):
            run = self.window.setProperty if value else self.window.clearProperty
            self.call(name, key, value, run, *((key, '1') if value else (key,)))

    def timings(self):
        """'page 40x 16ms, bar 7x 16ms' since the last time, or ''."""
        out = ', '.join('%s %dx %.0fms' % (name, len(v), 1000 * sorted(v)[len(v) // 2]) for name, v in sorted(self.spent.items()))
        self.spent = {}
        return out


BAR_STRIP = 1886   # canvas x from which a press counts as on a page bar (Home 9900-9902 and the show page 9990 sit at 1902, 10 wide)


def bar_press(x, left, right, strip=BAR_STRIP):
    """True when a press at screen x lands on the bar strip at the right edge of Kodi's window."""
    return right > left and (x - left) * 1920.0 / (right - left) >= strip


def holds_bar(x, left, right, blocked):
    """A press that pins the pointer to the bar's column until it is let go: on any page, not over a video or a dialog."""
    return not blocked and bar_press(x, left, right)


class FingerBar:
    """A finger on the show page's bar. That bar is our picture, so Kodi can do nothing with the finger: we take it from down to up and Kodi gets none of it (a tap
    there must not play an episode). A down message carries a stale position, so the press goes by the last tracked one (TouchSwipe.track)."""
    LOST = 5.0      # s without a message after which an up that never came is given up

    def __init__(self, touch):
        self.touch, self.held, self.at, self.waiting = touch, False, 0.0, False

    def feed(self, wparam, x, y, show, strip, now, to):
        """`strip`: the screen x from which a finger takes the bar. `to(screen_y, press)` moves the page. True when the message is ours."""
        if wparam == 0x200 and self.waiting:        # the down came with no position: this move says where the finger is
            self.waiting = False
            if show and x > strip:
                self.held, self.at = True, now
                self.touch.state = 'idle'
                self.touch.track(x, y)
                to(y, True)
                return True
        if wparam == 0x202:
            self.waiting = False
        if wparam == 0x201:
            self.waiting = bool(show and self.touch.pos is None)
            self.held = bool(show and self.touch.pos is not None and self.touch.pos[0] > strip)
            if self.held:
                self.at = now
                to(self.touch.pos[1], True)
            return self.held
        if not self.held:
            return False
        if not show:                        # a dialog opened under the finger
            self.held = False
            return False
        self.at = now
        if wparam == 0x200:
            self.touch.track(x, y)
            to(y, False)
        elif wparam == 0x202:
            self.held, self.touch.pos = False, None
        return True

    def lost(self, now):
        if self.held and now - self.at > self.LOST:
            self.held = False
            return True
        return False


def touch_event(extra):
    return (extra & 0xFFFFFF00) == SIGNATURE and bool(extra & TOUCH_BIT)


def relevant(wparam, flags, extra):
    """True for the events the hook looks at: a wheel message from a device, or any touch event. Touch mouse events arrive marked injected (flags 0x1, real touchscreen
    log 2026-12-19) with the touch signature, so the signature decides; our own replayed click has extra 0 and is left alone. Plain mouse moves are never looked at, so the
    hook costs nothing on them."""
    if touch_event(extra):
        return True
    return wparam == 0x20A and not flags & INJECTED


def input_structs():
    """The SendInput structures. INPUT must be exactly 40 bytes on 64-bit Windows (type, 4 bytes of padding, MOUSEINPUT of 32): an extra field made it 48 and every
    SendInput was refused, so no tap ever clicked (real device, 2026-12-19)."""
    import ctypes
    from ctypes import wintypes

    class MI(ctypes.Structure):
        _fields_ = [('dx', ctypes.c_long), ('dy', ctypes.c_long), ('data', wintypes.DWORD), ('flags', wintypes.DWORD),
                    ('time', wintypes.DWORD), ('extra', ctypes.c_size_t)]

    class INPUT(ctypes.Structure):
        _fields_ = [('type', wintypes.DWORD), ('mi', MI)]
    return MI, INPUT


# --- Windows plumbing -------------------------------------------------------------------------------------------------------------------------

# Play on TV: its list of TVs and the list of subtitles on "Playing on TV". Kodi counts both as dialogs, so a swipe went to them as a mouse drag and nothing moved
# (made-up finger, 2027-01-01). A swipe scrolls the list there, a row a step (tv_step); where all rows are in view it does nothing.
TV_PAGES = ' | '.join('Window.Is%sTopmost(%s)' % (kind, page) for page in ('IOSWinPlayOnTV.xml', 'IOSWinPlayOnTVNow.xml') for kind in ('ModalDialog', 'Dialog'))
TV_ROW = .1           # of the window's height: a TV's row is .09 of it, a language's .11
TV_SUBS = 9832        # the list of subtitles (ui/playontv.py SUB_LIST), five rows in view
TV_SUBS_OPEN = '!String.IsEmpty(Window.Property(pt.sublist))'      # not Control.IsVisible: that says yes for a list whose group is hidden


def tv_step(xbmc, step, first):
    """One row of a swipe. The list of TVs scrolls by Kodi's own wheel action: sent as an action it is not turned into Down by the keymap, which only moved the ring. The
    subtitles are Kodi's own list: the ring goes to the row at the edge first (`first`: the swipe just began), so that each step scrolls, and it never goes round the end."""
    down = step == 'Down'
    if step not in ('Up', 'Down'):
        return
    if not xbmc.getCondVisibility(TV_SUBS_OPEN):
        xbmc.executebuiltin('Action(%s)' % ('wheeldown' if down else 'wheelup'), True)
    elif xbmc.getCondVisibility('Container(%d).Has%s' % (TV_SUBS, 'Next' if down else 'Previous')):
        if first:
            xbmc.executebuiltin('SetFocus(%d,%d)' % (TV_SUBS, 4 if down else 0), True)
        xbmc.executebuiltin('Action(%s)' % step, True)


BLOCKED = ('Window.IsActive(fullscreenvideo) | Window.IsActive(fullscreenlivetv) | Window.IsActive(visualisation) | Window.IsActive(slideshow)'
           ' | [System.HasModalDialog + String.IsEmpty(Window(Home).Property(KodiWindows.StepPage))]')     # StepPage: a page of ours that Kodi counts as a dialog (the person page)

# Our pages that Kodi counts as dialogs (Accounts, the rows of a tab), Settings, the Library's file page and its problems page. At the first touch Kodi takes the ring from every button that is not under the finger
# (CGUIWindow::OnMouseAction, UnfocusFromPoint), and the next Down only puts it on the page's first button: each swipe began at the top again and the page never moved
# (made-up finger, 2027-01-01). So the ring goes to the row under the finger first, as with a mouse, and the steps go on from there.
LONG_PAGE = '[System.HasActiveModalDialog | Window.IsActive(settings) | Window.IsActive(IOSLibraryFiles.xml) | Window.IsActive(IOSDownloadProblems.xml)] + String.IsEmpty(Window(Home).Property(KodiWindows.StepPage))'
# Right and down, of a 1440 high window. Two rows are 14 apart, two groups with a heading between them 96 (Accounts), two posters side by side 43 (Library, and
# the middle of the screen is such a gap); a row is 107 or more high (measured 2027-01-01).
NEAR = ((0, 0), (0, -52), (0, 52), (40, 0))


def onto_row(nudge, ringed, x, y, height=1440, last='', refocus=None, wait=time.sleep):
    """Put the ring on the row under the finger and look that it moved there. Kodi sometimes needs longer than one wait: the steps then began at the top of the page
    (5 of 20 first swipes on the Movies rows page, made-up finger, 2027-01-01). Where no row is, Accounts gives the ring back to its first row: a ring that did not
    move proves nothing, so a row close by is tried (13 of 18 swipes there began at the top). No row close by, as below the end of a page: the ring goes back to where
    the last swipe left it (`last`, by `refocus`), or the page would jump to its top. True: it is on a row at the finger."""
    before = ringed()
    for right, down in NEAR:
        nudge(x + round(right * height / 1440), y + round(down * height / 1440))
        wait(0.06)
        now = ringed()
        if now and (now != before or now == last):      # == last: it outlived the touch where the last swipe left it, so the finger is on it
            return True
    if last:
        refocus(last)
        wait(0.06)
    return False


class Place:
    """Where the last swipe left the ring, and on which page. Anything but another swipe (a tap, a key, the mouse) makes it worthless."""
    def __init__(self):
        self.at, self.stepped = None, False

    def step(self):
        self.at, self.stepped = None, True

    def rest(self, page, ring):
        """The steps are done: page() and ring() are asked once; then only whether that page is still there (opened anew it starts at its top)."""
        if self.stepped:
            self.at, self.stepped = (page(), ring()), False
        elif self.at and self.at[0] != page():
            self.at = None

    def get(self, page):
        return self.at[1] if self.at and self.at[0] == page else ''

    def forget(self):
        self.at, self.stepped = None, False


def run(xbmc, monitor, log):
    """Install the hook on its own thread for the life of Kodi. Never raises."""
    if os.name != 'nt':
        return
    import ctypes
    import threading
    from ctypes import wintypes
    user32, kernel32 = ctypes.WinDLL('user32', use_last_error=True), ctypes.WinDLL('kernel32', use_last_error=True)
    LRESULT = ctypes.c_ssize_t

    class MSLL(ctypes.Structure):
        _fields_ = [('x', ctypes.c_long), ('y', ctypes.c_long), ('data', wintypes.DWORD), ('flags', wintypes.DWORD),
                    ('time', wintypes.DWORD), ('extra', ctypes.c_size_t)]

    HOOKPROC = ctypes.WINFUNCTYPE(LRESULT, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM)
    user32.CallNextHookEx.argtypes = [wintypes.HHOOK, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM]
    user32.CallNextHookEx.restype = LRESULT
    user32.SetWindowsHookExW.argtypes = [ctypes.c_int, HOOKPROC, wintypes.HINSTANCE, wintypes.DWORD]
    user32.SetWindowsHookExW.restype = wintypes.HHOOK
    user32.GetForegroundWindow.restype = wintypes.HWND
    kernel32.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
    kernel32.GetModuleHandleW.restype = wintypes.HMODULE   # the default int return cut a 64-bit handle and the hook was never set
    user32.UnhookWindowsHookEx.argtypes = [wintypes.HHOOK]
    pid = os.getpid()
    WM_MOUSEMOVE, WM_LBUTTONDOWN, WM_LBUTTONUP, WM_RBUTTONDOWN, WM_RBUTTONUP, WM_MOUSEWHEEL = 0x200, 0x201, 0x202, 0x204, 0x205, 0x20A
    actions = queue.Queue()
    pending = []
    wheel, touch = WheelFilter(), TouchSwipe(pending)
    import xbmcgui
    wheel_window = xbmcgui.Window(10000)
    wheel_at = [0.0]

    def wheel_now():
        fresh, wheel_at[0] = not wheel_at[0], time.perf_counter()
        give_way.scrolled()
        if fresh:                       # once per scroll, not with every message: this is the mouse hook, and a call into Kodi waits for its drawing lock
            wheel_window.setProperty(WHEEL_NOW, '1')
    state = {'blocked': False, 'tv': False, 'tv_step': None, 'home': False, 'show': False, 'stop_tap': False, 'touch_at': 0.0, 'bar_x': None, 'page_bar': False, 'view': 1080}
    import give_way
    page, hover = page_scroll.Page(), page_scroll.Hover()
    scroll = touch_scroll.PageTouch(page)

    def bar_to(hwnd, y, press=False):
        """The show page's bar follows a held pointer at screen height y."""
        area, corner = wintypes.RECT(), wintypes.POINT(0, 0)
        user32.GetClientRect(hwnd, ctypes.byref(area))
        user32.ClientToScreen(hwnd, ctypes.byref(corner))
        if area.bottom:
            at = (y - corner.y) * state['view'] / area.bottom
            if press:
                page.grab(at)
            page.drag(at)
    counts = {'wheel_in': 0, 'wheel_out': 0, 'taps': 0, 'drags': 0}

    finger, mark, held = FingerBar(touch), FingerMark(), HeldArrow()

    def mine():
        hwnd = user32.GetForegroundWindow()
        owner = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
        return hwnd, owner.value == pid

    def geometry(hwnd):
        rect = wintypes.RECT()
        user32.GetWindowRect(hwnd, ctypes.byref(rect))
        return rect.left, rect.top, rect.right, rect.bottom

    def proc(code, wparam, lparam):
        try:
            if code == 0:
                m = ctypes.cast(lparam, ctypes.POINTER(MSLL)).contents
                if not touch_event(m.extra):   # injected too: a remote-desktop or test mouse holds the bar the same way
                    # Owner 2026-12-21 ("draggind it with the pointer sometimes stops bc it highlights a show"): Kodi starts a bar drag only after the pointer has moved, and
                    # the bar is 10 units wide, so a hand drifting sideways hovered a poster or a row and the drag ended. While the button is held after a press on the bar
                    # strip, the pointer is kept on the bar's column: Kodi sees only the bar until the button is let go.
                    if wparam == WM_LBUTTONDOWN:
                        state['bar_x'] = None
                        hwnd, ours = mine()                                    # every page with a bar, not only Home and the show page
                        if ours:
                            left, top, right, bottom = geometry(hwnd)
                            if holds_bar(m.x, left, right, state['blocked']):
                                state['bar_x'] = m.x
                                if state['show']:          # the show page's bar is ours: Kodi never sees this press
                                    state['page_bar'] = True
                                    bar_to(hwnd, m.y, True)
                                    return 1
                    elif wparam == WM_LBUTTONUP:
                        state['bar_x'] = None
                        if state['page_bar']:
                            state['page_bar'] = False
                            return 1
                    elif wparam == WM_MOUSEMOVE and state['bar_x'] is not None:
                        if state['page_bar']:
                            bar_to(mine()[0], m.y)
                        if m.x != state['bar_x']:
                            user32.SetCursorPos(state['bar_x'], m.y)
                            return 1
                    if mark.want and not m.flags & INJECTED and mark.hand():
                        actions.put('hand')
                else:
                    mark.finger()
                if relevant(wparam, m.flags, m.extra):
                    hwnd, ours = mine()
                    if ours:
                        if wparam == WM_MOUSEWHEEL and not touch_event(m.extra):
                            delta = ctypes.c_short(m.data >> 16).value
                            counts['wheel_in'] += 1
                            wheel_now()
                            if state['show'] and abs(delta) >= WHEEL_DELTA:      # a mouse notch moves the show page one episode
                                page.by(-delta / WHEEL_DELTA * page_scroll.ROW_H)
                                return 1
                            if state['home'] and abs(delta) < WHEEL_DELTA:
                                # Owner 2026-12-20 ("its kinda laggy when i swipe"): on the show page the trackpad scrolls the page smoothly, as a finger does,
                                # instead of one row per STEP. A real mouse notch still passes.
                                scroll.wheel(hwnd, delta, time.perf_counter())
                                return 1
                            if not wheel.feed(delta, m.time):
                                return 1
                            counts['wheel_out'] += 1
                        elif touch_event(m.extra):
                            left, top, right, bottom = geometry(hwnd)
                            now = time.perf_counter()
                            state['touch_at'] = now
                            if finger.feed(wparam, m.x, m.y, state['show'], right - EDGE * (right - left), now, lambda y, press: bar_to(hwnd, y, press)):
                                state['page_bar'] = finger.held
                                return 1
                            if wparam == WM_LBUTTONDOWN:
                                state['stop_tap'] = scroll.press(hwnd, now)
                                touch.continuous = state['home']
                                verdict = touch.press((TV_ROW if state['tv'] else DRAG_ROWS) * (bottom - top), state['blocked'] and not state['tv'], right - EDGE * (right - left))
                            elif wparam == WM_MOUSEMOVE:
                                verdict = touch.move(m.x, m.y)
                                if touch.continuous and touch.state == 'drag' and touch.axis == 'v':
                                    scroll.move(m.y - touch.y0, now)
                            elif wparam == WM_LBUTTONUP:
                                scroll.release(now)
                                verdict = touch.up()
                                if state['stop_tap'] and isinstance(verdict, tuple):
                                    return 1
                            elif wparam == WM_RBUTTONDOWN:
                                verdict = touch.right_down()
                            elif wparam == WM_RBUTTONUP:
                                verdict = touch.right_up()
                            else:
                                verdict = 'pass'
                            for item in touch.taken():
                                wheel_now()
                                actions.put(item)
                            if isinstance(verdict, tuple):
                                actions.put(verdict)
                                return 1
                            if verdict == 'swallow':
                                return 1
        except Exception:
            pass
        return user32.CallNextHookEx(None, code, wparam, lparam)

    callback = HOOKPROC(proc)

    MI, INPUT = input_structs()

    def nudge(x, y):
        user32.SetCursorPos(int(x) + 2, int(y) + 2)   # Kodi must see the pointer arrive on the button before the click
        time.sleep(0.04)
        user32.SetCursorPos(int(x), int(y))

    def send_click(x, y, right=False):
        if right:
            open_menu(xbmc, lambda: nudge(x, y), lambda: press(0x0008, 0x0010), time.sleep)
        else:
            nudge(x, y)
            time.sleep(0.06)
            press(0x0002, 0x0004)

    def press(*flags):
        for flag in flags:   # down, up
            item = INPUT(0, MI(0, 0, 0, flag, 0, 0))
            if not user32.SendInput(1, ctypes.byref(item), ctypes.sizeof(INPUT)):
                log('Kodi Windows input feel: click refused (error %d, size %d)' % (ctypes.get_last_error(), ctypes.sizeof(INPUT)))
                return
            time.sleep(0.02)

    def send_button(x, y, flag):
        user32.SetCursorPos(int(x), int(y))
        time.sleep(0.02)
        item = INPUT(0, MI(0, 0, 0, flag, 0, 0))
        if not user32.SendInput(1, ctypes.byref(item), ctypes.sizeof(INPUT)):
            log('Kodi Windows input feel: button refused (error %d)' % ctypes.get_last_error())

    def tell(on, name=FINGER):
        import xbmcgui
        home = xbmcgui.Window(10000)
        home.setProperty(name, '1') if on else home.clearProperty(name)

    def worker():
        import xbmcgui
        place = Place()
        ring = lambda: xbmc.getInfoLabel('System.CurrentControlID')
        page = lambda: (xbmcgui.getCurrentWindowId(), xbmcgui.getCurrentWindowDialogId())
        refocus = lambda ident: xbmc.executebuiltin('SetFocus(%s)' % ident)
        while not monitor.abortRequested():
            try:
                item = actions.get(timeout=0.15 if place.stepped else 0.5)
            except queue.Empty:
                item = 'idle'
            try:
                if item == 'idle':
                    place.rest(page, ring)
                elif item not in ('Up', 'Down') and item[0] != 'point':
                    place.forget()
                mark.settle(lambda: xbmc.getCondVisibility(FINGER_KEPT), tell)      # before the tap that opens a page
                if item in ('hand', 'idle'):
                    continue
                if isinstance(item, tuple):
                    if item[0] == 'click':
                        counts['taps'] += 1
                        send_click(item[1], item[2])
                    elif item[0] == 'menu':
                        send_click(item[1], item[2], right=True)
                    elif item[0] == 'point':
                        state['tv_step'] = None
                        if not state['tv'] and xbmc.getCondVisibility(LONG_PAGE):
                            _, top, _, bottom = geometry(user32.GetForegroundWindow())
                            onto_row(nudge, ring, item[1], item[2], (bottom - top) or 1440, place.get(page()), refocus)
                    elif item[0] in ('press', 'release'):   # a drag in a video or a dialog: the button goes down where the finger started and up where it ended
                        send_button(item[1], item[2], 0x0002 if item[0] == 'press' else 0x0004)
                elif state['tv']:
                    tv_step(xbmc, item, item != state['tv_step'])      # a turn of the finger is a new beginning: the other edge
                    state['tv_step'] = item
                    time.sleep(0.035)
                else:
                    if item in ('Up', 'Down'):
                        counts['drags'] += 1
                        place.step()
                    xbmc.executebuiltin('Action(%s)' % item)
                    time.sleep(0.035)   # one row at a time, so the page can follow
            except Exception as error:
                log('Kodi Windows input feel: ' + type(error).__name__)

    def poll():
        import xbmcgui
        window, asked = xbmcgui.Window(10000), 0.0
        while not monitor.waitForAbort(.05 if scroll.active else .10):
            if mark.keys(lambda: [key for key in KEYS if user32.GetAsyncKeyState(key) & 0x8001]):
                actions.put('hand')
            try:
                held.look(mark.told, lambda: any(user32.GetAsyncKeyState(key) & 0x8000 for key in ARROWS), lambda on: tell(on, HELD))
                if wheel_at[0] and time.perf_counter() - wheel_at[0] > WHEEL_HOLD:
                    wheel_at[0] = 0.0
                    window.clearProperty(WHEEL_NOW)
            except Exception:
                pass
            if scroll.active or state['page_bar']:
                give_way.scrolled()
            if state['show'] and (scroll.active or state['page_bar']):
                if scroll.active:
                    try:
                        scroll.hold(xbmc)                   # one rare question: is the page still in front
                    except Exception:
                        pass
                continue                                    # nothing else to ask Kodi mid-stroke on the show page: it would hold the page up
            now = time.perf_counter()
            if not state['show'] and give_way.scrolling() and now - asked < SCROLL_LOOK:
                continue                                    # rows are gliding: which window this is does not need asking ten times a second
            asked = now
            try:
                state['blocked'] = bool(xbmc.getCondVisibility(BLOCKED))
                state['tv'] = bool(xbmc.getCondVisibility(TV_PAGES))      # also in the first moment, when its card is not a modal one yet
                state['home'] = scroll.pannable(xbmc)       # the show page: vertical strokes scroll it as a whole (touch_scroll)
                scroll.refresh(state['home'], window)
            except Exception:
                pass

    def show_page():
        import xbmcgui
        spot, area = wintypes.POINT(), wintypes.RECT()
        draw, looked, last, on, was_hand = None, 0.0, time.perf_counter(), False, False
        while not monitor.waitForAbort(.012 if on and (page.offset != page.target or scroll.active or state['page_bar']) else .05):
            try:
                now = time.perf_counter()
                step, last = min(now - last, .05), now
                # A stroke (finger, trackpad, held bar) asks Kodi nothing: every question waits for its drawing lock and held up the page.
                if finger.lost(now):
                    state['page_bar'] = False
                hand = scroll.active or state['page_bar']
                if hand or wheel_at[0]:
                    state['hand_at'] = now
                if not (hand and on) and (now - looked > .08 or was_hand):
                    looked = now
                    on = False
                    if xbmc.getCondVisibility('Window.IsActive(videos)'):
                        hwnd, ours = mine()
                        if ours and user32.GetClientRect(hwnd, ctypes.byref(area)) and area.right:
                            state['view'] = min(scroll.canvases, key=lambda h: abs(1920 * area.bottom / area.right - h))
                        user32.GetCursorPos(ctypes.byref(spot))
                        on = page_look(xbmc, state, page, hover, (spot.x, spot.y), now, hand or bool(wheel_at[0]) or now - state['touch_at'] < 1.0, state['view'])
                    else:
                        state['show'], draw = False, None
                        if not xbmc.getCondVisibility('Window.IsActive(fullscreenvideo) | Window.IsActive(videoosd)'):
                            page.path = None              # left the page: the next one opens at its top
                if on:
                    page.ease(step)
                    draw = draw or PageDraw(xbmcgui.Window(10025))
                    draw.draw(page, scroll.active and not state['page_bar'], state.get('row', 1))
                if was_hand and not hand and draw:
                    spent = draw.timings()
                    if spent:
                        log('Kodi Windows show page stroke: ' + spent)
                was_hand = hand
            except Exception as error:
                draw, on = None, False
                if not state.get('page_failed'):
                    state['page_failed'] = True
                    log('Kodi Windows input feel: show page %s' % type(error).__name__)

    def hook_thread():
        handle = user32.SetWindowsHookExW(14, callback, kernel32.GetModuleHandleW(None), 0)
        if not handle:
            log('Kodi Windows input feel: no mouse hook (error %d)' % ctypes.get_last_error())
            return
        log('Kodi Windows input feel: TouchScroll %s hook installed' % touch_scroll.VERSION)
        thread_id = kernel32.GetCurrentThreadId()

        def stop():
            monitor.waitForAbort()
            user32.PostThreadMessageW(thread_id, 0x12, 0, 0)   # WM_QUIT
        threading.Thread(target=stop, daemon=True).start()
        message = wintypes.MSG()
        while user32.GetMessageW(ctypes.byref(message), None, 0, 0) > 0:
            user32.TranslateMessage(ctypes.byref(message))
            user32.DispatchMessageW(ctypes.byref(message))
        user32.UnhookWindowsHookEx(handle)

    threading.Thread(target=scroll.run, args=(xbmc, monitor, log, user32), name='kodi-touch-scroll', daemon=True).start()
    for target, name in ((worker, 'worker'), (poll, 'poll'), (show_page, 'page'), (hook_thread, 'hook')):
        threading.Thread(target=target, name='kodi-windows-input-feel-' + name, daemon=True).start()
