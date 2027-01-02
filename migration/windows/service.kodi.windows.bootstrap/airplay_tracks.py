"""The film's sounds and subtitles as the TV's own tracks (Play on TV, an Apple TV). Python 3.8.

The TV gets a main list that names the picture, every sound and every text track with its language. It draws the lines itself and changes between them without a new stream.
One ffmpeg makes all of it in one reading of the film (airplay_stream.StreamConverter.tracks). Nothing here talks to a TV, a site or ffmpeg."""
import os
import re
import threading

SHIFT = 30      # seconds every output of ffmpeg is moved by. An output that would begin before 0 moves itself, each by its own amount: with a copied picture the lines were 1 s off, at the film's start
                # the sound 42 ms (2027-01-01). More than any picture group, so none does.
LEAD = 1.4      # seconds ffmpeg adds to the times in every TS piece
CLOCK = int(round((SHIFT + LEAD) * 90000))      # the pieces' clock where the film's is 0
MOST_SOUNDS, MOST_TEXTS = 8, 40
ROW = re.compile(r'^\s*Stream #0:(\d+)(?:\[[^\]]*\])?(?:\((\w+)\))?: (Video|Audio|Subtitle): (\w+)(.*)$')
TITLE = re.compile(r'^\s+title\s*:\s*(.+?)\s*$')
TAG = re.compile(r'<(/?)([a-zA-Z]+)[^<>]*>')
PLACE = re.compile(r'\{\\an?(\d+)\}')


class Track(object):
    def __init__(self, kind, index, number, language, codec, rest):
        self.kind, self.index, self.number, self.codec = kind, index, number, codec.lower()      # index: the stream in the file; number: which of its sounds
        self.language, self.title = _two(language), ''
        self.forced, self.impaired = '(forced)' in rest, '(hearing impaired)' in rest
        self.rest, self.name, self.given = rest, '', None      # given: (start, end, words) of a track that is not in the film


def _two(code):
    """'en' for 'eng': the TV knows the short ones. '' when the film does not say."""
    code = str(code or '').strip().lower()
    if code in ('', 'und', 'unk', 'mis', 'zxx', 'mul'):
        return ''
    try:
        import subtitle_match
        import track_menu
        return '-'.join(x for x in track_menu.REGION.get(subtitle_match.language(code), (subtitle_match.language(code) or code, '')) if x)
    except Exception:   # noqa: BLE001
        return code


def _called(track):
    """'English', or the film's own name for it, or a number: never nothing."""
    try:
        import track_menu
        language = track_menu.language_name({'pt-BR': 'pb', 'zh-TW': 'zt'}.get(track.language, track.language)) if track.language else ''
    except Exception:   # noqa: BLE001
        language = track.language.upper()
    title = '' if track.title.lower() == language.lower() else track.title
    extra = title or ('SDH' if track.impaired else '')
    return ('%s (%s)' % (language, extra) if language and extra else language or extra) or str(track.number + 1)


class Tracks(object):
    """What `ffmpeg -i` printed about a film: its sounds, its text tracks and its picture."""

    def __init__(self, said, text_codecs):
        self.sounds, self.texts, self.width, self.height, self.fps = [], [], 0, 0, 0.0
        last, sounds, texts = None, 0, 0
        for line in str(said or '').splitlines():
            row = ROW.match(line)
            if row:
                last, kind, rest = None, row[3], row[5]
                if kind == 'Video' and not self.width and '(attached pic)' not in rest:
                    size, rate = re.search(r'\b(\d{2,5})x(\d{2,5})\b', rest), re.search(r'([\d.]+) fps', rest)
                    self.width, self.height = (int(size[1]), int(size[2])) if size else (0, 0)
                    self.fps = float(rate[1]) if rate else 0.0
                elif kind == 'Audio':
                    last = Track('sound', int(row[1]), sounds, row[2], row[4], rest)
                    sounds += 1
                    if last.codec not in ('none', 'unknown'):
                        self.sounds.append(last)
                elif kind == 'Subtitle' and row[4].lower() in text_codecs:
                    last = Track('text', int(row[1]), texts, row[2], row[4], rest)
                    texts += 1
                    self.texts.append(last)
                continue
            if line.strip().startswith('Stream #') or line.startswith('  Stream'):
                last = None
            title = TITLE.match(line)
            if title and last is not None and not last.title:
                last.title = re.sub(r'["\r\n]', "'", title[1])[:80]
        del self.texts[MOST_TEXTS:]
        self._name()

    def _name(self):
        for group in (self.sounds, self.texts):      # two of one name are refused by the TV
            taken = set()
            for track in group:
                name, n = _called(track), 2
                while (name if n == 2 else '%s %d' % (name, n - 1)) in taken:
                    n += 1
                track.name = name if n == 2 else '%s %d' % (name, n - 1)
                taken.add(track.name)

    def pick_sounds(self, want):
        """Only so many are made, the one this PC plays always."""
        if len(self.sounds) > MOST_SOUNDS:
            mine = [s for s in self.sounds if s.number == want]
            self.sounds = sorted(mine + [s for s in self.sounds if s.number != want][:MOST_SOUNDS - len(mine)], key=lambda s: s.number)
            self._name()

    def worth(self):
        return bool(self.texts) or len(self.sounds) > 1 or any(s.language for s in self.sounds)

    def apart(self):
        """True when the sounds have pieces of their own; a single one stays with the picture."""
        return len(self.sounds) > 1

    def text(self, index):
        return next((t for t in self.texts if t.index == index), None)

    def sound(self, number):
        return next((s for s in self.sounds if s.number == number), None)

    def add(self, rows, language='en'):
        """A subtitle from elsewhere, all its lines known."""
        for old in [t for t in self.texts if t.given is not None]:
            self.texts.remove(old)
        track = Track('text', 900, 900, language, 'srt', '')
        track.given = rows
        self.texts.append(track)
        self._name()
        return track


