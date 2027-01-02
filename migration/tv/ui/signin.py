"""The TV's sign-in card, in place of the PC's (migration/windows/ui/signin.py) in the TV's copy: a picture for the phone's camera, the code beside it, and only buttons a remote needs. A TV
has no browser, so there is no "Open link" and no "Copy code". Same specs, window properties and control numbers as there; the picture comes from tv_code.py (property KodiTV.qr), and
without one the card shows the address in large letters."""
from pathlib import Path
import sys
sys.path.append(str(Path(__file__).resolve().parents[3] / 'scripts'))
import shared_files
sys.path.insert(0, str(shared_files.LIB))
import portrait as p
import signin_dialogs as sd

CARD_W, CARD_H, PAD, QR = 1180, 620, 60, 440
LEFT, WIDE = PAD + QR + 60, 1180 - (PAD + QR + 60) - PAD      # the column beside the picture
BUTTON_H = 72
PLACES = {'IOSSignInAllDebrid.xml': 'alldebrid.com/pin', 'IOSSignInDrive.xml': 'google.com/device', 'IOSSignInPremiumize.xml': 'premiumize.me/device', 'IOSSignInRealDebrid.xml': 'real-debrid.com/device',
          'IOSSignInSimkl.xml': 'simkl.com/pin', 'IOSSignInTMDb.xml': 'trakt.tv/activate', 'IOSSignInTorBox.xml': 'tor.box/link', 'IOSSignInTrakt.xml': 'trakt.tv/activate'}
NO_PICTURE = 'String.IsEmpty(Window().Property(KodiTV.qr))'


def window(spec):
    place, simple = PLACES[spec['file']], bool(spec.get('simple'))
    label = lambda y, h, text, font, color, extra='', align='left': p.label(LEFT, y, WIDE, h, text, font, color, align, extra)
    prop = lambda k: '$INFO[Window().Property(KodiIOS.%s)]' % k
    card = p.surface(0, 0, CARD_W, CARD_H, 'group.png', p.SURFACE, 72)
    card += p.surface(PAD, 90, QR, QR, 'group.png', p.SURFACE2, 72)
    card += ('<control type="image"><left>%d</left><top>90</top><width>%d</width><height>%d</height><aspectratio>keep</aspectratio><texture>$INFO[Window().Property(KodiTV.qr)]</texture>'
             '<visible>!%s</visible></control>' % (PAD, QR, QR, NO_PICTURE))
    card += p.label(PAD + 10, 90, QR - 20, QR, 'Go to[CR][B]%s[/B]' % place.replace('/', '[CR]/'), 'wd_page', p.WHITE, 'center',
                    '<aligny>center</aligny><wrapmultiline>true</wrapmultiline><visible>%s</visible>' % NO_PICTURE)
    card += label(84, 52, '[B]%s[/B]' % spec['title'], 'wd_page', p.WHITE)
    card += label(146, 70, 'Scan the picture with your phone, or go to [B]%s[/B] and enter the code.' % place, 'wd_body', p.GREY, '<aligny>top</aligny><wrapmultiline>true</wrapmultiline>')
    card += p.surface(LEFT, 236, WIDE, 160, 'group.png', p.SURFACE2, 72)
    card += label(248, 32, '[B]YOUR CODE[/B]', 'wd_caption', p.GREY, align='center')
    if spec.get('code_control'):      # the add-on's own dialog writes the code into this label
        card += ('<control type="label" id="%d"><left>%d</left><top>282</top><width>%d</width><height>70</height><font>wd_title</font><textcolor>%s</textcolor><align>center</align>'
                 '<aligny>center</aligny><scroll>false</scroll></control>' % (spec['code_control'], LEFT, WIDE, p.WHITE))
        card += label(356, 30, spec['expires'], 'wd_caption', p.GREY, align='center')
    else:
        card += label(282, 70, '[B]%s[/B]' % prop('code'), 'wd_title', p.WHITE, '<scroll>false</scroll>', 'center')
        card += label(356, 30, prop('expires'), 'wd_caption', p.GREY, align='center')
    buttons = [(spec['cancel'], 'Cancel', [spec['cancel_action']] if spec.get('cancel_action') else [])]
    if not simple:
        buttons = [(spec['new'], 'New code', [a for a in spec.get('new_action', '').split('|') if a]), (spec['later'], 'Later', [])] + buttons
    gap, count = 16, len(buttons)
    widths = (WIDE,) if count == 1 else (220, 148, 160)      # "New code" needs the most room
    for n, (ident, text, actions) in enumerate(buttons):
        card += ('<control type="button" id="%d"><left>%d</left><top>430</top><width>%d</width><height>%d</height><label>[B]%s[/B]</label><font>wd_button</font>'
                 '<textcolor>%s</textcolor><focusedcolor>FF000000</focusedcolor><align>center</align><aligny>center</aligny>'
                 '<texturefocus border="36" colordiffuse="%s">%spill_72.png</texturefocus><texturenofocus border="36" colordiffuse="%s">%spill_72.png</texturenofocus>'
                 '<onleft>%d</onleft><onright>%d</onright><onup>%d</onup><ondown>%d</ondown>%s</control>'
                 % (ident, LEFT + sum(widths[:n]) + n * gap, widths[n], BUTTON_H, text, p.WHITE, p.WHITE, p.MEDIA, p.SURFACE2, p.MEDIA, buttons[n - 1][0], buttons[(n + 1) % count][0], ident, ident,
                    ''.join('<onclick>%s</onclick>' % a for a in actions)))
    card += label(518, 40, 'This page closes by itself when you are signed in.', 'wd_caption', p.GREY)
    kept = ''.join('<control type="%s" id="%d"><left>0</left><top>0</top><width>10</width><height>10</height><visible>false</visible>%s</control>'
                   % (kind, ident, '<font>wd_caption</font>' if kind != 'image' else '') for kind, ident in (spec['hidden'],) + tuple(spec['extra']))
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- %s, TV -->\n<window type="dialog"><defaultcontrol always="true">%d</defaultcontrol>'
            '<animation effect="fade" start="0" end="100" time="180">WindowOpen</animation><animation effect="fade" start="100" end="0" time="140">WindowClose</animation>'
            '<controls>%s<control type="group"><centerleft>50%%</centerleft><centertop>50%%</centertop><width>%d</width><height>%d</height>%s</control>%s</controls></window>\n'
            ) % (p.MARKER, spec['cancel'], p.image(0, 0, 1920, 1080, p.MEDIA + 'white.png', '99000000'), CARD_W, CARD_H, card, kept)


def specs():
    tmdb = dict(sd.TRAKT, file='IOSSignInTMDb.xml', new_action='AlarmClock(tmdb-trakt,RunScript(plugin.video.themoviedb.helper,authenticate_trakt),00:06,silent)', open_action='', cancel_action='')
    return (sd.DRIVE, sd.TRAKT, sd.DEBRID_SIGNIN, sd.TORBOX_SIGNIN, sd.REALDEBRID_SIGNIN, sd.PREMIUMIZE_SIGNIN, sd.SIMKL_SIGNIN, tmdb)


def install(skin):
    done = []
    for spec in specs():
        target, text = Path(skin) / '1080i' / spec['file'], window(spec)
        if not target.is_file() or target.read_text(encoding='utf-8') != text:
            target.write_text(text, encoding='utf-8')
            done.append(spec['file'])
    return done
