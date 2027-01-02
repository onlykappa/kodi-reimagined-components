# -*- coding: utf-8 -*-
"""Anime season and episode matching: the other ways releases number one TMDb episode (Kodi Reimagined 1.4).

TMDb may hold one long season where releases say "2nd Season", "S2" or "Part 2" and start again at 1, or split what releases number
together. A small shipped table (anime_map.json) says which is which. For a Japanese animation that is not in it only the names of single seasons are
added (named(): "JoJo's Bizarre Adventure: Golden Wind" is season 4), from what TMDb says itself; any other show is left as it was.
No network, no Kodi imports.

Data: anime_map.json beside this file, our own format, pinned by DATA_SHA256. No third-party dataset is shipped; some rows were confirmed with the AniBridge project's list (docs/ANIME-NUMBERING.md).
docs/ANIME-NUMBERING.md lists the checks, any outstanding verification and how to add a show.

    {"version": 1, "credits": "...", "shows": {"<TMDb show id>": [
        {"tmdb_season": 1, "first": 13, "last": 24,      the TMDb episodes this release entry holds
         "start": 1,                                      the number releases give the first of them
         "season": 1, "part": 2,                          what releases call it (either may be null)
         "titles": ["Show Part 2"]}                       names used for this entry only, never the show's plain title
    ]}}

List every entry of a show, the first one too: a name that belongs to another entry is then refused.
"open": true on the last piece of a show that goes on: TMDb may add episodes to it after this file was written.
"by_name": true where the releases' season numbers cannot be trusted (Demon Slayer, whose arcs are counted in more than one way): only a release
with the season's own name is taken, never "S03" or a bare number. "whole": true where a long break inside the season was checked and starts nothing new.
"not": [[2, 1, 21]] names what another common count (TVDB) uses for other episodes: "Bleach S02E05" is its 25th for most releases, never episode 5 here.
An optional "ways" list gives additional numberings inside a row's TMDb span. Each has its own first, last, start,
season, part and titles. A named way applies only under its titles. An unnamed way requires its season.
"""
import hashlib
import json
import os
import re

import source_match

DATA_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'anime_map.json')
DATA_SHA256 = '27c5a28d923d164613e26f1efe1d03d1df65147bfd25173aa460d89fcfa90d7d'
_loaded = {}


def _number(value, low=0):
    return isinstance(value, int) and not isinstance(value, bool) and value >= low


def _valid(row):
    return (isinstance(row, dict) and _number(row.get('tmdb_season')) and _number(row.get('first'), 1) and _number(row.get('last'), 1)
            and row['last'] >= row['first'] and _number(row.get('start'), 1)
            and all(row.get(k) is None or _number(row[k], 1) for k in ('season', 'part'))
            and isinstance(row.get('titles'), list) and all(isinstance(t, type(u'')) and t.strip() for t in row['titles'])
            and all(isinstance(n, list) and len(n) == 3 and all(_number(x, 1) for x in n) for n in row.get('not', ()))
            and ('ways' not in row or (isinstance(row['ways'], list) and bool(row['ways'])
                                       and all(_valid_way(row, w) for w in row['ways']))))


def _valid_way(row, way):
    return (isinstance(way, dict) and set(way) <= {'first', 'last', 'start', 'season', 'part', 'titles'}
            and _valid(dict(way, tmdb_season=row['tmdb_season']))
            and row['first'] <= way['first'] <= way['last'] <= row['last']
            and bool(way['titles'] or way.get('season')))


def load(path=None, digest=None):
    """{tmdb id: [rows]}. A missing, changed or damaged file is an empty table; a show with any bad row is left out."""
    path, digest = path or DATA_PATH, DATA_SHA256 if digest is None else digest
    key = (path, digest)
    if key not in _loaded:
        shows = {}
        try:
            with open(path, 'rb') as handle:
                raw = handle.read().replace(b'\r\n', b'\n')
            if hashlib.sha256(raw).hexdigest() == digest:
                data = json.loads(raw.decode('utf-8'))
                if data.get('version') == 1:
                    shows = dict((str(k), v) for k, v in data['shows'].items() if isinstance(v, list) and v and all(_valid(r) for r in v))
        except (IOError, OSError, ValueError, TypeError, KeyError, AttributeError):
            shows = {}
        _loaded[key] = shows
    return _loaded[key]


