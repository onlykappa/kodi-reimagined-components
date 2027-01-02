"""Apple TV only: the remote's Back on Home comes to the app.

Kodi 21.3 xbmc/platform/darwin/tvos/input/LibInputTouch.mm (gestureRecognizer:shouldReceivePress:) gives Back to Apple while Kodi's window is Home, no card is open and nothing plays, and
Apple then closes the app's picture. Our Movies and TV pages are that same window, so Back threw a person out of the app there instead of going to the Home tab (run 53274080991). No key
table and no skin is asked before that. Here the window it compares with becomes 0, which no window has: Back always comes to us, and Home's page says what it does (tv_payload.home_back).
The remote's TV button still leaves the app from anywhere; that one is Apple's alone.

patch(path) returns 'patched', 'already' or raises ValueError when the code is not found exactly once (a different Kodi must be looked at by a person, not guessed)."""
import re
import sys

HOME, NONE = bytes.fromhex('08e28452'), bytes.fromhex('08008052')      # mov w8, #10000 ; mov w8, #0
# cmp w0, w8 ; b.ne ours ; bl GetGUI ; bl GetWindowManager ; bl HasVisibleModalDialog ; tbz w0, #0, IsPlaying ; ours: mov w19, #1
AFTER = bytes.fromhex('1f00086b') + bytes.fromhex('a1000054') + b'(?:...[\x94-\x97]){3}' + bytes.fromhex('60010036') + bytes.fromhex('33008052')


def patch(path):
    with open(path, 'rb') as handle:
        data = handle.read()
    found = [m.start() for m in re.finditer(b'(?:%s|%s)' % (re.escape(HOME), re.escape(NONE)) + AFTER, data, re.DOTALL) if not m.start() % 4]
    if len(found) != 1:
        raise ValueError('Back on Home is not where it was in Kodi 21.3 for tvOS (%d matches)' % len(found))
    at = found[0]
    if data[at:at + 4] == NONE:
        return 'already'
    with open(path, 'r+b') as handle:
        handle.seek(at)
        handle.write(NONE)
    return 'patched'


if __name__ == '__main__':
    print(patch(sys.argv[1]))
