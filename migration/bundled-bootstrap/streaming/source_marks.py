"""What a file's own name says about its picture and sound (boards v1.7 custom-07 and custom-11): the words and logos on a row of the quality card and of All sources.

marks(name) -> {'dv', 'hdr', 'audio', 'disc'}: only what the name really says, '' for the rest. Nothing is asked, opened or guessed."""
import re

WORD = lambda inside: re.compile(r'(?i)(?<![a-z0-9])(?:%s)(?![a-z0-9])' % inside)
DV = WORD(r'dv|dovi|dolby[ ._-]?vision')
HDR10PLUS = re.compile(r'(?i)(?<![a-z0-9])hdr[ ._-]?10(?:\+|[ ._-]?p(?:lus)?(?![a-z0-9]))')
HDR10 = WORD(r'hdr[ ._-]?10')
HDR = WORD(r'hdr')
NUMBERS = r'[ ._-]?(?:\d(?:[ ._]\d)?)?'      # DDP5.1, DD+ 7.1, AC3.2.0
# The best sound a name says stands for it: a file with Atmos says Dolby Digital Plus or TrueHD as well.
AUDIO = (('atmos', WORD(r'(?:dd[p+][ ._]?\d?[ ._]?\d?[ ._-]?|truehd[ ._-]?)?atmos|ddpa' + NUMBERS)),
         ('dtsx', WORD(r'dts[ ._:-]?x(?!26[45])')),
         ('truehd', WORD(r'true[ ._-]?hd' + NUMBERS)),
         ('dtshd', WORD(r'dts[ ._-]?hd[ ._-]?ma' + NUMBERS)),
         ('ddp', re.compile(r'(?i)(?<![a-z0-9])(?:dd\+|(?:ddp|e[ ._-]?ac[ ._-]?3|dolby[ ._-]?digital[ ._-]?plus)%s(?![a-z]))' % NUMBERS)),
         ('dts', WORD(r'dts(?:[ ._-]?(?:hd|es|hra))?' + NUMBERS)),
         ('dd', WORD(r'(?:dd|ac[ ._-]?3|dolby[ ._-]?digital)' + NUMBERS)))
DISC = WORD(r'blu[ ._-]?ray|bd[ ._-]?remux|bdrip|brrip|bd25|bd50|bd66|bd100')
VIDEO = {'dv': 'DOLBY VISION', 'hdr10p': 'HDR10+', 'hdr10': 'HDR10', 'hdr': 'HDR'}      # names of techniques, the same in every language


def marks(name):
    name = str(name or '')
    hdr = 'hdr10p' if HDR10PLUS.search(name) else 'hdr10' if HDR10.search(name) else 'hdr' if HDR.search(name) else ''
    return {'dv': 'dv' if DV.search(name) else '', 'hdr': hdr, 'audio': next((key for key, said in AUDIO if said.search(name)), ''), 'disc': 'bluray' if DISC.search(name) else ''}


def name_of(item):
    """The name of the file that plays, when the torrent holds several; else the torrent's."""
    item = item or {}
    return '%s %s' % (item.get('name') or '', item.get('file_name') or '')


def props(item):
    """The marks as the pages read them: 'mk' says which pair of words stands there, 'mi' which picture with the logos follows ('' for none)."""
    found = marks(name_of(item))
    return {'mk': '-'.join(x for x in (found['dv'], found['hdr']) if x), 'mi': '-'.join(x for x in (found['audio'], found['disc']) if x)}


WORDS = ('dv', 'hdr', 'hdr10', 'hdr10p', 'dv-hdr', 'dv-hdr10', 'dv-hdr10p')      # every 'mk' there can be (no plus in a name: in a condition Kodi reads it as AND)
LOGOS = tuple(key for key, _ in AUDIO)      # every logo beside 'bluray'


def spoken(mk):
    """('DOLBY VISION', 'HDR10') for 'dv-hdr10'."""
    return [VIDEO[key] for key in mk.split('-') if key]


THIN = '\u200a'      # between the letters, as the board spaces them


def spaced(word):
    return THIN.join(word).replace(THIN + ' ' + THIN, '  ')


def written(mk):
    """The words of 'mk' as one text, the board's space between two of them: the card shows a row's words in one label."""
    return ('\u00a0' * 6).join(spaced(word) for word in spoken(mk))


# Where a note stands after the marks: a list's rows cannot put one thing behind another, so the note begins with as many spaces as the marks are wide. Widths: playpage.WIDTHS and the logos' own.
WIDE = {'dv': 238, 'hdr': 96, 'hdr10': 132, 'hdr10p': 150, 'atmos': 50, 'dtsx': 50, 'truehd': 50, 'dtshd': 50, 'ddp': 50, 'dts': 50, 'dd': 50, 'bluray': 68}
SPACE, APART = 6.75, 44


def after(mk, mi, note):
    """`note` with the room of the marks in front of it ('' stays '')."""
    wide = sum(WIDE[key] for key in mk.split('-') if key) + sum(WIDE[key] + 38 for key in mi.split('-') if key)
    return '\u00a0' * int(round((wide - (38 if mi else 0) + (APART if mi else 6 if mk else 0)) / SPACE)) + note if note else ''