def _span(row):
    return row['start'], row['start'] + row['last'] - row['first']


def alternatives(tmdb, season, episode, counts, table=None):
    """Release numbering of TMDb's season/episode, or None if the row is missing, overlaps another or exceeds TMDb's season.
    `counts` is {TMDb season: episode count}. Only shows with additional ways carry the extra matching rules."""
    rows = (load() if table is None else table).get(str(tmdb or ''))
    if not rows or season is None or not episode:
        return None
    season, episode, counts = int(season), int(episode), counts or {}
    rows = _today(rows, counts)
    covering = [r for r in rows if r['tmdb_season'] == season and r['first'] <= episode <= r['last']]
    if len(covering) != 1:
        return None
    size = counts.get(season) or 0
    row = covering[0]
    if episode > size or row['last'] > size:
        return None
    within = row['start'] + episode - row['first']
    named, part = row.get('season'), row.get('part')
    # "S02E01" can only be read the releases' way when TMDb has no other episode by that number.
    by_season = named is not None and (part is not None or (named, within) == (season, episode) or (counts.get(named) or 0) < within)
    own = dict((source_match.normalize(t), t) for t in row['titles'])
    other, spans, ambiguous = [], [], []
    for r in rows:
        if r is row:
            continue
        low, high = _span(r)
        if (r.get('season'), r.get('part')) == (named, part) and low <= within <= high:
            by_season = False
        for title in r['titles']:
            key = source_match.normalize(title)
            if key not in own:
                other.append(title)
                spans.append([low, high])
            elif low <= _span(row)[1] and high >= _span(row)[0]:       # one name, two entries numbered alike
                ambiguous.append(title)
    before = [counts.get(n) for n in range(1, season)]
    absolute = sum(before) + episode if season and all(before) else None
    result = {'tmdb_season': season, 'tmdb_episode': episode, 'absolute': absolute, 'season': named, 'part': part, 'episode': within,
              'start': row['start'], 'end': _span(row)[1], 'by_season': by_season, 'titles': [t for t in row['titles'] if t not in ambiguous],
              'other_titles': other, 'other_spans': spans, 'ambiguous_titles': ambiguous}
    taken = [[r.get('season'), r.get('part')] + list(_span(r)) for r in rows if r is not row and r.get('season') == season != named]
    if taken:
        result['taken'] = taken                                         # TMDb's season 2 is the releases' fourth, and their second is somewhere else
    if row.get('by_name'):
        result['by_name'] = True
    if row.get('not'):
        result['not'] = row['not']
    if any('ways' in r for r in rows):
        ways = []
        for r in rows:
            if r['last'] > (counts.get(r['tmdb_season']) or 0):
                return None
            ways.append(dict((k, v) for k, v in r.items() if k not in ('ways', 'not')))
            ways.extend(dict(w, tmdb_season=r['tmdb_season']) for w in r.get('ways', ()))
        # Keep TMDb's own seasons in the same comparison. A real S17E48 would make a different reading unsafe.
        for n, size in counts.items():
            if size:
                ways.append({'tmdb_season': n, 'first': 1, 'last': size, 'start': 1, 'season': n, 'part': None, 'titles': []})
        result['ways'] = ways
    return result


def _today(rows, counts):
    """The rows with the open piece as long as TMDb has it now."""
    return [dict(r, last=counts[r['tmdb_season']]) if r.get('open') and (counts.get(r['tmdb_season']) or 0) > r['last'] else r for r in rows]


WORDS = {u'一': 1, u'二': 2, u'三': 3, u'四': 4, u'五': 5, u'六': 6, 'second': 2, 'third': 3, 'fourth': 4, 'fifth': 5, 'sixth': 6}
NUMERAL = {'2': 2, '3': 3, '4': 4, '5': 5, '6': 6, '7': 7, '8': 8, '9': 9}         # normalize() has made II a 2
SEASON_NAME = re.compile(r'(?:\b|第)(?:seasons? ?(\d{1,2})|(\d{1,2}) ?[季期]|(\d{1,2})(?:st|nd|rd|th) (?:season|series)|s(\d{1,2})(?!\w)|series (\d{1,2})|(second|third|fourth|fifth|sixth) (?:season|series)|(?<=第)([一二三四五六])[季期])(?!\w)')
ARC_NAME = re.compile(r'(?:\b(?:arc|hen|saga|shou|chapter|kanketsuhen)|[編篇编章])$')
PIECE_NAME = re.compile(r'\b(?:part(?! ?1\b)|parts|parte|cour|cours|ova|ovas|oad|ona|movie|film|specials?|final chapters?|s\d{1,2}p\d{1,2})\b')
PLAIN_SEASON = re.compile(r'^(?:season|series|part|cour|staffel|temporada|saison) ?\d{1,2}$|^specials?$')


