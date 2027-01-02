"""Windows: the approved pop-up (IOSWinConfirm.xml, board v1.7/error-01-all-messages) in place of Kodi's yes/no and OK boxes on the download path.

`wrap(dialog)` returns a stand-in whose yesno() and ok() draw the card on Windows; on any other system, or when the card cannot open, the real dialog is used. Everything else
(select, multiselect, input ...) goes to the real dialog unchanged. Plain Python 3.8; xbmcgui is imported when a card opens.
"""
import os
import time
from reimagined_words import t

WINDOW = 'IOSWinConfirm.xml'
UPPER, LOWER, THIRD = 1, 2, 3      # the pills from top to bottom: the last digit of pill_id()
NO_SOURCES = 'No sources found'
BACK_KEYS = (9, 10, 92, 110, 216, 247, 257, 275, 61467, 61448)


# The letters of the pop-up (confirmsheet.py) and of the quality card's messages (cardmessages.py): (room, size, bold); and the lines there is a pop-up for.
HEAD, BODY, CARD_HEAD, CARD_BODY = (904, 52, True), (904, 39, False), (900, 58, True), (900, 40, False)
VPN_HEAD, VPN_BODY, VPN_NOTE = (900, 40, True), (900, 28, False), (900, 24, False)      # the VPN card's own letters (board popups-08)
BODIES = (1, 2, 3, 4, 5, 6, 8)
RED = ('Close', 'Not now', 'Cancel')
DELETE = ('Delete', 'Delete Them')
DELETE_WHAT = 'Delete %s'
# Questions that take something away: the remote starts on the safe pill. Yes: a question that does not say what its yes does.
CAREFUL = ('Yes', 'Remove', 'Remove All', 'Clear', 'Clear All', 'Stop', 'Cancel All', 'Cancel Copy')


def lines(text, font, least, most):
    """How many lines a text takes in `font` (room, letter size, bold), within least..most, broken between words as Kodi does. Kodi cannot say, so Inter's own widths are added up."""
    import p2p_view
    room, size, bold = font
    count = 0
    for part in str(text or '').split('\n'):
        count, used = count + 1, 0.0
        for word in part.split(' '):
            wide = p2p_view.width(word + ' ', size, bold)
            if used and used + wide - p2p_view.width(' ', size, bold) > room * 0.985:
                count, used = count + 1, 0.0
            used += wide
    return max(least, min(most, count))


def shape(title, body, note='', status='', kind=''):
    """Which card: lines of the heading and of the words. The VPN card's (board popups-08) has the small text's lines and whether there is a yellow line as well."""
    if kind == 'vpn':
        return '%d-%d-%d-%d' % (lines(title, VPN_HEAD, 1, 2), lines(body, VPN_BODY, 2, 3), lines(note, VPN_NOTE, 2, 3) if note else 0, 1 if status else 0)
    need = lines(body, BODY, 1, BODIES[-1])
    return '%d-%d' % (lines(title, HEAD, 1, 2), next(n for n in BODIES if n >= need))


def pill_id(shape_text, pills, number):
    """The control number of a card's pill. The window holds a card for every shape; with the same number in each, Kodi gives the focus to a hidden one and no ring is seen."""
    return int('%d%s%d%d' % (4 if shape_text.count('-') == 3 else 3, shape_text.replace('-', ''), pills, number))


def ring_on(window, ident, tries=25, pause=0.02):
    """Put the remote on a pill. Kodi refuses one it has not drawn yet, and the card is drawn only after it has read its properties; so look, and ask again for half a second."""
    for _ in range(tries):
        try:
            window.setFocusId(ident)
            if window.getFocusId() == ident:
                return True
        except Exception:      # Kodi raises when nothing has the focus yet
            pass
        time.sleep(pause)
    return False


def deletes(label):
    """Is this the pill that deletes? In any of the six languages, with or without the name of what goes."""
    before, _, after = t(DELETE_WHAT).partition('%s')
    return label in [word for key in DELETE for word in (key, t(key))] or bool(label) and any(
        len(label) > len(x + y) and label.startswith(x) and label.endswith(y) for x, y in ((before, after), tuple(DELETE_WHAT.split('%s'))) if x or y)


def red_of(labels):
    """The numbers of the red pills, as '2': only Close, Not now, Cancel and Delete are red (board v1.7/error-01). When one deletes, that one alone is."""
    gone = [n for n, label in enumerate(labels, 1) if deletes(label)]
    plain = {word for key in RED for word in (key, t(key))}
    return ''.join(str(n) for n in gone or [n for n, label in enumerate(labels, 1) if label in plain])


def title_line(title, sub):
    """The small line over a message: 'Title \u00b7 2025', an episode's numbers written out: 'Series name \u00b7 Season 2 \u00b7 Episode 3'."""
    import re
    episode = re.match(r'[^\d\W]+(\d+)\W+[^\d\W]+(\d+)$', str(sub or ''))
    if episode:
        sub = '%s \u00b7 %s' % (t('Season %s') % int(episode.group(1)), t('Episode %d') % int(episode.group(2)))
    return ' \u00b7 '.join(str(x) for x in (title, sub) if x)


