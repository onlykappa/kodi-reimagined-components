"""The rows that know the person (1.7, section 6): a row's name gives its titles and how old they are. A page only reads a file here; row_worker.py renews the files quietly.

    get(profile, row, page)   {'items', 'at', 'age', 'state', 'source'}. `profile` is Kodi's profile folder (special://profile/).
    path(row, page)           what a list on the page asks for; the watch add-on's route answers it with shown()
    distinct(rows, keep)      no title twice on a page: the higher row keeps it, the lower one goes on with its next titles

row     recommended, trending, new_episodes, trakt_recommended, trakt_watchlist, simkl_plan, simkl_trending, anime_trending (shows only; its name must say Simkl)
page    home (films and shows in turn), movies (films), tv (shows), anime (shows, Japanese animation)
state   ready; making (wanted, never made yet); nothing (made, and there is nothing to show: the row stays away); sign_in (its service wants the person to sign in again; the last titles stay)
source  what it was made from: trakt, simkl, trakt+simkl, history (played in this app), tmdb, bell

An item looks exactly like one in ios_cache's copies (label, path, folder, info, art, ids, props, menu), so what draws and opens those draws and opens these.
Files: addon_data/service.kodi.ios.bootstrap/row-lists/<row>.<movie|tv>.json. No Kodi in here. Python 3.8."""
import hashlib
import json
import os
import re
import tempfile
import time
from file_lock import replace as atomic_replace

FORMAT = 1
STATE = 'addon_data/service.kodi.ios.bootstrap'
FOLDER = STATE + '/row-lists'
WATCH = 'addon_data/plugin.video.kodi.ios.watch'
ROUTE = 'plugin://plugin.video.kodi.ios.watch/?action=row'
STAMP = 'KodiIOS.RowStamp.'      # + the row's name: a property of Home, part of the row's path. Only the row that changed loads again
ROWS = ('recommended', 'trending', 'new_episodes', 'trakt_recommended', 'trakt_watchlist', 'simkl_plan', 'simkl_trending', 'anime_trending')
SHOWS = ('new_episodes', 'anime_trending')      # no films in them
SERVICE = {'trakt_recommended': 'trakt', 'trakt_watchlist': 'trakt', 'simkl_plan': 'simkl'}      # empty without that sign-in
KINDS = {'home': ('movie', 'tv'), 'movies': ('movie',), 'tv': ('tv',), 'anime': ('tv',)}
KEEP = 20            # titles a row shows
WISH = 7             # days
SPARE = 40           # titles saved: the second half takes the place of what stands higher on the page or was watched since
LISTS = {'home': 'homewidgets', 'movies': '1102widgets', 'tv': '1101widgets'}      # = rows_editor.TABS
FRESH = ('recommended', 'trakt_recommended', 'simkl_plan', 'trakt_watchlist')      # what was watched here a minute ago is out at once, not at the next renewal


def path(row, page):
    return '%s&row=%s&page=%s&stamp=$INFO[Window(Home).Property(%s%s)]' % (ROUTE, row, page, STAMP, row)


def row_of(address):
    """The row's name in a list's path, or '' when it is not one of these rows."""
    found = re.search(r'[?&]row=(\w+)', str(address or '')) if str(address or '').startswith(ROUTE) else None
    return found.group(1) if found and found.group(1) in ROWS else ''


def read_json(where, default):
    try:
        with open(where, encoding='utf-8') as handle:
            data = json.load(handle)
    except (OSError, ValueError):
        return default
    return data if isinstance(data, type(default)) else default


def write_json(where, data):
    os.makedirs(os.path.dirname(where), exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(where), prefix='.row-')
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as handle:
            handle.write(json.dumps(data, separators=(',', ':'), ensure_ascii=False))      # not dump(): that one is ten times slower
        atomic_replace(tmp, where)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


# ---- the files ---------------------------------------------------------------------------------------------

def file_of(profile, row, kind):
    return os.path.join(str(profile), FOLDER, '%s.%s.json' % (row, kind))


def load(profile, row, kind):
    data = read_json(file_of(profile, row, kind), {})
    return data if data.get('format') == FORMAT and isinstance(data.get('items'), list) else {}


def save(profile, row, kind, items, source, whose=None, now=None):
    """True when the titles or their order are others than before."""
    before = load(profile, row, kind)
    write_json(file_of(profile, row, kind), {'format': FORMAT, 'at': time.time() if now is None else now, 'source': source, 'whose': whose or {}, 'items': items})
    return not before or [i.get('path') for i in before['items']] != [i.get('path') for i in items]