def _season_of(text):
    found = SEASON_NAME.search(text)
    if not found:
        return None
    said = next(g for g in found.groups() if g)
    return WORDS.get(said) or int(said)


def named(details, rows):
    """([(title, the row it belongs to)], [names that belong to some season nobody can tell]) out of TMDb's own lists: the names of its seasons and the
    show's further names. A name for one season only used to count as the show's: "Golden Wind - 05" opened as season 1 episode 5 (2027-01-01: all 279
    such names of 165 anime). `rows` are the show's in the table, or one for each season."""
    norm = source_match.normalize
    first = [t for t in (details.get('name'), details.get('original_name')) if t]
    more = [(r.get('title'), norm(r.get('type') or '')) for r in (details.get('alternative_titles') or {}).get('results') or () if r.get('title')]
    more += [((r.get('data') or {}).get('name'), '') for r in (details.get('translations') or {}).get('translations') or () if (r.get('data') or {}).get('name')]
    plain = set(norm(t) for t in first)
    seasons = {}
    for r in details.get('seasons') or ():
        number, label = r.get('season_number'), norm(r.get('name') or '')
        if number and label and not PLAIN_SEASON.match(label) and len(label) > 2 and not any(label in t for t in plain):
            seasons[number] = (label, r['name'])
    every = plain | set(norm(t) for t, _ in more)
    only = len(rows) == 1 and rows[0]['last'] <= 14                     # one short season: nothing to mix up

    def of_tmdb(number):
        mine = [r for r in rows if r['tmdb_season'] == number and r['part'] is None]
        return mine[0] if len(mine) == 1 else None

    def of_release(number):
        mine = [r for r in rows if r['season'] == number and r['part'] is None]
        return mine[0] if len(mine) == 1 else None

    told, unknown, seen = [], [], set(plain)
    for number, (label, said) in sorted(seasons.items()):
        row = of_tmdb(number)
        for title in first[:1]:
            whole = said if any(t in label for t in plain) else u'%s %s' % (title, said)
            if norm(whole) not in seen:
                seen.add(norm(whole))
                told.append((whole, row)) if row else unknown.append(whole)
    for title, kind in more:
        text = norm(title)
        if not text or text in seen:
            continue
        seen.add(text)
        number = _season_of(text)
        last = text.rpartition(' ')
        if number is None and last[2] in NUMERAL and last[0] in every:
            number = NUMERAL[last[2]]
        hits = [n for n, (label, _) in seasons.items() if text == label or (text.endswith(' ' + label) and text[:-len(label) - 1] in every)]
        inside = [n for n, (label, _) in seasons.items() if (' ' + label + ' ') in (' ' + text + ' ')]
        hit = max(hits, key=lambda n: len(seasons[n][0])) if hits else None
        typed = _season_of(kind)
        if typed == 1 and number is None and not inside:
            continue
        answers = set(id(r) if r else 0 for r in ([of_release(number)] if number else []) + ([of_tmdb(hit)] if hit else []) + ([of_release(typed)] if typed else []))
        elsewhere = number and not hit and any(r['season'] != number for r in rows if r['tmdb_season'] in inside)      # "Owarimonogatari 2nd Season"
        if elsewhere or PIECE_NAME.search(text) or PIECE_NAME.search(kind):
            unknown.append(title)
        elif answers:
            row = next((r for r in rows if id(r) in answers), None)
            if number == 1 and len(answers) == 1 and row:
                told.append((title, row))
            elif len(answers) == 1 and row and (number or typed or not inside or hit):
                told.append((title, row))
            else:
                unknown.append(title)
        elif inside:
            unknown.append(title)
        elif not only and ARC_NAME.search(text) and any(text.startswith(t + ' ') for t in every if t and t != text and len(t) > 3) and not any(text in t for t in plain):
            unknown.append(title)                                       # the show's name and an arc nobody can place
    return told, unknown


