"""The show page scrolls as ONE page (Sir 2026-12-26: "the whole page should move not just the episode list when i swipe up and down").

ui/show.py lays the right column out at its full height in one group (9900): season pills, every episode, then Starring and the other rows. Nothing inside it scrolls; this moves the
group. The poster and the buttons on the left stay (Version 1.7). The wheel, a swipe, the drag bar and keys all change one offset; a pointer resting on a row only marks it. Positions are canvas units."""
PAGE, BAR = 9900, 9990
LEFT = -420                      # ui/show.py: the page's place in its column
ROW_H, CHOSEN = 182, 208          # ui/showpage.py: an episode with its gap, and the white one
LIST_TOP = 120                   # ui/show.py LIST_TOP: where the episodes start on the page
GAP, BELOW = 20, (380,) * 4      # ui/show.py BELOW_GAP and below_heights(): a row for each of the four places a part of the page can stand at (Info page settings)
KEYS = ('cast', 'crew', 'similar', 'videos')      # ui/moviepage.py KEYS
ROW_IDS = tuple(tuple(5301 + 10 * place + key for key in range(4)) for place in range(4))      # ui/moviepage.py row_id
ROWS = {ident: place for place, idents in enumerate(ROW_IDS) for ident in idents}
TITLE = (9005, 61)               # the season pills: the page's top. The buttons on the left never move it
BUTTON, BUTTON_X, BUTTON_Y = 9120, 1750, 191      # ui/showpage.py row_button: the round button of the white row
BAR_X, BAR_TOP, BAR_FOOT = 1886, 40, 10
SHORTEST = 120                    # board settings-21: the thumb is never shorter


def row_there(place):
    """The condition under which the row at `place` takes up its place, as its own group decides it (ui/show.py below): the part that stands there, and its cards or its off screen copy
    (9531 + n) there or loading. Not whether the cards are drawn: they are not while the keys are beside the unmoved page, and the page would count as shorter."""
    out = []
    for n, (key, ident) in enumerate(zip(KEYS, ROW_IDS[place])):
        string = 'Skin.String(Kodi.InfoPage.Place%d)' % (place + 1)
        here = 'String.IsEqual(%s,%s)' % (string, key) + (' | String.IsEmpty(%s)' % string if n == place else '')
        out.append('[[%s] + [%s]]' % (here, ' | '.join('Integer.IsGreater(Container({0}).NumItems,0) | Container({0}).IsUpdating'.format(i) for i in (ident, 9531 + n))))
    return ' | '.join(out)


class Page:
    def __init__(self):
        self.path = self.seen = None
        self.offset = self.target = 0.0
        self.content = self.view = 1080
        self.hold = None
        self.begun = ''

    @property
    def limit(self):
        return max(0, self.content - self.view)

    def clamp(self, value):
        return float(min(self.limit, max(0, value)))

    def measure(self, path, count, below, view, held=False):
        """`below`: which of the four rows take up their place. A different show starts at the top. The height changes only when there is something new to say: not while
        the episodes load (the last height stays, and a new show has no bar yet) and not under a hand on the page or the bar, so the bar keeps one length (Sir 2026-12-26)."""
        if path != self.path:
            self.path, self.seen, self.offset, self.target, self.content, self.begun = path, None, 0.0, 0.0, view, ''
        self.view = view
        if not count or (held and self.content > view):
            return
        self.content = LIST_TOP + count * ROW_H + CHOSEN - ROW_H + GAP + sum(h for h, there in zip(BELOW, below) if there) + 20
        self.offset, self.target = self.clamp(self.offset), self.clamp(self.target)

    def begin(self, at):
        """A season opens on the episode you are at (episode_start.py): a row far down is brought into sight at once. `at`: (the season's folder, the row); once for each."""
        self.begun = at
        top = LIST_TOP + (at[1] - 1) * ROW_H
        self.to(0 if top + CHOSEN <= self.view - 20 else top - ROW_H)

    def by(self, distance):
        self.target = self.clamp(self.target + distance)

    def to(self, offset):
        self.offset = self.target = self.clamp(offset)

    def follow(self, focus, item, below, held):
        """Keys move the focus and the page brings it into sight, by as little as that takes. `held`: a hand is on the page or the bar, was a moment ago, or the pointer
        moved: the focus is only noted (seen in Kodi 2026-12-26: a row lit up under the pointer mid-swipe and threw the page to the top or far down). A row already
        wholly in sight never moves the page, so a row under a resting pointer cannot either."""
        if (focus, item) == self.seen or (focus not in (60, 52) + TITLE and focus not in ROWS):
            return
        self.seen = focus, item
        if held:
            return
        if focus in TITLE:
            self.target = 0.0
            return
        if focus in (60, 52):
            top, height = LIST_TOP + (item - 1) * ROW_H, CHOSEN
        else:
            n = ROWS[focus]
            height = BELOW[n]
            under = sum(h for h, there in zip(BELOW, below) if there)
            top = self.content - 20 - under + sum(h for h, there in zip(BELOW[:n], below) if there)
        if top - self.target < 40:
            self.target = 0.0 if focus in (60, 52) and item <= 1 else self.clamp(top - 40)
        elif top + height - self.target > self.view - 20:
            self.target = self.clamp(top + height - self.view + 20)

    def ease(self, seconds):
        """A short glide towards where the keys or the wheel sent the page. True while it moves."""
        if self.offset == self.target:
            return False
        self.offset += (self.target - self.offset) * min(1.0, seconds * 14)
        if abs(self.target - self.offset) < 1:
            self.offset = self.target
        return True

    def thumb(self):
        """The drag bar's top and height."""
        track = self.view - BAR_TOP - BAR_FOOT
        height = max(SHORTEST, track * self.view // max(self.content, self.view))
        return int(BAR_TOP + (track - height) * (self.offset / self.limit if self.limit else 0)), int(height)

    def grab(self, y):
        """A press on the bar at canvas height y. On the thumb, it keeps its place under the pointer; beside it, its middle comes to the pointer."""
        top, height = self.thumb()
        self.hold = y - top if top <= y <= top + height else height / 2

    def drag(self, y):
        height = self.thumb()[1]
        room = self.view - BAR_TOP - BAR_FOOT - height
        if room > 0:
            self.to((y - BAR_TOP - (self.hold if self.hold is not None else height / 2)) * self.limit / room)


class Hover:
    """A pointer that moved a moment ago is hovering. A wheel notch, a swipe or a held bar moves it too and is not a hover."""
    RECENT, SLACK = .4, 2

    def __init__(self):
        self.at, self.moved = None, -10 ** 9

    def look(self, position, now, scrolling):
        if self.at is not None and max(abs(position[0] - self.at[0]), abs(position[1] - self.at[1])) > self.SLACK:
            self.moved = now
        self.at = position
        return not scrolling and now - self.moved < self.RECENT
