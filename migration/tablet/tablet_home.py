"""Sideways Home on a tablet follows the person's own rows (Settings > Customisation > Rows), as the PC's does. Compatible with Kodi's embedded Python 3.8.

The package's page tablet/Home.xml has the title of every row in it, and tablet/Includes_Portrait.xml beside it the lists that fill them. A changed row was written only for the upright
page, so held sideways the old rows stayed. Now both are drawn again here, with the steps of home_rows.py (it is the PC's page) and then the tablet's own. Those are in this file, and
scripts/tablet_pages.py makes the package's page with the same ones. The page and its lists are only ever written together.

RunScript(service.kodi.windows.bootstrap,home_rows)         after a change (portrait.refresh_rows)
RunScript(service.kodi.windows.bootstrap,home_rows,start)   at the start of a tablet whose rows were changed once (page_turn.rows_at_start): an update brings the package's page back"""
import os
from pathlib import Path
import re
import xml.etree.ElementTree as ET

BUILD = 'tablet_build'          # not home_rows.BUILD: that folder says "this is a PC" to customise_rows.py
PAGES = ('tablet/Home.xml', 'tablet/Includes_Portrait.xml')
STOCK = '1080i/Home.xml'        # Fuse's own Home, which a phone package leaves as it is; a PC puts it aside


def open_tabs(text, open_rows):
    """Home with Movies or TV chosen before it opens (the tablet was turned there, or the tab was tapped on Library or Search): it does what a tap on that tab does. On a PC
    a thread of the Windows service marks both tabs (tab_rows.first_tabs); a tablet has none, and both stayed empty (seen on Android, run 53110472856)."""
    lines = ''
    for tab in ('movies', 'tv'):
        here = 'String.IsEqual(Window(Home).Property(Portrait.Tab),%s)' % tab
        for condition, action in [('', 'SetProperty(Portrait.Seen.%s,1,home)' % tab)] + open_rows(tab):
            lines += '<onload condition="%s">%s</onload>' % (here + (' + ' + condition if condition else ''), action)
    if text.count('<controls>') != 1 or 'Portrait.Seen.movies' not in text:
        raise ValueError('The wide Home has a new form')
    return text.replace('<controls>', lines + '<controls>')


ANCHOR = '9097'       # windows/ui/wheel.py: the button nobody sees, on which Home opens


def no_ring_yet(text):
    """Home opens with nothing chosen. On a PC its unseen first button hands on to the Home tab, and the white ring stands there; on a tablet that ring stood on Home while
    Movies was open, with no key pressed (run 53125993406). The button keeps its arrows, so the first arrow of a keyboard or a pad still leads to the tabs."""
    start = text.find('<control type="button" id="%s">' % ANCHOR)
    end = text.find('</control>', start)
    block = text[start:end]
    if start < 0 or '<defaultcontrol>%s</defaultcontrol>' % ANCHOR not in text or '<onfocus' not in block or '<onright>' not in block:
        raise ValueError('The first button of the wide Home has a new form')
    return text[:start] + re.sub(r'<onfocus[^>]*>[^<]*</onfocus>', '', block) + text[end:]


EXIT = 'RunScript(service.kodi.windows.bootstrap,exit)'


def no_power_button(text):
    """The page without the Exit ring in its top bar and the Exit row of the menu at the side (two buttons: the sign, and the word of the open menu): an app on a tablet is
    left by the system's own gesture. Also no arrow leads to it any more."""
    if EXIT not in text:
        return text
    root = ET.fromstring(text)
    parents = {child: parent for parent in root.iter() for child in parent}
    buttons = [n for n in root.iter('control') if any((c.text or '').strip() == EXIT for c in n.findall('onclick'))]
    gone = {button.get('id') for button in buttons}
    for button in buttons:
        ring = button
        while ring is not None and not any((i.findtext('texture') or '').endswith('power.png') for i in ring.iter('control')):
            ring = parents.get(ring)
        if ring is None or any(c.get('id') not in gone | {None} for c in ring.iter('control')):
            raise ValueError('The Exit ring has a new form: it shares its group with other buttons')
        if ring in list(parents[ring]):      # not with its twin yet
            parents[ring].remove(ring)
    for node in list(root.iter()):
        for child in list(node):
            if child.tag in ('onleft', 'onright', 'onup', 'ondown') and (child.text or '').strip() in gone:
                node.remove(child)
    to_the_edge(root)
    return ET.tostring(root, encoding='unicode')


BELL, GEAR, STEP = '9207', '9206', 96       # windows/ui/header.py: the bell, Settings, then Power, each 96 further right


def to_the_edge(root):
    """The bell and Settings move up into the place that Power leaves, so that the bar ends where the page does."""
    parents = {child: parent for parent in root.iter() for child in parent}
    for ident in (BELL, GEAR):
        ring = next((n for n in root.iter('control') if n.get('id') == ident), None)
        if ring is None:
            continue
        if len([c for c in parents[ring].findall('control') if c.get('type') == 'button']) == 2:
            continue      # a row of the menu at the side (the sign, and the word of the open menu): it stays where it is
        while ring is not None and not (ring.get('type') == 'group' and ring.findtext('top') == '20' and int(ring.findtext('left') or 0) > 1500):
            ring = parents.get(ring)
        if ring is None:
            raise ValueError('The bell or Settings has a new place in the top bar')
        ring.find('left').text = str(int(ring.findtext('left')) + STEP)


