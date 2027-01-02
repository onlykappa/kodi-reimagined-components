"""How each of the person's rows is made (names and files: row_lists.py; who watched what: row_history.py). Every maker gives (titles, source), raises when a service did not answer, and
leaves it to row_worker.py to keep the old titles then. Reading only: nothing is written at Trakt or Simkl. No Kodi in here. Python 3.8.

Recommended For You
  Trakt     Trakt's own list (/recommendations, asked by TMDb Helper, which holds the sign-in), in Trakt's order.
  Simkl     Made here: for the 8 titles that count most (watched lately,
            rated well) what their viewers recommend at Simkl, and TMDb's list for the same title. A tip named for several of them, or high in a list, comes first.
  both      the two lists in turn, the service in use first; what both name stands at the top.
  neither   made the same way from what was played in this app, with TMDb alone. Nothing played yet: no row (the approved board).
  Left out everywhere: watched, begun, stopped or removed titles, what is not out yet, and tips few people rated or rated under 6."""
import datetime
import math

import row_history
import row_lists
import row_tmdb

WEIGHT = {'simkl': 1.3, 'tmdb': 1.0}      # people who watched it name it; TMDb's list is made by likeness
DEPTH = 3.0          # the first places of a list count most, the tenth still a fifth of the first
SAME = 0.8           # each further tip that comes from the same title counts less, so one film does not fill the row
MOST = 9             # less than half of a row
FEW = 4              # fewer titles to go by than this: TMDb's second twenty for each as well
LOOKED = 70          # candidates whose own page is read, so SPARE are left after the last look
OUT_DAYS = 30        # = anticipated.OUT_DAYS: how long an episode is new
TRAKT_PAGES = 3      # of 20 titles: what the row above shows leaves enough for a Trakt row below it
ADULT = ('erotica', 'hentai')


class Nothing(LookupError):
    """The service answered, with no titles."""


def _order(votes):
    """votes: {tip: [(points, seed)]} -> [(tip, seed)], the best first; see SAME. Of every 20 at most MOST come from one title, as long as another one has tips left."""
    left = {tip: (sum(p for p, _ in rows), max(rows)[1]) for tip, rows in votes.items()}
    used, out = {}, []
    while left:
        row = [seed for _, seed in out[len(out) - len(out) % row_lists.KEEP:]]
        free = [k for k in left if row.count(left[k][1]) < MOST] or left
        tip = max(free, key=lambda k: (left[k][0] * SAME ** used.get(left[k][1], 0), k))
        out.append((tip, left.pop(tip)[1]))
        used[out[-1][1]] = used.get(out[-1][1], 0) + 1
    return out


def _liked(item):
    """0.3 to 1.5: how well a title is rated, and by how many. Without it a film rated 6.3 that stands in two lists came before Blade Runner (looked at 2027-01-01 with made-up history)."""
    info = item['info']
    many = min(1.0, math.log10(max(10, int(info.get('votes') or 0))) / 4)      # 10,000 people or more count in full
    return min(1.5, max(0.5, 1 + (float(info.get('rating') or 0) - 7) * 0.5)) * (0.4 + 0.6 * many)


