"""Settings > Reimagined settings > Customisation > Menu (board v1.7/anime-03b; window: migration/windows/ui/menupage.py; what is kept: menu_order.py). Compatible with Kodi's embedded
Python 3.8.

OK on a button picks it up; the arrows then move it and the menu on top follows; OK drops it, Back puts it where it was. With the mouse: a click picks it up, a click on another row drops it there.
"""
import menu_order
from shared import t

PICK, LIST, RESET, BACK = 9920, 9400, 9890, 9001
BACK_ACTIONS = (9, 10, 92)
MOUSE_MOVE = 107


def rows(order, picked, lifted=None):      # picked: the pages in the menu that a person chooses, one or two
    """[{'label', 'pos', 'state', 'moving'}] of the list, in order."""
    out = []
    for n, thing in enumerate(order):
        names = [menu_order.pick_name(key) for key in picked] if thing == 'pick' else [menu_order.NAMES[thing]]
        out.append({'label': ', '.join(t(name) for name in names), 'pos': 'first' if n == 0 else 'last' if n == len(order) - 1 else 'mid', 'moving': '1' if thing == lifted else '',
                    'state': t('Moving' if thing == lifted else 'Your pick' if thing == 'pick' else 'Always on')})
    return out


class Mover:
    """What the keys do to the order; `write(order, before)` stores it."""
    def __init__(self, order, write):
        self.order, self.write, self.lifted, self.was = list(order), write, None, None

    def _to(self, order):
        if order != self.order:
            before, self.order = self.order, order
            self.write(order, before)

    def follow(self, at):
        """The chosen row is now `at`: the lifted button goes there. True when it moved."""
        if self.lifted is None or self.order[at] == self.lifted:
            return False
        self._to(menu_order.moved(self.order, self.lifted, at))
        return True

    def press(self, at):
        if self.lifted is None:
            self.lifted, self.was = self.order[at], list(self.order)
        else:
            self.follow(at)
            self.lifted = None

    def give_up(self):
        """Back while one is lifted: everything as it was. False when none is."""
        if self.lifted is None:
            return False
        self._to(self.was)
        self.lifted = None
        return True


def show():
    import xbmc
    import xbmcaddon
    import xbmcgui

    class Page(xbmcgui.WindowXMLDialog):
        def onInit(self):
            self.picked = menu_order.picks(xbmc)
            self.mover = Mover(menu_order.read(xbmc), lambda order, before: menu_order.write(xbmc, order, before))
            box = self.getControl(LIST)
            box.reset()
            box.addItems([xbmcgui.ListItem('') for _ in menu_order.THINGS])
            self.draw()
            self.setFocusId(PICK + [key for key, _, _ in menu_order.PICKS].index(self.picked[0]))

        def draw(self):
            for n, (key, _, _) in enumerate(menu_order.PICKS):
                self.setProperty('mp.on.%d' % n, '1' if key in self.picked else '')
            self.setProperty('mp.moving', '1' if self.mover.lifted else '')
            box = self.getControl(LIST)
            for n, row in enumerate(rows(self.mover.order, self.picked, self.mover.lifted)):
                item = box.getListItem(n)
                item.setLabel(row['label'])
                for key in ('pos', 'state', 'moving'):
                    item.setProperty(key, row[key])

        def onClick(self, ident):
            if ident == LIST:
                self.mover.press(self.getControl(LIST).getSelectedPosition())
                self.draw()
                return
            self.mover.lifted = None                # a click elsewhere drops it where it is
            if PICK <= ident < PICK + len(menu_order.PICKS):
                self.picked = menu_order.press_pick(xbmc, menu_order.PICKS[ident - PICK][0], self.picked)      # one is always on
            elif ident == RESET:
                import switch_pages
                if switch_pages.ask_reset('menu'):
                    self.picked = [menu_order.FRESH]
                    self.mover.order = list(menu_order.usual_order(xbmc))
            elif ident == BACK:
                self.close()
                return
            self.draw()

        def onAction(self, action):
            key = action.getId()
            if key in BACK_ACTIONS:
                was = self.mover.lifted
                if not self.mover.give_up():
                    self.close()
                    return
                self.getControl(LIST).selectItem(self.mover.order.index(was))
                self.draw()
            elif key != MOUSE_MOVE and self.mover.lifted and self.getFocusId() == LIST:      # Kodi has moved the choice already: the button goes along
                if self.mover.follow(self.getControl(LIST).getSelectedPosition()):
                    self.draw()
    window = Page('IOSWinTabs.xml', xbmcaddon.Addon('service.kodi.ios.bootstrap').getAddonInfo('path'), 'Default', '1080i')
    window.doModal()
    del window
