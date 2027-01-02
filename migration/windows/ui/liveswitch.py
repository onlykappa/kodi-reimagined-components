"""Windows-only: "Live TV / Sports" at the top left of the Live page and of Sports (board v1.7/anime-02, part 3), there only while Sports is not in the menu. The grey line under the page's name
makes room to its right. The pages are windows of their own, so the other one opens after this one has closed (home.close_first, by the caller)."""
import xml.etree.ElementTree as ET

import portrait as p
import menuorder

LIVE, SPORTS = 9251, 9252
ON = {'sports': menuorder.ON['live'] + ' + !' + menuorder.BOTH,       # Live stands in the menu, so Sports does not
      'live': menuorder.ON['live'] + ' + !' + menuorder.BOTH + ' + String.IsEmpty(Window().Property(solo))'}      # Sports' own Live channels is the same window: no switch there
X, W, H, ROOM = 72, 150, 54, 340          # one half; what the grey line moves over
ACTIONS = {'live': 'RunScript(service.kodi.ios.bootstrap,live)', 'sports': 'RunScript(service.kodi.ios.bootstrap,sports)'}


def control(page, y, down):
    """The switch on `page` ('live' or 'sports'); `down`: what stands under it."""
    body = p.surface(X, y, 2 * W + 12, H + 10, 'pill_%d.png' % (H + 10), p.SURFACE, (H + 10) // 2)
    for n, (key, ident, words) in enumerate((('live', LIVE, 'Live TV'), ('sports', SPORTS, 'Sports'))):
        x, here = X + 5 + n * (W + 2), 'Control.HasFocus(%d)' % ident
        if key == page:
            body += p.surface(x, y + 5, W, H, 'pill_%d.png' % H, 'FF48484A', H // 2)
        body += p.surface(x, y + 5, W, H, 'focus_26.png', 'FFFFFFFF', 26, '<visible>%s</visible>' % here)
        body += p.label(x, y + 5, W, H, '[B]%s[/B]' % words, 'wd_caption', p.WHITE if key == page else 'FFC7C7CC', 'center', '<scroll>false</scroll>')
        body += ('<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label></label><texturefocus /><texturenofocus />'
                 '<onclick>%s</onclick><onup>%d</onup><ondown>%d</ondown><on%s>%d</on%s></control>'
                 % (ident, x, y + 5, W, H, 'noop' if key == page else ACTIONS[key], 9301 + menuorder.IDS['live'], down, 'left' if n else 'right', LIVE if n else SPORTS, 'left' if n else 'right'))
    return ET.fromstring('<control type="group"><visible>%s</visible>%s</control>' % (ON[page], body))


def own(page):
    return LIVE if page == 'live' else SPORTS


def downs(page, down):
    """Where Down from the menu goes: the switch while it is there."""
    return [(ON[page], own(page)), ('', down)]


def make_room(label, page):
    ET.SubElement(label, 'animation', effect='slide', start='0,0', end='%d,0' % ROOM, time='0', condition=ON[page]).text = 'Conditional'
