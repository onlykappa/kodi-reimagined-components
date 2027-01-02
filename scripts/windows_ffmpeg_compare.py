"""For 1.6: two ffmpeg.exe side by side, the one the Windows app ships and a new one, over every command line our own code makes (AirPlay, Play on TV, Google Drive's MP4).

Run on a Windows PC before a new ffmpeg.exe is used anywhere; each kind of graphics card needs its own run on a PC that has it. Nothing is fetched: the films are made here, by the OLD exe, and the
web cases use a small server on this PC. A way this PC cannot try is named at the end as NOT TRIED, never counted as good.
What must be equal: the exit code, the streams, the colours, the length, the pieces; a copied picture or sound byte for byte; a picture made anew in its number of pictures and its likeness (PSNR).
Usage: py -3 scripts/windows_ffmpeg_compare.py OLD.exe NEW.exe [--work DIR] [--only WORD]
"""
import argparse
import functools
import glob
import http.server
import os
import re
import shutil
import ssl
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LIKE = 38.0          # dB: a picture made anew by both is at least this much alike; the same encoder with the same picture is far above
NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
CARDS = ('h264_nvenc', 'h264_qsv', 'h264_amf')
LONG = 12            # seconds of each made-up film


def judge(old, new):
    """What differs between two results (dicts made by Side.look), as plain sentences; [] when the new one may take the old one's place here."""
    wrong = []
    if old['code'] != new['code'] and (old['code'] == 0 or new['code'] == 0):
        return ['ends with code %s, the old one with %s: %s' % (new['code'], old['code'], new['said'][-200:])]
    for key, name in (('files', 'the files made'), ('streams', 'the streams'), ('facts', 'what our code reads from its words'), ('copied', 'a copied stream'), ('pictures', 'the number of pictures'),
                      ('words', 'the words our code looks for')):
        if old.get(key) != new.get(key):
            wrong.append('%s: %s, the old one %s' % (name, new.get(key), old.get(key)))
    if abs((old.get('length') or 0) - (new.get('length') or 0)) > 0.1:
        wrong.append('the length: %.2f s, the old one %.2f s' % (new.get('length') or 0, old.get('length') or 0))
    if new.get('like') is not None and new['like'] < LIKE:
        wrong.append('the picture: %.1f dB alike, %.0f wanted' % (new['like'], LIKE))
    if old.get('made') and new.get('like') is None and not wrong:
        wrong.append('the picture could not be compared')
    return wrong


def plain(line):
    """A stream line of `ffmpeg -i` without what may differ: the encoder's name, rates, and which decoder ffmpeg would take."""
    line = re.sub(r'\((?:native|libaom-av1|libdav1d|av1)\)', '', line)
    line = re.sub(r',? ?\d+ kb/s', '', line)
    return re.sub(r'\s+', ' ', line).strip()


def run(command, cwd=None, wait=240):
    try:
        done = subprocess.run([str(x) for x in command], cwd=cwd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=wait, creationflags=NO_WINDOW)
    except subprocess.TimeoutExpired:
        return 'no end after %d s' % wait, '', ''
    return done.returncode, done.stdout.decode('utf-8', 'replace'), done.stderr.decode('utf-8', 'replace')


