"""Settings > Reimagined settings > Customisation > Start page (board v1.7/custom-08; window: migration/windows/ui/startpage.py). The choice is the skin string set_extra.OPEN_ON, which
Interface > Start-up shows too; ui/openon.py and set_extra.open_first act on it. Compatible with Kodi's embedded Python 3.8."""
import page_memory
import set_extra
from shared import t

LIST, RESET, RESET_GROUP, BACK = 9300, 9310, 9311, 9001
RESET_X, RESET_Y, ITEM = 80, 210, 114          # ui/startpage.py: the reset stands right under the last row
BACK_ACTIONS = (9, 10, 92)


def rows(kodi):
    """[{'key', 'name', 'shows', 'opens', 'default', 'chosen'}]: shows is the page drawn on the right."""
    now, out = set_extra.opens_on(kodi), []
    last = kodi.getInfoLabel('Skin.String(%s)' % set_extra.LAST) or 'home'
    for key, _ in set_extra.offered(kodi):
        name = t(set_extra.START_NAMES[key])
        out.append({'key': key, 'name': name, 'shows': last if key == 'last' else key or 'home',
                    'opens': t('Opens on the page you left') if key == 'last' else t('Opens on %s') % name, 'default': key == '', 'chosen': key == now})
    return out


def pictures(memory):
    """{window property: text} of the small pages."""
    out = {}
    for page in page_memory.LISTS:
        seen = memory.get(page) or {}
        out['st.%s.title' % page] = seen.get('title') or ''
        out['st.%s.art' % page] = seen.get('art') or ''
        for short, kind in (('w', 'wide'), ('p', 'posters')):
            cards = seen.get(kind) or []
            for n in range(page_memory.CARDS):
                out['st.%s.%s%d' % (page, short, n)] = cards[n].get('art', '') if n < len(cards) else ''
    return out


def show():
    import xbmc
    import xbmcaddon
    import xbmcgui
    import xbmcvfs
    folder = xbmcvfs.translatePath('special://profile/addon_data/service.kodi.windows.bootstrap/')

    class Page(xbmcgui.WindowXMLDialog):
        def onInit(self):
            for key, text in pictures(page_memory.load(folder)).items():
                self.setProperty(key, text)
            self.fill()
            self.setFocusId(LIST)

        def fill(self):
            self.rows = rows(xbmc)
            items = []
            for row in self.rows:
                item = xbmcgui.ListItem(row['name'])
                item.setProperty('default', '1' if row['default'] else '')
                item.setProperty('chosen', '1' if row['chosen'] else '')
                items.append(item)
            box = self.getControl(LIST)
            box.reset()
            box.addItems(items)
            box.selectItem(next(n for n, row in enumerate(self.rows) if row['chosen']))
            self.getControl(RESET_GROUP).setPosition(RESET_X, RESET_Y + ITEM * len(items))
            self.picture()

        def picture(self):
            """The small page and the words under it: of the row with the tick."""
            row = next(row for row in self.rows if row['chosen'])
            self.setProperty('st.shows', row['shows'])
            self.setProperty('st.opens', row['opens'])

        def choose(self, key):
            set_extra.set_page_key(xbmc, key)
            box, now = self.getControl(LIST), set_extra.opens_on(xbmc)
            for n, row in enumerate(self.rows):
                row['chosen'] = row['key'] == now
                box.getListItem(n).setProperty('chosen', '1' if row['chosen'] else '')
            self.picture()

        def onClick(self, ident):
            if ident == LIST:
                self.choose(self.rows[self.getControl(LIST).getSelectedPosition()]['key'])
            elif ident == RESET:
                import switch_pages
                if switch_pages.ask_reset('start'):
                    self.choose('')
                    self.getControl(LIST).selectItem(0)
                    self.setFocusId(LIST)
            elif ident == BACK:
                self.close()

        def onAction(self, action):
            if action.getId() in BACK_ACTIONS:
                self.close()
    window = Page('IOSStartPage.xml', xbmcaddon.Addon('service.kodi.ios.bootstrap').getAddonInfo('path'), 'Default', '1080i')
    window.doModal()
    del window
