"""Japanese, Chinese and Korean on our own pages, in Kodi's font set "Default (Unicode)".

That set exists for these languages, but every text style of ours named the small Inter files in it too, so a Japanese title was a row of boxes. The two Inter-Unicode files of the
font add-on hold every letter of Inter in the same measures, and 28,000 more: no text moves. The normal set keeps the small files: with the large ones Kodi took about 300 MB
more memory (856 against 544 MB, measured once on 2026-12-31)."""
from pathlib import Path
import re

FOLDER = 'resource://resource.font.robotocjksc/'
LARGE = {'Inter-Bold.ttf': 'Inter-Unicode-Bold.ttf', 'Inter-Regular.ttf': 'Inter-Unicode-Regular.ttf', 'Inter-Light.ttf': 'Inter-Unicode-Regular.ttf'}
SET = re.compile(r'<fontset\b[^>]*\bunicode="true"[^>]*>.*?</fontset>', re.S)


def install(skin):
    """Returns how many styles changed. After the last step that adds a font."""
    path = Path(skin) / '1080i/Font.xml'
    text = path.read_bytes().decode('utf-8')
    count = 0

    def style(match):
        nonlocal count
        count += 1
        return '<filename>%s%s</filename>' % (FOLDER, LARGE[match[1]])
    new, sets = SET.subn(lambda m: re.sub(r'<filename>\s*(%s)\s*</filename>' % '|'.join(map(re.escape, LARGE)), style, m[0]), text)
    if not sets:
        raise ValueError('Font.xml has no font set for Japanese and Chinese any more')
    if count:
        path.write_bytes(new.encode('utf-8'))
    return count