class Films(object):
    """The made-up films, each made once by the old exe."""

    def __init__(self, ffmpeg, folder):
        self.ffmpeg, self.folder, self.missing = ffmpeg, folder, {}
        picture = ['-f', 'lavfi', '-i', 'testsrc2=size=640x360:rate=24:duration=%d' % LONG]
        tone = ['-f', 'lavfi', '-i', 'sine=frequency=440:sample_rate=48000:duration=%d' % LONG]
        h264 = ['-c:v', 'libx264', '-preset', 'ultrafast', '-g', '24', '-pix_fmt', 'yuv420p']
        hdr = ['-vf', 'format=yuv420p10le,setparams=color_primaries=bt2020:color_trc=smpte2084:colorspace=bt2020nc']
        x265 = ['-c:v', 'libx265', '-preset', 'ultrafast', '-x265-params']
        aom = ['-c:v', 'libaom-av1', '-cpu-used', '8', '-usage', 'realtime', '-b:v', '500k']
        vp9 = ['-c:v', 'libvpx-vp9', '-deadline', 'realtime', '-cpu-used', '8']
        lines = os.path.join(folder, 's.srt')
        Path(lines).write_text('1\n00:00:01,000 --> 00:00:10,000\nHello there\n', encoding='utf-8')
        Path(folder, 's.vtt').write_text('WEBVTT\n\n00:01.000 --> 00:10.000\nHello there\n', encoding='utf-8')
        sounds = {'aac': ['aac'], 'ac3': ['ac3'], 'eac3': ['eac3'], 'dts': ['dca', '-strict', '-2'], 'truehd': ['truehd', '-strict', '-2'], 'flac': ['flac'], 'opus': ['libopus'], 'vorbis': ['libvorbis'],
                  'mp3': ['libmp3lame'], 'mp2': ['mp2'], 'pcm': ['pcm_s16le'], 'pcm24': ['pcm_s24le'], 'alac': ['alac'], 'wma': ['wmav2']}
        for name, codec in sounds.items():
            self.make('a_%s.mkv' % name, picture + tone + ['-i', lines, '-map', '0', '-map', '1', '-map', '2'] + h264 + ['-c:a'] + codec + ['-c:s', 'srt'])
        both = picture + tone
        for name, options in {
                'hevc.mkv': x265 + ['log-level=error', '-c:a', 'ac3'],
                'hdr.mkv': hdr + x265 + ['log-level=error:colorprim=bt2020:transfer=smpte2084:colormatrix=bt2020nc', '-c:a', 'eac3'],
                'av1.mkv': aom + ['-c:a', 'libopus'], 'av1hdr.mkv': hdr + aom + ['-c:a', 'libopus'],
                'vp9.webm': vp9 + ['-c:a', 'libopus'], 'vp9hdr.webm': hdr + vp9 + ['-profile:v', '2', '-c:a', 'libopus'],
                'vp8.webm': ['-c:v', 'libvpx', '-deadline', 'realtime', '-cpu-used', '8', '-c:a', 'libvorbis'],
                'mpeg2.ts': ['-c:v', 'mpeg2video', '-c:a', 'mp2'], 'mpeg2.mpg': ['-c:v', 'mpeg2video', '-c:a', 'mp2'], 'mpeg1.mpg': ['-c:v', 'mpeg1video', '-c:a', 'mp2'],
                'mpeg4.avi': ['-c:v', 'mpeg4', '-vtag', 'XVID', '-c:a', 'libmp3lame'], 'msmpeg4.avi': ['-c:v', 'msmpeg4', '-c:a', 'libmp3lame'], 'theora.ogv': ['-c:v', 'libtheora', '-c:a', 'libvorbis'],
                'wmv1.wmv': ['-c:v', 'wmv1', '-c:a', 'wmav1'], 'wmv2.wmv': ['-c:v', 'wmv2', '-c:a', 'wmav2'],
                'h264.ts': h264 + ['-c:a', 'aac'], 'h264.mp4': h264 + ['-c:a', 'aac'], 'h264.flv': h264 + ['-c:a', 'aac']}.items():
            self.make(name, both + options)
        self.make('ass.mkv', both + ['-i', lines, '-map', '0', '-map', '1', '-map', '2'] + h264 + ['-c:a', 'aac', '-c:s', 'ass'])
        self.make('zlib.mkv', ['-i', os.path.join(folder, 'ass.mkv'), '-c', 'copy', '-disposition:a:0', 'default'])
        for name, extra in (('live', []), ('locked', ['-hls_key_info_file', 'key.txt'])):
            os.makedirs(os.path.join(folder, name), exist_ok=True)
            if extra:
                Path(folder, 'key.bin').write_bytes(b'0123456789abcdef')
                Path(folder, 'key.txt').write_text('key.bin\n%s\n' % os.path.join(folder, 'key.bin'), encoding='utf-8')
                shutil.copy(os.path.join(folder, 'key.bin'), os.path.join(folder, name, 'key.bin'))
            self.make(name + '/l.m3u8', ['-i', 'h264.ts', '-c', 'copy', '-f', 'hls', '-hls_time', '2', '-hls_list_size', '0', '-hls_segment_filename', name + '/p%03d.ts'] + extra)

    def make(self, name, options):
        code, _, said = run([self.ffmpeg, '-y', '-v', 'error'] + options + [name], self.folder)
        if code:
            self.missing[name] = said.strip()[-150:]


