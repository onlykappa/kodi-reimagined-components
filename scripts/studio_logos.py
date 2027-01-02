"""The studio logos take 72 MB in 7,433 names; this writes the same file smaller, as a step of every build: Windows (windows_initialize.py), iPhone and Android (build_customized_ipa.prepare).

The pictures themselves are not too big: 7,086 of them are 161 x 109, and the skin draws them in a box of 300 x 80, which is 600 x 160 on a 4K screen. Fewer pixels would save 0.3 MB or make
them soft. What costs the room is colour nobody sees: hundreds of nearly equal shades in one logo. Each logo keeps its pixels, its size and its name, and shades that are nearly the same become
one: no colour moves by more than LIMIT of 255 (as it is seen, so less counts where the logo is transparent). Then Kodi's own packing (LZO) finds far more repeats.

    python scripts/studio_logos.py IN/Textures.xbt OUT/Textures.xbt

IN is never written. The same input gives the same bytes. Only Python's own library is used. Every picture is unpacked again from the finished file and compared before it is kept.
Kodi's file (XBTFormat.h): 'XBTF' and a version, the number of names, for each name 256 bytes, loop, number of frames, and for each frame width, height, format, packed size, size, duration
and where its bytes start.
"""
from collections import Counter
import hashlib
from multiprocessing import Pool
import os
from pathlib import Path
import struct
import subprocess
import sys

ADDON = 'resource.images.studios.coloured'
# The published file -> the small one it must become: its sum, and the sum of what it holds (holds()). Another one on either side stops the build: then the add-on has a new version,
# or this machine made something else. A file that is packed otherwise but holds the same names, sizes and pixels is good too.
SUMS = {'399b5ddd693c842dd603d36aabd00300dc63b4d3945aa21f204e0801f4a3f0e2':      # 0.0.24
        ('8b9b558fc17a92fab0a14da0b27c9be32c819d1d5769a4ecd943bdfd83cf7a0f', '3cf846d51f15d33cff10ee1778ec8867fd35662eaa114c68181fbda0239a5c2b')}
FILE = ADDON + '/resources/Textures.xbt'
LIMIT = 12
FRAME = struct.Struct('<IIIQQIQ')
BGRA = (0x10, 0x10010)      # XB_FMT_A8R8G8B8, and the same with "no transparency" noted
TRIES, FAR = 24, 49151       # how many earlier places are compared; how far back LZO can point


def frames(data):
    """(name, where the frame's entry stands, its seven values) of every picture."""
    if data[:5] != b'XBTF2':
        raise ValueError('Not a Kodi picture file of version 2')
    out, at = [], 9
    for _ in range(struct.unpack_from('<I', data, 5)[0]):
        name = data[at:at + 256].split(b'\0')[0].decode('utf-8')
        count = struct.unpack_from('<I', data, at + 260)[0]
        at += 264
        for _ in range(count):
            out.append((name, at, FRAME.unpack_from(data, at)))
            at += FRAME.size
    return out, at


