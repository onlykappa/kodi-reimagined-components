"""The soft picture behind the movie page and the show page (Version 1.7, board detail-01-movie-and-show): the title's own wide picture, very small and blurred, so only its
colours are left. Kodi cannot blur, so it is made here, in a thread of its own. A page never waits for it: it opens on the plain dark background and the colours come in.

Kept as small files in the profile (the next opening has them at once). Properties on Home: KodiWin.Wash (the file), KodiWin.WashFor (the picture it was made from, so a page
never shows another title's colours), KodiWin.LongTitle and KodiWin.LongShow (the title needs two lines, which a skin cannot tell). Python 3.8."""
import hashlib
import io
import os
import random
import re
import time

SIZE, BLUR = (192, 108), 14                 # the board's own numbers
DRAWN = (384, 216)
COLOUR, LIGHT = 1.25, .48
DARK_TO = .5                                # the left half runs to nearly black: words stand there on both pages
KEEP = 300                                  # files; one is about 50 KB
LONG_FROM, LONGEST, LONG_SHOW = 20, 42, 16               # so many middling letters fit in one line of the movie page's and the show page's title
SHOW_NAME = ('ListItem.TVShowTitle', 'Container.PluginCategory', 'Container.FolderName')      # portrait.py Portrait_Show_Title
FILM, SHOW = 'Window.IsVisible(movieinformation)', 'Window.IsActive(videos) + [Container.Content(seasons) | Container.Content(episodes)]'
SHOW_ART = ('Container(50).ListItem.Art(tvshow.fanart)', 'Container(50).ListItem.Art(fanart)', 'Container.Art(tvshow.fanart)', 'Container.Art(fanart)',
            'Container(52).ListItem.Art(tvshow.fanart)', 'Container(52).ListItem.Art(fanart)')
FIRST_ROW = ' | '.join('Container(%d).IsUpdating' % n for n in range(5201, 5205))      # ui/moviepage.py row_ids()[0]
ROWS_LEAST, ROWS_MOST = 1.0, 8.0
NARROW, WIDE = set("iljtfrI.,:;'!|() -1"), set('mwMW@%')


def width(text):
    """About how many middling letters wide."""
    return sum(.5 if c in NARROW else 1.5 if c in WIDE else 1.15 if c.isupper() else 1 for c in text or '')


def small(url):
    """A TMDb picture is asked for in its small size: more is lost in the blur anyway."""
    return re.sub(r'/t/p/(?:w\d+|original|h\d+)(?:_[^/]*)?/', '/t/p/w300/', url, count=1) if 'image.tmdb.org' in url else url


def paint(data):
    """-> PNG bytes of the blurred picture. Small: Kodi draws it large, and that is soft by itself. Dark colours have few steps, which stood as bands (or as JPEG's blocks) across the
    screen, so each point is rounded up or down by chance."""
    from PIL import Image, ImageEnhance, ImageFilter
    picture = Image.open(io.BytesIO(data))
    picture.draft('RGB', (384, 216))        # a big JPEG is read at an eighth of its size
    picture = picture.convert('RGB').resize(SIZE, Image.BICUBIC).filter(ImageFilter.GaussianBlur(BLUR))
    picture = ImageEnhance.Color(picture).enhance(COLOUR)
    wide, high = DRAWN
    edge = wide * DARK_TO
    shade = [LIGHT * (.12 + .88 * min(x / edge, 1) ** 1.3) for x in range(wide)] * high
    chance = [random.random() for _ in range(wide * high)]
    drawn = [Image.new('L', DRAWN) for _ in range(3)]
    for layer, out in zip(picture.split(), drawn):
        out.putdata([max(0, min(255, int(v * s + c))) for v, s, c in zip(layer.convert('F').resize(DRAWN, Image.BICUBIC).getdata(), shade, chance)])
    out = io.BytesIO()
    Image.merge('RGB', drawn).save(out, 'PNG')
    return out.getvalue()


def tidy(folder):
    files = sorted((os.path.join(folder, n) for n in os.listdir(folder)), key=os.path.getmtime)
    for path in files[:-KEEP]:
        os.remove(path)