class Web(object):
    """A server on this PC: films with ranges, /cut/ breaks off once in the middle, /no/ refuses (403). https with a made-up certificate when openssl is here."""

    def __init__(self, folder):
        self.cut = set()
        web = self

        class Handler(http.server.SimpleHTTPRequestHandler):
            protocol_version = 'HTTP/1.1'

            def log_message(self, *args):
                pass

            def do_GET(self):
                way, _, name = self.path.lstrip('/').partition('/')
                if way == 'no':
                    self.send_response(403)
                    self.send_header('Content-Length', '0')
                    self.end_headers()
                    return
                path = os.path.join(folder, *(name if way in ('ok', 'cut') else self.path.lstrip('/')).split('/'))
                if not os.path.isfile(path):
                    self.send_response(404)
                    self.send_header('Content-Length', '0')
                    self.end_headers()
                    return
                data, at = Path(path).read_bytes(), 0
                asked = re.match(r'bytes=(\d+)-(\d*)$', self.headers.get('Range') or '')
                end = len(data)
                if asked:
                    at, end = int(asked[1]), int(asked[2]) + 1 if asked[2] else end
                self.send_response(206 if asked else 200)
                self.send_header('Accept-Ranges', 'bytes')
                self.send_header('Content-Length', str(max(0, end - at)))
                if asked:
                    self.send_header('Content-Range', 'bytes %d-%d/%d' % (at, end - 1, len(data)))
                self.end_headers()
                part = data[at:end]
                if way == 'cut' and name not in web.cut and len(part) > 200000:
                    web.cut.add(name)
                    part = part[:len(part) // 2]
                    self.close_connection = True
                try:
                    self.wfile.write(part)
                except OSError:
                    pass

        self.plain = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        threading.Thread(target=self.plain.serve_forever, daemon=True).start()
        self.http = 'http://127.0.0.1:%d/' % self.plain.server_port
        self.https = ''
        openssl = shutil.which('openssl')
        if openssl:
            key, cert = os.path.join(folder, 'k.pem'), os.path.join(folder, 'c.pem')
            env = dict(os.environ, MSYS_NO_PATHCONV='1')
            subprocess.run([openssl, 'req', '-x509', '-newkey', 'rsa:2048', '-nodes', '-days', '2', '-subj', '/CN=localhost', '-keyout', key, '-out', cert], env=env, stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL)
            if os.path.isfile(cert):
                safe = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Handler)
                context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
                context.load_cert_chain(cert, key)
                safe.socket = context.wrap_socket(safe.socket, server_side=True)
                threading.Thread(target=safe.serve_forever, daemon=True).start()
                self.https = 'https://127.0.0.1:%d/' % safe.server_port