def remove(profile, row, kind):
    try:
        os.remove(file_of(profile, row, kind))
        return True
    except OSError:
        return False


def troubles(profile):
    """{'trakt' | 'simkl': 'sign_in'} for a service whose sign-in ran out (row_worker writes it)."""
    return read_json(os.path.join(str(profile), FOLDER, 'troubles.json'), {})


def in_turn(first, second):
    """One of each in turn, what is left of the longer one after that."""
    out = []
    for n in range(max(len(first), len(second))):
        out += first[n:n + 1] + second[n:n + 1]
    return out


def get(profile, row, page, now=None):
    if row not in ROWS or page not in KINDS:
        raise ValueError('no such row or page')
    now = time.time() if now is None else now
    copies = [load(profile, row, kind) for kind in KINDS[page]]
    made = [copy for copy in copies if copy]
    lists = [copy.get('items') or [] for copy in copies]
    items = in_turn(*lists) if len(lists) == 2 else list(lists[0])
    if row == 'new_episodes':      # the newest first, whatever kind it is
        items.sort(key=lambda i: str((i.get('info') or {}).get('premiered') or ''), reverse=True)
    if page == 'anime' and row != 'anime_trending':
        items = [i for i in items if (i.get('props') or {}).get('anime') == 'true']
    if row in FRESH:
        out = finished_here(profile)
        items = [i for i in items if key_of(i) not in out]
    service = SERVICE.get(row)
    made = made or ([{'at': now, 'source': 'bell', 'items': []}] if row in SHOWS and page == 'movies' else [])      # never on the films' page: nothing is being made
    state = 'sign_in' if service and troubles(profile).get(service) else 'making' if not made else 'ready' if items else 'nothing'
    at = min([copy['at'] for copy in made] or [0])
    return {'items': items, 'at': at, 'age': max(0, now - at) if at else None, 'state': state, 'source': next((c['source'] for c in made if c['items']), made[0]['source'] if made else '')}


# ---- no title twice on a page --------------------------------------------------------------------------------

def key_of(item):
    """('movie' | 'tv', TMDb's number) or None: an episode counts as its show."""
    info, props, ids = item.get('info') or {}, item.get('props') or {}, item.get('ids') or {}
    kind = info.get('mediatype') or ''
    if kind == 'movie':
        number = ids.get('tmdb') or props.get('tmdb_id')
    elif kind in ('tvshow', 'season', 'episode'):
        kind, number = 'tv', props.get('tvshow.tmdb_id') or (ids.get('tmdb') or props.get('tmdb_id') if kind == 'tvshow' else None)
    else:
        return None
    return (kind, str(number)) if str(number or '').isdigit() else None


def name_of(item):
    """For a title without TMDb's number (a file, the Library): its name, a film's with the year."""
    info = item.get('info') or {}
    film = info.get('mediatype') == 'movie'
    name = info.get('title') or item.get('label') if film or info.get('mediatype') == 'tvshow' else info.get('tvshowtitle')
    name = ''.join(c for c in str(name or '').casefold() if c.isalnum())
    return ('movie' if film else 'tv', name, str(info.get('year') or '') if film else '') if name else None


class Taken(object):
    """The titles the page has so far."""
    def __init__(self):
        self.keys, self.names, self.bare = set(), set(), set()

    def has(self, item):
        key, name = key_of(item), name_of(item)
        return key in self.keys or name in self.bare if key else bool(name) and name in self.names

    def add(self, item):
        key, name = key_of(item), name_of(item)
        if key:
            self.keys.add(key)
        if name:
            self.names.add(name)
            if not key:
                self.bare.add(name)

    def take(self, items, keep=KEEP):
        out = []
        for item in items:
            if len(out) >= keep:
                break
            if not self.has(item):
                self.add(item)
                out.append(item)
        return out


def distinct(rows, keep=KEEP):
    """rows: [(anything, items)] from the top of the page down -> the same with every title once. Hand in more than `keep` titles where there are more: they fill the gaps."""
    taken = Taken()
    return [(row, taken.take(items, keep)) for row, items in rows]


def _continue(profile):
    return read_json(os.path.join(str(profile), WATCH, 'continue.json'), {})