def numbering(details, season, episode, counts, on=None, table=None):
    """What exp['numbering'] holds for the episode of this show, or None. `on`: source_match.runs_on."""
    ident = str(details.get('id') or '')
    table = load() if table is None else table
    japanese = details.get('original_language') == 'ja' and any(g.get('id') == 16 for g in details.get('genres') or ())
    if not japanese or not season or not episode:
        return alternatives(ident, season, episode, counts, table)
    season, episode = int(season), int(episode)
    rows = table.get(ident)
    if rows and any('ways' in r for r in rows):
        return alternatives(ident, season, episode, counts, table)
    last = max([n for n, size in counts.items() if n and size] or [0])
    if on:
        return {'tmdb_season': season, 'tmdb_episode': episode, 'absolute': episode, 'season': season, 'part': None, 'episode': episode, 'start': episode, 'end': sum(size for n, size in counts.items() if n and n <= season), 'by_season': True,
                'titles': [], 'other_titles': [], 'other_spans': [], 'ambiguous_titles': [], 'plain': True, 'last': last, 'size': counts.get(season) or 0, 'on': True}
    own = [dict(r, titles=list(r['titles'])) for r in _today(rows, counts)] if rows and alternatives(ident, season, episode, counts, table) else None
    if own is None:
        own = [{'tmdb_season': n, 'first': 1, 'last': size, 'start': 1, 'season': n, 'part': None, 'titles': []} for n, size in sorted(counts.items()) if n and size]
        rows = None
    told, unknown = named(details, own)
    for title, row in told:
        row['titles'].append(title)
    placed = set(source_match.normalize(t) for r in own for t in r['titles'])
    unknown = [t for t in unknown if source_match.normalize(t) not in placed]
    found = alternatives(ident, season, episode, counts, {ident: own})
    if found:
        found['ambiguous_titles'] = found['ambiguous_titles'] + unknown
        found['last'] = last
        if not rows:
            found['plain'] = True
    return found


def release_number(exp, season, episode):
    """(season, episode) releases use for TMDb's season/episode when they give the season another number (Bleach 17), else None: what a source that
    is asked by season and episode is asked again with. Never for a season releases split into parts, where "S02E01" would be part one's."""
    num = (exp or {}).get('numbering')
    if not isinstance(num, dict) or (num.get('tmdb_season'), num.get('tmdb_episode')) != (season, episode):
        return None
    if num['part'] is not None or num['season'] is None or num['season'] == season or not num['by_season']:
        return None
    return num['season'], num['episode']


def _current(exp):
    """The expected identity's numbering, when it is for the episode asked."""
    num = (exp or {}).get('numbering')
    if isinstance(num, dict) and num.get('tmdb_season') == exp.get('season') and num.get('tmdb_episode') == exp.get('episode'):
        return num
    return None


SEASON = re.compile(r'^(?:s(\d{1,2})(?![0-9])|season ?(\d{1,2})(?!\d)|(\d{1,2})(?:st|nd|rd|th) season(?![a-z]))')
SXE = re.compile(r'^ ?e(\d{1,4})(?:-?e(\d{1,4}))?(?![0-9])')
PART = re.compile(r'^ ?(?:- )?(?:part|cour) ?(\d{1,2})(?!\d)')
MARK = r'(?:- ?(?:(?:episode|ep|e) ?)?|(?:episode|ep|e) ?)'
RANGE = re.compile(r'^ ?' + MARK + r'?(\d{1,4})(?:-| ?~ ?)(\d{1,4})(?= |$)')
MARKED = re.compile(r'^ ?' + MARK + r'(\d{1,4})(?:v\d)?(?= |$)')
BARE = re.compile(r'^ ?(\d{1,4})(?:v\d)?(?= |$)')
DASHED = re.compile(r'^(?:s\d{1,2}|season ?\d{1,2}) - \d{1,4}(?:v\d)?(?= |$)')
ORDINAL = re.compile(r'^(?:\d{1,2}(?:st|nd|rd|th)|part|cour)$')
PACK_WORDS = frozenset(('batch', 'bd', 'complete')) | source_match.TAGS


