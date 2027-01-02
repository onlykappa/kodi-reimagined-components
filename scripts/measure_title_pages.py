"""How fast a film page and a show page open, in a test copy of Kodi that is already running (never Sir's own). The same five titles for an old and a new build, then compare.

    python scripts/measure_title_pages.py --kodi C:/path/to/copy --name 1.6 [--rounds 5]

--kodi is the copy's folder (portable_data in it); its web server must be on. From the order to open until: seen (the title is there and the ring is on it), episodes, cast (the first row
below is filled). Prints every round and the middle value, and writes title-pages-NAME.json beside the copy. It opens and closes pages only; nothing is played."""
import argparse
import base64
import json
import re
import statistics
import time
import urllib.request
from pathlib import Path

ADDRESS = 'plugin://plugin.video.themoviedb.helper/?info=%s&tmdb_type=%s&tmdb_id=%d'
FILMS = (('Dune', 438631), ('Inception', 27205), ('Night of the Living Dead', 10331))
SHOWS = (('Breaking Bad', 1396), ('The Simpsons', 456))
FILM_CAST, SHOW_CAST = 5201, 5301      # the Starring rows, the same in 1.6 and 1.7


class Kodi:
    def __init__(self, folder):
        text = (Path(folder) / 'portable_data/userdata/guisettings.xml').read_text(encoding='utf-8', errors='replace')
        value = lambda name: (re.search(r'id="services\.%s"[^>]*>([^<]*)<' % name, text) or ['', ''])[1]
        self.url = 'http://127.0.0.1:%s/jsonrpc' % (value('webserverport') or '8080')
        self.head = {'Content-Type': 'application/json'}
        if value('webserverpassword'):
            self.head['Authorization'] = 'Basic ' + base64.b64encode((value('webserverusername') + ':' + value('webserverpassword')).encode()).decode()

    def call(self, method, **params):
        body = json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params}).encode()
        return json.load(urllib.request.urlopen(urllib.request.Request(self.url, body, self.head), timeout=30)).get('result')

    def until(self, condition, most=25):
        """The moment it came true, or None."""
        end = time.time() + most
        while time.time() < end:
            if all(self.call('XBMC.GetInfoBooleans', booleans=[condition]).values()):
                return time.time()
            time.sleep(.02)
        return None

    def open(self, info, kind, ident):
        self.call('GUI.ActivateWindow', window='videos', parameters=[ADDRESS % (info, kind, ident), 'return'])

    def home(self):
        self.call('GUI.ActivateWindow', window='home')
        self.until('Window.IsActive(home) + !Window.IsVisible(movieinformation)')
        time.sleep(1.5)


def film(kodi, name, ident):
    kodi.open('details', 'movie', ident)
    kodi.until('Window.IsActive(videos) + !Container.IsUpdating + Control.HasFocus(53) + String.IsEqual(ListItem.Title,%s)' % name)
    time.sleep(1.2)
    start = time.time()
    kodi.call('Input.Info')
    times = {'seen': kodi.until('Window.IsVisible(movieinformation) + Control.HasFocus(8) + String.IsEqual(ListItem.Title,%s)' % name),
             'cast': kodi.until('Integer.IsGreater(Container(%d).NumItems,0) + !Container(%d).IsUpdating' % (FILM_CAST, FILM_CAST))}
    kodi.call('Input.Back')
    time.sleep(.6)
    return start, times


def show(kodi, name, ident):
    start = time.time()
    kodi.open('seasons', 'tv', ident)
    return start, {'seen': kodi.until('Window.IsActive(videos) + Container.Content(seasons) + !Container.IsUpdating + String.IsEqual(Container(50).ListItem.TVShowTitle,%s)' % name),
                   'episodes': kodi.until('Integer.IsGreater(Container(60).NumItems,0) + !Container(60).IsUpdating + String.IsEqual(Container(60).ListItem.TVShowTitle,%s)' % name),
                   'cast': kodi.until('Integer.IsGreater(Container(%d).NumItems,0) + !Container(%d).IsUpdating' % (SHOW_CAST, SHOW_CAST), 15)}


def main():
    args = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    args.add_argument('--kodi', required=True)
    args.add_argument('--name', required=True)
    args.add_argument('--rounds', type=int, default=5)
    args = args.parse_args()
    kodi, runs = Kodi(args.kodi), {}
    for number in range(args.rounds):
        for make, titles in ((film, FILMS), (show, SHOWS)):
            for name, ident in titles:
                kodi.home()
                start, times = make(kodi, name, ident)
                times = {part: round(at - start, 2) if at else None for part, at in times.items()}
                print(number + 1, name, times, flush=True)
                for part, value in times.items():
                    runs.setdefault(name, {}).setdefault(part, []).append(value)
    kodi.home()
    middle = {name: {part: statistics.median([v for v in values if v is not None]) if any(v is not None for v in values) else None for part, values in parts.items()} for name, parts in runs.items()}
    print('MIDDLE', json.dumps(middle, indent=1))
    (Path(args.kodi).resolve().parent / ('title-pages-%s.json' % args.name)).write_text(json.dumps({'runs': runs, 'middle': middle}, indent=1), encoding='utf-8')


if __name__ == '__main__':
    main()
