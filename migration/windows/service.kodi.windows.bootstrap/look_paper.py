"""Light or dark (boards v1.7/look-02 and custom-03b). Compatible with Kodi's embedded Python 3.8.

What is chosen is the skin string Look.Paper: auto, light, dark, or nothing (the app as it always was: dark). Light is a colour theme of the skin (colors/light.xml, made by ui/paper.py); Kodi loads
the skin once more for it, so that is done only when no window of ours and no film is open."""
import json

KEY, THEME, DARK = 'Look.Paper', 'light', 'SKINDEFAULT'
CHOICES = (('auto', 'Automatic'), ('light', 'Light'), ('dark', 'Dark'))
SETTING = 'lookandfeel.skincolors'
WINDOWS = r'Software\Microsoft\Windows\CurrentVersion\Themes\Personalize'
FREE = '!System.HasActiveModalDialog + !Player.HasVideo + !Window.IsVisible(startup)'


def system_light():
    """Is this computer set to light? Windows says it for apps."""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, WINDOWS) as key:
            return winreg.QueryValueEx(key, 'AppsUseLightTheme')[0] == 1
    except (ImportError, OSError):
        return False


def chosen(kodi):
    """'auto', 'light', 'dark' or '' (nothing chosen)."""
    said = kodi.getInfoLabel('Skin.String(%s)' % KEY)
    return said if said in dict(CHOICES) else ''


def choose(kodi, key):
    kodi.executebuiltin('Skin.SetString(%s,%s)' % (KEY, key))


def reset(kodi):
    kodi.executebuiltin('Skin.Reset(%s)' % KEY)


def is_light(choice, system=system_light):
    return choice == 'light' or choice == 'auto' and system()


def _ask(kodi, method, **params):
    return json.loads(kodi.executeJSONRPC(json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params})) or '{}').get('result')


def drawn(kodi):
    return (_ask(kodi, 'Settings.GetSettingValue', setting=SETTING) or {}).get('value') or DARK


def apply(kodi, system=system_light):
    """Makes the app light or dark when it is not yet. True when it was changed. A theme of the skin that is not ours stays: a person set it in Kodi's own settings."""
    now, want = drawn(kodi), THEME if is_light(chosen(kodi), system) else DARK
    if now == want or now not in (THEME, DARK) or not kodi.getCondVisibility(FREE):
        return False
    return bool(_ask(kodi, 'Settings.SetSettingValue', setting=SETTING, value=want))


def watch(kodi, monitor, log, pause=2):
    """Draws what was chosen once the Colour page and what is under it are closed, and follows the computer for Automatic. Kodi is asked for one word every two seconds, and more only when the
    answer is another one than the app is drawn in."""
    was = None
    while not monitor.waitForAbort(pause):
        try:
            want = is_light(chosen(kodi))
            if want != was:
                if apply(kodi):
                    log('light or dark: now %s' % ('light' if want else 'dark'))
                if drawn(kodi) != (DARK if want else THEME):
                    was = want
        except Exception as error:      # noqa: BLE001  a look never stops the app
            log('light or dark: %s' % error)
