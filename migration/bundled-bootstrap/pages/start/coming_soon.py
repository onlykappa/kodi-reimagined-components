"""RunScript(service.kodi.ios.bootstrap,coming_soon,p2p|upscale): what a phone does not have yet (board v1.5/mobile-11)."""
import sys

import xbmc
import xbmcaddon
import xbmcgui
import page_turn
from reimagined_words import t

PAGES = {'p2p': ('P2P', 'P2P will arrive in a later update.'), 'upscale': ('AI Upscale', 'AI Upscale will arrive in a later update.')}


class Page(xbmcgui.WindowXMLDialog):
    def onClick(self, control):
        if control in (9001, 9611):
            self.close()

    def onAction(self, action):
        if action.getId() in (9, 10, 92):
            self.close()


def run(which):
    name, line = PAGES.get(which, PAGES['p2p'])
    path = xbmcaddon.Addon('service.kodi.ios.bootstrap').getAddonInfo('path')
    for page in page_turn.each(xbmc, xbmcgui, lambda last: Page('IOSComingSoon.xml', path, 'Default', '1080i')):
        page.setProperty('soon.name', t(name))
        page.setProperty('soon.line', t(line))
        page.doModal()


run(sys.argv[1] if len(sys.argv) > 1 else 'p2p')
