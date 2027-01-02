"""Settings, Customisation, Video controls (Version 1.7, approved board custom-10): what shows while a film plays. The page is drawn by ui/controlspage.py, the player by ui/player.py.

Everything is kept in Kodi's skin settings, so the player and the example on the page follow at the press. Nothing set = as it always was, which is also what "Reset to defaults" brings back.
Ids on the page: Back 9900, Skip by 9910 + n, Hide buttons after 9914 + n, the switches 9920 + n, Reset 9950. Python 3.8."""
WINDOW = 'IOSWinVideoControls.xml'
BACK, SKIP_ID, HIDE_ID, ROW, RESET_ID = 9900, 9910, 9914, 9920, 9950
SKIP = 'Kodi.Controls.Skip'             # '' = 10 s, and the Left and Right keys keep their own Skip steps; '15' or '30': the two round buttons and those keys
SKIPS = ('', '15', '30')
HIDE = 'OSD_Timeout'                    # player_osd.py: seconds, 0 = never
HIDES, HIDE_FRESH = ('3', '5', '10', '0'), '3'
HIDE_KNOWN = ('ios_osd_timeout_default', 'ios_osd_timeout_3')      # player_osd.py puts its first value there once, and moves an old 5 to 3 once: not over a choice made here
TEXT_KNOWN = 'ios_osd_info_default'     # ... and switches the description off once
NO_NEXT, NO_SPEED, NO_PICTURE, NO_CONTINUE = ('Kodi.Controls.No' + name for name in ('Next', 'Speed', 'Picture', 'Continue'))
NO_INTRO = 'Stream.NoSkipIntro'         # the same switch as in Streaming
NO_ART, NO_TEXT = 'OSD.InfoOverlay.DisableLandscapeOnInfo', 'OSD.InfoOverlay.DisablePlotRatingsOnInfo'
SWITCHES = (('Next Episode button', NO_NEXT), ('Skip intro button', NO_INTRO), ('Playback speed button', NO_SPEED), ('Video settings button', NO_PICTURE), ('Continue Watching', NO_CONTINUE),
            ('Artwork when paused', NO_ART), ('Description & rating when paused', NO_TEXT))      # set = off
RESET = (tuple('Skin.Reset(%s)' % name for name in (SKIP, NO_NEXT, NO_INTRO, NO_SPEED, NO_PICTURE, NO_CONTINUE, NO_ART))
         + ('Skin.SetString(%s,%s)' % (HIDE, HIDE_FRESH), 'Skin.SetBool(%s)' % NO_TEXT) + tuple('Skin.SetBool(%s)' % name for name in HIDE_KNOWN + (TEXT_KNOWN,)))


def skip_is(seconds):
    """The condition for one of SKIPS."""
    text = 'Skin.String(%s' % SKIP
    return '%s,%s)' % (text, seconds) if seconds else '![%s]' % ' | '.join('%s,%s)' % (text, other) for other in SKIPS if other)


def skip_seconds(xbmc):
    """The number somebody chose; 0 while nobody did."""
    return next((int(s) for s in SKIPS if s and xbmc.getCondVisibility(skip_is(s))), 0)


def first(seconds, known):
    """What player_osd.py does the first time a film plays, done as the page opens: else it would show no number, and change one that is chosen here. seconds: OSD_Timeout as it is;
    known(setting): it is set."""
    out = []
    if (not seconds and not known(HIDE_KNOWN[0])) or (seconds == '5' and not known(HIDE_KNOWN[1])):
        out.append('Skin.SetString(%s,%s)' % (HIDE, HIDE_FRESH))
    if not known(TEXT_KNOWN):
        out.append('Skin.SetBool(%s)' % NO_TEXT)
    return out + ['Skin.SetBool(%s)' % name for name in HIDE_KNOWN + (TEXT_KNOWN,) if not known(name)]


def show():
    import xbmc
    import xbmcaddon
    import xbmcgui
    path = xbmcaddon.Addon('service.kodi.ios.bootstrap').getAddonInfo('path')
    known = {'ios_osd_timeout_default': xbmc.getCondVisibility('Skin.HasSetting(ios_osd_timeout_default)'), 'ios_osd_timeout_3': xbmc.getCondVisibility('Skin.HasSetting(ios_osd_timeout_3)'),
             'ios_osd_info_default': xbmc.getCondVisibility('Skin.HasSetting(ios_osd_info_default)')}
    for action in first(xbmc.getInfoLabel('Skin.String(OSD_Timeout)'), known.get):
        xbmc.executebuiltin(action, True)

    class Page(xbmcgui.WindowXMLDialog):      # every press but Back is in the page itself
        def onInit(self):
            self.setFocusId(SKIP_ID + next((n for n, s in enumerate(SKIPS) if xbmc.getCondVisibility(skip_is(s))), 0))

        def onClick(self, control):
            if control == BACK:
                self.close()

        def onAction(self, action):
            if action.getId() in (9, 10, 92):
                self.close()

    page = Page(WINDOW, path, 'Default', '1080i')
    page.doModal()
    del page
