"""Settings, Customisation, Video Controls on a phone and an upright tablet (Version 1.7, approved board custom-10, "Phones"): what somebody chose, and the player that follows it.

The names and the values are the computer's (service.kodi.windows.bootstrap/video_controls.py; test_phone_controls.py holds the two together), so a tablet has one set of choices however it
is held. Everything is kept in Kodi's skin settings. Nothing set = as it always was. The page is phone_controls_page.py. Nothing here asks Kodi."""
import re
from xml.sax.saxutils import escape

SKIP = 'Kodi.Controls.Skip'             # '' = 10 s; '15' or '30'
SKIPS = ('', '15', '30')
HIDE = 'OSD_Timeout'                    # player_osd.py: seconds, 0 = never
HIDES, HIDE_FRESH = ('3', '5', '10', '0'), '3'
HIDE_KNOWN = ('ios_osd_timeout_default', 'ios_osd_timeout_3')      # player_osd.py puts its first value there once, and moves an old 5 to 3 once: not over a choice made here
TEXT_KNOWN = 'ios_osd_info_default'     # ... and switches the description off once
NO_NEXT, NO_SPEED, NO_PICTURE, NO_CONTINUE = 'Kodi.Controls.NoNext', 'Kodi.Controls.NoSpeed', 'Kodi.Controls.NoPicture', 'Kodi.Controls.NoContinue'
NO_INTRO = 'Stream.NoSkipIntro'         # the same switch as in Streaming
NO_ART, NO_TEXT = 'OSD.InfoOverlay.DisableLandscapeOnInfo', 'OSD.InfoOverlay.DisablePlotRatingsOnInfo'
SWITCHES = (('Next Episode button', NO_NEXT), ('Skip intro button', NO_INTRO), ('Playback speed button', NO_SPEED), ('Video settings button', NO_PICTURE), ('Continue Watching', NO_CONTINUE),
            ('Artwork when paused', NO_ART), ('Description & rating when paused', NO_TEXT))      # set = off
RESET = (tuple('Skin.Reset(%s)' % name for name in (SKIP, NO_NEXT, NO_INTRO, NO_SPEED, NO_PICTURE, NO_CONTINUE, NO_ART))
         + ('Skin.SetString(%s,%s)' % (HIDE, HIDE_FRESH), 'Skin.SetBool(%s)' % NO_TEXT) + tuple('Skin.SetBool(%s)' % name for name in HIDE_KNOWN + (TEXT_KNOWN,)))

EARLIER, LATER, NEXT, SPEED, PICTURE, CONTINUE = 7111, 7113, 7103, 7121, 7124, 7142      # player_osd.py's buttons
ICON_GAP = 180                          # from one icon at the top right to the next


def skip_is(seconds):
    """The condition for one of SKIPS."""
    text = 'Skin.String(%s' % SKIP
    return '%s,%s)' % (text, seconds) if seconds else '![%s]' % ' | '.join('%s,%s)' % (text, other) for other in SKIPS if other)


# Written out: scripts/skin_setting_names.py reads from here which settings a package asks for.
OFF = {NO_NEXT: 'Skin.HasSetting(Kodi.Controls.NoNext)', NO_INTRO: 'Skin.HasSetting(Stream.NoSkipIntro)', NO_SPEED: 'Skin.HasSetting(Kodi.Controls.NoSpeed)',
       NO_PICTURE: 'Skin.HasSetting(Kodi.Controls.NoPicture)', NO_CONTINUE: 'Skin.HasSetting(Kodi.Controls.NoContinue)',
       NO_ART: 'Skin.HasSetting(OSD.InfoOverlay.DisableLandscapeOnInfo)', NO_TEXT: 'Skin.HasSetting(OSD.InfoOverlay.DisablePlotRatingsOnInfo)'}


def off(name):
    return OFF[name]


def first(seconds, known):
    """What player_osd.py does the first time a film plays, done as the page opens: else the page would show no number, and the player change one that is chosen here. seconds: OSD_Timeout
    as it is; known(setting): it is set."""
    out = []
    if (not seconds and not known(HIDE_KNOWN[0])) or (seconds == '5' and not known(HIDE_KNOWN[1])):
        out.append('Skin.SetString(%s,%s)' % (HIDE, HIDE_FRESH))
    if not known(TEXT_KNOWN):
        out.append('Skin.SetBool(%s)' % NO_TEXT)
    return out + ['Skin.SetBool(%s)' % name for name in HIDE_KNOWN + (TEXT_KNOWN,) if not known(name)]


def once(pattern, new, xml, times=1):
    """Every place is known: a player that looks otherwise is a mistake of ours, seen by the test and never half done on a phone (player() gives the page back as it came)."""
    xml, count = re.subn(pattern, new, xml, flags=re.S)
    if count != times:
        raise ValueError('The player has %d of %s' % (count, pattern[:60]))
    return xml


def _chosen(xml):
    see = lambda condition: '<visible>%s</visible>' % escape(condition)
    slide = '<animation effect="slide" end="%d,0" time="0" condition="%s">Conditional</animation>' % (ICON_GAP, off(NO_SPEED))
    for ident, extra in ((SPEED, see('!' + off(NO_SPEED))), (PICTURE, see('!' + off(NO_PICTURE)) + slide)):      # the button and its picture; the gear takes the place of the speed
        xml = once(r'(<control type="button" id="%d">(?:(?!</control>).)*)</control>(<control type="image">(?:(?!</control>).)*)</control>' % ident,
                   lambda m, more=extra: '%s%s</control>%s%s</control>' % (m.group(1), more, m.group(2), more), xml)
    xml = once(r'</visible>(<control type="button" id="%d">)' % NEXT, lambda m: ' + !%s</visible>%s' % (off(NO_NEXT), m.group(1)), xml)
    xml = once(r'(<control type="button" id="%d">(?:(?!</control>).)*)</control>' % CONTINUE, lambda m: m.group(1) + see('!' + off(NO_CONTINUE)) + '</control>', xml)
    for way in (-1, 1):
        xml = once(r'<onclick>Seek\(%d\)</onclick>' % (10 * way), ''.join('<onclick condition="%s">Seek(%d)</onclick>' % (escape(skip_is(s)), way * int(s or 10)) for s in SKIPS), xml)
    return once(r'<control type="label">(?:(?!</control>).)*<label>\$NUMBER\[10\]</label></control>',
                lambda m: ''.join(m.group(0).replace('$NUMBER[10]</label>', '$NUMBER[%s]</label>%s' % (s or 10, see(skip_is(s)))) for s in SKIPS), xml, 2)


def player(xml):
    """VideoOSD.xml with what somebody switched off gone, without a gap, and the two round buttons skipping as far as chosen. Nothing chosen: the same player as before."""
    try:
        return _chosen(xml)
    except ValueError:
        return xml
