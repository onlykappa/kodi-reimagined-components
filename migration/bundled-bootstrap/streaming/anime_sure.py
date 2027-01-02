# -*- coding: utf-8 -*-
"""Is an anime's numbering sure enough for the anime page? (Kodi Reimagined 1.7)

TMDb and the releases count the same show in different ways, and a wrong guess plays the wrong episode. So the page lists a show only when what
TMDb itself says leaves one reading:

    one       one season: a number without a season is that episode, and a name for a later season says so and is refused (anime_match.py)
    seasons   several seasons, each after a real break: everybody cuts there
    on        TMDb numbers the later seasons on from the last (One Piece): the number is the straight-through number
    table     TMDb keeps several of the releases' seasons in one: anime_map.json says which episode starts which season
    off       anything else, with the reason. Never listed.

A break inside a season is harmless in the last one (what starts again there carries another season's or part's name, and those are refused). In an
earlier one a long break may be a season of its own, and then every later "S03" means something else: that is "off" unless the table knows it.

The facts are TMDb's own: the episodes' dates and the last episode shown. No network and no Kodi here; anime_lists.py asks, scripts/anime_numbers.py
writes the table. Compatible with Python 3.8."""
import datetime

BREAK = 42          # days without an episode that make a break (a show resting over New Year stays under it)
HALF = 130          # days: a second half comes after one season of the year (91 to 123 days). A new season takes longer.

TWO_ORDERS = {'42511': 'releases come in two orders, as shown and as the story goes',       # Haruhi Suzumiya: "- 05" is another episode in each
              '34163': 'TMDb counts half episodes',                                         # Urusei Yatsura: 218 there, 195 for the releases
              '9537': 'TMDb counts parts of episodes',                                      # Atashin'chi: 663 there, 330 for the releases
              '45950': 'season 4 begins with an episode 0',                                 # High School DxD: "Hero - 01" is TMDb's second
              '11279': 'season 1 has two episodes less than the releases',                  # GANTZ
              '106301': 'another show has the same name and the same seasons',              # Cardfight!! Vanguard
              '205493': 'the releases count a season between the first and the second'}     # The Prince of Tennis II


def day(value):
    try:
        return datetime.date(*[int(part) for part in str(value or '').split('-')])
    except (TypeError, ValueError):
        return None


def regular(details):
    """[(season number, episodes)] without the specials and the seasons that have no episode yet."""
    rows = []
    for row in (details or {}).get('seasons') or ():
        number, count = row.get('season_number'), row.get('episode_count')
        if isinstance(number, int) and number > 0 and isinstance(count, int) and count > 0:
            rows.append((number, count))
    return sorted(rows)


def pieces(episodes):
    """[[first number, last number, first day, last day]]: a season cut at every break."""
    out, before = [], None
    for number, shown in episodes:
        when = day(shown)
        if not out or (when and before and (when - before).days > BREAK):
            out.append([number, number, when, when])
        out[-1][1] = number
        if when:
            out[-1][2] = out[-1][2] or when
            out[-1][3] = when
            before = when
    return out


def gap(first, second):
    """Days between the end of one piece and the start of the next; None when a date is missing."""
    return (second[2] - first[3]).days if first[3] and second[2] else None


def long_breaks(found):
    """The first episode of every piece that starts after more than HALF days (or whose days are not known)."""
    return [second[0] for first, second in zip(found, found[1:]) if (gap(first, second) or HALF + 1) > HALF]


def covered(rows, number, found, shown=None):
    """The table's rows hold every episode of this season once and start where every long break ends. `shown`: the last episode there is yet."""
    mine = [row for row in rows or () if row.get('tmdb_season') == number]
    found = [piece for n, piece in enumerate(found) if not n or not shown or piece[0] <= shown]     # a later season announced in this one
    last = found[-1][1]
    for episode in range(found[0][0], last + 1):
        if len([1 for row in mine if row['first'] <= episode and (row.get('open') or episode <= row['last'])]) != 1:
            return False
    starts = set(row['first'] for row in mine)
    for row in mine:
        starts.update(way['first'] for way in row.get('ways') or ())
    whole = [row for row in mine if row.get('whole')]
    return all(first in starts or any(row['first'] <= first <= row['last'] for row in whole) for first in long_breaks(found))


def verdict(details, seasons, rows=None, on=None):
    """(word, reason). `seasons` is {season number: [(episode number, 'YYYY-MM-DD' or None)]}, `rows` the show's rows in the table, `on` source_match.runs_on."""
    listed = regular(details)
    if str(details.get('id')) in TWO_ORDERS:
        return 'off', TWO_ORDERS[str(details['id'])]
    if not listed:
        return 'off', 'no episodes'
    if [number for number, _ in listed] != list(range(1, len(listed) + 1)):
        return 'off', 'a season is missing'
    cut, count = {}, 0
    for number, size in listed:
        episodes = seasons.get(number) or []
        numbers = [n for n, _ in episodes]
        start = count + 1 if on and number > 1 else 1
        if len(episodes) != size or numbers != list(range(start, start + size)):
            return 'off', 'season %d has numbers missing' % number
        cut[number] = pieces(episodes)
        count += size
    if on:
        return 'on', ''
    if rows:
        seen = details.get('last_episode_to_air') or {}
        if all(covered(rows, number, cut[number], seen.get('episode_number') if seen.get('season_number') == number else None) for number, _ in listed):
            return 'table', ''
        return 'off', 'the table does not fit TMDb any more'
    for number, _ in listed[1:]:
        between = gap(cut[number - 1][-1], cut[number][0])
        if between is None:
            if cut[number][0][2] is None:
                continue                                                # announced, no date yet: nothing of it can be opened
            return 'off', 'season %d has no dates' % (number - 1)
        if between <= BREAK:
            return 'off', 'season %d starts without a break' % number
    for number, _ in listed[:-1]:
        if long_breaks(cut[number]):
            return 'off', 'season %d has a long break' % number
    return ('seasons' if len(listed) > 1 else 'one'), ''
