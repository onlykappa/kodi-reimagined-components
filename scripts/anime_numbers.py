"""Fill migration/bundled-bootstrap/streaming/anime_map.json from TMDb (run by us on a PC, never in the app; docs/ANIME-NUMBERING.md).

TMDb keeps some shows as one season that the releases cut into several. Rows are written for such a show only when TMDb proves the cut twice: an
episode group that sorts the show into seasons starts each of them where the episodes' dates show a break. Rows checked by hand stay as they are.
What cannot be proven gets no row, and anime_sure.py says whether the show can be listed without one.

    python scripts/anime_numbers.py --key-file <TMDb Helper's tmdb.py> --cache <folder> [--write]      about 3 s for 100 shows that are in the folder already
"""
import argparse
import concurrent.futures
import hashlib
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / 'scripts'))
import shared_files  # noqa: E402
sys.path.insert(0, str(shared_files.LIB))
import anime_lists  # noqa: E402
import anime_sure as sure  # noqa: E402
import source_match  # noqa: E402

MAP = shared_files.find('anime_map.json')
KNOWN = shared_files.find('anime_known.json')          # the answer for each of them, so the page need not ask again (anime_lists.py)
MATCH = shared_files.find('anime_match.py')
HAND = ('30984', '209867', '240411', '203737', '127532', '120089', '100565', '94664', '82684', '86031', '1429', '60863', '88046', '45782',   # checked by hand, two pages each
        '12971', '30669', '27845', '27660', '62883', '46261', '38251', '38464', '76757', '46437', '36046', '34158', '35610',     # by hand from TMDb's episode names, confirmed with
        # the public list of the AniBridge project (github.com/anibridge/anibridge-mappings, v3, MIT licence), which no row comes from alone and which is not shipped
        '85937', '45790', '114868', '46195')                                                # by hand from TMDb's own names for each season (docs/ANIME-NUMBERING.md)
SEASON_WORD = re.compile(r'(?i)\bseasons?\b')
OTHER_WORD = re.compile(r'(?i)\b(?:cours?|parts?|split|arcs?|sagas?|story|ova|blu|dvd)\b')
GENERIC = re.compile(r'(?i)^(?:season|part|cour|s) ?\d+\b[\s:.\-–—]*')


class Tmdb(object):
    def __init__(self, key, cache):
        self.key, self.cache, self.asked = key, Path(cache), 0
        self.cache.mkdir(parents=True, exist_ok=True)

    def get(self, path, **query):
        name = re.sub(r'[^A-Za-z0-9]+', '_', path + '_' + urllib.parse.urlencode(sorted(query.items())))[:150] + '.json'
        kept = self.cache / name
        if kept.is_file():
            return json.loads(kept.read_text(encoding='utf-8'))
        address = 'https://api.themoviedb.org/3' + path + '?' + urllib.parse.urlencode(dict(query, api_key=self.key))
        for turn in range(3):
            try:
                self.asked += 1
                with urllib.request.urlopen(urllib.request.Request(address, headers={'User-Agent': 'KodiReimagined'}), timeout=12) as answer:
                    data = json.load(answer)
                break
            except OSError:
                time.sleep(1 + turn)
        else:
            return {}
        kept.write_text(json.dumps(data), encoding='utf-8')
        return data


def wanted(tmdb, pool, today):
    """The shows the page can list, and the well-known ones: {id: name}."""
    base = {'with_genres': '16', 'with_original_language': 'ja', 'include_adult': 'false', 'language': 'en-US', 'sort_by': 'popularity.desc', 'without_genres': '10762'}
    year = today.year
    asks = [dict(base, **{'vote_count.gte': 200, 'page': n}) for n in range(1, 19)]
    asks += [dict(base, **{'air_date.gte': '%d-10-01' % (year - 1), 'air_date.lte': '%d-12-31' % (year - 1), 'page': n}) for n in range(1, 7)]
    asks += [dict(base, **{'air_date.gte': '%d-01-01' % year, 'air_date.lte': '%d-03-31' % year, 'page': n}) for n in range(1, 6)]
    asks += [dict(base, **{'with_genres': '16,%d' % genre, 'vote_count.gte': 20, 'page': n}) for genre, _ in anime_lists.KINDS for n in (1, 2, 3)]
    found = {}
    for answer in pool.map(lambda ask: tmdb.get('/discover/tv', **ask), asks):
        for row in answer.get('results') or ():
            found.setdefault(str(row['id']), row['name'])
    return found


def facts(tmdb, ident):
    details = tmdb.get('/tv/%s' % ident, append_to_response='alternative_titles,episode_groups', language='en-US')
    seasons = {}
    for number, _ in sure.regular(details):
        episodes = tmdb.get('/tv/%s/season/%s' % (ident, number), language='en-US').get('episodes') or []
        seasons[number] = [(e['episode_number'], e.get('air_date')) for e in episodes]
    return details, seasons