def outputs(tracks, segment, start, moved):
    """ffmpeg's options for the sounds and the lines, after those of the picture. start: the first piece's number; moved: seconds the times are moved by."""
    out = []
    if tracks.apart():
        for s in tracks.sounds:
            out += ['-map', '0:a:%d' % s.number, '-c:a'] + (['copy'] if s.codec == 'aac' else ['aac', '-b:a', '192k', '-ac', '2'])
            out += ['-output_ts_offset', '%g' % moved, '-start_number', str(start), '-vn', '-sn', '-dn', '-f', 'hls', '-hls_time', str(segment), '-hls_playlist_type', 'event', '-hls_segment_type', 'mpegts',
                    '-hls_flags', 'independent_segments', '-hls_segment_filename', 's%d_%%05d.ts' % s.number, 's%d.m3u8' % s.number]
    for t in tracks.texts:
        if t.given is None:
            out += ['-map', '0:%d' % t.index, '-c:s', 'srt', '-output_ts_offset', '%g' % moved, '-flush_packets', '1', '-f', 'srt', 'l%d_%05d.srt' % (t.index, start)]
    return out


# --- the lists


def _quoted(text):
    return str(text).replace('"', "'").replace('\n', ' ').replace('\r', ' ')


def main_list(tracks, film, sound, text, codec, peak, average, size, at=0.0):
    """The list the TV is sent. film: the picture's own list. sound, text: the number and the index of the ones that are on (text None: none). Only those may be picked by the TV by itself.
    Lines that are on stand there twice. With the sound in its own language an Apple TV shows by itself no lines but forced ones (Apple, MACaptionAppearanceDisplayType: automatic), so the button would do
    nothing for an English film. The second entry is forced, in the sound's language; the TV's menu does not name forced ones."""
    out = ['#EXTM3U', '#EXT-X-VERSION:6', '#EXT-X-INDEPENDENT-SEGMENTS']
    if at >= 1:
        out.append('#EXT-X-START:TIME-OFFSET=%.3f,PRECISE=YES' % at)
    yes = lambda on: 'YES' if on else 'NO'
    for s in tracks.sounds:
        on = s.number == sound or not tracks.apart()
        out.append('#EXT-X-MEDIA:TYPE=AUDIO,GROUP-ID="sound",NAME="%s"%s,DEFAULT=%s,AUTOSELECT=%s%s%s' % (
            _quoted(s.name), ',LANGUAGE="%s"' % s.language if s.language else '', yes(on), yes(on), '' if s.codec == 'aac' else ',CHANNELS="2"', ',URI="s%d.m3u8"' % s.number if tracks.apart() else ''))
    for t in tracks.texts:
        on = t.index == text
        out.append('#EXT-X-MEDIA:TYPE=SUBTITLES,GROUP-ID="text",NAME="%s"%s,DEFAULT=%s,AUTOSELECT=%s,FORCED=%s,URI="t%d.m3u8"' % (
            _quoted(t.name), ',LANGUAGE="%s"' % t.language if t.language else '', yes(on), yes(on or (t.forced and text is None)), yes(t.forced and not on), t.index))
    picked, heard = tracks.text(text) if text is not None else None, tracks.sound(sound)
    if picked is not None:
        language = heard.language if heard is not None and heard.language else picked.language
        out.append('#EXT-X-MEDIA:TYPE=SUBTITLES,GROUP-ID="text",NAME="%s",%sDEFAULT=NO,AUTOSELECT=YES,FORCED=YES,URI="t%d.m3u8"' % (
            _quoted(picked.name + ' +'), 'LANGUAGE="%s",' % language if language else '', picked.index))
    sounds = sorted({'mp4a.40.5' if 'HE-AAC' in s.rest and s.codec == 'aac' else 'mp4a.40.2' for s in tracks.sounds})
    out.append('#EXT-X-STREAM-INF:BANDWIDTH=%d,AVERAGE-BANDWIDTH=%d,CODECS="%s"%s%s%s%s,CLOSED-CAPTIONS=NONE' % (
        peak, average, ','.join([codec] + sounds), ',RESOLUTION=%dx%d' % size if size[0] and size[1] else '', ',FRAME-RATE=%.3f' % tracks.fps if tracks.fps else '',
        ',AUDIO="sound"' if tracks.sounds else '', ',SUBTITLES="text"' if tracks.texts else ''))
    return '\n'.join(out + [film]) + '\n'