def unpack(src, size):
    """LZO1X back to plain bytes."""
    out, at, state = bytearray(), 0, 0

    def more(base):
        nonlocal at
        while not src[at]:
            base += 255
            at += 1
        at += 1
        return base + src[at - 1]
    if src[0] > 17:
        at = src[0] - 16
        out += src[1:at]
        state = min(at - 1, 4)
    while True:
        op = src[at]
        at += 1
        if op < 16 and not state:
            count = (op or more(15)) + 3
            out += src[at:at + count]
            at += count
            state = 4
            continue
        after = op & 3
        if op < 16:
            back, count = (2049, 3) if state == 4 else (1, 2)
            back += (op >> 2) + (src[at] << 2)
            at += 1
        elif op >= 64:
            back, count = 1 + (op >> 2 & 7) + (src[at] << 3), (op >> 5) + 1
            at += 1
        else:
            mask = 31 if op >= 32 else 7
            count = (op & mask or more(mask)) + 2
            low = src[at] | src[at + 1] << 8
            at += 2
            back, after = (low >> 2) + 1, low & 3
            if op < 32:
                back += ((op & 8) << 11) + 16383
                if back == 16384:
                    break
        start = len(out) - back
        out += out[start:start + count] if back >= count else (bytes(out[start:]) * (count // back + 1))[:count]
        out += src[at:at + after]
        at += after
        state = after
    if len(out) != size:
        raise ValueError('A picture does not unpack to its size')
    return bytes(out)


def _long(out, base, count, mask):
    """An op with its count; a count that does not fit goes into the bytes behind it."""
    if count <= mask:
        out.append(base | count)
        return
    out.append(base)
    count -= mask
    while count > 255:
        out.append(0)
        count -= 255
    out.append(count)


def pack(data):
    """Plain bytes to LZO1X."""
    size, out, seen, done, at, tail = len(data), bytearray(), {}, 0, 0, 0

    def plain(upto):
        count = upto - done
        if not count:
            return
        if not out and count <= 238:
            out.append(17 + count)
        elif out and count <= 3:
            out[tail] |= count
        else:
            _long(out, 0, count - 3, 15)
        out.extend(data[done:upto])

    def longest(at):
        best = place = 0
        for start in reversed(seen.get(data[at:at + 4], ())):
            if at - start > FAR:
                break
            if best and data[start:start + best + 1] != data[at:at + best + 1]:
                continue
            count, step = 4, 64
            while at + count + step <= size and data[start + count:start + count + step] == data[at + count:at + count + step]:
                count += step
                step *= 2
            while step:
                if at + count + step <= size and data[start + count:start + count + step] == data[at + count:at + count + step]:
                    count += step
                step //= 2
            if count > best:
                best, place = count, at - start
        return best, place

    def note(at):
        places = seen.setdefault(data[at:at + 4], [])
        places.append(at)
        if len(places) > TRIES:
            del places[0]
    while at < size - 3:
        count, back = longest(at)
        note(at)
        if not count or count < 32 and longest(at + 1)[0] > count + 1:
            at += 1
            continue
        plain(at)
        if count <= 8 and back <= 2048:
            out += bytes(((count - 1) << 5 | (back - 1 & 7) << 2, back - 1 >> 3))
            tail = len(out) - 2
        else:
            if back <= 16384:
                _long(out, 32, count - 2, 31)
                back -= 1
            else:
                back -= 16384
                _long(out, 16 | back >> 11 & 8, count - 2, 7)
                back &= 16383
            out += bytes(((back & 63) << 2, back >> 6))
            tail = len(out) - 2
        for passed in range(at + 1, min(at + count, size - 3), 1 if count < 64 else 4):
            note(passed)
        at = done = at + count
    plain(size)
    return bytes(out) + b'\x11\0\0'


def alike(one, two, limit=LIMIT):
    """Two colours (blue, green, red, how solid) nobody can tell apart."""
    return abs(one[3] - two[3]) <= limit and max(abs(one[0] - two[0]), abs(one[1] - two[1]), abs(one[2] - two[2])) * max(one[3], two[3], 64) <= limit * 255


def fewer(raw, limit=LIMIT):
    """The same picture with fewer shades: the most used ones stay, each other one becomes the first it is alike to."""
    pixels = struct.unpack('<%dI' % (len(raw) // 4), raw)
    kept, becomes = {}, {}
    for pixel, _ in sorted(Counter(pixels).items(), key=lambda item: (-item[1], item[0])):
        colour = pixel.to_bytes(4, 'little')
        shelf = colour[3] // (limit + 1)
        for near in (shelf, shelf - 1, shelf + 1):
            same = next((one for one in kept.get(near, ()) if alike(one, colour, limit)), None)
            if same is not None:
                break
        else:
            same = colour
            kept.setdefault(shelf, []).append(colour)
        becomes[pixel] = same
    return b''.join([becomes[pixel] for pixel in pixels])


def _one(job):
    """(the smaller bytes, their sha256 as a picture). A picture that does not get smaller stays as it is."""
    packed, (_, _, kind, held, size, _, _) = job
    if kind not in BGRA or not size:
        return packed
    small = fewer(unpack(packed, size) if held != size else packed)
    new = pack(small)
    if unpack(new, size) != small:
        raise ValueError('A picture came back different')
    return new if len(new) < held else packed


def shrink(source, target, workers=None):
    """Write target, the small version of source. Returns (bytes before, bytes after, names, pictures)."""
    data = Path(source).read_bytes()
    entries, head = frames(data)
    jobs = {}
    for _, _, values in entries:
        jobs.setdefault((values[6], values[3]), (data[values[6]:values[6] + values[3]], values))
    with Pool(workers or os.cpu_count()) as pool:
        made = dict(zip(jobs, pool.map(_one, list(jobs.values()), chunksize=16)))
    out, placed = bytearray(data[:head]), {}
    for _, at, values in entries:
        new = made[(values[6], values[3])]
        key = hashlib.sha256(new).digest()
        if key not in placed:
            placed[key] = len(out)
            out += new
        FRAME.pack_into(out, at, *values[:3], len(new), values[4], values[5], placed[key])
    if [(name, v[:3], v[4:6]) for name, _, v in frames(bytes(out))[0]] != [(name, v[:3], v[4:6]) for name, _, v in entries]:
        raise ValueError('A logo is missing or has another size')
    Path(target).write_bytes(out)
    return len(data), len(out), len(entries), len(placed)


def _sum(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def holds(path):
    """The sum of what a picture file holds: every name with its size, kind, time and pixels, however they are packed. Unpacks each picture once."""
    data, known, whole = Path(path).read_bytes(), {}, hashlib.sha256()
    for name, _, (wide, high, kind, held, size, lasts, at) in frames(data)[0]:
        if (at, held) not in known:
            packed = data[at:at + held]
            known[at, held] = hashlib.sha256(unpack(packed, size) if held != size else packed).hexdigest()
        whole.update(('%s\0%d %d %d %d %d %s\n' % (name, wide, high, kind, size, lasts, known[at, held])).encode())
    return whole.hexdigest()


def in_build(addons, changed=None):
    """The build's step: the packed add-on gets the small file, and both files are checked by their sums. -> what to print.
    changed: the phones' list of changed files (path in the app, sha256 before and after); their build stops at a file that is not in it.
    In a process of its own, because the workers start the caller's script again on Windows."""
    path = Path(addons) / FILE
    if not path.is_file():
        return 'Studio logos: not in this build'
    before = _sum(path)
    if before in {file for file, _ in SUMS.values()}:
        return 'Studio logos: already the small ones'
    if before not in SUMS:
        raise ValueError('The studio logos are another version: make them small once with studio_logos.py, look at them, and write both sums into SUMS')
    small = path.with_name('small.xbt')
    try:
        said = subprocess.run([sys.executable, '-B', str(Path(__file__).resolve()), str(path), str(small)], check=True, stdout=subprocess.PIPE, text=True).stdout.strip()
        after = _sum(small)
        file, inside = SUMS[before]
        if after != file and holds(small) != inside:
            raise ValueError('The small studio logos are not the checked ones: ' + after)
        os.replace(small, path)
    finally:
        small.unlink(missing_ok=True)
    if changed is not None:
        changed.append({'path': 'addons/' + FILE, 'before_sha256': before, 'after_sha256': after})
    return said


if __name__ == '__main__':
    if len(sys.argv) != 3 or Path(sys.argv[1]).resolve() == Path(sys.argv[2]).resolve():
        sys.exit(__doc__)
    before, after, names, pictures = shrink(sys.argv[1], sys.argv[2])
    print('Studio logos: %.1f MB instead of %.1f, all %d names, %d pictures' % (after / 1e6, before / 1e6, names, pictures))
