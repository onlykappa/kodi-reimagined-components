"""Windows: the poster's own colours, soft, behind the pages between Play and the picture (boards v1.7 watch-01, custom-07 and custom-11).

poster_glow gives one colour; the boards show the picture's own colours where they stand, blurred until nothing of the picture is left. Kodi cannot blur, so a small picture is worked out
here from the same block averages poster_glow reads, and Kodi draws it over the whole screen. The same two calls as poster_glow (cached_path, warm), so the pages need not know which one it is.
A picture that cannot be read gets poster_glow's plain glow."""
import hashlib
import os
import struct
import sys
import threading
import zlib

import poster_glow

WIDE, HIGH = 48, 27      # what is worked out; Kodi makes it smooth over the screen
BAND = (.21, .58)        # the part of the poster the board took: faces and light, not the title at the foot
SOFT, REACH = 3.4, 8     # the blur, in points of that small picture
COLOUR, LIGHT = 1.25, .62
NAME = 'playback-%s.png'
_memory = {}
_running = {}
_lock = threading.Lock()


def computers_page(xbmcgui=None):
    """Do the pages between Play and the picture come from the computer's folder? On a PC always; also on a tablet held sideways (scripts/tablet_pages.py). Ask this for what such a page shows
    or where its ring stands; what means the PC itself (P2P, files, timing) asks for the system. The turn loop's word goes first: while a page is open the tablet may be turned, and the page
    stays the one it was (page_turn.wide)."""
    if os.name == 'nt':
        return True
    try:
        import page_turn
        if xbmcgui is None:
            import xbmcgui
        loaded = str(xbmcgui.Window(10000).getProperty(page_turn.PAGES) or '')
        if loaded in ('sideways', 'upright'):
            return loaded == 'sideways'
    except Exception:      # noqa: BLE001 - no turn loop here: the screen says it
        pass
    try:
        import wide_page
        return wide_page.wide()
    except Exception:      # noqa: BLE001
        return False


def maker():
    """What gives these pages their colours: this module for the computer's pages, the one soft colour (poster_glow) on a phone until its own pages are drawn."""
    return sys.modules[__name__] if __name__ in sys.modules and computers_page() else poster_glow


NARROW, BROAD = "iljtfrI .,:;!'|-\u00b7", 'mwMW@%'
ROOM = 980.0


def title_size(title):
    """How a title is written at the right of the poster: '' at the board's 84, 'm' at 64, 's' as two lines of 44, by how wide it is (Inter Bold, a little on the safe side)."""
    wide = sum(.34 if c in NARROW else .9 if c in BROAD else 1.0 if ord(c) > 0x2E7F else .72 if c.isupper() else .61 for c in str(title or ''))
    return '' if wide * 84 <= ROOM else 'm' if wide * 64 <= ROOM else 's'


def _grid(data):
    """-> (columns, rows, [(r, g, b)]): the picture's block averages and how they lie."""
    frame = poster_glow._tables(data)[2]
    across = 8 * max(c['h'] for c in frame['c'])
    down = 8 * max(c['v'] for c in frame['c'])
    return -(-frame['w'] // across), -(-frame['h'] // down), poster_glow.block_colors(data)


def _stretched(columns, rows, blocks):
    top, deep = BAND[0] * rows, (BAND[1] - BAND[0]) * rows
    out = []
    for y in range(HIGH):
        at = min(max(top + (y + .5) * deep / HIGH - .5, 0), rows - 1)
        y0 = int(at)
        y1, fy = min(y0 + 1, rows - 1), at - y0
        line = []
        for x in range(WIDE):
            at = min(max((x + .5) * columns / WIDE - .5, 0), columns - 1)
            x0 = int(at)
            x1, fx = min(x0 + 1, columns - 1), at - x0
            a, b, c, d = blocks[y0 * columns + x0], blocks[y0 * columns + x1], blocks[y1 * columns + x0], blocks[y1 * columns + x1]
            line.append(tuple((a[i] * (1 - fx) + b[i] * fx) * (1 - fy) + (c[i] * (1 - fx) + d[i] * fx) * fy for i in (0, 1, 2)))
        out.append(line)
    return out


def _blurred(lines):
    weights = [2.718281828 ** (-(n * n) / (2 * SOFT * SOFT)) for n in range(-REACH, REACH + 1)]
    whole = sum(weights)
    weights = [(n - REACH, w / whole) for n, w in enumerate(weights)]

    def along(lines):      # one direction, turned over: twice is both
        out = []
        for line in lines:
            last = len(line) - 1
            out.append([tuple(sum(line[min(max(x + n, 0), last)][i] * w for n, w in weights) for i in (0, 1, 2)) for x in range(len(line))])
        return [list(row) for row in zip(*out)]
    return along(along(lines))


def _toned(pixel):
    grey = .299 * pixel[0] + .587 * pixel[1] + .114 * pixel[2]
    return bytes(min(255, max(0, int((grey + (v - grey) * COLOUR) * LIGHT + .5))) for v in pixel)


def picture(data):
    """PNG bytes from a poster's bytes. Raises when the poster cannot be read."""
    lines = _blurred(_stretched(*_grid(data)))
    rows = b''.join(b'\0' + b''.join(_toned(pixel) for pixel in line) for line in lines)
    chunk = lambda tag, body: struct.pack('>I', len(body)) + tag + body + struct.pack('>I', zlib.crc32(tag + body) & 0xFFFFFFFF)
    return b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', WIDE, HIGH, 8, 2, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(rows, 9)) + chunk(b'IEND', b'')


def _file(url, folder=None):
    import sports_glow_file
    return os.path.join(folder or sports_glow_file.temp_dir(), NAME % hashlib.sha1(str(url).encode('utf-8', 'replace')).hexdigest()[:20])


def cached_path(url, folder=None):
    """The picture for this poster when it was made before (this run or an earlier one), else ''. No network, no work."""
    if not url:
        return ''
    found = _memory.get((url, folder))
    if found is None:
        target = _file(url, folder)
        try:
            found = target if os.path.getsize(target) > 60 else ''
        except OSError:
            found = ''
        if found:
            _memory[(url, folder)] = found
    return found or ''


def warm(url, on_ready=None, folder=None, opener=None, wait=False):
    """Make it in the background, once per poster; everybody who asked meanwhile is called with the path when it is there."""
    url = str(url or '')
    if not url:
        return
    path = cached_path(url, folder)
    if path:
        if on_ready:
            on_ready(path)
        return
    with _lock:
        waiting = _running.get(url)
        if waiting is not None:
            waiting.append(on_ready)
            return
        _running[url] = [on_ready]

    def work():
        path = ''
        try:
            data = poster_glow.read_picture(url, opener)
            try:
                made = picture(data)
                target = _file(url, folder)
                os.makedirs(os.path.dirname(target), exist_ok=True)
                with open(target + '.tmp', 'wb') as handle:
                    handle.write(made)
                os.replace(target + '.tmp', target)
                path = target
            except Exception:      # not a picture that can be read here: one soft colour, kept for this run only
                import sports_glow_file
                path = sports_glow_file.path_for(poster_glow.ALPHA + (poster_glow.color_of(data) or poster_glow.NEUTRAL), folder) if data else ''
            if path:
                _memory[(url, folder)] = path
        except Exception:
            pass
        with _lock:
            waiting = _running.pop(url, [])
        for tell in waiting:
            if path and tell:
                try:
                    tell(path)
                except Exception:
                    pass
    thread = threading.Thread(target=work, daemon=True)
    thread.start()
    if wait:
        thread.join()