def renamed(playlist, name):
    """A list with other names for its pieces: name(number)."""
    return re.sub(r'(?m)^seg(\d+)\.\w+$', lambda m: name(int(m[1])), playlist)


def spans(playlist):
    """{piece number: (from, to)} in the list's own seconds."""
    out, at, length = {}, 0.0, 0.0
    for line in playlist.splitlines():
        if line.startswith('#EXTINF:'):
            length = float(line[8:].split(',')[0])
        elif line and not line.startswith('#'):
            out[int(re.search(r'(\d+)\.\w+$', line)[1])] = (at, at + length)
            at += length
    return out


# --- the lines


def shown(words):
    """The words of an .srt line as WebVTT takes them: slanted, bold and underlined stay, every other mark goes. -> (words, True when they belong at the top)"""
    place = PLACE.search(words)
    words = re.sub(r'\{\\[^{}]*\}', '', words).replace('\\h', ' ')
    parts, at = [], 0
    for tag in TAG.finditer(words):
        parts.append(_plain(words[at:tag.start()]))
        if tag[2].lower() in ('i', 'b', 'u'):
            parts.append('<%s%s>' % (tag[1], tag[2].lower()))
        at = tag.end()
    parts.append(_plain(words[at:]))
    lines = [line.strip() for line in ''.join(parts).replace('-->', '->').split('\n')]
    return '\n'.join(line for line in lines if re.sub(r'<[^<>]*>', '', line).strip()), bool(place and place[1] in '789')


def _plain(text):
    return text.replace('&amp;', '&').replace('&lt;', '<').replace('&gt;', '>').replace('&nbsp;', ' ').replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')


def tidy(rows):
    """Sorted, none twice, and a line ends where the next one begins (the TV stacks them otherwise, ISSUE-359). Lines that begin together stay together."""
    out, seen = [], {}
    for start, end, words in sorted(rows):
        before = seen.get(words)
        if before is not None and abs(before - start) < 0.3:      # the same line of another run
            continue
        seen[words] = start
        out.append([start, end, words])
    begins = [row[0] for row in out]
    for n, row in enumerate(out):
        for later in begins[n + 1:]:
            if later > row[0] + 0.05:
                row[1] = min(row[1], later)
                break
    return [tuple(row) for row in out if row[1] > row[0]]