def _parse(name, exp, keys):
    """Read the longest known title and the numbers immediately following it."""
    text = source_match._fold(source_match._clean(name))
    tokens = list(source_match.TOKEN.finditer(text))
    found = None
    for i, token in enumerate(tokens):
        title = source_match.normalize(text[:token.end()])
        kind = keys.get(title) or keys.get(title.replace(u' ', u''))
        after = tokens[i + 1].group(0) if i + 1 < len(tokens) else None
        if kind and (after is None or source_match._boundary(after, True) or ORDINAL.match(after) or after in ('season', 'batch')
                     or (after in source_match.ROMAN and NUMBERED.match(u' '.join(text[token.end():].split())))):
            found = (kind, token.end())                                 # the longest title wins
    if not found:
        if None not in keys:
            return None
        found = (keys[None], 0)                                       # a season folder or a file named just S17E48
    kind, end = found
    rest = re.sub(r'^[^\w\s\-~]+', u'', text[end:])                                       # the title's own "!!"
    rest = u' '.join(re.sub(r'[\s._\[\]()]+', u' ', rest).split())
    rest = after = re.sub(r'^-? ?-(?= (?:- ?\d|s\d|season \d))', u'', rest).strip()      # and its closing dash: "-Ultra Romantic- - 05"
    if not end and not SEASON.match(rest):
        return None
    while rest:
        word = rest.split(u' ')[0]
        year = source_match._year(word)
        country = source_match.COUNTRY.get(word)
        if year is not None:
            if exp.get('show_year') and year != exp['show_year']:
                return None
        elif country is None:
            break
        elif exp.get('countries') and country not in exp['countries']:
            return None
        rest = rest[len(word):].lstrip()
    # "S2 - 05", spaces round the dash, is season 2 episode 5; "S01-S05" and "Season 1-3" are ranges of seasons.
    if not DASHED.match(rest) and any(rx.search(rest) for rx in source_match.SEASON_RANGE):
        return None
    season = part = span = None
    sxe = False
    m = SEASON.match(rest)
    if m:
        season, rest = int(next(g for g in m.groups() if g)), rest[m.end():]
        e = SXE.match(rest)
        if e:
            sxe, span, rest = True, (int(e.group(1)), int(e.group(2) or e.group(1))), rest[e.end():]
    m = NUMBERED.match(rest) if season is None else None
    if m:
        season, rest = int(source_match.ROMAN.get(m.group(1), m.group(1))), rest[m.end():]
    if span is None:
        m = PART.match(rest)
        if m:
            part, rest = int(m.group(1)), rest[m.end():]
        m = RANGE.match(rest)
        if m and int(m.group(2)) > int(m.group(1)):
            span, rest = (int(m.group(1)), int(m.group(2))), rest[m.end():]
        else:
            m = MARKED.match(rest) or (BARE.match(rest) if season is None and part is None else None)
            if m and source_match._year(m.group(1)) is None:
                span, rest = (int(m.group(1)), int(m.group(1))), rest[m.end():]
    words = rest.split()
    pack = span is None and (not words or words[0] in PACK_WORDS or re.match(r'^\d{3,4}p$', words[0]) is not None)
    return kind, season, part, span, sxe, pack, rest, after


EXTRA = re.compile(r'^(?:- )?(?:sp|specials?|ova|ovas|oad|ona|movie|film|gekijouban)\b(?! edition)')
FINAL = re.compile(r'^(?:- )?(?:the )?final (?:season|series)\b')
NUMBERED = re.compile(r'^([2-9]|ii|iii|iv|v|vi|vii|viii)(?= - \d{1,4}(?:v\d)?(?: |$))')      # "Show 2 - 05", "Show II - 05": its second season; "Show 02 - 05" is a range


def _not_this(after, num):
    """What follows the show's plain name says another season, a film or a special."""
    if not num.get('last') or not num['tmdb_season']:
        return False
    return bool(EXTRA.match(after) or (FINAL.match(after) and num['tmdb_season'] != num['last']))


def _elsewhere(season, span, num):
    """This season and number (or the whole season) is something else in the other common count."""
    return any(season == n and (span is None or (span[0] <= high and span[1] >= low)) for n, low, high in num.get('not') or ())


