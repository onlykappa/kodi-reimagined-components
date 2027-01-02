"""The TV's keys, made from the PC's (migration/windows/keymaps/desktop.xml), so what the two share stays the same: the player's arrows, Back on Home, Library and Search, a held Back.

Left out: everything for a mouse, and what is for typing on a PC's keyboard (Return as "done" in a text box: on a remote it must press the on-screen key; Ctrl; V for a film on another TV).
Added: Android's Back key wherever Backspace has a meaning, the remote's menu key, and Back out of the on-screen keys."""
import xml.etree.ElementTree as ET

TYPING = (('VirtualKeyboard', None), ('window1105', 'return'), ('window1105', 'enter'), ('global', 'v'), ('global', 'm'))      # (window, key); None: the whole window
NEEDED = (('FullscreenVideo', 'up', 'OSD'), ('FullscreenVideo', 'backspace', 'Stop'), ('Home', 'backspace', None), ('busydialog', 'backspace', None))


def remote(source):
    """The keymap as text. `source`: the PC's keymap as text."""
    root = ET.fromstring(source)
    for window in list(root):
        for device in list(window):
            if device.tag == 'mouse':
                window.remove(device)
                continue
            for key in list(device):
                if key.get('mod') or (window.tag, key.tag) in TYPING:
                    device.remove(key)
            back, other = device.find('backspace'), device.find('browser_back')
            if device.tag == 'keyboard' and back is not None and other is None:
                ET.SubElement(device, 'browser_back').text = back.text
            if not len(device):
                window.remove(device)
        if not len(window) or (window.tag, None) in TYPING:
            root.remove(window)
    ET.SubElement(root.find('global/keyboard'), 'menu').text = 'ContextMenu'
    # A remote's Back and a keyboard's Backspace are the same key to Kodi on Android. Kodi's own map deletes a letter with it, so a remote could not leave the on-screen keys; they have their
    # own delete key.
    keys = ET.SubElement(ET.SubElement(root, 'VirtualKeyboard'), 'keyboard')
    for name in ('backspace', 'browser_back'):
        ET.SubElement(keys, name).text = 'Back'
    for window, key, says in NEEDED:
        found = [k.text for w in root.findall(window) for k in w.findall('keyboard/' + key)]
        if len(found) != 1 or says and found != [says]:
            raise ValueError("The PC's keys changed: look at scripts/tv_keys.py again (%s %s: %s)" % (window, key, found))
    return ET.tostring(root, encoding='unicode')


# The Siri remote has numbers of its own in Kodi (system/keymaps/customcontroller.SiriRemote.xml): 1 up, 2 down, 3 left, 4 right, 5 press, 6 Back, 7 hold, 8 to 11 a swipe up, down, left, right.
SIRI = {'up': (1, 8), 'down': (2, 9), 'left': (3, 10), 'right': (4, 11), 'return': (5,), 'backspace': (6,)}


def siri(source):
    """The same keys for the Siri remote, read after Kodi's own table. `source`: the PC's keymap as text."""
    root, out = ET.fromstring(remote(source)), ET.Element('keymap')
    for window in root:
        found = [(number, key.text) for key in window.findall('keyboard/*') for number in SIRI.get(key.tag, ())]
        if window.tag == 'FullscreenVideo':
            found += [(5, 'OSD'), (7, 'OSD')]      # Kodi pauses with a press; Play / Pause has a key of its own
        if window.tag == 'Home':
            found += [(6, 'Back')]      # the page itself says where it goes (tv_payload.home_back); Kodi hands it over since tv_back_patch.py
        if window.tag == 'global':
            found += [(27, 'noop'), (28, 'noop')]      # Kodi's own pages for live TV
        if found and window.tag != 'VirtualKeyboard':      # Apple's own keys write the text there
            keys = ET.SubElement(ET.SubElement(out, window.tag), 'customcontroller', name='SiriRemote')
            for number, says in sorted(dict(found).items()):
                ET.SubElement(keys, 'button', id=str(number)).text = says
    return ET.tostring(out, encoding='unicode')
