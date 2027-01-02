"""The quality card's messages on a computer (board v1.7/error-01-all-messages): every reason and every P2P card fits in the six languages, the red pills and the start of the remote are
the board's, and the page has the buttons the app answers to."""
import os
import re
import sys
import types
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import shared_files

sys.path.insert(0, str(shared_files.LIB))
sys.path.insert(0, str(ROOT / 'migration/windows/ui'))
import cardmessages
import p2p_cards
import p2p_view
import stream_quality
import why_not
import win_dialogs

LANGUAGES = ('en_gb', 'de_de', 'es_es', 'fr_fr', 'it_it', 'pt_pt')
SERVICES = tuple(value[0] for value in p2p_cards.SERVICES.values())
FACTS = {'offline': True, 'signin': 'debrid', 'says': 'realdebrid', 'said': '', 'pause': 14, 'refused': True, 'fetching': 'debrid', 'choices': 3, 'packs': True, 'heavy': (120, 40), 'off': 'debrid'}


def table(lang):
    text = (ROOT / 'migration/windows/service.kodi.windows.bootstrap/resources/language' / ('resource.language.' + lang) / 'strings.po').read_text(encoding='utf-8')
    return dict(re.findall(r'msgid "(.*)"\nmsgstr "(.*)"', text))


def spoken(lang):
    """why_not and p2p_cards say it in this language."""
    words = table(lang)
    say = lambda text: words.get(text) or text
    return mock.patch.multiple(why_not, t=say), say


class Words(unittest.TestCase):
    def cards(self):
        """(language, heading, words, pills) of the ten reasons and the P2P cards."""
        for lang in LANGUAGES:
            patch, say = spoken(lang)
            with patch:
                for key in why_not.ORDER + ('unknown',):
                    for service in p2p_cards.SERVICES:
                        facts = dict(FACTS, **{key: service} if key in ('signin', 'says', 'fetching', 'off') else {})
                        facts['said'] = say('Today\u2019s traffic is used up. Try again tomorrow.')
                        heading, body, choices, _ = why_not.words(key, facts, ('x',))
                        yield lang, heading, body, [label for _, label in choices]
            yield lang, say('No hosted file found'), say('You can stream with P2P instead.'), [say(x) for x in ('Stream with P2P', 'Stream and don\u2019t ask again', 'Sign in to a debrid service', 'Not now')]
            yield lang, say('P2P needs to be turned on'), say('No hosted file was found. Turn on P2P to stream with it. A VPN is needed.'), [say(x) for x in ('Open P2P settings', 'Debrid services', 'Not now')]
            for service in SERVICES:
                yield (lang, say(p2p_cards.LAST_RESORT), say('Nothing was found with %s or as a hosted file.') % service + ' ' + say('P2P is the last way.'),
                       [say('Switch off debrid and use P2P'), say('Not now')])

    def test_every_text_has_its_room(self):
        for lang, heading, body, pills in self.cards():
            self.assertLess(win_dialogs.lines(heading, win_dialogs.CARD_HEAD, 1, 9), 4, (lang, heading))
            self.assertLess(win_dialogs.lines(body, win_dialogs.CARD_BODY, 1, 9), 6, (lang, body))
            for pill in pills:
                self.assertLessEqual(p2p_view.width(pill, 38, True), cardmessages.PILL_W - 48, (lang, pill))
            head, text = win_dialogs.lines(heading, win_dialogs.CARD_HEAD, 1, 9), win_dialogs.lines(body, win_dialogs.CARD_BODY, 1, 9)
            tall = 54 + cardmessages.LOGO[1] + 28 + head * cardmessages.HEAD_H + 8 + text * cardmessages.BODY_H + 36 + len(pills) * (cardmessages.PILL_H + cardmessages.GAP)
            self.assertLessEqual(tall, 1000, (lang, heading))

    def test_the_words_break_between_words_and_by_the_letters_widths(self):
        font = (200, 40, False)
        self.assertEqual(win_dialogs.lines('', font, 1, 9), 1)
        self.assertEqual(win_dialogs.lines('iiii iiii iiii', font, 1, 9), 1)
        self.assertEqual(win_dialogs.lines('WWWW WWWW WWWW', font, 1, 9), 3)
        self.assertEqual(win_dialogs.lines('a\nb', font, 1, 9), 2)


@unittest.skipUnless(os.name == 'nt', 'Windows only')
class Card(unittest.TestCase):
    def sheet(self, title='A film', sub='2025'):
        return stream_quality.Sheet([], title, sub, xbmcgui=object(), xbmc=types.SimpleNamespace(getCondVisibility=lambda c: False), home='.')

    def told(self, sheet, *args, **more):
        seen = {}
        sheet._asked = lambda out, focus, wait, tick: seen.update(out, focus=focus) or 1
        sheet.message(*args, **more)
        return seen

    def test_what_the_page_is_told(self):
        out = self.told(self.sheet('Series name', 'S02 \u00b7 E03'), 'It didn\u2019t start', 'We don\u2019t know why.', ['Report a problem', 'Close'])
        self.assertEqual((out['msg.hl'], out['msg.bl'], out['msg.red'], out['msg.line'], out['focus']), ('1', '1', '2', 'Series name \u00b7 Season 2 \u00b7 Episode 3', 9821))
        out = self.told(self.sheet(), 'P2P needs to be turned on', 'x', ['Open P2P settings', 'Debrid services', 'Not now'], ring=3)
        self.assertEqual((out['msg.red'], out['msg.line'], out['focus']), ('3', 'A film \u00b7 2025', 9823))
        self.assertTrue(set(out) - {'focus'} <= set(stream_quality.MESSAGE_KEYS))      # else the card would keep the last message's words

    def test_a_tablet_is_told_too(self):
        """It shows this page sideways, and without the number of lines the heading and the words would not be drawn."""
        with patch.object(win_dialogs, 'os', types.SimpleNamespace(name='posix')):
            out = self.told(self.sheet(), 'No internet connection', 'Check your connection, then try again.', ['Try again', 'Close'])
        self.assertEqual([out.get(key) for key in win_dialogs.LOOK_KEYS], ['1', '1', '2', 'A film \u00b7 2025'])

    def test_the_line_over_it(self):
        for sub, line in (('2025', 'A \u00b7 2025'), ('1995 \u00b7 2 h 50 min', 'A \u00b7 1995 \u00b7 2 h 50 min'), ('', 'A'), ('E10', 'A \u00b7 E10')):
            self.assertEqual(win_dialogs.title_line('A', sub), line)

    def test_the_page(self):
        root = ET.fromstring('<c>' + cardmessages.message_state() + cardmessages.list_state() + '</c>')
        buttons = {c.get('id'): c for c in root.iter('control') if c.get('type') == 'button'}
        self.assertEqual(set(buttons), {str(n) for n in stream_quality.MESSAGE_IDS + stream_quality.SERVICE_IDS + (stream_quality.LIST_CANCEL,)})
        for ident, button in buttons.items():
            for way in ('onup', 'ondown', 'onleft', 'onright'):
                self.assertTrue(button.findall(way), (ident, way))
        for name in cardmessages.PICTURES:
            self.assertIn(name, ET.tostring(root, encoding='unicode'))


if __name__ == '__main__':
    unittest.main()
