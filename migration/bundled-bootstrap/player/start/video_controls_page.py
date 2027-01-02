"""Settings, Customisation, Video Controls on a phone and an upright tablet (board v1.7/custom-10): RunScript(service.kodi.ios.bootstrap,video_controls_page). The page is drawn by
resources/lib/phone_controls_page.py and keeps every choice itself; here is only what a page cannot do. A tablet held sideways has the computer's page (`custom`, migration/tablet)."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'resources', 'lib'))
LEAVE = (9, 10, 92, 110, 216, 247, 257, 275)


def main():
    import xbmc
    import xbmcgui
    import phone_controls as v
    import phone_controls_page as look
    import tool_windows
    known = {'ios_osd_timeout_default': xbmc.getCondVisibility('Skin.HasSetting(ios_osd_timeout_default)'), 'ios_osd_timeout_3': xbmc.getCondVisibility('Skin.HasSetting(ios_osd_timeout_3)'),
             'ios_osd_info_default': xbmc.getCondVisibility('Skin.HasSetting(ios_osd_info_default)')}
    for action in v.first(xbmc.getInfoLabel('Skin.String(OSD_Timeout)'), known.get):
        xbmc.executebuiltin(action, True)

    class Page(xbmcgui.WindowXMLDialog):
        def onInit(self):
            for key, words in look.texts().items():
                self.setProperty(key, words)

        def onClick(self, control):
            if control == look.BACK:
                return self.close()
            self.setProperty('vc.shows', 'paused' if control in look.PAUSED_ROWS else '')      # the example shows what was pressed

        def onAction(self, action):
            if action.getId() in LEAVE:
                self.close()

    tool_windows.show(Page, look.WINDOW)


if __name__ == '__main__':
    main()
