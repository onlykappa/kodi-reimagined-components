"""The menu at the side on the pages that are not Home: Library, Search, Live, Sports and the Menu page (board v1.7/custom-03: it stands wherever the bar on top stands).

The app cannot draw these pages again as it does Home (home_rows.py), so each carries both menus and the skin's switch says which one is there. Nothing chosen: the switch is off, the bar on top is
what it was, and nothing here is seen. With the switch on the bar is gone and the page stands beside the narrow menu, a little smaller (ZOOM) so that its right edge and its foot stay where they are."""
from pathlib import Path
import xml.etree.ElementTree as ET

import home
import menuorder
import portrait as p
import sidemenu
import wheel

SIDE = 'Skin.HasSetting(%s)' % menuorder.mo.SIDE
PAGES = {'Custom_1103_Hub.xml': 'library', 'Custom_1105_Search.xml': 'search', 'IOSLive.xml': 'live', 'IOSSports.xml': 'sports', 'IOSWinTabs.xml': None}
SCREENS = ('IOSLive.xml', 'IOSSports.xml', 'IOSWinTabs.xml')      # windows of their own that hold the screen: closed before another one opens
BASE, FOOT = 9341, (9257, 9256, 9259)
MARK = 'windows-side-menu'
M, RIGHT, LEFT = 72, 1848, 168
ZOOM = 100.0 * (RIGHT - LEFT) / (RIGHT - M)
RINGS = ('9206', '9207', '9209')
TAKES = {'edit', 'button', 'togglebutton', 'radiobutton', 'list', 'fixedlist', 'wraplist', 'panel', 'slider', 'spincontrol'}


def _bar(root):
    """The pieces of the bar on top: the glass, the tabs and the rings."""
    parents = {c: q for q in root.iter() for c in q}
    mine = {str(home.NAV_BASE + place) for place, _, _, _ in home.TABS} | set(RINGS)
    held = lambda node: {c.get('id') for c in node.iter('control') if c.get('id')}
    out = []
    for button in [c for c in root.iter('control') if c.get('id') in mine]:
        node = button
        while parents[node].tag == 'control' and held(parents[node]) <= {button.get('id')}:
            node = parents[node]
        out.append(node)
    glass = [c for c in root.iter('control') if (c.findtext('texture') or '').endswith('glass_96.png') and c.findtext('left') == str(menuorder.LEFT0 - 18)]
    if len(glass) != 1 or len(out) < len(home.TABS):
        raise ValueError('the bar on top is not what it was: %d glass, %d buttons' % (len(glass), len(out)))
    return glass + out


def _enter(root):
    """Right from the menu goes where Down from the bar goes."""
    tab = next(c for c in root.iter('control') if c.get('id') == str(home.NAV_BASE))
    return ''.join('<onright%s>%s</onright>' % (' condition="%s"' % p.e(line.get('condition')) if line.get('condition') else '', line.text) for line in tab.findall('ondown'))


def _ways_out(root, bar, own):
    """Left from where a page begins opens the menu, also where an earlier step gave it the button that takes lost focus (dpad.py); Back that went to the bar goes to the menu."""
    above = {c for node in bar for c in node.iter()}
    tabs = {str(home.NAV_BASE + place): str(BASE + place) for place, _, _, _ in home.TABS}
    for node in [c for c in root.iter('control') if c not in above and c.get('type') in TAKES and c.get('id') or c.get('type') == 'grouplist' and c.findtext('orientation') == 'horizontal']:      # in such a row Left of its first button is Left of the row
        lefts = node.findall('onleft')
        ends = [line for line in lefts if not line.get('condition')]
        if not ends or all(line.text in (node.get('id'), 'noop', str(wheel.ANCHOR), *tabs) for line in ends):
            way = ET.Element('onleft', condition=SIDE)
            way.text = str(own)
            node.insert(list(node).index(ends[0]) if ends else len(node), way)
        for line in node.findall('onback'):
            if line.text in tabs:
                way = ET.Element('onback', condition=' + '.join(w for w in (SIDE, '[%s]' % line.get('condition') if line.get('condition') else '') if w))
                way.text = str(own)
                node.insert(list(node).index(line), way)


def place(text, name):
    active = PAGES[name]
    root = ET.fromstring(text)
    controls = root.find('controls')
    ids = {key: BASE + number for number, key, _, _ in home.TABS}
    own = ids[active or 'home']
    bar, into = _bar(root), _enter(root)
    _ways_out(root, bar, own)
    for node in bar:
        ET.SubElement(node, 'visible').text = '!' + SIDE
    kept = [c for c in controls if c.tag is ET.Comment or c.get('type') == 'image' and c.findtext('width') in ('1920', '100%')]
    edge = [c for c in controls if c.get('type') == 'scrollbar' or c.findtext('width') == '560' or c.findtext('width') == '1080' and c.findtext('left') == '420']      # the drag bar, the TV's corner button and Kodi's own bar stay
    page = [c for c in controls if c not in kept + edge]
    for node in page + edge:
        controls.remove(node)
    near = ET.fromstring('<control type="group"><left>0</left><top>0</top><width>1920</width><height>1080</height>'
                         '<animation effect="slide" start="0,0" end="%d,0" time="180" tween="cubic" easing="out" condition="%s + %s">Conditional</animation>'
                         '<animation effect="zoom" start="100" end="%.2f" center="%d,1080" time="0" condition="%s">Conditional</animation></control>'
                         % (sidemenu.MOVE, SIDE, sidemenu.opened(ids, FOOT), ZOOM, RIGHT, SIDE))
    near.extend(page)
    controls.append(near)
    controls.extend(edge)
    rail = ET.fromstring(sidemenu.rail(ids, {active: 'true'} if active else {}, home.page_actions(active), into, foot=FOOT))
    ET.SubElement(rail, 'visible').text = SIDE
    if name in SCREENS:
        home.close_first([rail])
    controls.append(rail)
    controls.insert(0, ET.Comment(MARK))
    return ET.tostring(root, encoding='unicode')


def install(skin):
    done = []
    for name in PAGES:
        target = Path(skin) / '1080i' / name
        text = target.read_text(encoding='utf-8') if target.is_file() else MARK
        if MARK not in text:
            target.write_text(place(text, name), encoding='utf-8')
            done.append(name)
    return done