class Side(object):
    """One of the two programs, and what came out of a command line with it. What it made is always read by the OLD one."""

    def __init__(self, ffmpeg, reader, folder, parse):
        self.ffmpeg, self.reader, self.folder, self.parse = ffmpeg, reader, folder, parse

    def look(self, name, command, out=None, made=False, words=()):
        """command: the options after the program, run in an own empty folder; out: the file it makes there."""
        folder = os.path.join(self.folder, re.sub(r'\W+', '_', name))
        shutil.rmtree(folder, ignore_errors=True)
        os.makedirs(folder)
        begin = time.monotonic()
        code, _, said = run([self.ffmpeg] + command(folder), folder)
        result = {'code': code, 'said': said.strip(), 'took': time.monotonic() - begin, 'made': made, 'words': [w for w in words if re.search(w, said)], 'like': None, 'folder': folder}
        result['files'] = sorted(os.path.basename(x) for x in glob.glob(os.path.join(folder, '*')) if not x.endswith('p.srt'))
        if code or not out:
            return result
        path = os.path.join(folder, out)
        result['path'] = path
        _, _, facts = run([self.reader, '-hide_banner', '-i', path], folder)
        result['streams'] = [plain(x) for x in facts.splitlines() if 'Stream #' in x]
        result['length'] = self.parse(facts).get('duration')
        kinds = [x.get('kind') for x in self.parse(facts).get('streams') or []]
        copied = [n for n, kind in enumerate(kinds) if kind in ('video', 'audio') and not (kind == 'video' and made)]
        if made:      # sound made anew may differ in a bit: only its streams and length count
            copied = []
        if copied:
            _, sums, _ = run([self.reader, '-v', 'error', '-i', path] + [x for n in copied for x in ('-map', '0:%d' % n)] + ['-c', 'copy', '-f', 'streamhash', '-hash', 'md5', '-'], folder)
            result['copied'] = [x for x in sums.split() if ',v,' in x]      # the sound is only copied for AAC; compared below when it is
        if 'video' in kinds:
            _, _, counted = run([self.reader, '-hide_banner', '-i', path, '-map', '0:v:0', '-f', 'null', '-'], folder)
            found = re.findall(r'frame=\s*(\d+)', counted)
            result['pictures'] = int(found[-1]) if found else 0
        return result

    def alike(self, old, new):
        """dB; 100 for the same picture."""
        _, _, said = run([self.reader, '-hide_banner', '-i', new['path'], '-i', old['path'], '-filter_complex', '[0:v:0][1:v:0]psnr', '-f', 'null', '-'], new['folder'])
        found = re.search(r'average:(inf|[\d.]+)', said)
        return None if not found else 100.0 if found[1] == 'inf' else float(found[1])


