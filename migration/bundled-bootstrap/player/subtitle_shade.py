"""Subtitles stay out of the player's buttons (Version 1.7; seen by the HOME PC tester in 1.6): while the controls are open and subtitles are on, the lower part of the picture is black behind
the title, the bar and the buttons, so no subtitle shows through them. They are back the moment the controls close. For the phones, tablets and Windows.

Why not moved or switched off: Kodi draws subtitles itself, under the controls (CGUIWindowFullScreen::Render), and a page cannot place them. Its one command for it (SubtitleShiftUp) works for two
of the four positions only, opens a slider of its own and moves by uneven steps. Switching them off and on again could leave somebody without subtitles. This changes nothing but the page."""
import re

ON = 'VideoPlayer.HasSubtitles + VideoPlayer.SubtitlesEnabled'
TOP, SOLID = 690, 890          # on a page 1080 high: clear above TOP, black from SOLID down. Two lines of the usual size begin at about 900
LAST = re.compile(r'<control type="image"><left>0</left><bottom>0</bottom><right>0</right><height>520</height><texture[^>]*>([^<]*)fade_up\.png</texture></control>')      # the controls' own shade


def add(xml):
    """VideoOSD.xml with the black part right above its own shade, under everything else. A page without that shade stays as it is."""
    found = LAST.search(xml or '')
    if not found or 'id="7190"' in xml:
        return xml
    picture = '<control type="image"><left>0</left><right>0</right><top>%d</top>%s<texture colordiffuse="%s">' + found.group(1) + '%s</texture></control>'
    ours = ('<control type="group" id="7190"><visible>%s</visible>' % ON + picture % (TOP, '<height>%d</height>' % (SOLID - TOP), 'FFFFFFFF', 'fade_up.png') +
            picture % (SOLID, '<bottom>0</bottom>', 'FF000000', 'white.png') + '</control>')
    return xml[:found.end()] + ours + xml[found.end():]