def _read(name, exp, num):
    """(verdict, names one or several episodes). True: this name is the episode in the releases' numbering. False: the table says it is
    something else. None: nothing to add, the ordinary rules decide."""
    keys = {}
    numbers = [n for n in (exp.get('episode'), exp.get('absolute')) if n and n != num['episode']]
    spans = num.get('other_spans') or [(0, 0)] * len(num['other_titles'])
    # The name of another entry that has this number itself ("Golden Wind - 31" is its own 31st) is never the show counted straight on.
    clash = [t for t, (low, high) in zip(num['other_titles'], spans) if any(low <= n <= high for n in numbers)]
    for kind, titles in (('main', exp.get('titles') or ()), ('other', num['other_titles']), ('ambiguous', clash), ('own', num['titles']),
                         ('ambiguous', num['ambiguous_titles'])):
        for title in titles:
            # The show's first title is never an entry's own name, whatever the table says.
            if kind != 'main' and source_match.normalize(title) == source_match.normalize((exp.get('titles') or [''])[0]):
                continue
            for key in source_match.title_keys(title):
                keys[key] = kind
    parsed = _parse(name, exp, keys)
    if parsed is None:
        return None, False
    kind, season, part, span, sxe, pack, rest, after = parsed
    if kind == 'main' and _not_this(after, num):
        return False, span is not None
    if kind == 'main' and (num.get('by_name') or _elsewhere(season, span, num)):
        return False, span is not None
    covers = span is not None and span[0] <= num['episode'] <= span[1]
    if part == 1 and num['part'] is None:
        part = None                                                    # "Season 3 Part 1" of a season whose first entry it is
    one = span[0] if span is not None and span[0] == span[1] else None
    if kind in ('main', 'own') and not sxe and one is not None and one != num['episode'] and one <= num.get('end', 0):
        # A number the season has itself: "S2 - 13" is its 13th episode, not the 13th of the show (S02E01 after a season of 12).
        if kind == 'own' or (season is not None and season == num['season'] and part == num['part']):
            return False, True
    if kind == 'main' and span is not None and season is not None and any(t[:2] == [season, part] and t[2] <= span[0] <= t[3] for t in num.get('taken') or ()):
        return False, True
    # Counted on the old way ("Part 2 name - 13", "- 60"): the number is TMDb's own, so the ordinary rules keep their say.
    counted_on = one is not None and part is None and one != num['episode'] and one in (exp.get('episode'), exp.get('absolute'))

    if kind == 'main' and NUMBERED.match(after) and num.get('last'):
        return season == num['season'] and part == num['part'] and covers, True
    if kind == 'main' and num.get('plain'):
        # Seasons counted on and seasons counted from 1 share the low numbers: "S02E63" of Hunter x Hunter is its 125th episode or its 63rd.
        if num.get('on') and season == num['season'] and season > 1 and one is not None and (one <= num['size'] + 10 if sxe else one != num['episode']):
            return False, True
        return None, False

    if kind == 'other' and counted_on:
        return None, False
    if kind in ('other', 'ambiguous'):
        return False, span is not None
    if kind == 'own':
        if (season is not None and season != (num['season'] or 1)) or (part is not None and part != num['part']):
            return False, span is not None
        if span is not None:
            return (None, False) if counted_on and not covers else (covers, True)
        return (True if pack else None), False
    if season is None and part is None:
        return None, False                                             # the plain title, numbered straight through: the ordinary rules
    if num['season'] is not None and (1 if season is None else season) == num['season'] and part == num['part']:
        if not num['by_season']:
            return None, False
        if span is None:
            return (True if pack else None), False
        if covers:
            return True, True
        if sxe:
            return None, False
    elif part is not None and num['part'] is not None and part != num['part']:
        return False, span is not None
    if span is None or sxe:
        return None, False
    # "Show S2 - 05" used to pass as a season 2 pack for any episode of season 2.
    if part is None and one is not None and season == exp.get('season') and one in (exp.get('episode'), exp.get('absolute')):
        return None, False
    if part is None and season == num['season'] and counted_on:        # "S2 - 29" for the season TMDb folded into its first
        return None, False
    return False, True


def _way_keys(exp, num):
    """Keep every reading of a title, including competing readings."""
    plain = [w for w in num['ways'] if not w['titles']]
    keys = {None: plain}
    titles = exp.get('titles') or []
    for title in titles:
        for key in source_match.title_keys(title):
            keys[key] = plain
    primary = source_match.title_keys(titles[0]) if titles else set()
    for way in num['ways']:
        for title in way['titles']:
            for key in source_match.title_keys(title):
                if key in primary:
                    continue
                if keys.get(key) is plain:
                    keys[key] = []
                keys.setdefault(key, []).append(way)
    return keys


