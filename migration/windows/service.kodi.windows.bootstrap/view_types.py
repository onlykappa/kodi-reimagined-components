"""Settings > Reimagined settings > Customisation > View types (board v1.7/custom-05; window and the looks themselves: migration/windows/ui/viewtypes.py). Compatible with Kodi's embedded Python 3.8.

One choice for movies, shows and anime, kept where the phones keep theirs (Skin.String(Portrait.Grid)): nothing = Posters, as today; 'large' = Big posters; 'list' = List. The pages ask the skin
each time they open, so nothing is drawn again. The pictures are the person's own films as Movies, TV or Home last showed them (page_memory.py); nothing is asked from the internet."""
import page_memory
from shared import t

SETTING = 'Portrait.Grid'
CHOICES = (('', 'Posters'), ('large', 'Big posters'), ('list', 'List'))
BACK, RESET, FIRST = 9001, 9890, 9400      # a button is FIRST + the place of its choice
FILMS = 18


def chosen(kodi):
    now = kodi.getInfoLabel('Skin.String(%s)' % SETTING)
    return now if now in dict(CHOICES) else ''


def value(kodi):
    """The word on the Customisation page."""
    return t(dict(CHOICES)[chosen(kodi)])


def choose(kodi, want):
    kodi.executebuiltin('Skin.SetString(%s,%s)' % (SETTING, want) if want else 'Skin.Reset(%s)' % SETTING)


def films(seen):
    """(heading, [{'name', 'art'}]) of the small pictures: Movies if it was ever open, else TV, else Home; what is known of the other pages fills up, no film twice."""
    first = next((page for page in ('movies', 'tv', 'home') if (seen.get(page) or {}).get('posters')), None)
    found, names = [], set()
    for page in [first] + [page for page in ('movies', 'tv', 'home') if page != first] if first else []:
        for card in (seen.get(page) or {}).get('posters') or []:
            if card.get('name') and card.get('art') and card['name'] not in names:
                names.add(card['name'])
                found.append({'name': card['name'], 'art': card['art']})
    return {'movies': t('Movies'), 'tv': t('TV Shows')}.get(first, ''), found[:FILMS]


def pictures(seen):
    """{window property: text}. What is not known stays empty."""
    title, found = films(seen)
    out = {'vt.title': title}
    for n in range(FILMS):
        card = found[n] if n < len(found) else {}
        out['vt.name.%d' % n], out['vt.art.%d' % n] = card.get('name') or '', card.get('art') or ''
    return out


def show():
    import xbmc
    import xbmcaddon
    import xbmcgui
    import xbmcvfs

    class Page(xbmcgui.WindowXMLDialog):
        def onInit(self):
            for name, text in pictures(page_memory.load(xbmcvfs.translatePath('special://profile/addon_data/service.kodi.windows.bootstrap/'))).items():
                self.setProperty(name, text)
            now = chosen(xbmc)
            self.mark(now)
            self.setFocusId(FIRST + [key for key, _ in CHOICES].index(now))

        def mark(self, now):
            self.setProperty('vt.now', now or 'posters')

        def onClick(self, ident):
            if 0 <= ident - FIRST < len(CHOICES):
                want = CHOICES[ident - FIRST][0]
                choose(xbmc, want)
                self.mark(want)
            elif ident == RESET:
                import switch_pages
                if switch_pages.ask_reset('views'):
                    self.mark(chosen(xbmc))
            elif ident == BACK:
                self.close()

        def onAction(self, action):
            if action.getId() in (9, 10, 92):
                self.close()
    window = Page('IOSWinViews.xml', xbmcaddon.Addon('service.kodi.ios.bootstrap').getAddonInfo('path'), 'Default', '1080i')
    window.doModal()
    del window
