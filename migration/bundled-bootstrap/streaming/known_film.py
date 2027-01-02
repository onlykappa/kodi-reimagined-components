"""What Kodi is told about a film's address before it opens it: a film, and no need to ask.

Kodi asks a web server "what type is this" first and, without an answer it can use, opens the film twice: front, end, front again, end again, and only then the place to go on at. In the
small Kodi against a server as slow as the one in Sir's phone logs (1.5 s to answer, 1.3 MB a second; 2027-01-01) Continue needed 7 requests and 12.3 s to the picture; with both lines
below 3 requests and 5.5 s. One of the two alone saves one request or none. Windows had them for fresh streams since 2026-12-14; Continue and the phones did not.

The type does not choose how the film is read: Kodi looks into the file for that. application/octet-stream would be thrown away and asked for again."""
import urllib.parse

LISTS = ('.m3u8', '.m3u', '.mpd', '.ism', '.strm', '.pls')      # a playlist is no film: another part of Kodi opens it, and it goes by the type


def type_of(url):
    """The type to name for this address, '' for what is no film on a web server (a file on the device, a playlist)."""
    parts = urllib.parse.urlsplit(str(url or '').partition('|')[0])
    if parts.scheme.lower() not in ('http', 'https'):
        return ''
    words = [parts.path.lower()] + [value.lower() for _, value in urllib.parse.parse_qsl(parts.query)]
    if any(word.endswith(LISTS) or any(kind + '/' in word for kind in LISTS) for word in words):
        return ''
    return 'video/mp4' if '/film-index/' in words[0] or any(word.endswith(('.mp4', '.m4v')) for word in words) else 'video/x-matroska'


def tell(item, url):
    """Before the item is handed over. Returns whether Kodi was told."""
    kind = type_of(url)
    if not kind:
        return False
    try:
        item.setMimeType(kind)
        item.setContentLookup(False)
        return True
    except Exception:      # noqa: BLE001  a nicety: the film plays without it
        return False