def _way(name, exp, num, keys):
    """(pack start, wanted number, numbered), False for a mismatch or ambiguity, None for an unrecognised name."""
    parsed = _parse(name, exp, keys)
    if parsed is None:
        return None
    ways, season, part, span, sxe, pack, rest, _ = parsed
    plain = ways is keys[None]
    if plain and _elsewhere(season, span, num):
        return False
    if span is not None and re.search(r'(?:^| )(?:(?:s|season ?)\d{1,2}(?: ?e\d+)?|(?:part|cour|episode|ep|e) ?\d+|- ?\d+|\d{1,2}x\d+)(?= |$)', rest):
        return False
    if plain and season is None and part is None:
        if span is None:
            return None
        # A plain show title counts from the beginning of the show, never from the beginning of a cour.
        absolute = num['absolute']
        return (1, absolute, True) if absolute and span[0] <= absolute <= span[1] else False
    if span is None and not pack:
        return False
    answers = set()
    for way in ways:
        if (plain or season is not None) and season != way.get('season'):
            continue
        if (plain or part is not None) and part != way.get('part'):
            continue
        low, high = _span(way)
        if span is not None and (span[1] < low or span[0] > high):
            continue
        episode = num['tmdb_episode']
        if way['tmdb_season'] != num['tmdb_season'] or not way['first'] <= episode <= way['last']:
            return False
        within = low + episode - way['first']
        if span is not None and not span[0] <= within <= span[1]:
            return False
        answers.add((low, within, span is not None))
    return answers.pop() if len(answers) == 1 else False


def _pack_way(folders, exp, num, keys, pack=None):
    for folder in folders:
        found = _way(folder, exp, num, keys)
        if found is False or (found and pack and found[:2] != pack[:2]):
            return False
        if found:
            pack = found
    return pack


def _bare_file(name):
    base = os.path.splitext(name)[0].strip()
    m = re.match(r'(?i)^(?:(?:episode|ep|e)[ ._-]*)?(\d{1,4})(?:v\d)?$', base)
    return int(m.group(1)) if m else None


def judge(name, exp):
    """True / False / None for one release or file name (see _read)."""
    num = _current(exp)
    if not num:
        return None
    parts = [p for p in re.split(r'[/\\]', source_match._s(name)) if p.strip()]
    if 'ways' in num and parts:
        keys = _way_keys(exp, num)
        pack = _pack_way(parts[:-1], exp, num, keys)
        if pack is False:
            return False
        found = _way(parts[-1], exp, num, keys)
        if found is not None:
            return bool(found)
        if pack:
            number = _bare_file(parts[-1])
            return number == pack[1] if number is not None else False
        return None
    for text in ([parts[-1]] if len(parts) > 1 else []) + [name]:
        verdict = _read(text, exp, num)[0]
        if verdict is not None:
            return verdict
    return None


def _pick_ways(videos, exp, release, num, bare_number):
    keys = _way_keys(exp, num)
    pack = _way(release, exp, num, keys) if release else None
    if pack is False:
        return [], []
    named, groups = [], {}
    for item in videos:
        parts = [p for p in re.split(r'[/\\]', item[0]) if p]
        if not parts:
            continue
        context = _pack_way(parts[:-1], exp, num, keys, pack)
        if context is False:
            continue
        found = _way(parts[-1], exp, num, keys)
        if found and found[2]:
            named.append(item)
        elif found is None and context:
            number = _bare_file(parts[-1])
            if number is None and re.match(r'(?i)^(?:episode|ep|e)[ ._-]*\d', parts[-1]):
                number = bare_number(parts[-1])
            if number is not None:
                key = (tuple(parts[:-1]), context[0], context[1])
                groups.setdefault(key, []).append((number, item))
    if not named:
        for (_, start, wanted), entries in groups.items():
            if min(n for n, _ in entries) == start:
                named.extend(item for n, item in entries if n == wanted)
    # Do not leave a rejected file for AllDebrid's single-video or absolute-number fallback.
    return named, named


