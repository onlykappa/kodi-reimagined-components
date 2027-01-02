"""The layout a person chose (Settings > Customisation > Layout, board v1.7/custom-03): which Home, where the menu stands, and the size. Pure logic, no Kodi modules; Python 3.8.

It stands in a file and not in the skin's settings: home_rows.py asks for it at the start, before Kodi has read those. Nothing chosen: no file, and the app is as it always was."""
import json
import os
from pathlib import Path

FILE = 'addon_data/service.kodi.windows.bootstrap/layout.json'
CHOICES = (('home', ('big', 'shift')), ('menu', ('top', 'side')), ('size', ('normal', 'small', 'large')))      # the first of each is today's look
DEFAULT = {key: values[0] for key, values in CHOICES}


def clean(said):
    """A whole choice; what is missing or unknown is today's look."""
    said = said if isinstance(said, dict) else {}
    return {key: said.get(key) if said.get(key) in values else values[0] for key, values in CHOICES}


def load(profile):
    try:
        return clean(json.loads((Path(profile) / FILE).read_text(encoding='utf-8')))
    except (OSError, ValueError):
        return dict(DEFAULT)


def save(profile, choice):
    """-> the whole choice that stands now. Today's look leaves no file."""
    choice, path = clean(choice), Path(profile) / FILE
    if choice == DEFAULT:
        if path.is_file():
            path.unlink()
        return choice
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix('.tmp')
    temp.write_text(json.dumps(choice), encoding='utf-8')
    os.replace(str(temp), str(path))
    return choice


def word(choice):
    """One short word for a choice, empty for today's look: part of what Home was made from."""
    choice = clean(choice)
    return '' if choice == DEFAULT else ' '.join(choice[key] for key, _ in CHOICES)