def from_history(kind, history, client, related=None, now=0, keep=row_lists.SPARE, today=None):
    """related(kind, Simkl's number) -> Simkl's answer for a title, or None to do without it."""
    seeds = history.seeds(kind, now)
    if not seeds:
        return []
    votes = {}

    def vote(number, points, seed):
        if (kind, str(number)) not in history.out:
            votes.setdefault(str(number), []).append((points, seed))
    pages = (1, 2) if len(seeds) < FEW else (1,)
    asked = [(seed, weight, page) for seed, weight in seeds for page in pages]
    answers = client.many([('/%s/%s/recommendations' % (kind, seed), {'page': page}) for seed, _, page in asked])
    for (seed, weight, page), answer in zip(asked, answers):
        for place, tip in enumerate([t for t in (answer or {}).get('results') or [] if row_tmdb.good(t) and row_tmdb.is_out(t, today)], 20 * (page - 1)):
            vote(tip['id'], weight * WEIGHT['tmdb'] / (DEPTH + place), seed)
    if related:
        for seed, weight in seeds:
            number = history.simkl.get((kind, seed))
            try:
                answer = related(kind, number) if number else None
            except Exception:      # noqa: BLE001 - TMDb's half is there
                break
            for place, tip in enumerate((answer or {}).get('users_recommendations') or []):
                known = str((tip.get('ids') or {}).get('tmdb') or '')
                if known.isdigit() and (tip.get('type') == 'movie') == (kind == 'movie'):
                    vote(known, weight * WEIGHT['simkl'] / (DEPTH + place), seed)
    titles = client.titles([(kind, tip) for tip, _ in _order(votes)[:LOOKED]])
    worth = {tip: item for (_, tip), item in titles.items() if _worth(item, today)}
    out = []
    for tip, seed in _order({tip: [(points * _liked(item), seed) for points, seed in votes[tip]] for tip, item in worth.items()}):
        item = worth[tip]
        if history.names.get((kind, seed)):
            item['props']['because'] = history.names[(kind, seed)]      # "Because you watched ...", for a page that wants to say so
        out.append(item)
    return out[:keep]


def _worth(item, today=None):
    info = item['info']
    return row_tmdb.good({'vote_count': info.get('votes'), 'vote_average': info.get('rating')}) and row_tmdb.is_out({'release_date': info.get('premiered')}, today)


def without(items, out):
    return [i for i in items if row_lists.key_of(i) and row_lists.key_of(i) not in out and not row_history.was_watched(i)]


def mixed(first, second):
    """Two people's lists for one person: what both name first, then one of each in turn."""
    other = {row_lists.key_of(i) for i in second}
    both = [i for i in first if row_lists.key_of(i) in other]
    taken = row_lists.Taken()
    return taken.take(both + row_lists.in_turn(first, second), row_lists.SPARE)


def recommended(kind, history, client, use='', trakt=None, simkl=False, related=None, now=0, today=None, kept=False):
    """trakt: a function giving Trakt's list, or None when it is not signed in. use: the service the person has on. kept: there is a good row from before. Then a Trakt that does not answer is an
    error and that row stays; without one the row is made from what is left."""
    lists, error = {}, None
    if trakt:
        try:
            lists['trakt'] = without(trakt(), history.out)
            if not lists['trakt']:
                del lists['trakt']
                raise Nothing('Trakt gave no titles')      # also how TMDb Helper answers an ended sign-in
        except Exception as problem:      # noqa: BLE001
            if kept:
                raise
            error = problem
    if simkl or len(lists.get('trakt') or []) < row_lists.KEEP:      # a new person at Trakt: a short list is filled up
        try:
            made = from_history(kind, history, client, related if simkl else None, now, today=today)
            if made:
                lists['simkl' if simkl else 'history'] = made
        except Exception as problem:      # noqa: BLE001
            error = error or problem
    if not lists:
        if error and not isinstance(error, Nothing):
            raise error
        return [], 'trakt' if trakt else 'simkl' if simkl else 'history'
    if len(lists) == 1:
        source, items = list(lists.items())[0]
        return items[:row_lists.SPARE], source
    if 'history' in lists:
        return row_lists.Taken().take(lists['trakt'] + lists['history'], row_lists.SPARE), 'trakt'
    first, second = ('simkl', 'trakt') if use == 'simkl' else ('trakt', 'simkl')
    return mixed(lists[first], lists[second]), '%s+%s' % (first, second)


def trending(kind, client, today=None):
    """TMDb's week, the same for everybody: two lists of 20, then each title's own page."""
    answers = client.many([('/trending/%s/week' % kind, {'page': page}) for page in (1, 2)])
    if not answers[0]:
        raise LookupError('no trending list')
    rows = [t for answer in answers for t in (answer or {}).get('results') or [] if row_tmdb.is_out(t, today) and not t.get('adult')]
    titles = client.titles([(kind, str(t['id'])) for t in rows])
    return [titles[(kind, str(t['id']))] for t in rows if (kind, str(t['id'])) in titles], 'tmdb'


