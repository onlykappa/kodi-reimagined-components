"""Settings > Reimagined settings > Customisation > Layout (board v1.7/custom-03; window: migration/windows/ui/layoutpage.py). Compatible with Kodi's embedded Python 3.8.

The pictures are the person's own Home as it was last on the screen (page_memory.py): their rows, their films, Continue Watching first if they have it. Nothing is asked from the internet and no
title is made up: what is not known stays empty. A choice stands at once in the pictures; Home itself is drawn again once, when the page closes (home_rows.py)."""
import re
from pathlib import Path

import layout_choice
import page_memory
from shared import t

BACK, RESET, HOME, MENU, SIZE = 9001, 9890, 9400, 9410, 9420      # the buttons are these + the place of the choice
BUTTONS = {base + n: (key, value) for base, (key, values) in zip((HOME, MENU, SIZE), layout_choice.CHOICES) for n, value in enumerate(values)}
ROWS, CARDS = 2, 9
WORD = re.compile(r'\$ADDON\[(\S+) (\d+)\]')


def row_title(home_xml, ident, word):
    """The title of a row as the drawn Home writes it. word(addon, number) -> the text."""
    at = home_xml.find('<control type="list" id="%d"' % ident)
    found = re.findall(r'<font>wd_(?:heading|shift_row[_sl]*)</font>(?:(?!</control>).)*?<label>([^<]*)</label>', home_xml[:at], re.S) if at > 0 else []
    if not found:
        return ''
    from xml.sax.saxutils import unescape
    return WORD.sub(lambda m: word(m[1], int(m[2])), unescape(found[-1], {'&quot;': '"'}))


def pictures(seen, title_of):
    """{window property: text} of the pictures. seen: what page_memory keeps of Home."""
    out = {'lp.hero.art': seen.get('art') or '', 'lp.hero.title': seen.get('title') or '', 'lp.hero.facts': seen.get('facts') or '', 'lp.hero.plot': seen.get('plot') or ''}
    rows = (seen.get('rows') or [])[:ROWS]
    first = rows[0] if rows else {}
    for name in ('art', 'title', 'facts', 'plot'):
        out['lp.pick.' + name] = first.get(name) or ''
    for n in range(ROWS):
        row = rows[n] if n < len(rows) else {}
        out['lp.row.%d' % n] = title_of(row['id']) if row else ''
        cards = row.get('cards') or []
        for c in range(CARDS):
            card = cards[c] if c < len(cards) else {}
            out['lp.poster.%d.%d' % (n, c)], out['lp.wide.%d.%d' % (n, c)] = card.get('poster') or '', card.get('wide') or card.get('poster') or ''
        out['lp.cards.%d' % n] = '1' if row.get('wide') else ''
    return out


def marks(choice):
    return {'lp.' + key: value for key, value in layout_choice.clean(choice).items()}


def value(choice):
    """The word on the Customisation page."""
    choice = layout_choice.clean(choice)
    return t('Shift' if choice['home'] == 'shift' else 'Big picture')


def reset(kodi, profile):
    """-> True when something was put back."""
    if layout_choice.load(profile) == layout_choice.DEFAULT:
        return False
    tell_skin(kodi, layout_choice.save(profile, {}))
    kodi.executebuiltin('RunScript(service.kodi.windows.bootstrap,home_rows)')
    return True


def tell_skin(kodi, choice=None):
    """The pages that are not drawn again carry both menus and ask the skin which one stands (ui/sidepages.py)."""
    import menu_order
    if choice is None:
        import xbmcvfs
        choice = layout_choice.load(xbmcvfs.translatePath('special://profile/'))
    want = choice['menu'] == 'side'
    if menu_order.at_side(kodi) != want:
        kodi.executebuiltin('Skin.%s(%s)' % ('SetBool' if want else 'Reset', menu_order.SIDE))


def show():
    import xbmc
    import xbmcaddon
    import xbmcgui
    import xbmcvfs
    profile = xbmcvfs.translatePath('special://profile/')
    before = layout_choice.load(profile)

    def word(addon, number):
        try:
            return xbmcaddon.Addon(addon).getLocalizedString(number)
        except RuntimeError:
            return ''

    class Page(xbmcgui.WindowXMLDialog):
        def onInit(self):
            self.choice = layout_choice.load(profile)
            seen = page_memory.load(profile + 'addon_data/service.kodi.windows.bootstrap/').get('home') or {}
            try:
                drawn = (Path(xbmcaddon.Addon(xbmc.getSkinDir()).getAddonInfo('path')) / '1080i/Home.xml').read_text(encoding='utf-8')
            except (OSError, RuntimeError):
                drawn = ''
            for name, text in pictures(seen, lambda ident: row_title(drawn, ident, word)).items():
                self.setProperty(name, text)
            self.draw()
            self.setFocusId(HOME + layout_choice.CHOICES[0][1].index(self.choice['home']))

        def draw(self):
            for name, text in marks(self.choice).items():
                self.setProperty(name, text)

        def onClick(self, ident):
            if ident in BUTTONS:
                key, picked = BUTTONS[ident]
                self.choice = layout_choice.save(profile, dict(self.choice, **{key: picked}))
                self.draw()
            elif ident == RESET:
                import switch_pages
                if switch_pages.ask_reset('layout'):
                    self.choice = layout_choice.load(profile)
                    self.draw()
            elif ident == BACK:
                self.close()

        def onAction(self, action):
            if action.getId() in (9, 10, 92):
                self.close()
    window = Page('IOSWinLayout.xml', xbmcaddon.Addon('service.kodi.ios.bootstrap').getAddonInfo('path'), 'Default', '1080i')
    window.doModal()
    del window
    if layout_choice.load(profile) != before:
        tell_skin(xbmc, layout_choice.load(profile))
        xbmc.executebuiltin('RunScript(service.kodi.windows.bootstrap,home_rows)')