def continue_items(profile):
    """Continue Watching stands first on every page: the titles in it, as far as this app knows them."""
    data = _continue(profile)
    hidden, out = data.get('hidden') or {}, []
    for key, entry in (data.get('items') or {}).items():
        if float(entry.get('position') or 0) <= 0 or key in hidden and float(entry.get('played') or 0) <= float(hidden[key]):
            continue
        film = entry.get('kind') == 'movie'
        out.append({'label': entry.get('title') or '', 'info': {'mediatype': 'movie' if film else 'episode', 'title': entry.get('title') or '', 'year': entry.get('year') or '',
                                                               'tvshowtitle': entry.get('tvshowtitle') or ''},
                    'props': {'tmdb_id' if film else 'tvshow.tmdb_id': str(entry.get('tmdb_id') or '')}})
    return out


def finished_here(profile):
    """What was finished, begun or taken off Continue Watching on this device."""
    data, out = _continue(profile), set()
    for key in list(data.get('done') or {}) + list(data.get('hidden') or {}) + list(data.get('items') or {}):
        part = str(key).split(':')
        if len(part) >= 2 and part[0] in ('movie', 'episode') and part[1].isdigit():
            out.add(('movie' if part[0] == 'movie' else 'tv', part[1]))
    out.update(('tv', key[5:]) for key in data.get('show_done') or {} if key.startswith('tmdb:'))
    return out


def _listing(profile, address):
    """A TMDb Helper row's saved copy (ios_cache), asked for with and without the titles that are not out yet, as rows_editor.copy_items does."""
    for asked in (address, address + '&hide_unaired=true'):
        key = 'r' + hashlib.sha1(re.sub(r'[&?]page=\d+$', '', asked).encode('utf-8')).hexdigest()[:15]
        items = read_json(os.path.join(str(profile), WATCH, 'listings', key + '.json'), {}).get('items')
        if items:
            return [i for i in items if isinstance(i, dict) and key_of(i)]
    return []


def page_rows(profile, page):
    """The page's rows that are on, from the top down: [(path, as saved by Tabs & Rows)]."""
    where = os.path.join(str(profile), 'addon_data/script.skinvariables/nodes/skin.arctic.fuse.3/skinvariables-shortcut-%s.json' % LISTS.get(page, ''))
    return [r for r in read_json(where, []) if isinstance(r, dict) and str(r.get('disabled') or '').lower() not in ('true', '1')]


def taken_above(profile, page, address, now=None):
    """What stands higher on this page than the row with this path. `address` may be the row's name.
    New Episodes keeps its shows wherever it stands: a followed show that is also in Trending has its news in one place only. Just Continue Watching goes before it."""
    taken, wanted = Taken(), row_of(address) or str(address)
    for item in continue_items(profile):
        taken.add(item)
    rows = [(row_of(row.get('path')), row) for row in page_rows(profile, page)]
    if wanted == 'new_episodes':
        return taken
    if any(name == 'new_episodes' for name, _ in rows):
        taken.take(get(profile, 'new_episodes', page, now)['items'])
    for name, row in rows:
        if wanted in (name, str(row.get('path'))):
            return taken
        if name == 'new_episodes':
            continue
        if name:
            taken.take(get(profile, name, page, now)['items'])
        else:
            for item in _listing(profile, str(row.get('path') or ''))[:KEEP]:
                taken.add(item)
    return taken


def wishes(profile, now=None):
    """[(row, page)] asked for in the last WISH days on a page whose list is not one of LISTS (the anime page, See all): the worker makes those as well."""
    now = time.time() if now is None else now
    kept = read_json(os.path.join(str(profile), FOLDER, 'wishes.json'), {})
    return [tuple(k.split(' ')) for k, at in kept.items() if 0 <= now - at < WISH * 86400 and k.split(' ')[0] in ROWS and k.split(' ')[-1] in KINDS]


def wish(profile, row, page, now=None):
    now, where = time.time() if now is None else now, os.path.join(str(profile), FOLDER, 'wishes.json')
    if page in LISTS and any(row_of(r.get('path')) == row for r in page_rows(profile, page)):
        return
    kept = read_json(where, {})
    if not 0 <= now - kept.get('%s %s' % (row, page), 0) < 86400:      # written once a day at most
        write_json(where, dict(kept, **{'%s %s' % (row, page): now}))


def shown(profile, row, page, now=None):
    """What the row shows on that page: get(), without what stands higher, KEEP titles at most."""
    found = get(profile, row, page, now)
    wish(profile, row, page, now)
    found['items'] = taken_above(profile, page, row, now).take(found['items'])
    if found['state'] == 'ready' and not found['items']:      # a short list, all of it higher on the page already
        found['state'] = 'nothing'
    return found