P2P_WORDS = '$ADDON[service.kodi.windows.bootstrap 30007]'      # "No debrid service? A P2P VPN works too; ..." on the first start's sign-in page


def no_p2p_words(text):
    """The page without that sentence, in every language: a tablet has no P2P."""
    if P2P_WORDS not in text:
        return text
    new, count = re.subn(r'<control type="textbox">(?:(?!</?control).)*%s(?:(?!</?control).)*</control>' % re.escape(P2P_WORDS), '', text, flags=re.S)
    if P2P_WORDS in new:
        raise ValueError('The sentence about P2P has a new form')
    return new


COVER = re.compile(r'(<control type="image"[^>]*>\s*<left>0</left>\s*<top>0</top>\s*<width>1920</width>\s*)<bottom>0</bottom>((?:(?!</?control\b).)*?(?:white\.png|Property\([\w.]*[Gg]low\)\])</texture>)', re.S)
BELOW = 1600          # higher than every canvas (4:3 is 1440): what is too much falls off the screen


def cover_the_foot(name, text):
    """A card's plain dark cover and the poster's soft colours on it, down to the edge of the glass. An iPad keeps a strip free at its foot and the page ends above it, but Kodi does not cut there: a list
    behind the card was drawn on into the strip, and only there it could be seen. Nothing changes where the page is as high as the screen."""
    if not (name.startswith('Dialog') or '<window type="dialog"' in text[:300]):
        return text
    return COVER.sub(r'\g<1><height>%d</height>\2' % BELOW, text)


def finished(name, text, open_rows):
    """One of the two files as a tablet has it, from the PC's."""
    if name == 'Home.xml':
        text = no_ring_yet(open_tabs(text, open_rows))
    return cover_the_foot(name, no_p2p_words(no_power_button(text)))


def draw(skin, profile, lib, build, watch, trakt=False, temp=None):
    """{file under the skin: bytes}: sideways Home and its lists. Drawn as a PC's page at a phone's width, whatever this tablet is, as the package's maker does it. Nothing in the skin changes here.
    watch: the folder of plugin.video.kodi.ios.watch, which has the rows' first pictures; on Android and the iPad it does not lie beside the skin."""
    import sys
    import tablet
    sys.modules.pop('portrait', None)       # its sizes are reckoned while it loads
    here, tablet.here = tablet.here, lambda *_: None
    try:
        import home_rows
        import page_words
        import portrait
        before = portrait.ON_PC, portrait.SPORTS_TAB, page_words.pages
        portrait.ON_PC = portrait.SPORTS_TAB = True
        page_words.pages = lambda files, ids=None: files      # the last step names the words, out of the PC's list
        try:
            made = home_rows.draw(skin, profile, lib, build, trakt, original=Path(skin) / STOCK, beside=watch, temp=temp, colours=False,      # as scripts/tablet_pages.py
                                  finish=lambda name, text, steps: finished(name, text, steps['home'].open_rows))
        finally:
            portrait.ON_PC, portrait.SPORTS_TAB, page_words.pages = before
    finally:
        tablet.here = here
        sys.modules.pop('portrait', None)
    return {'tablet/' + name.split('/')[-1]: data for name, data in made.items()}


def again(skin, profile, lib, build, watch, trakt=False, temp=None):
    """Draw, write, note. -> the names that were different. The skin's list of our files learns these two first, so that the next update knows them as ours (skin_extras.py)."""
    import home_rows
    import skin_extras
    files = draw(skin, profile, lib, build, watch, trakt, temp)
    with skin_extras.drawing(skin, files):
        new = home_rows.write(skin, files)
    home_rows.remember(skin, profile, trakt, PAGES)
    return new


def main(word=''):
    import time
    import xbmc
    import xbmcaddon
    import xbmcgui
    import xbmcvfs
    import home_rows
    started = time.time()
    try:
        skin, profile, lib = home_rows._places()
        import page_turn
        import tablet
        if not (Path(skin) / PAGES[0]).is_file() or not tablet.here(True):
            return
        trakt = home_rows._trakt(xbmc)
        if word == 'start' and not home_rows.needed(skin, profile, trakt, PAGES, asked=True):
            return
        new = again(skin, profile, lib, os.path.join(os.path.dirname(os.path.abspath(__file__)), BUILD), xbmcaddon.Addon('plugin.video.kodi.ios.watch').getAddonInfo('path'), trakt, xbmcvfs.translatePath('special://temp/'))
    except Exception as error:      # Home stays as it is, its lists too
        xbmc.log('Kodi tablet rows: sideways Home not drawn again: %s %s' % (type(error).__name__, str(error)[:160]), xbmc.LOGERROR)
        return
    xbmc.log('Kodi tablet rows: sideways Home drawn again, %d files (%.1f s)' % (len(new), time.time() - started), xbmc.LOGINFO)
    if not new:
        return
    for _ in range(7200):      # a film goes on undisturbed
        if not xbmc.getCondVisibility('Player.HasVideo'):
            break
        if xbmc.Monitor().waitForAbort(1):
            return
    if page_turn.wide(xbmcgui):      # held upright these pages are not loaded; the next turn loads them
        xbmc.executebuiltin('ReloadSkin()')
