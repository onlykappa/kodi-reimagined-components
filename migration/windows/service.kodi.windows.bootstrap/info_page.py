"""Settings, Customisation, Info page (drawn by ui/infopage.py, board custom-09). RunScript(service.kodi.windows.bootstrap,info_page).

What is kept, all in Kodi's skin settings: a switch for each part (set = the part is off) and the key of the part that stands at each of the four places. Nothing set = all four, in the
board's order, which is also what "Reset to defaults" brings back. The movie page and the show page read the same settings (ui/moviepage.py). Python 3.8."""
KEYS = ('cast', 'crew', 'similar', 'videos')      # the parts in their first order
NAMES = {'cast': 'Starring', 'crew': 'Crew', 'similar': 'More Like This', 'videos': 'Videos & Trailers'}
OFF = {'cast': 'VideoInfo.Widgets.DisableStarring', 'crew': 'VideoInfo.Widgets.DisableCrew', 'similar': 'VideoInfo.Widgets.DisableRecommendations', 'videos': 'VideoInfo.Widgets.DisableVideos'}
PLACE = 'Kodi.InfoPage.Place%d'
SETTINGS = tuple(OFF[key] for key in KEYS) + tuple(PLACE % (n + 1) for n in range(len(KEYS)))      # everything this page keeps; cleared = as new
WINDOW = 'IOSWinInfoPage.xml'
BACK, ROW, UP, DOWN, RESET, MOVIE, SHOW = 9900, 9920, 9930, 9940, 9950, 9951, 9952


def order(read):
    """The parts from top to bottom. read(setting) is a skin string; anything that is not the four parts once each counts as never set."""
    got = [read(PLACE % (n + 1)) or key for n, key in enumerate(KEYS)]
    return got if sorted(got) == sorted(KEYS) else list(KEYS)


def moved(parts, n, by):
    """The parts with number n one place up or down, and where it stands then."""
    to = n + by
    if not 0 <= to < len(parts):
        return list(parts), n
    out = list(parts)
    out[n], out[to] = out[to], out[n]
    return out, to


def keep(parts):
    """The builtins that write this order; the first order is written as nothing at all."""
    if list(parts) == list(KEYS):
        return ['Skin.Reset(%s)' % (PLACE % (n + 1)) for n in range(len(KEYS))]
    return ['Skin.SetString(%s,%s)' % (PLACE % (n + 1), key) for n, key in enumerate(parts)]


def show():
    import xbmc
    import xbmcaddon
    import xbmcgui
    from shared import t
    path = xbmcaddon.Addon('service.kodi.ios.bootstrap').getAddonInfo('path')

    def do(actions):
        for action in actions:
            xbmc.executebuiltin(action, True)

    class Page(xbmcgui.WindowXMLDialog):
        def onInit(self):
            self.parts = order(lambda name: xbmc.getInfoLabel('Skin.String(%s)' % name))
            self.on = {key: not xbmc.getCondVisibility('Skin.HasSetting(%s)' % OFF[key]) for key in KEYS}
            self.setProperty('ip.tab', 'movie')
            self.draw()

        def draw(self):
            for n, key in enumerate(self.parts):
                self.setProperty('ip.%d.key' % n, key)
                self.setProperty('ip.%d.name' % n, t(NAMES[key]))
                self.setProperty('ip.%d.on' % n, '1' if self.on[key] else '')

        def onClick(self, control):
            if control == BACK:
                return self.close()
            if control in (MOVIE, SHOW):
                return self.setProperty('ip.tab', 'movie' if control == MOVIE else 'show')
            if control == RESET:
                self.parts, self.on = list(KEYS), {key: True for key in KEYS}
                self.draw()
                return do('Skin.Reset(%s)' % name for name in SETTINGS)
            base, n = control // 10 * 10, control % 10
            if base == ROW:
                key = self.parts[n]
                self.on[key] = not self.on[key]
                self.draw()
                do(['Skin.Reset(%s)' % OFF[key] if self.on[key] else 'Skin.SetBool(%s)' % OFF[key]])
            elif base in (UP, DOWN):
                self.parts, to = moved(self.parts, n, -1 if base == UP else 1)
                self.draw()
                self.setFocusId(base + to)      # the arrow goes along with its part
                do(keep(self.parts))

        def onAction(self, action):
            if action.getId() in (9, 10, 92):
                self.close()

    page = Page(WINDOW, path, 'Default', '1080i')
    page.doModal()
    del page
