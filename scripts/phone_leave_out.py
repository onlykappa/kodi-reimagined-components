"""1.6, smaller: what stays out of the phone app (Sir, 2026-12-28). The list and the work are Windows' own (windows_leave_out.py): one list for every device.

build_customized_ipa.prepare() calls run() on the skin as the phone would get it, and check() on the finished add-ons. An update does not replace the skin a phone already has
(base/bootstrap.stage_skins keeps it), so the package also carries a note of what was taken out of it, and addons/left_out.py does the same there once."""
import hashlib
import json
from pathlib import Path

import windows_leave_out as shared

NOTE = 'left_out.txt'      # in the app's own folder; not .json: shared.asked() reads those, and it holds the names
ADDONS = shared.WHOLE + tuple(shared.HELPERS)


def _skin(skin):
    return {p.relative_to(skin).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(skin.rglob('*')) if p.is_file()}


def run(addons):
    """Takes the parts out; -> the note for the phone: the add-ons that are gone, the skin's pages that are gone, and the ones that changed with what they were before."""
    addons = Path(addons)
    skin = addons / shared.SKIN
    missing = [n for n in shared.FILES + tuple('%s/resources/%s' % (shared.FONT, n) for n in shared.CJK) if not (addons / n).is_file()]
    if missing:
        raise ValueError('The font add-on changed, look at windows_leave_out.py again: ' + ', '.join(missing))
    before = _skin(skin)
    for name in shared.FILES:
        (addons / name).unlink()
    shared.no_weather(addons)
    shared.no_splash(addons)      # after the weather pages, which draw its lightning
    shared.no_helpers(addons)
    after = _skin(skin)
    if set(after) - set(before):
        raise ValueError('A new skin file: left_out.py on the phone does not know it: ' + ', '.join(sorted(set(after) - set(before))[:5]))
    return {'addons': sorted(ADDONS), 'gone': sorted(set(before) - set(after)), 'changed': {n: before[n] for n in sorted(after) if after[n] != before[n]}}


def write(note, bootstrap):
    (Path(bootstrap) / NOTE).write_text(json.dumps(note, indent=1, sort_keys=True) + '\n', encoding='utf-8')


def check(addons):
    """On the finished add-ons: nothing of it came back with a later part, and nothing asks for it."""
    addons = Path(addons)
    back = [n for n in ADDONS + shared.FILES if (addons / n).exists()]
    if back:
        raise ValueError('Left out of the phone app but in it again: ' + ', '.join(back))
    shared.check(addons)
