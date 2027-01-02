"""Settings > Reimagined settings > Customisation > Rows (boards v1.7/custom-04 and 04c; window: migration/windows/ui/rowspage.py). Compatible with Kodi's embedded Python 3.8.

OK on a row turns it on or off, the arrows move it. Add rows: a row turned on goes to the bottom of the tab one came from. The menu key or a long press on a row opens its small menu: another
name, posters or wide pictures, take it away. Home is drawn again once, when the page closes (home_rows.py)."""
import rows_editor as re_
import rows_new
from shared import t

TABS = (('home', 'Home'), ('movies', 'Movies'), ('tv', 'TV'))      # Anime comes with its own page (section 15)
SOURCES = ('trakt', 'simkl', 'more')
TAB, SOURCE, ADD, RESET, BACK, SIGN, NARROW = 9300, 9320, 9310, 9890, 9001, 9330, 40
ROW, DOWN, UP, ADD_ROW, CELL = 9400, 9440, 9480, 9520, 9600
SLOTS, ADDS = 31, 30
ALL = len(TABS)
BACK_ACTIONS, MENU = (9, 10, 92), 117


class Board(object):
    """The page's state and what each press does. `ui` asks the questions (tests give their own); click() says where the focus goes, None: it stays."""
    def __init__(self, profile, ui, signed):
        self.profile, self.ui, self.signed = profile, ui, signed
        self.at, self.screen, self.source, self.changed = 0, '', 0, False
        self.rows = {key: re_.load(profile, lst) for key, _, lst in re_.TABS}
        self.lists = {key: lst for key, _, lst in re_.TABS}
        self.named = {}

    def key(self, n=None):
        n = self.at if n is None else n
        return TABS[min(n, ALL - 1)][0]

    def shown(self, key):
        """The places in the list of the rows the page shows, in order (Continue Watching stands before them)."""
        return [n for n in re_.view(self.rows[key]) if not re_.why_not_shown(self.rows[key][n])][:SLOTS - 1]

    def _save(self, key, rows):
        self.rows[key], self.changed = rows, True
        re_.save(self.profile, self.lists[key], rows)

    def _all_lines(self):
        out = {}
        for c, (key, name) in enumerate(TABS):
            out['rw.head.%d' % c] = t(name)
            for n, (title, on, lock) in enumerate([(t('Continue Watching'), True, True)] + [(self.title(key, i), re_.is_on(self.rows[key][i]), False) for i in self.shown(key)]):
                out.update({'rw.all.%d.%d.title' % (c, n): title, 'rw.all.%d.%d.on' % (c, n): '1' if on else '', 'rw.all.%d.%d.lock' % (c, n): '1' if lock else ''})
        return out

    def title(self, key, i):
        label = self.rows[key][i].get('label') or ''
        return t(label) if label else t('Untitled')

    def props(self):
        out = {'rw.screen': self.screen, 'rw.tab': 'all' if self.at == ALL else self.key(), 'rw.source': SOURCES[self.source], 'rw.sign': ''}
        if self.screen:
            name = {'trakt': 'Trakt', 'simkl': 'Simkl'}.get(SOURCES[self.source])
            if name and not self.signed(SOURCES[self.source]):
                out['rw.sign'] = t('Sign in to %s') % name
            rows = self.rows[self.key()]
            for n, (title, path) in enumerate(self.offers()):
                held = rows_new.holds(rows, path)
                out.update({'rw.add.%d.title' % n: t(title), 'rw.add.%d.on' % n: '1' if held is not None and re_.is_on(rows[held]) else '', 'rw.add.%d.open' % n: '1' if path == rows_new.OPEN else ''})
        elif self.at == ALL:
            out.update(self._all_lines())
        else:
            key = self.key()
            places = self.shown(key)
            out.update({'rw.0.title': t('Continue Watching'), 'rw.0.lock': '1'})
            for n, i in enumerate(places, 1):
                out.update({'rw.%d.title' % n: self.title(key, i), 'rw.%d.on' % n: '1' if re_.is_on(self.rows[key][i]) else '', 'rw.%d.up' % n: '1' if n > 1 else '', 'rw.%d.down' % n: '1' if n < len(places) else ''})
        # what is gone since the last time is cleared: a window keeps its properties
        gone = {name: '' for name in self.named if name not in out}
        self.named = dict(out)
        return dict(gone, **out)

    def offers(self):
        return rows_new.offers(self.key(), SOURCES[self.source])[:ADDS]

    def back(self):
        """True: the page closes."""
        if self.screen:
            self.screen = ''
            return False
        return True

    def toggle(self, key, i):
        rows = self.rows[key]
        self._save(key, rows[:i] + [re_.set_on(rows[i], not re_.is_on(rows[i]))] + rows[i + 1:])

    def move(self, slot, step):
        key = self.key()
        places = self.shown(key)
        if not (1 <= slot <= len(places) and 1 <= slot + step <= len(places)):
            return None
        self._save(key, re_.move_shown(self.rows[key], places[slot - 1], step))
        slot += step
        if step < 0:
            return UP + slot if slot > 1 else DOWN + slot
        return DOWN + slot if slot < len(places) else UP + slot

    def add(self, n):
        offers, key = self.offers(), self.key()
        if not 0 <= n < len(offers):
            return
        name, path = offers[n]
        if path == rows_new.OPEN:
            path = self.ui.browse(t('Choose the folder that fills the row'))
            if not path:
                return
            name = self.ui.text(t('Name'), '')
            if not name:
                return
        rows = self.rows[key]
        held = rows_new.holds(rows, path)
        if held is None:
            if len(self.shown(key)) >= SLOTS - 1:
                self.ui.notify(t('This tab is full. Take a row away first.'))
                return
            self._save(key, re_.add(rows, name, path))
        elif re_.is_on(rows[held]):
            self._save(key, re_.delete(rows, held))
        else:      # it was switched off: on again, and at the bottom as every row one adds
            self._save(key, re_.add(re_.delete(rows, held), rows[held].get('label') or name, path))

    def reset(self):
        keys = [key for key, _ in TABS] if self.at == ALL else [self.key()]
        if not self.ui.confirm(t('Reset all tabs') if self.at == ALL else t('Reset to defaults'), t('Back to the rows the app came with.')):
            return
        for key in keys:
            if re_.restore(self.profile, self.lists[key]):
                self.rows[key], self.changed = re_.load(self.profile, self.lists[key]), True

    def menu(self, slot):
        """The small menu of a row: today's Name, Style and Delete."""
        key = self.key()
        places = self.shown(key)
        if self.screen or self.at == ALL or not 1 <= slot <= len(places):
            return
        i = places[slot - 1]
        rows = self.rows[key]
        poster = re_.style_name(rows[i]) == t('Poster')
        pick = self.ui.menu([t('Rename'), t('Show as wide pictures') if poster else t('Show as posters'), t('Delete')])
        if pick == 0:
            name = self.ui.text(t('Name'), self.title(key, i))
            if name:
                self._save(key, re_.rename(rows, i, name))
        elif pick == 1:
            self._save(key, re_.set_style(rows, i, '' if poster else 'Poster'))
        elif pick == 2 and self.ui.confirm(t('Delete'), t('Delete "%s"?') % self.title(key, i)):
            self._save(key, re_.delete(rows, i))

    def click(self, ident):
        plain = ident - NARROW if TAB + NARROW <= ident < TAB + NARROW + ALL + 1 or ident in (ADD + NARROW, RESET + NARROW) else ident
        if TAB <= plain <= TAB + ALL:
            self.at = plain - TAB
            return TAB + self.at + (NARROW if self.at == ALL else 0)
        if plain == ADD:
            self.screen, self.source = 'add', 0
            return SOURCE
        if plain == RESET:
            self.reset()
        elif SOURCE <= plain < SOURCE + len(SOURCES):
            self.source = plain - SOURCE
        elif plain == SIGN:
            self.ui.sign_in(SOURCES[self.source])
        elif ADD_ROW <= plain < ADD_ROW + ADDS:
            self.add(plain - ADD_ROW)
        elif CELL <= plain < CELL + NARROW * ALL:
            column, n = divmod(plain - CELL, NARROW)
            places = self.shown(TABS[column][0])
            if 1 <= n <= len(places):
                self.toggle(TABS[column][0], places[n - 1])
        elif ROW < plain < ROW + SLOTS:
            places = self.shown(self.key())
            if plain - ROW <= len(places):
                self.toggle(self.key(), places[plain - ROW - 1])
        elif UP < plain < UP + SLOTS:
            return self.move(plain - UP, -1)
        elif DOWN < plain < DOWN + SLOTS:
            return self.move(plain - DOWN, 1)
        return None


