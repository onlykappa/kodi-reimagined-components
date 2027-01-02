"""How subtitles look when they are drawn into the picture for Play on TV: plain white letters in a see-through dark box with slightly round corners, no rim (the owner's photo, 2027-01-01).

ffmpeg's own subtitle box has square corners only, so the box is drawn here as a shape behind the letters. Its width is the width of the words as Windows measures them; ffmpeg's text
drawer (libass) takes the same font the same size. Sizes are in parts of a picture 720 high, so they hold for every film. libass sizes letters by the picture's height but shapes by its
width, so the file must say the shape of the film's picture, or the box does not fit the words."""
import ctypes
import re

FONT, SIZE = 'Segoe UI Semibold', 43
WIDE = 860               # the longest line, and never more than nine tenths of the picture
SHAPE = 16 / 9.0
SIDE, ABOVE, ROUND = 18, 8, 14      # box around the words, and its corners
EDGE = 46                # from the box to the edge of the picture
HEAD = """[Script Info]
ScriptType: v4.00+
PlayResX: @WIDTH@
PlayResY: 720
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Words,%s,%d,&H00FFFFFF,0,0,0,0,0,0,0,100,100,0,0,1,0,0,2,0,0,%d,1
Style: Box,Arial,20,&H73181818,0,0,0,0,0,0,0,100,100,0,0,1,0,0,2,0,0,%d,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
""" % (FONT, SIZE, EDGE + ABOVE, EDGE)
TAG = re.compile(r'<[^<>]*>|\{[^{}]*\}')


def measure(lines):
    """The width of each line, as Windows sets it in the font the lines are drawn in (ten times as large, for the parts of a point)."""
    try:
        gdi, out = ctypes.WinDLL('gdi32'), []
        handle, number = ctypes.c_void_p, ctypes.c_int
        gdi.CreateCompatibleDC.restype = gdi.CreateFontW.restype = gdi.SelectObject.restype = handle
        gdi.CreateCompatibleDC.argtypes = gdi.DeleteDC.argtypes = gdi.DeleteObject.argtypes = [handle]
        gdi.SelectObject.argtypes = [handle, handle]
        gdi.CreateFontW.argtypes = [number] * 13 + [ctypes.c_wchar_p]
        gdi.GetTextExtentPoint32W.argtypes = [handle, ctypes.c_wchar_p, number, handle]
        canvas = gdi.CreateCompatibleDC(None)
        font = gdi.CreateFontW(SIZE * 10, 0, 0, 0, 600, 0, 0, 0, 1, 0, 0, 0, 0, FONT)
        before = gdi.SelectObject(canvas, font)
        try:
            for line in lines:
                size = (ctypes.c_long * 2)()
                if not gdi.GetTextExtentPoint32W(canvas, line, len(line.encode('utf-16-le')) // 2, size):
                    raise OSError('not measured')
                out.append(size[0] / 10.0)
        finally:
            gdi.SelectObject(canvas, before)
            gdi.DeleteObject(font)
            gdi.DeleteDC(canvas)
        return out
    except (AttributeError, OSError):
        return [len(line) * SIZE * 0.45 for line in lines]      # a box a little too wide is better than no lines


def bare(line):
    return TAG.sub('', line)


def fold(line, width, wide=WIDE):
    """One line of words as the lines that fit."""
    out = ['']
    for word in line.split():
        longer = (out[-1] + ' ' + word).strip()
        if out[-1] and width([bare(longer)])[0] > wide:
            out.append(word)
        else:
            out[-1] = longer
    return [x for x in out if bare(x).strip()]


def marked(line):
    """The words with their slanted, bold and underlined parts in ffmpeg's way; colours and every other mark are left out."""
    out, last = [], 0
    for tag in TAG.finditer(line):
        found = re.match(r'<\s*(/?)\s*([ibu])\s*>$', tag.group(), re.I)
        out += [plain(line[last:tag.start()]), '{\\%s%d}' % (found.group(2).lower(), not found.group(1)) if found else '']
        last = tag.end()
    return ''.join(out) + plain(line[last:])


def plain(words):
    return words.replace('\\', '/').replace('{', '(').replace('}', ')')


def box(wide, high, r=ROUND):
    """The box as a shape: four straight sides and four round corners."""
    k = r * 0.45
    w, h = wide, high
    return 'm %d %d l %d %d b %d %d %d %d %d %d l %d %d b %d %d %d %d %d %d l %d %d b %d %d %d %d %d %d l %d %d b %d %d %d %d %d %d' % tuple(int(round(x)) for x in (
        r, 0, w - r, 0, w - k, 0, w, k, w, r, w, h - r, w, h - k, w - k, h, w - r, h, r, h, k, h, 0, h - k, 0, h - r, 0, r, 0, k, k, 0, r, 0))


def moments(rows):
    """[(start, end, words, at the top)] with never two at one time in one place: lines that overlap stand in one box."""
    out = []
    for top in (False, True):
        here = [(a, b, words) for a, b, words in rows if ('{\\an8}' in words or '{\\an7}' in words or '{\\an9}' in words) == top and b > a]
        edges = sorted({x for a, b, _ in here for x in (a, b)})
        for start, end in zip(edges, edges[1:]):
            said = []
            for a, b, words in here:
                if a < end and b > start and words not in said:
                    said.append(words)
            if said and out and out[-1][1:] == (start, '\n'.join(said), top):
                out[-1] = (out[-1][0], end, '\n'.join(said), top)
            elif said:
                out.append((start, end, '\n'.join(said), top))
    return sorted(out)


def clock(seconds):
    n = int(round(max(0.0, seconds) * 100))
    return '%d:%02d:%02d.%02d' % (n // 360000, n // 6000 % 60, n // 100 % 60, n % 100)


def document(rows, shape=SHAPE, width=measure):
    """ffmpeg's subtitle file for [(start, end, words)]. shape: how many times as wide as high the film's picture is."""
    across = int(round(720 * shape))
    out, wide = [HEAD.replace('@WIDTH@', str(across))], min(WIDE, across * 0.9 - 2 * SIDE)
    for start, end, words, top in moments(rows):
        lines = [x for line in words.split('\n') for x in fold(line, width, wide)]
        if not lines:
            continue
        time, place = '%s,%s' % (clock(start), clock(end)), '{\\an8}' if top else ''
        out.append('Dialogue: 0,%s,Box,,0,0,0,,%s{\\p1}%s\n' % (time, place, box(max(width([bare(x) for x in lines])) + 2 * SIDE, SIZE * len(lines) + 2 * ABOVE)))
        out.append('Dialogue: 1,%s,Words,,0,0,0,,%s%s\n' % (time, place, '\\N'.join(marked(x) for x in lines)))
    if len(out) == 1:      # the filter wants a line to be there
        out.append('Dialogue: 0,99:00:00.00,99:00:01.00,Words,,0,0,0,,-\n')
    return ''.join(out)