def season_groups(tmdb, details):
    """[[(first episode as (season, number), name)]] of every group that sorts the episodes into seasons, in order."""
    out = []
    for group in (details.get('episode_groups') or {}).get('results') or ():
        if OTHER_WORD.search(group.get('name') or ''):
            continue
        rows = []
        for part in tmdb.get('/tv/episode_group/%s' % group['id'], language='en-US').get('groups') or ():
            inside = sorted((e['season_number'], e['episode_number']) for e in part.get('episodes') or () if e['season_number'])
            if inside:
                rows.append((inside[0], inside[-1], str(part.get('name') or '').strip(), len(inside)))
        rows.sort()
        named = sum(1 for row in rows if re.match(r'(?i)^season ?\d', row[2]))
        if len(rows) > 1 and (SEASON_WORD.search(group.get('name') or '') or named > 1) and not any(OTHER_WORD.search(row[2]) and GENERIC.match(row[2]) for row in rows):
            if all(a[1] < b[0] for a, b in zip(rows, rows[1:])):
                out.append(rows)
    return out


def rows_for(tmdb, details, seasons):
    """Rows for a show whose TMDb season holds several of the releases' seasons, or None: one row for each group of the best list that
    cuts at breaks only, keeps TMDb's own cuts and has at least one more."""
    listed = sure.regular(details)
    cut = dict((number, sure.pieces(seasons[number])) for number, _ in listed)
    starts = set((number, piece[0]) for number, found in cut.items() for piece in found)
    heads = set((number, cut[number][0][0]) for number, _ in listed)
    best = None
    for group in season_groups(tmdb, details):
        firsts = set(row[0] for row in group)
        # A list that cuts where no break is, or joins TMDb's seasons, proves nothing.
        if firsts <= starts and heads < firsts and (best is None or len(firsts) > len(best)):
            best = group
    if not best:
        return None
    rows = []
    for n, (first, _, label, _) in enumerate(best):
        after = best[n + 1][0] if n + 1 < len(best) else None
        last = after[1] - 1 if after and after[0] == first[0] else dict(listed)[first[0]]
        new = [piece for piece in sure.long_breaks(cut[first[0]]) if first[1] < piece <= last]
        late = min(new) if new and not after else None                  # a season announced since that list was made
        last = late - 1 if late else last
        label = GENERIC.sub('', label).strip()
        row = {'tmdb_season': first[0], 'first': first[1], 'last': last, 'start': 1, 'season': n + 1, 'part': None, 'titles': []}
        if len(label) > 3 and n and not re.search(r'\b(?:19|20)\d\d\b', label):
            plain = source_match.normalize(details['name'])
            row['titles'].append(label if plain in source_match.normalize(label) else '%s %s' % (details['name'], label))
        rows.append(row)
    if details.get('status') not in ('Ended', 'Canceled') and not late:
        rows[-1]['open'] = True                                         # still going: TMDb adds the next episodes of this piece later
    return rows


def main(argv=None):
    import datetime
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--key-file', type=Path, required=True)
    parser.add_argument('--cache', type=Path, required=True)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args(argv)
    key = re.search(r"API_KEY\s*=\s*['\"]([0-9a-f]{20,})", args.key_file.read_text(encoding='utf-8')).group(1)
    tmdb = Tmdb(key, args.cache)
    data = json.loads(MAP.read_text(encoding='utf-8'))
    table = dict((ident, rows) for ident, rows in data['shows'].items() if ident in HAND)
    report, known, now = {}, {}, int(time.time())
    with concurrent.futures.ThreadPoolExecutor(8) as pool:
        shows = wanted(tmdb, pool, datetime.date.today())
        for ident in HAND:
            shows.setdefault(ident, '')
        for ident, (details, seasons) in zip(shows, pool.map(lambda i: facts(tmdb, i), list(shows))):
            counts = dict(sure.regular(details))
            on = source_match.runs_on(details, counts)
            word, why = sure.verdict(details, seasons, table.get(ident), on)
            if ident not in HAND and ident not in sure.TWO_ORDERS and (word == 'one' or why.endswith('has a long break') or (word == 'seasons' and any(len(sure.pieces(s)) > 1 for s in seasons.values()))):
                rows = rows_for(tmdb, details, seasons)
                if rows:
                    word, why = sure.verdict(details, seasons, rows, on)
                    if word == 'table':
                        table[ident] = rows
            report[ident] = (word, why, details.get('name') or shows[ident], sum(counts.values()))
            if counts:
                known[ident] = dict({'w': word, 's': [size for _, size in sure.regular(details)], 't': now}, **({'r': 1} if ident in table else {}))
    data['shows'] = table
    text = json.dumps(data, ensure_ascii=False, separators=(',', ':')).replace('"shows":{', '"shows":{\n').replace(']}],"', ']}],\n"').replace('}],"', '}],\n"') + '\n'
    print('asked TMDb %d times; %d shows; table %d shows, %d bytes' % (tmdb.asked, len(shows), len(table), len(text.encode('utf-8'))))
    for word in ('one', 'seasons', 'on', 'table', 'off'):
        print('%-8s %d' % (word, sum(1 for row in report.values() if row[0] == word)))
    (args.cache / 'report.json').write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding='utf-8')
    (args.cache / 'table.json').write_text(text, encoding='utf-8')
    if args.write:
        MAP.write_bytes(text.encode('utf-8'))
        KNOWN.write_bytes((json.dumps({'format': 1, 'known': known}, separators=(',', ':')).replace('},"', '},\n"') + '\n').encode('utf-8'))
        digest = hashlib.sha256(text.encode('utf-8')).hexdigest()
        code = MATCH.read_bytes()
        MATCH.write_bytes(re.sub(rb"DATA_SHA256 = '[0-9a-f]{64}'", b"DATA_SHA256 = '%s'" % digest.encode('ascii'), code))
        print('written', digest)


if __name__ == '__main__':
    main()
