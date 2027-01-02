"""Android only: sign-in links open in the phone's browser. Takes the place of the iPhone's native_open.py (android_payload.py).

Android is asked directly (android_java.py), because it then says whether an app took the address. Kodi's own StartAndroidActivity keeps that answer to itself: a phone
without a browser that is switched on showed nothing at all after a tap. Kodi's way is still the spare when Java cannot be reached."""
from urllib.parse import urlsplit

NEW_TASK = 0x10000000      # the browser stands on its own, beside Kodi
NO_APP = 'android.content.ActivityNotFoundException'


def allowed(address):
    """Only plain web addresses are handed to Android; a quote or a space would end Kodi's command early."""
    text = str(address or '')
    try:
        parsed = urlsplit(text)
    except ValueError:
        return False
    return parsed.scheme in ('https', 'http') and bool(parsed.hostname) and len(text) < 600 and not any(ord(c) < 33 or c in '"\\' for c in text)


def library(xbmcvfs=None):
    return True


def ask(address):
    """'taken', 'nobody', or the kind of error that kept us from asking. Never the address: it carries the sign-in."""
    try:
        import android_java
        with android_java.Java(android_java.kodis_env()) as java:
            page = java.static('android/net/Uri', 'parse', '(Ljava/lang/String;)Landroid/net/Uri;', address)
            wish = java.new('android/content/Intent', '(Ljava/lang/String;Landroid/net/Uri;)V', 'android.intent.action.VIEW', page)
            java.call(wish, 'addFlags', '(I)Landroid/content/Intent;', NEW_TASK)
            java.call(android_java.application(java), 'startActivity', '(Landroid/content/Intent;)V', wish)
        return 'taken'
    except Exception as error:
        kind = str(error).split(':')[0].strip()
        return 'nobody' if kind == NO_APP else kind if kind.startswith(('android.', 'java.')) and ' ' not in kind else type(error).__name__


def open_url(address):
    """False: not an address we open. True: Android was asked, and the person was told if no app could open it."""
    if not allowed(address):
        return False
    import xbmc
    answer = ask(str(address))
    xbmc.log('Kodi Android open link: ' + answer, xbmc.LOGINFO)
    if answer == 'nobody':
        import xbmcgui
        from reimagined_words import t
        xbmcgui.Dialog().ok('Kodi', t('The browser did not open. Turn on a browser such as Chrome in Android’s settings, then try again.'))
    elif answer != 'taken':
        xbmc.executebuiltin('StartAndroidActivity("","android.intent.action.VIEW","","%s")' % address)
    return True