def ways(films, web, old, tried):
    """Every command line, made by the app's own code: (name, command(folder), file to look at, picture made anew, words). `tried` collects what this PC cannot try."""
    import airplay_convert as convert
    import airplay_stream as stream
    import airplay_subs as subs
    import windows_convert as drive
    folder = films.folder
    path = functools.partial(os.path.join, folder)

    def facts(name):
        said = run([old, '-hide_banner', '-i', name], folder)[2]
        found = drive.parse_info(said)
        found['hdr'] = any(x in said for x in ('smpte2084', 'arib-std-b67'))      # as airplay_convert.Converter.facts
        return found

    def pieces(name, film, card=None, source=None, kind='ts', anew=False, lines=False, start=0, reads=False, words=()):
        if film in films.missing:
            tried.append('%s (the film could not be made: %s)' % (name, films.missing[film]))
            return None
        args, says, _ = convert.plan(facts(film), subs='none', h264=card)
        if anew:
            at = args.index('-c:v')
            args = args[:at] + convert.video_args(card) + args[at + 2:]
        args = stream.lighter(args)
        if reads:
            args[args.index('-vf') + 1] = convert.CARD_TONEMAP
        if card:
            args += ['-force_key_frames', 'expr:gte(t,n_forced*%d)' % stream.ENCODED_SEGMENT]
            if card in stream.FORCED_IDR:
                args += [stream.FORCED_IDR[card], '1']
        if lines:
            args = subs.drawn(args, 'p.srt')

        def command(out):
            shutil.copy(path('s.srt'), os.path.join(out, 'p.srt'))
            return stream.command('', source or path(film), args, out, kind, stream.ENCODED_SEGMENT if card else stream.SEGMENT, start)[1:]
        return name, command, 'index.m3u8', anew or 'copied' not in says, words

    def line(name, film, options, out, made=False, words=()):
        if film in films.missing:
            tried.append('%s (the film could not be made: %s)' % (name, films.missing[film]))
            return None
        return name, lambda _folder: [str(x) for x in options], out, made, words

    out = []
    for sound in 'aac ac3 eac3 dts truehd flac opus vorbis mp3 mp2 pcm pcm24 alac wma'.split():
        out.append(pieces('sound ' + sound, 'a_%s.mkv' % sound))
    for film in ('av1.mkv', 'av1hdr.mkv', 'vp9.webm', 'vp9hdr.webm', 'vp8.webm', 'mpeg2.ts', 'mpeg2.mpg', 'mpeg1.mpg', 'mpeg4.avi', 'msmpeg4.avi', 'theora.ogv', 'wmv1.wmv', 'wmv2.wmv', 'h264.flv', 'h264.ts',
                 'zlib.mkv'):
        out.append(pieces('film ' + film, film))
    out += [pieces('fMP4 pieces, H.264', 'a_aac.mkv', kind='fmp4'), pieces('fMP4 pieces, HEVC copied', 'hevc.mkv', kind='fmp4')]
    works = [card for card in CARDS if convert.works(old, card)]
    tried += ['the card encoder %s: this PC has none that works' % card for card in CARDS if card not in works]
    for card in works + ['libx264']:
        out += [pieces('HEVC made H.264, ' + card, 'hevc.mkv', card), pieces('HDR made normal, ' + card, 'hdr.mkv', card), pieces('H.264 made anew, ' + card, 'a_aac.mkv', card, anew=True),
                pieces('subtitles drawn in, ' + card, 'a_aac.mkv', card, anew=True, lines=True), pieces('HDR and subtitles, ' + card, 'hdr.mkv', card, lines=True),
                pieces('a jump to 4 s, ' + card, 'a_aac.mkv', card, anew=True, start=1)]
    if not hasattr(convert, 'card_reads'):
        tried.append('AV1 read by the card: this code does not do it yet')
    elif 'av1hdr.mkv' not in films.missing and convert.card_reads(old, path('av1hdr.mkv')):
        out += [pieces('AV1 in HDR read by the card', 'av1hdr.mkv', reads=True), pieces('the same with subtitles', 'av1hdr.mkv', reads=True, lines=True)]
    else:
        tried.append('AV1 read by the card: this PC has none that can')
    out += [pieces('over http', 'a_ac3.mkv', source=web.http + 'ok/a_ac3.mkv'),
            pieces('over http, broken off once', 'a_pcm.mkv', source=web.http + 'cut/a_pcm.mkv', words=(r'(?i)ends? prematurely', r'Will reconnect at \d+')),
            pieces('over http, refused', 'a_ac3.mkv', source=web.http + 'no/a_ac3.mkv', words=(r'HTTP error 4\d\d|Server returned 4',))]
    if web.https:
        out.append(pieces('over https', 'a_ac3.mkv', source=web.https + 'ok/a_ac3.mkv'))
    else:
        tried.append('over https: no openssl here to make a certificate')
    for name in ('live', 'locked'):
        if name + '/l.m3u8' in films.missing:
            tried.append('%s channel (%s)' % (name, films.missing[name + '/l.m3u8']))
        else:
            out.append((name + ' channel', lambda folder, name=name: stream.live_command('', web.http + name + '/l.m3u8')[1:], 'index.m3u8', False, ()))
    for film in ('a_ac3.mkv', 'ass.mkv', 'hevc.mkv'):
        args = convert.plan(facts(film), subs='all')[0] if film not in films.missing else []
        out.append(line('the whole film as MP4, ' + film, film, ['-y', '-hide_banner', '-loglevel', 'error', '-i', path(film)] + args + ['-dn', '-movflags', '+faststart', 'w.mp4'], 'w.mp4'))
    for text in ('s.srt', 's.vtt'):
        out.append(line('English joined in, ' + text, 'h264.mp4', ['-y', '-hide_banner', '-loglevel', 'error', '-i', path('h264.mp4'), '-i', path(text), '-map', '0', '-map', '1', '-c:v', 'copy', '-c:a', 'copy',
                                                                  '-c:s', 'mov_text', '-metadata:s:s:0', 'language=eng', '-movflags', '+faststart', 'j.mp4'], 'j.mp4'))
    for film in ('ass.mkv', 'a_aac.mkv'):
        out.append(line('subtitle lines read ahead, ' + film, film, ['-y', '-hide_banner', '-loglevel', 'error', '-copyts', '-i', path(film), '-map', '0:2', '-c:s', 'srt', '-flush_packets', '1', '-f', 'srt', 'l.srt',
                                                                     '-map', '0:v:0', '-c', 'copy', '-flush_packets', '1', '-f', 'framecrc', 'l.txt'], 'l.srt'))
    for film in ('a_dts.mkv', 'a_ac3.mkv', 'a_truehd.mkv', 'av1.mkv', 'vp9.webm', 'hevc.mkv'):
        command = drive.build_command('', path(film), 'd.mp4', facts(film))[1:] if film not in films.missing else []
        out.append(line('Google Drive MP4, ' + film, film, command, 'd.mp4'))
    for film in ('h264.mp4', 'hevc.mkv', 'av1.mkv', 'vp9.webm'):
        out.append(line('the check of a finished MP4, ' + film, film, ['-hide_banner', '-nostdin', '-v', 'error', '-ss', '6', '-i', path(film), '-t', '2', '-map', '0:v:0', '-f', 'null', '-'], None))
    out.append(line('the test picture', 'h264.mp4', ['-y', '-loglevel', 'error', '-f', 'lavfi', '-i', 'testsrc=duration=3:size=1280x720:rate=30', '-f', 'lavfi', '-i', 'sine=frequency=440:duration=3', '-c:v', 'libx264',
                                                    '-pix_fmt', 'yuv420p', '-profile:v', 'high', '-b:v', '300k', '-c:a', 'aac', '-b:a', '64k', '-shortest', '-movflags', '+faststart', 't.mp4'], 't.mp4', made=True))
    return [x for x in out if x]


