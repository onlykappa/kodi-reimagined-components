"""One continuous reader that keeps ahead of the TV, for a stream whose server takes one or two requests at a time (A1; Sir, 2026-12-28, logs 849aefcd / 734b1dea / 25e9536f).

Apple's converter hangs up on a read that is silent for 4 s and asks again (kr_source.c, STALL_SECONDS). Each ask used to open its own request to the film's server; the one given up kept
running for nobody and held one of the two places. Here the asks only look into shared memory: a reader thread per connection (`PLACES` at most) fills it from where somebody asked, stays up to
`LEAD` ahead of what was taken, and a second ask for the same place waits for the same bytes. A far seek takes over the connection that was used longest ago, at once.

Used by remote_media.Foreground for a TV only (for_tv); Kodi's own player keeps its own way (relay_tail)."""
import collections
import threading
import time
import urllib.request

SLICE = 128 * 1024


class Gone(BrokenPipeError):
    """The place this reader waited for was given up for a newer one: its connection ends (nobody listens any more)."""


def silent(error):
    """The server took the connection and said nothing (no refusal, no broken one)."""
    return isinstance(error, TimeoutError) or isinstance(getattr(error, 'reason', None), TimeoutError)


class _Reader:
    """One connection to the server, reading on from `start`."""
    def __init__(self, lead, start, after=None):
        self.lead, self.start, self.pos, self.after = lead, start, start, after      # after: the reader whose place this one takes
        self.goal = start + lead.FIRST   # read up to here; grows with what is taken
        self.last, self.taken, self.used = start, 0, time.monotonic()
        self.over, self.error, self.response, self.until = False, None, None, 0      # until: where the answer that is open ends
        self.thread = threading.Thread(target=self.run, name='CastLead', daemon=True)

    def drop(self):
        """Ends the connection without waiting for it (a stalled read is interrupted)."""
        response, self.response = self.response, None
        if response is not None:
            try: getattr(response, 'abort', response.close)()
            except Exception: pass

    def run(self):
        lead, fails, part = self.lead, 0, b''
        if self.after is not None:      # its connection is closed first: a third one, even for a moment, is refused by a server with two places
            self.after.drop(); self.after.thread.join(lead.HANDOVER); self.after = None      # closed here, on this thread, so it is closed when this goes on
        while True:
            with lead.cond:
                while not self.over and not lead.closed and (self.pos >= min(self.goal, lead.total)):
                    if self.response is not None and (self.pos >= lead.total or time.monotonic() - self.used > lead.IDLE): break      # the film's end: the server gets its place back at once
                    lead.cond.wait(1.0)
                if self.over or lead.closed: break
                idle = self.pos >= min(self.goal, lead.total)
            if idle:   # nobody takes anything (a pause on the TV): the server gets its place back, the bytes stay
                self.drop(); part = b''; continue
            if self.response is not None and self.pos + len(part) >= self.until: self.drop()      # a bounded answer is over: the next one goes on
            began = time.monotonic()
            try:
                if self.response is None:
                    at = self.pos + len(part); self.until = min(lead.total, at + (lead.part or lead.total))
                    response = lead.open(at, self.until)
                    with lead.cond:
                        if self.over or lead.closed: self.response = response; break
                        self.response = response
                data = self.response.read(min(SLICE - len(part), self.until - self.pos - len(part)))
                if not data: raise ConnectionError('the stream ended early')
            except Exception as error:
                if self.over or lead.closed: break
                self.drop(); part = b''; fails += 1
                if silent(error): lead.alone(self)
                if fails >= lead.TRIES:
                    with lead.cond: self.error = error; self.over = True; lead.cond.notify_all()
                    break
                with lead.cond:
                    if not self.over and not lead.closed: lead.cond.wait(min(4.0, lead.PAUSE * 2 ** (fails - 1)))
                continue
            part += data; lead.count(len(data)); lead.timed(len(data), time.monotonic() - began)
            # The tries are counted afresh only for a whole piece: a server that always cuts off half way gives nothing, and would be asked for ever.
            if len(part) == SLICE or self.pos + len(part) >= lead.total:
                with lead.cond:
                    if self.over or lead.closed: break      # the send ended while this piece was coming
                    lead.slices[self.pos // SLICE] = part; self.pos += len(part); part = b''; fails = 0; lead.trim(); lead.cond.notify_all()
        self.drop()


class Lead:
    PLACES = 2
    FIRST = 2 * 1024 * 1024    # read at once from a new place; a single look far away costs no more than this
    LEAD = 40 * 1024 * 1024    # ahead of the TV at most
    KEEP = 56 * 1024 * 1024    # in memory at most: the lead and what was just taken (the sound is read a little behind the picture)
    REACH = 4 * 1024 * 1024    # an ask this far past a running reader waits for it instead of opening another connection
    HANDOVER = .5              # a new reader waits this long at most for the old connection to close
    IDLE = 20.0
    TRIES, PAUSE = 5, .3
    PART = 16 * 1024 * 1024    # one answer's size at a server that was silent once: in log 32bb906a every small ask was answered and only the one for all the rest was not
    WAIT = 30.0                # one ask waits this long at most (the converter has asked again long before)

    def __init__(self, open_at, total, count=lambda size: None):
        self.open, self.total, self.count = open_at, total, count
        self.cond = threading.Condition()
        self.slices = collections.OrderedDict(); self.readers = []; self.closed = False
        self.places, self.part, self.quiet = self.PLACES, 0, lambda: None      # quiet(): closes what others hold at this server (remote_media)
        self.pace = 0.0   # bytes a second while it is reading (a rest because enough is ahead does not count)

    slice = SLICE
    def give(self, index, data):
        """A whole piece somebody has read already (the file's first bytes): nobody asks the server for it again."""
        with self.cond:
            if not self.closed and len(data) == min(SLICE, self.total - index * SLICE): self.slices.setdefault(index, bytes(data)); self.cond.notify_all()

    def timed(self, size, seconds):
        """The last few megabytes count: a weight by bytes, so one quick piece does not hide a slow minute."""
        self._bytes = getattr(self, '_bytes', 0.0) * .98 + size; self._seconds = getattr(self, '_seconds', 0.0) * .98 + seconds
        self.pace = self._bytes / max(self._seconds, .001)

    def left(self):
        """Bytes ready ahead of what the TV took last."""
        with self.cond: live = [r for r in self.readers if not r.over and r.taken]
        return self.ahead(max(live, key=lambda r: r.used).last) if live else 0

    def held(self):
        with self.cond: return sum(len(x) for x in self.slices.values())

    def trim(self):
        """Lock held. Over KEEP the slice of least use goes: long taken ones first, then the farthest ahead."""
        while len(self.slices) * SLICE > self.KEEP:
            places = [r.last // SLICE for r in self.readers if not r.over] or [0]
            far = self.LEAD // SLICE
            self.slices.pop(max(self.slices, key=lambda i: min((i - p) if i >= p else far + p - i for p in places)))

    def one_place(self):
        """Every connection is closed before the next one is opened; what was read stays."""
        with self.cond:
            readers, self.readers = self.readers, []
            for r in readers: r.over = True
            self.cond.notify_all()
        for r in readers: r.drop()
        for r in readers: r.thread.join(self.HANDOVER)

    def alone(self, reader):
        """`reader` got no byte: this server serves one connection at a time. From now on there is one, in parts, and whatever else is open to the server is closed before it asks again."""
        with self.cond:
            if self.closed or reader.over: return
            self.places, self.part = 1, self.PART; others = [r for r in self.readers if r is not reader]; self.readers = [reader]
            for r in others: r.over = True
            self.cond.notify_all()
        for r in others: r.drop()
        self.quiet()

    def fill(self, start, need):
        """Read `need` bytes from `start` before anybody takes them (the head start of a send)."""
        with self.cond:
            if self.closed: return
            r = self._reader(start // SLICE * SLICE) if start // SLICE not in self.slices else None
            for r in ([r] if r else [x for x in self.readers if not x.over and x.start <= start <= x.pos]):
                r.goal = max(r.goal, start + min(need, self.LEAD)); r.last = max(r.last, start); r.used = time.monotonic()
            self.cond.notify_all()

    def ahead(self, start):
        """Bytes in memory from `start` on, without a gap."""
        with self.cond:
            index = start // SLICE; got = 0
            while index in self.slices: got += len(self.slices[index]); index += 1
            return max(0, got - start % SLICE)

    def _reader(self, at):
        """Lock held. The reader that brings `at`, a new one when none is near."""
        self.readers = [r for r in self.readers if not r.over]
        for r in self.readers:
            if r.pos <= at <= r.pos + self.REACH:
                r.goal = max(r.goal, at + SLICE); r.used = time.monotonic(); return r
        old = None
        if len(self.readers) >= self.places:
            old = min(self.readers, key=lambda r: r.used)
            old.over = True; self.readers.remove(old)      # the new reader closes it
        r = _Reader(self, at // SLICE * SLICE, old); self.readers.append(r); r.thread.start(); self.cond.notify_all(); return r

    def _taken(self, position, size):
        """Lock held. What is taken pulls its reader on: twice, then four times as much, up to LEAD."""
        near = [r for r in self.readers if not r.over and r.start <= position <= r.pos]
        if near:
            r = min(near, key=lambda r: r.pos - position)
            r.last, r.used = position, time.monotonic(); r.taken += size
            goal = position + size + min(self.LEAD, self.FIRST + 4 * r.taken)
            if goal > r.goal: r.goal = goal; self.cond.notify_all()

    def read(self, position):
        """The bytes from `position` to the end of its slice, waited for; b'' when the server would not give them."""
        index = position // SLICE; end = time.monotonic() + self.WAIT
        with self.cond:
            reader = None
            while index not in self.slices:
                if self.closed: raise Gone('closed')
                if reader is None: reader = self._reader(index * SLICE)
                elif reader.over:
                    if reader.error is not None: return b''
                    raise Gone('a newer place was asked for')
                elif reader.pos > index * SLICE: reader = None; continue   # it came and was let go again
                left = end - time.monotonic()
                if left <= 0: return b''
                self.cond.wait(min(left, 1.0))
            piece = self.slices[index][position - index * SLICE:]
            self._taken(position, len(piece)); return piece

    def rest(self):
        """The send is over: memory and connections go, a later read begins anew."""
        with self.cond:
            readers, self.readers = self.readers, []; self.slices.clear()
            for r in readers: r.over = True
            self.cond.notify_all()
        for r in readers: threading.Thread(target=r.drop, daemon=True).start()

    def close(self):
        with self.cond:
            self.closed = True; readers, self.readers = self.readers, []; self.slices.clear(); self.cond.notify_all()
        for r in readers: threading.Thread(target=r.drop, daemon=True).start()