class Wash:
    def __init__(self, xbmc, window, folder, read, log, paint=paint):
        self.xbmc, self.window, self.folder, self.read, self.log, self.paint = xbmc, window, folder, read, log, paint
        self.shown = self.title = self.show = self.since = None
        self.path = ''
        self.failed = {}

    def art(self):
        """The picture of the page that is open, or ''."""
        if self.xbmc.getCondVisibility(FILM):
            return self.xbmc.getInfoLabel('ListItem.Art(fanart)')
        if self.xbmc.getCondVisibility(SHOW):
            return next((a for a in map(self.xbmc.getInfoLabel, SHOW_ART) if a), '')
        return ''

    def name(self):
        if self.xbmc.getCondVisibility(FILM):
            title = self.xbmc.getInfoLabel('ListItem.Title')
            if title != self.title:
                self.title = title
                self.window.setProperty('KodiWin.LongTitle', '2' if width(title) > LONGEST else '1' if width(title) > LONG_FROM else '')
        elif self.xbmc.getCondVisibility(SHOW):
            title = next((t for t in map(self.xbmc.getInfoLabel, SHOW_NAME) if t), '')
            if title != self.show:
                self.show = title
                self.window.setProperty('KodiWin.LongShow', '1' if width(title) > LONG_SHOW else '')

    def rows(self, clock=time.monotonic):
        """The movie page's parts below the first wait for it (ui/moviepage.py rested). One with nothing in it, or a slow one, must not keep them: after a moment they may go on."""
        path = self.xbmc.getInfoLabel('ListItem.FolderPath') if self.xbmc.getCondVisibility(FILM) else ''
        if path != self.path:
            self.path, self.since = path, clock()
            if path:
                self.window.setProperty('KodiWin.RowsFor', '')
        elif path and self.since is not None:
            waited = clock() - self.since
            if waited > ROWS_MOST or (waited > ROWS_LEAST and not self.xbmc.getCondVisibility(FIRST_ROW)):
                self.window.setProperty('KodiWin.RowsFor', path)
                self.since = None

    def once(self):
        self.name()
        self.rows()
        art = self.art()
        if not art or art == self.shown or self.failed.get(art, 0) > time.time():
            return False
        path = os.path.join(self.folder, hashlib.md5(art.encode('utf-8')).hexdigest() + '.png')
        began = time.time()
        if not os.path.isfile(path):
            try:
                data = self.paint(self.read(art))
            except Exception as error:      # noqa: BLE001  no network, no such picture: the page keeps its plain background
                self.failed[art] = time.time() + 60
                self.log('Kodi Windows page colours: %s' % type(error).__name__)
                return False
            os.makedirs(self.folder, exist_ok=True)
            with open(path + '.part', 'wb') as handle:
                handle.write(data)
            os.replace(path + '.part', path)
            tidy(self.folder)
            self.log('Kodi Windows page colours: made in %d ms' % ((time.time() - began) * 1000))
        self.window.setProperty('KodiWin.Wash', path)
        self.window.setProperty('KodiWin.WashFor', art)
        self.shown = art
        return True


def reader(xbmc, xbmcvfs):
    """Kodi's own saved copy of the picture when it has one, else a small download, else whatever Kodi can open."""
    import json

    def read(url):
        plain = url
        if url.startswith('image://'):
            from urllib.parse import unquote
            plain = unquote(url[8:].rstrip('/'))
        try:
            got = json.loads(xbmc.executeJSONRPC(json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': 'Textures.GetTextures', 'params': {
                'properties': ['cachedurl'], 'filter': {'field': 'url', 'operator': 'is', 'value': plain}}})))['result'].get('textures') or []
            for texture in got:
                path = xbmcvfs.translatePath('special://thumbnails/' + texture['cachedurl'])
                if texture.get('cachedurl') and os.path.isfile(path):
                    with open(path, 'rb') as handle:
                        return handle.read()
        except (KeyError, ValueError, OSError):
            pass
        if plain.startswith(('http://', 'https://')):
            import urllib.request
            with urllib.request.urlopen(urllib.request.Request(small(plain), headers={'User-Agent': 'Kodi'}), timeout=6) as answer:
                return answer.read(4000000)
        handle = xbmcvfs.File(plain)
        try:
            return bytes(handle.readBytes())
        finally:
            handle.close()
    return read


def run(xbmc, xbmcgui, xbmcvfs, monitor, folder, log):
    work = Wash(xbmc, xbmcgui.Window(10000), folder, reader(xbmc, xbmcvfs), log)
    if monitor.waitForAbort(8):
        return
    try:
        from PIL import Image, ImageEnhance, ImageFilter      # noqa: F401  a second of loading: after the start, before the first page needs it
    except ImportError as error:
        log('Kodi Windows page colours: none, %s' % error)
    work.window.setProperty('KodiWin.RowsKept', '1')      # from now on the parts below the first wait for once() (ui/moviepage.py rested)
    open_ = False
    while not monitor.waitForAbort(.1 if open_ else .25):      # with no such page open: one question, four times a second
        try:
            open_ = xbmc.getCondVisibility('%s | [%s]' % (FILM, SHOW))
            if open_ or work.path:
                work.once()
        except Exception as error:      # noqa: BLE001
            log('Kodi Windows page colours: %s' % type(error).__name__)
            monitor.waitForAbort(5)
