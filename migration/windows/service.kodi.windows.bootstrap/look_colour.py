"""Settings > Reimagined settings > Customisation > Colour (board v1.7/look-02; window: migration/windows/ui/colourpage.py). Compatible with Kodi's embedded Python 3.8.

What is chosen is kept in four skin strings, which the variables of ui/lookcolour.py read: Look.Colour (the key), Look.Fill (buttons), Look.Text (links, marks and small words on dark) and Look.Word
(a word on a filled button). All four empty: nothing is chosen, and the app looks as it always did; that is not the same as Blue, which fills Play and the page you are on."""
import look_paper
import page_memory
from shared import t

# Board v1.7/look-02, measured by the Designer: (key, name, fill, word on it, links and small words on dark). In light the last one is another code: ui/paper.py has them.
COLOURS = (('red', 'Red', 'E5383B', 'FFFFFF', 'FF6961'), ('orange', 'Orange', 'E8700A', 'FFFFFF', 'FF9F0A'), ('yellow', 'Yellow', 'FFD60A', '000000', 'FFD60A'),
           ('green', 'Green', '248A3D', 'FFFFFF', '30D158'), ('teal', 'Teal', '00809A', 'FFFFFF', '40C8E0'), ('blue', 'Blue', '0A84FF', 'FFFFFF', '4FA8FF'),
           ('purple', 'Purple', '8E44E0', 'FFFFFF', 'C77DFF'), ('pink', 'Pink', 'D9366F', 'FFFFFF', 'FF6B9D'), ('grey', 'Grey', '636366', 'FFFFFF', 'C7C7CC'))
KEY, FILL, TEXT, WORD = 'Look.Colour', 'Look.Fill', 'Look.Text', 'Look.Word'
FIRST, RESET, BACK = 9400, 9890, 9001      # the nine colours are 9400 to 9408
PAPER = 9420      # Automatic, Light, Dark
# What the small picture of the app shows: (window property, with a colour chosen, with nothing chosen)
SHOWN = (('co.fill', 'fill', 'FFFFFFFF'), ('co.word', 'word', 'FF000000'), ('co.pill', 'fill', 'FF2C2C2E'), ('co.pillword', 'word', 'FF4FA8FF'), ('co.text', 'text', 'FF4FA8FF'))
# The same in light, and what is round it. Written small, so the page shows them as they are, whatever the app is in now (ui/paper.py).
LIGHT = {'FFFFFFFF': 'FF000000', 'FF000000': 'FFFFFFFF', 'FF2C2C2E': 'FFE5E5EA', 'FF4FA8FF': 'FF0063CC'}
TEXT_LIGHT = {'FF6961': 'C9252D', 'FF9F0A': 'B35300', 'FFD60A': '856800', '30D158': '1F7A35', '40C8E0': '00718A', '4FA8FF': '0063CC', 'C77DFF': '7A30C9', 'FF6B9D': 'C2255C', 'C7C7CC': '48484A'}
ROUND = {'co.card': ('FF1C1C1E', 'FFFFFFFF'), 'co.raise': ('FF2C2C2E', 'FFE5E5EA'), 'co.ink': ('FFFFFFFF', 'FF000000')}


def find(key):
    return next((dict(zip(('key', 'name', 'fill', 'word', 'text'), c)) for c in COLOURS if c[0] == key), None)


def chosen(kodi):
    """The colour that was picked, or None."""
    return find(kodi.getInfoLabel('Skin.String(%s)' % KEY))


def choose(kodi, key):
    colour = find(key)
    if colour is None:
        return reset(kodi)
    for name, value in ((KEY, key), (FILL, colour['fill']), (TEXT, colour['text']), (WORD, colour['word'])):
        kodi.executebuiltin('Skin.SetString(%s,%s)' % (name, value))


def reset(kodi):
    for name in (KEY, FILL, TEXT, WORD):
        kodi.executebuiltin('Skin.Reset(%s)' % name)
    look_paper.reset(kodi)


def preview(colour, light=False):
    """{window property: colour} of the small picture."""
    out = {name: pair[light] for name, pair in ROUND.items()}
    for name, part, usual in SHOWN:
        code = colour[part] if colour else usual
        if light:
            code = LIGHT[usual] if not colour else TEXT_LIGHT[code] if part == 'text' else code
        out[name] = code if len(code) == 8 else 'FF' + code
    return {name: code.lower() for name, code in out.items()}


def show():
    import xbmc
    import xbmcaddon
    import xbmcgui
    import xbmcvfs
    folder = xbmcvfs.translatePath('special://profile/addon_data/service.kodi.windows.bootstrap/')

    class Page(xbmcgui.WindowXMLDialog):
        start = None      # Kodi tells of the first focus before onInit has run (seen in Kodi, 2027-01-01)

        def onInit(self):
            seen = page_memory.load(folder).get('home') or {}
            self.setProperty('co.art', seen.get('art') or '')
            self.setProperty('co.title', seen.get('title') or '')
            self.picked = chosen(xbmc)
            self.paper, self.over = look_paper.chosen(xbmc), ''      # what was picked, and the one the ring is on
            self.start = self.place()
            self.moved = False
            self.draw(self.picked)
            self.setFocusId(self.start)

        def place(self):
            """The button of the chosen colour; Blue's when there is none."""
            return FIRST + next(n for n, c in enumerate(COLOURS) if c[0] == (self.picked['key'] if self.picked else 'blue'))

        def draw(self, colour):
            paper = look_paper.chosen(xbmc) if self.paper is None else self.paper
            for name, value in preview(colour, look_paper.is_light(self.over or paper)).items():
                self.setProperty(name, value)
            self.setProperty('co.picked', self.picked['key'] if self.picked else '')
            self.setProperty('co.paper', paper)

        def onFocus(self, ident):
            # The colour you are on is shown at once; until you move, the picture is the app as it is.
            if self.start is None:
                return
            if ident != self.start:
                self.moved = True
            on = FIRST <= ident < FIRST + len(COLOURS)
            self.over = look_paper.CHOICES[ident - PAPER][0] if PAPER <= ident < PAPER + len(look_paper.CHOICES) else ''
            self.draw(find(COLOURS[ident - FIRST][0]) if on and self.moved else self.picked)

        def onClick(self, ident):
            if FIRST <= ident < FIRST + len(COLOURS):
                choose(xbmc, COLOURS[ident - FIRST][0])
                self.picked = find(COLOURS[ident - FIRST][0])
                self.draw(self.picked)
            elif PAPER <= ident < PAPER + len(look_paper.CHOICES):
                self.paper = look_paper.CHOICES[ident - PAPER][0]
                look_paper.choose(xbmc, self.paper)
                self.draw(self.picked)
            elif ident == RESET:
                import switch_pages
                if switch_pages.ask_reset('colour'):
                    self.picked, self.moved, self.paper, self.over = None, False, '', ''
                    self.start = self.place()
                    self.draw(None)
                    self.setFocusId(self.start)
            elif ident == BACK:
                self.close()

        def onAction(self, action):
            if action.getId() in (9, 10, 92):
                self.close()
    window = Page('IOSWinColour.xml', xbmcaddon.Addon('service.kodi.ios.bootstrap').getAddonInfo('path'), 'Default', '1080i')
    window.doModal()
    del window
