"""The rows of Version 1.7 (boards custom-04, 04b and 04c, approved by Sir 2027-01-01): what each tab starts with, how a person's own list gets the new rows, and what "Add rows" offers.

rows_editor.py keeps reading and writing the lists; this file only knows what is new. Pure logic: no Kodi modules. Nothing here runs on a phone until the phone's pages ask for it."""
import json
from pathlib import Path

import row_lists
import rows_editor as re_

own = row_lists.path      # (row, page): what row_lists.py fills. Each row has a mark of its own: when it changes, that row alone is read again
NOTE = 'addon_data/service.kodi.ios.bootstrap/rows-1.7.json'
# What comes in under Continue Watching, in this order (board 04b). People who changed their rows get these too and can switch them off (Sir, 2027-01-01).
COMES = {'home': (('New Episodes', own('new_episodes', 'home')), ('Recommended For You', own('recommended', 'home')), ('Trending This Week', own('trending', 'home'))),
         'movies': (('Recommended For You', own('recommended', 'movies')), ('Trending Movies', own('trending', 'movies'))),
         'tv': (('New Episodes', own('new_episodes', 'tv')), ('Recommended For You', own('recommended', 'tv')), ('Trending Shows', own('trending', 'tv')))}
NAMES = {'home': {'Recently Added Movies': 'Recently Downloaded Movies', 'Recently added Tv': 'Recently Downloaded TV'},      # the board's names for rows it came with; a name of one's own stays
         'movies': dict({'Popular Movies': 'Popular'}, **{kind + ' Movies': kind for kind in ('Action', 'Comedy', 'Drama', 'Thriller', 'Horror', 'Sci-Fi', 'Family')}),
         'tv': dict({'Top Rated TV Shows': 'Top Rated', 'Recently Added Episodes': 'Recently Downloaded Episodes'},
                    **{kind + ' Shows': kind for kind in ('Comedy', 'Action and Adventure', 'Drama', 'Crime and Thriller', 'Sci-Fi and Fantasy')})}
WEEK = {re_.TMDB % ('trending_week', kind): own('trending', page) for kind, page in (('movie', 'movies'), ('tv', 'tv'))}      # TMDb Helper's own list of the week: the same row, but it does not know what stands above it
OLD_TRAKT = ('Recommended Movies For You', 'Recommended Shows For You')      # the two Trakt rows it came with: Recommended For You takes their place, without a sign-in


def _row(label, path):
    return {'label': label, 'path': path, 'icon': 'special://skin/extras/icons/folder.png', 'target': 'videos', 'widget_style': 'Poster'}


def _same(path):
    """A row's path as one and the same list: the stamp and a slash before the question mark say nothing, and the week's list is one row, whoever fills it."""
    path = str(path or '')
    return WEEK.get(path, path).split('&stamp=')[0].replace('/?', '?')


def holds(rows, path):
    """The place of the row with this path, or None."""
    return next((n for n, row in enumerate(rows) if _same(row.get('path')) == _same(path)), None)


def with_new(key, rows, untouched):
    """The list with the new rows at its top and the board's names. `untouched`: the person never changed it, so the two old Trakt rows go."""
    rows = [dict(row, label=NAMES[key].get(row.get('label'), row.get('label'))) for row in rows if not (row.get('label') in OLD_TRAKT and (untouched or not re_.is_on(row)))]
    first = next((n for n, row in enumerate(rows) if not re_.in_progress(row)), len(rows))
    return rows[:first] + [_row(label, path) for label, path in COMES[key] if holds(rows, path) is None] + rows[first:]


def packaged(nodes):
    """The package's part: the lists a new profile starts with get the new rows, before the pages are drawn from them. `nodes`: the folder with the lists."""
    for key, _, lst in re_.TABS:
        path = Path(nodes) / Path(re_.NODES % lst).name
        re_._write(path, with_new(key, json.loads(path.read_text(encoding='utf-8')), True))


def upgrade(profile):
    """Once per profile: every tab's list, and the copy Reset puts back. -> the lists that changed."""
    note = Path(profile) / NOTE
    if note.is_file():
        return []
    done = []
    for key, _, lst in re_.TABS:
        rows, kept = re_.load(profile, lst), Path(profile) / (re_.DEFAULTS % lst)
        if not rows and not kept.is_file():
            continue
        new = with_new(key, rows, not kept.is_file())
        if kept.is_file():
            re_._write(kept, with_new(key, json.loads(kept.read_text(encoding='utf-8')), True))
        if new != rows:
            re_._write(re_.path_of(profile, lst), new)
            done.append(lst)
    note.parent.mkdir(parents=True, exist_ok=True)
    note.write_text(json.dumps({'schema': 1, 'lists': done}), encoding='utf-8')
    return done


_KIND = {'home': 'movie', 'movies': 'movie', 'tv': 'tv'}
TRAKT = (('Recommended Movies', 'movies', 'trakt_recommended'), ('Recommended Shows', 'tv', 'trakt_recommended'), ('Because You Watched', '', 'trakt_becauseyouwatched'), ('Watchlist', '', 'trakt_watchlist'),
         ('Coming Up', 'tv', 'trakt_airingnext'), ('Most Watched This Week', '', 'trakt_mostviewers'), ('Trending Now', '', 'trakt_trending'), ('Most Anticipated', '', 'trakt_anticipated'),
         ('Box Office', 'movies', 'trakt_boxoffice'))      # (name, the only tab it fits besides Home, its list)
OURS = ('trakt_recommended', 'trakt_watchlist')      # filled by row_lists.py, the others by TMDb Helper
SIMKL = (('Simkl Plan to Watch', 'simkl_plan'), ('Simkl Trending', 'simkl_trending'))      # their rule: their name stands in it
OPEN = 'open'


def offers(key, source):
    """[(name, path)] of "Add rows" for a tab; the path of the last line of More is OPEN (an add-on or a folder)."""
    if source == 'trakt':
        return [(name, own(info, only or key) if info in OURS else re_.TMDB % (info, _KIND[only or key])) for name, only, info in TRAKT if key in ('home', only or key)]
    if source == 'simkl':
        return [(name, own(row, key)) for name, row in SIMKL]
    ready = [path for path in (_same(p) for _, p in COMES[key])]
    return [(name, path) for name, path in re_.CATALOGUE[key] if 'trakt' not in path and _same(path) not in ready] + [('From an add-on or folder…', OPEN)]
