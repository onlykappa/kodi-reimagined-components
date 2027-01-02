"""1.6, smaller: an update also clears, on a phone that has the app already, what the package no longer brings (Sir, 2026-12-28).

The package's own add-ons are new after every update. The skin is not: the phone keeps its writable copy, so pages that are gone from the package would stay there and draw pictures that no
longer exist. left_out.txt (scripts/phone_leave_out.py writes it while the app is packed; Windows has none, its installer does this) says which pages went and which changed. They are brought
in line once per list. Settings, sign-ins, saved rows and a person's own add-ons are not touched."""
import hashlib
import json
import os
from pathlib import Path

import file_lock

NOTE = 'left_out.txt'
SKIN = 'skin.arctic.fuse.3'
MARKER = 'left_out.done'


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _inside(root, name):
    """The file of that name under root, never anything outside it and never through a link."""
    parts = name.split('/')
    if not name or os.path.isabs(name) or '\\' in name or any(p in ('', '.', '..') for p in parts):
        raise ValueError('Unsafe name in the note')
    path = root
    for part in parts:
        path = path / part
        if path.is_symlink():
            raise ValueError('Link refused')
    return path


def note(root):
    """(the package's note, its digest) or (None, '')."""
    try:
        data = (Path(root) / NOTE).read_bytes()
    except OSError:
        return None, ''
    return json.loads(data.decode('utf-8')), _sha(data)


def skin(told, packed, own, backup):
    """Brings the phone's own copy of the skin in line with the packaged one, only in the files the note names. -> how many files changed."""
    count = 0
    for name in told['gone']:
        sides = [name] + (['portrait/' + name[len('1080i/'):]] if name.startswith('1080i/') else [])      # the phone's own page was made from it
        for side in sides:
            path = _inside(own, side)
            if path.is_file():
                path.unlink()
                count += 1
    for name, before in told['changed'].items():
        path, new = _inside(own, name), (packed / name).read_bytes()
        old = path.read_bytes() if path.is_file() else None
        if old == new:
            continue
        if old is not None and _sha(old) != before:      # not as the last package had it: kept beside the app's other copies
            kept = backup / name
            kept.parent.mkdir(parents=True, exist_ok=True)
            if not kept.exists():
                kept.write_bytes(old)
        path.parent.mkdir(parents=True, exist_ok=True)
        temp = path.with_name(path.name + '.left-out-tmp')
        temp.write_bytes(new)
        file_lock.replace(temp, path)
        count += 1
    return count


def run(root, home, profile, rpc, log):
    """root: the app's own folder in the package. Before the pages are looked at (navigation.upgrade), so they are made again from the new files in the same start.
    -> files changed in the skin; the caller reloads it when that is not 0. Anything that fails is tried again at the next start."""
    told, mark = note(root)
    if not told:
        return 0
    state = Path(profile) / 'addon_data/service.kodi.ios.bootstrap'
    marker = state / MARKER
    try:
        if marker.read_text(encoding='utf-8').strip() == mark:
            return 0
    except OSError:
        pass
    addons = Path(home) / 'addons'
    own = addons / SKIN
    if own.is_symlink() or addons.is_symlink():
        raise ValueError('Link refused')
    if not own.is_dir():      # the first start of a new install: the skin is copied from the package in a moment
        return 0
    count = skin(told, Path(root).parent / SKIN, own, state / 'left-out-backup')
    import retired_addons
    answer = retired_addons.remove_dropped_once(rpc, state, log, addons, names=tuple(told['addons']), done='left_out.%s' % mark[:12])      # only copies Kodi itself put there; what a person's add-on needs stays
    log('left out since this version: %d skin files brought in line, add-on copies %s' % (count, answer))
    if answer != 'waiting':
        state.mkdir(parents=True, exist_ok=True)
        marker.write_text(mark + '\n', encoding='utf-8')
    return count