def load():
    """The app's own modules, from this checkout."""
    windows = ROOT / 'migration/windows/service.kodi.windows.bootstrap'
    import shared_files
    sys.path[:0] = [str(windows), str(shared_files.LIB)]


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('old')
    parser.add_argument('new')
    parser.add_argument('--work', help='a folder for the made-up films and results; kept when given')
    parser.add_argument('--only', default='', help='only the ways whose name has this word')
    asked = parser.parse_args()
    old, new = os.path.abspath(asked.old), os.path.abspath(asked.new)
    load()
    import windows_convert
    work = os.path.abspath(asked.work) if asked.work else tempfile.mkdtemp(prefix='kodi-ffmpeg-compare-')
    films_in = os.path.join(work, 'films')
    os.makedirs(films_in, exist_ok=True)
    tried = ['DTS-HD, Dolby Vision, VC-1, interlaced film and picture subtitles: no made-up film of these can be made here']
    bad = good = 0
    try:
        films, web = Films(old, films_in), Web(films_in)
        sides = [Side(exe, old, os.path.join(work, name), windows_convert.parse_info) for exe, name in ((old, 'old'), (new, 'new'))]
        for name in sorted(x for x in os.listdir(films_in) if x.rpartition('.')[2] in ('mkv', 'mp4', 'ts', 'avi', 'webm', 'wmv', 'flv', 'mpg', 'ogv')):      # what our code reads from `-i`
            if asked.only in 'facts ' + name:
                seen = [windows_convert.parse_info(run([exe, '-hide_banner', '-i', os.path.join(films_in, name)])[2]) for exe in (old, new)]
                wrong = judge({'code': 0, 'facts': seen[0]}, {'code': 0, 'facts': seen[1], 'said': ''})
                good, bad = good + (not wrong), bad + bool(wrong)
                if wrong:
                    print('DIFFERENT  facts %s\n           %s' % (name, '; '.join(wrong)), flush=True)
        for name, command, out, made, words in ways(films, web, old, tried):
            if asked.only not in name:
                continue
            results = []
            for side in sides:
                web.cut.clear()
                results.append(side.look(name, command, out, made, words))
            if made and all('path' in x for x in results):
                results[1]['like'] = sides[1].alike(*results)
            wrong = judge(*results)
            good, bad = good + (not wrong), bad + bool(wrong)
            print('%-10s %-46s %5.1f s, the old one %5.1f s%s' % ('DIFFERENT' if wrong else 'same', name, results[1]['took'], results[0]['took'],
                                                                 '' if results[1]['like'] is None else ', %.0f dB alike' % results[1]['like']), flush=True)
            for text in wrong:
                print('           ' + text, flush=True)
    finally:
        if not asked.work:
            shutil.rmtree(work, ignore_errors=True)
    for text in tried:
        print('NOT TRIED  ' + text)
    print('%d the same, %d different, %d not tried. Size: %.1f MB, the old one %.1f MB' % (good, bad, len(tried), os.path.getsize(new) / 1e6, os.path.getsize(old) / 1e6))
    return 1 if bad or not good else 0


if __name__ == '__main__':
    sys.exit(main())
