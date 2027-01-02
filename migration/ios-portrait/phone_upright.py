"""An iPhone's pages stay upright while a film holds it sideways. Applied to Kodi 21.3 after ipad_turn.py, for the iPhone app only.

    python3 phone_upright.py <Kodi's source, already patched>

Kodi picks the folder of a page by the screen's shape when it reads the page. Home is read again as a film closes, and the phone is still sideways then: it stood upright in
the sideways layout. Android's library has had the rule against it all along, and ipad_turn.py brought the same words into the iPhone's Kodi, but only an iPad said when it
had turned. Now an iPhone says it too:
- a page, and the includes it is built from, always comes from the upright folder; the player's own windows and every dialog follow the screen as before,
- a reload of the skin that is asked for while the phone is sideways waits until it is upright again.
An iPad does what it did. A file of its own, because ipad_turn.py is pinned as built (r47). Each piece of text must be there exactly once, or the build stops."""
from pathlib import Path
import sys

from ipad_turn import BUILTINS, CONTROLLER

SAID = 'The screen is upright again: the skin is loaded now, as asked for while it was sideways'
EDITS = (
    (CONTROLLER, '''  if (s_tabletTurns)
    KODI_IOS::TabletScreenTurned();
''', '''  // Kodi-iOS r48: an iPhone too, a film turns it. Its pages stay upright and a reload of the skin waits (phone_upright.py).
  if (!OnTablet() || s_tabletTurns)
    KODI_IOS::TabletScreenTurned();
'''),
    (CONTROLLER, 'void TabletScreenTurned(); // PlayerBuiltins.cpp\n', '// r48: an iPhone as well.\nvoid TabletScreenTurned(); // PlayerBuiltins.cpp\n'),
    (BUILTINS, '''// Kodi's application thread, before the windows are laid out for the turned screen. Called on an iPad only.
''', '''// Kodi's application thread, before the windows are laid out for the turned screen. An iPad that turns, and every iPhone (r48).
'''),
    (BUILTINS, '''  if (!sideways && ADDON::CSkinInfo::TakeWaitingReload())
    CServiceBroker::GetAppMessenger()->PostMsg(TMSG_EXECUTE_BUILT_IN, -1, -1, nullptr, "ReloadSkin");
''', '''  if (!sideways && ADDON::CSkinInfo::TakeWaitingReload())
  {
    CLog::Log(LOGINFO, "%s");
    CServiceBroker::GetAppMessenger()->PostMsg(TMSG_EXECUTE_BUILT_IN, -1, -1, nullptr, "ReloadSkin");
  }
''' % SAID),
)


def turned(name, text):
    """This file's text with its changes."""
    for where, old, new in EDITS:
        if where == name:
            if text.count(old) != 1 or new in text:
                raise ValueError('%s changed: %s' % (name, old.strip().splitlines()[0]))
            text = text.replace(old, new)
    return text


def apply(source):
    """Everything is looked at before anything is written."""
    source = Path(source)
    made = {name: turned(name, (source / name).read_text(encoding='utf-8')) for name in dict.fromkeys(name for name, _, _ in EDITS)}
    for name, text in made.items():
        (source / name).write_text(text, encoding='utf-8')
    return sorted(made)


if __name__ == '__main__':
    print("An iPhone's pages stay upright: " + ', '.join(apply(sys.argv[1])))