def followed(shows):
    """The shows with a switch of the bell on (episode_watch.option's rule)."""
    return [str(number) for number, show in shows.items() if show.get('alert', False) or show.get('auto', True)]


def next_new(out, last):
    """Of a show's episodes that are out, newest first: the one to watch now and how many more wait; None when the person is up to date."""
    fresh = [e for e in out if not last or (e['season'], e['episode']) > tuple(last)]
    if not fresh:
        return None
    return (min(fresh, key=lambda e: (e['season'], e['episode'])) if last else fresh[0]), len(fresh) - 1


def new_episodes(shows, history, client, watched=None, today=None):
    """What came out in the last 30 days of the shows with the bell on, newest first. watched(show, season) -> {episode} seen at Trakt, asked only for a show that has something new."""
    import anticipated
    today = today or datetime.date.today()
    numbers, rows = followed(shows), []
    for number, details in zip(numbers, client.many([('/tv/%s' % number, {}) for number in numbers])):
        out = anticipated.released(details, lambda n, number=number: client.ask('/tv/%s/season/%s' % (number, n)), today, OUT_DAYS, 30)
        if out and watched:
            try:
                seen = watched(number, out[0]['season'])
            except Exception:      # noqa: BLE001 - rather an episode too many than none
                seen = ()
            if seen:
                history.at_episode(number, out[0]['season'], max(seen))
        found = next_new(out, history.last.get(number))
        if found:
            rows.append((number, found))
    titles = client.titles([('tv', number) for number, _ in rows])
    items = [row_tmdb.episode_item(titles[('tv', number)], number, episode, more) for number, (episode, more) in rows if ('tv', number) in titles]
    return sorted(items, key=lambda i: i['info']['premiered'], reverse=True), 'bell'


def simkl_plan(kind, titles, client):
    """Plan to Watch, what was put there last first."""
    rows = sorted(((row.get('added') or 0, slot.split(':')[1]) for slot, row in titles.items() if row['status'] == 'plantowatch' and slot.startswith(kind + ':')), reverse=True)[:row_lists.SPARE]
    found = client.titles([(kind, number) for _, number in rows])
    return [found[(kind, number)] for _, number in rows if (kind, number) in found], 'simkl'


def simkl_trending(kind, ask, client, today=None):
    """Simkl's public week file. Its rule: the row's name must say Simkl ("Trending on Simkl")."""
    rows = (ask() or {}).get('movies' if kind == 'movie' else 'tv') or []
    numbers = [str((r.get('ids') or {}).get('tmdb') or '') for r in rows if not any(str(g).lower() in ADULT for g in r.get('genres') or [])]
    numbers = [n for n in numbers if n.isdigit()][:LOOKED]
    found = client.titles([(kind, n) for n in numbers])
    return [found[(kind, n)] for n in numbers if (kind, n) in found and row_tmdb.is_out({'release_date': found[(kind, n)]['info'].get('premiered')}, today)][:row_lists.SPARE], 'simkl'


def anime_trending(ask, client, today=None):
    """The anime of the same week file, for the anime page; the name of this row must say Simkl too. The seasons of a show are one card. Films are left out: Simkl gives an anime film its show's
    number at TMDb now and then."""
    rows = [r for r in (ask() or {}).get('anime') or [] if r.get('anime_type') != 'movie' and not any(str(g).lower() in ADULT for g in r.get('genres') or [])]
    numbers = list(dict.fromkeys(n for n in (str((r.get('ids') or {}).get('tmdb') or '') for r in rows) if n.isdigit()))[:LOOKED]
    found = client.titles([('tv', n) for n in numbers])
    return [found[('tv', n)] for n in numbers if ('tv', n) in found and row_tmdb.is_out({'release_date': found[('tv', n)]['info'].get('premiered')}, today)][:row_lists.SPARE], 'simkl'