def _clock(seconds):
    ms = int(round(max(0.0, seconds) * 1000))
    return '%02d:%02d:%02d.%03d' % (ms // 3600000, ms // 60000 % 60, ms // 1000 % 60, ms % 1000)


def piece(rows, start, stop):
    """The WebVTT piece for these seconds of the film. rows: tidy lines in the film's time. A line over the cut stands in both pieces, whole."""
    out = ['WEBVTT', 'X-TIMESTAMP-MAP=MPEGTS:%d,LOCAL:00:00:00.000' % CLOCK, '']
    for a, b, words in rows:
        if a < stop and b > start:
            text, top = shown(words)
            if text:
                out += ['%s --> %s%s' % (_clock(a), _clock(b), ' line:5%' if top else ''), text, '']
    return ('\n'.join(out) + '\n').encode('utf-8')


class Book(object):
    """The lines of the film's text tracks as ffmpeg writes them: one file per track and run, all in the film's time."""

    def __init__(self, folder):
        self.folder, self.lock, self.kept = folder, threading.Lock(), {}

    def raw(self, track):
        """The track's lines as the film has them, also where two stand at once; what two runs both wrote comes once."""
        import airplay_subs
        rows, seen = [], {}
        try:
            names = sorted(n for n in os.listdir(self.folder) if n.startswith('l%d_' % track.index) and n.endswith('.srt'))
        except OSError:
            names = []
        for name in names:
            try:
                with open(os.path.join(self.folder, name), encoding='utf-8', errors='replace') as handle:
                    rows += [(a - SHIFT, b - SHIFT, words) for a, b, words in airplay_subs.parse(handle.read())]
            except OSError:
                pass
        out = []
        for row in sorted(rows):
            if row[2] not in seen or row[0] - seen[row[2]] >= 0.3:
                out.append(row)
            seen[row[2]] = row[0]
        return out

    def rows(self, track):
        if track.given is not None:
            return tidy(track.given)
        import airplay_subs
        try:
            names = sorted(n for n in os.listdir(self.folder) if n.startswith('l%d_' % track.index) and n.endswith('.srt'))
        except OSError:
            names = []
        stamp = []
        for name in names:
            try:
                stamp.append((name, os.path.getsize(os.path.join(self.folder, name))))
            except OSError:
                pass
        with self.lock:
            kept = self.kept.get(track.index)
            if kept and kept[0] == stamp:
                return kept[1]
            rows = []
            for name, _ in stamp:
                try:
                    with open(os.path.join(self.folder, name), encoding='utf-8', errors='replace') as handle:
                        rows += [(a - SHIFT, b - SHIFT, words) for a, b, words in airplay_subs.parse(handle.read())]
                except OSError:
                    pass
            rows = tidy(rows)
            self.kept[track.index] = (stamp, rows)
            return rows


# --- the picture's pieces


def _packets(data):
    for at in range(0, len(data) - 187, 188):
        yield at, (data[at + 1] & 31) << 8 | data[at + 2]


def _body(data, at):
    """Where a packet's content begins."""
    return at + 4 + (1 + data[at + 4] if data[at + 3] & 32 else 0)


def _crc(data):
    crc = 0xffffffff
    for byte in data:
        crc ^= byte << 24
        for _ in range(8):
            crc = (crc << 1 ^ 0x04c11db7 if crc & 0x80000000 else crc << 1) & 0xffffffff
    return crc


def only_picture(data):
    """A TS piece without its sound: where the sounds have pieces of their own, the picture's may hold none (Apple A-9.7). The piece as it is when it is not what we make."""
    table = sounds = None
    for at, pid in _packets(data):
        if data[at] != 0x47:
            return data
        if pid == 0 and table is None and data[at + 1] & 64:
            b = _body(data, at)
            b += 1 + data[b]
            table = (data[b + 10] & 31) << 8 | data[b + 11]
        elif pid == table and data[at + 1] & 64:
            b = _body(data, at)
            b += 1 + data[b]
            end, n = b + 3 + ((data[b + 1] & 15) << 8 | data[b + 2]) - 4, b + 12 + ((data[b + 10] & 15) << 8 | data[b + 11])
            head, rows, sounds = data[b:n], b'', set()
            while n + 5 <= end:
                size = 5 + ((data[n + 3] & 15) << 8 | data[n + 4])
                if data[n] in (0x1b, 0x24, 0x02, 0x10):
                    rows += data[n:n + size]
                else:
                    sounds.add((data[n + 1] & 31) << 8 | data[n + 2])
                n += size
            break
    if not sounds:
        return data
    section = bytearray(head + rows)
    length = len(section) - 3 + 4
    section[1], section[2] = section[1] & 0xf0 | length >> 8, length & 255
    section += _crc(section).to_bytes(4, 'big')
    out = bytearray()
    for at, pid in _packets(data):
        if pid in sounds:
            continue
        if pid == table and data[at + 1] & 64:
            out += data[at:at + 3] + bytes([data[at + 3] & 0xdf | 0x10, 0]) + section + b'\xff' * (183 - len(section))
        else:
            out += data[at:at + 188]
    return bytes(out)


def codec_of(data):
    """'avc1.640028' as the picture itself says it, from the beginning of a piece; None when it is no H.264."""
    found, video = bytearray(), None
    for at, pid in _packets(data):
        b = _body(data, at)
        if data[at + 1] & 64 and data[b:b + 3] == b'\0\0\1' and 0xe0 <= data[b + 3] <= 0xef and video is None:
            video = pid
        if pid == video and video is not None:
            found += data[b:at + 188]
            if len(found) > 4000:
                break
    at = re.search(rb'\x00\x00\x01[\x07\x27\x47\x67](...)', bytes(found), re.S)
    return 'avc1.%s' % at[1].hex() if at else None


def first_time(data):
    """The earliest picture time in the beginning of a piece, in seconds; None when there is none."""
    times = []
    for at, _ in _packets(data):
        b = _body(data, at)
        if data[at + 1] & 64 and data[b:b + 3] == b'\0\0\1' and 0xe0 <= data[b + 3] <= 0xef and data[b + 7] & 128:
            q = data[b + 9:b + 14]
            times.append(((q[0] >> 1 & 7) << 30 | q[1] << 22 | q[2] >> 1 << 15 | q[3] << 7 | q[4] >> 1) / 90000.0)
    return min(times) if times else None