LOOK_KEYS = ('msg.hl', 'msg.bl', 'msg.red', 'msg.line')


def message_look(heading, body, buttons, title='', sub=''):
    """What the quality card must be told about a message (windows/ui/cardmessages.py): the lines of its heading and words, its red pills and the small line over it. Said on every device:
    a tablet held sideways has the computer's card (scripts/tablet_pages.py); the phone's own card does not ask for these."""
    return {'msg.hl': str(lines(heading, CARD_HEAD, 1, 3)), 'msg.bl': str(lines(body, CARD_BODY, 1, 5)), 'msg.red': red_of(buttons),
            'msg.line': title_line(title, sub)}


def start_of(upper):
    """Where the remote starts on a question: 0 on the white pill, 1 on the safe one under it when the white one takes something away."""
    return 1 if deletes(upper) or upper in {word for key in CAREFUL for word in (key, t(key))} else 0


def card(heading, body, upper, lower='', start=None, third='', look='', note='', status='', back=None):
    """Show the card. -> 0 for the upper button, 1 for the lower, 2 for the third, -1 for Back / Escape. A notice (no lower button) answers 0
    for both; with a third button Back is the third (its Close)."""
    import xbmcgui
    result = {'value': -1}
    kind = look
    heading, body, upper, lower, third, note, status = [t(text) if text else text for text in (heading, body, upper, lower, third, note, status)]
    two = bool(lower)
    if start is None:
        start = start_of(upper)
    form = shape(heading, body, note, status, kind)
    first = pill_id(form, 1 + two + bool(third), UPPER if start == 0 or not two else LOWER)

    class Card(xbmcgui.WindowXMLDialog):
        def onInit(self):
            for key, value in (('Confirm.note', note), ('Confirm.status', status), ('Confirm.shape', form), ('Confirm.red', red_of([upper, lower, third])),
                               ('Confirm.kind', kind), ('Confirm.title', heading), ('Confirm.body', body), ('Confirm.b1', upper), ('Confirm.b2', lower), ('Confirm.b3', third)):
                self.setProperty(key, value or '')
            ring_on(self, first)

        def onClick(self, control):
            if control % 10 in (UPPER, LOWER, THIRD):
                result['value'] = control % 10 - UPPER
                self.close()

        def onAction(self, action):
            if action.getId() in BACK_KEYS:
                result['value'] = back if back is not None else 2 if third else (1 if two else 0)
                self.close()

    import xbmcaddon
    home = xbmcaddon.Addon('service.kodi.ios.bootstrap').getAddonInfo('path')
    Card(WINDOW, home, 'Default', '1080i').doModal()
    return result['value']


class Dialog(object):
    """Stands in for xbmcgui.Dialog(): yesno() and ok() are the card on Windows."""
    def __init__(self, real):
        self._real = real

    def __getattr__(self, name):
        return getattr(self._real, name)

    def yesno(self, heading, message, nolabel='No', yeslabel='Yes', *args, **kwargs):
        try:
            answer = card(heading, message, yeslabel, nolabel)
        except Exception:
            _log('yesno')
            return self._real.yesno(t(heading), t(message), nolabel=t(nolabel), yeslabel=t(yeslabel))
        return answer == 0

    def ok(self, heading, message, *args, **kwargs):
        try:
            card(heading, message, 'OK')
        except Exception:
            _log('ok')
            return self._real.ok(heading, message)
        return True

    def retry(self, heading, message, again='Try again', close='Close'):
        """A problem trying again can help (new): True for Try again."""
        try:
            return card(heading, message, again, close, start=0) == 0
        except Exception:
            _log('retry')
            return False


def stream_failed(no_sources):
    """Board popups-06 (owner 2026-12-23): -> 'another' (Try another version), 'again' (Try again) or '' (Close, Back). Raises when the card
    cannot open, so the caller shows Kodi's box."""
    if no_sources:
        return {0: 'again'}.get(card(NO_SOURCES, 'Nothing matched this title right now. Try again later.', 'Try again', 'Close', start=0), '')
    return {0: 'another', 1: 'again'}.get(card('Stream failed', 'This version could not be opened. Try another one.', 'Try another version', 'Try again',
                                               start=0, third='Close'), '')


def paused(dialog):
    """Board download-4, 'Uploads paused': -> 0 (download now and resume uploads) or 1 (keep it queued, uploads stay paused); Back is the lower one. A card that cannot open: 1."""
    try:
        return card(t('Uploads paused'), t('Choose what happens to this download.'), t('Download now and resume uploads'), t('Keep it queued, uploads stay paused'))
    except Exception:
        _log('paused')
        return 1


def _log(what):
    try:
        import traceback
        import xbmc
        xbmc.log('Kodi iOS confirm card (%s) failed, Kodi\'s box used: %s' % (what, traceback.format_exc().replace('\n', ' | ')[-600:]), xbmc.LOGWARNING)
    except Exception:
        pass


def wrap(dialog):
    return Dialog(dialog) if os.name == 'nt' else dialog