def names_episode(name, exp):
    """For a name that passed judge(): True when it names one or several episodes, False for a whole season or part, None when the table does not know it."""
    num = _current(exp)
    if not num:
        return None
    last = [p for p in re.split(r'[/\\\\]', source_match._s(name)) if p.strip()][-1:] or [name]
    if 'ways' in num:
        found = _way(last[0], exp, num, _way_keys(exp, num))
        return found[2] if found else None
    verdict, numbered = _read(last[0], exp, num)
    return numbered if verdict else None


def pick_files(videos, exp, release, bare_number):
    """For the files of a pack [(path, size, ...)]: (files that may still be picked, files that are this episode in the releases'
    numbering). `release` is the pack's name; `bare_number(path)` reads a file that names no season ("Show - 01")."""
    num = _current(exp)
    if not num:
        return videos, []
    if 'ways' in num:
        return _pick_ways(videos, exp, release, num, bare_number)
    pack = _read(release, exp, num)[0] if release else None
    if pack is False and num.get('plain'):
        return [], []                                                  # another season's pack: none of its files
    allowed, named, bare = [], [], []
    for item in videos:
        parts = [p for p in item[0].split('/') if p]
        verdict, numbered = _read(parts[-1], exp, num)
        folders = [_read(p, exp, num)[0] for p in parts[:-1]]
        if verdict is False or (verdict is None and False in folders):
            continue
        allowed.append(item)
        if verdict and numbered:
            named.append(item)
        elif verdict is None and (pack or True in folders) and not re.search(r'(?i)(?<![a-z0-9])(s\d{1,2}|season)(?![a-z])|\d{1,2}x\d{2}', parts[-1]):
            number = bare_number(item[0])
            if number is not None:
                bare.append((number, item))
    # A bare "- 05" counts only in a pack that visibly starts its numbering where this entry does.
    if not named and bare and min(n for n, _ in bare) == num['start']:
        named = [item for n, item in bare if n == num['episode']]
    return allowed, named


def _words(words):
    return ' '.join(re.sub(r'[^A-Za-z0-9\s.]+', ' ', words.replace('&', 'and')).split())


def search_queries(exp):
    """Extra name queries in table order, without duplicates or the ordinary TMDb query."""
    num = _current(exp)
    if not num:
        return []
    if 'ways' in num:
        keys = _way_keys(exp, num)
        title = (exp.get('titles') or [''])[0]
        queries = []
        for way in num['ways']:
            episode = num['tmdb_episode']
            if way['tmdb_season'] != num['tmdb_season'] or not way['first'] <= episode <= way['last']:
                continue
            within = way['start'] + episode - way['first']
            if way['titles']:
                words = '%s - %02d' % (way['titles'][0], within)
            elif title and way.get('season') and (way['season'], within) != (num['tmdb_season'], episode):
                if way.get('part'):
                    words = '%s S%d Part %d - %02d' % (title, way['season'], way['part'], within)
                else:
                    words = '%s S%02dE%02d' % (title, way['season'], within)
            else:
                continue
            query = _words(words)
            if query and query not in queries and _way(words, exp, num, keys):
                queries.append(query)
        if title and num['absolute'] and num['tmdb_season'] > 1:
            query = _words('%s %d' % (title, num['absolute']))
            if query not in queries:
                queries.append(query)
        return queries
    latin = [t for t in num['titles'] if re.match(u'^[\x20-\x7e\u00c0-\u024f\u2010-\u2026]+$', t)]
    if latin:
        words = '%s %02d' % (latin[0], num['episode'])
    elif num.get('plain'):
        return []
    elif num['by_season'] and exp.get('titles'):
        words = '%s S%d%s %02d' % (exp['titles'][0], num['season'], ' Part %d' % num['part'] if num['part'] else '', num['episode'])
    else:
        return []
    return [_words(words)]


ENOUGH = 3      # releases of the episode in a site's first answer: with this many it is not asked again


def more_queries(exp, names, limit):
    """What else a site that is searched by name is asked, for a show the releases number differently whose first answer (`names`) holds little of
    the episode: the releases' own names and numbers for it. [] for every other show."""
    if not _current(exp) or sum(1 for name in names if source_match.check(name, exp)[0]) >= ENOUGH:
        return []
    return search_queries(exp)[:limit]


def search_words(exp):
    """One more query for a site that is searched by name, or '' (the ordinary words are enough)."""
    queries = search_queries(exp)
    return queries[0] if queries else ''