class KodiUI(object):
    def __init__(self, xbmc, xbmcgui):
        self.xbmc, self.d = xbmc, xbmcgui.Dialog()

    def confirm(self, heading, text):
        return self.d.yesno(heading, text)

    def notify(self, text):
        self.d.notification(t('Rows'), text, time=2500)

    def text(self, heading, default):
        return self.d.input(heading, default).strip()

    def menu(self, names):
        return self.d.contextmenu(names)

    def browse(self, heading):
        value = self.d.browse(0, heading, 'videos')
        return value if isinstance(value, str) and value and value != 'videos' else ''

    def sign_in(self, source):
        self.xbmc.executebuiltin('RunScript(service.kodi.ios.bootstrap,%s_page)' % source)


def show():
    import xbmc
    import xbmcaddon
    import xbmcgui
    import xbmcvfs
    profile = xbmcvfs.translatePath('special://profile/')

    def signed(source):
        try:
            if source == 'trakt':
                import setup_state
                return bool(setup_state.trakt_state(xbmc, xbmcaddon)[0])
            import simkl_api
            return bool(simkl_api.signed_in(profile))
        except Exception:
            return False
    board = Board(profile, KodiUI(xbmc, xbmcgui), signed)

    class Page(xbmcgui.WindowXMLDialog):
        drawn = {}

        def onInit(self):
            self.draw()
            self.setFocusId(TAB)

        def draw(self):
            for name, value in board.props().items():
                if self.drawn.get(name) != value:
                    self.setProperty(name, value)
                    self.drawn[name] = value

        def go_back(self):
            was = board.at
            if board.back():
                self.close()
                return
            self.draw()
            self.setFocusId(ADD + (NARROW if was == ALL else 0))

        def onClick(self, ident):
            if ident == BACK:
                self.go_back()
                return
            goes = board.click(ident)
            self.draw()
            if goes:
                xbmc.sleep(30)      # the button is there once the page is drawn with it
                self.setFocusId(goes)

        def onAction(self, action):
            key = action.getId()
            if key in BACK_ACTIONS:
                self.go_back()
            elif key == MENU:
                at = self.getFocusId()
                slot = next((at - first for first in (ROW, UP, DOWN) if first < at < first + SLOTS), 0)
                if slot:
                    board.menu(slot)
                    self.draw()
    window = Page('IOSWinRows.xml', xbmcaddon.Addon('service.kodi.ios.bootstrap').getAddonInfo('path'), 'Default', '1080i')
    window.doModal()
    del window
    if board.changed:
        xbmc.executebuiltin('RunScript(service.kodi.windows.bootstrap,home_rows)')
        xbmc.executebuiltin('RunScript(service.kodi.ios.bootstrap,customise_counts)')
