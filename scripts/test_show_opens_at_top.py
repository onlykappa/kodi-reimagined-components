"""A phone's show page opens at its top when it is another show than the last one (Android and the iPhone, 1.6: it opened at "Episodes", without its picture and Play).

Kodi keeps the page in memory with its place, and its first focus (the seasons) only ever takes it up as far as the seasons. The season row and the episode list therefore
send it to the top themselves, once per show. This reads the made page; that a phone moves is for the phones' looks."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401
import re
import sys
import unittest
import xml.etree.ElementTree as ET
import shared_files

sys.path.insert(0, str(shared_files.LIB))
import portrait

PLAIN = portrait.video_nav('<window id="10025"><defaultcontrol always="true">50</defaultcontrol><controls /></window>')


def actions(page, control, **now):
    """What Kodi runs when this list takes the focus: conditions are read first, then the actions run in their order."""
    def true(condition):
        last, name = re.fullmatch(r'\[(.+)\] \+ !String\.IsEqual\(Window\(Home\)\.Property\(KodiIOS\.PageShow\),(.+)\)', condition).groups()
        assert last and name == 'Container(%d).ListItem.TVShowTitle' % control, condition
        return now['last'] != now['show']
    return [one.text for one in page.find(".//control[@id='%d']" % control).findall('onfocus') if true(one.get('condition'))]


class OpensAtTop(unittest.TestCase):
    def setUp(self):
        self.page = ET.fromstring(portrait.show_from_top(PLAIN))

    def test_another_show_goes_to_the_top_and_is_remembered(self):
        for control in (50, 52):
            with self.subTest(control=control):
                self.assertEqual(actions(self.page, control, last='One', show='Two'),
                                 ['SetFocus(9897)', 'SetProperty(KodiIOS.PageShow,$ESCINFO[Container(%d).ListItem.TVShowTitle],home)' % control])

    def test_the_same_show_keeps_its_place(self):      # after a film, an episode, a season and back
        for control in (50, 52):
            self.assertEqual(actions(self.page, control, last='Two', show='Two'), [])

    def test_the_top_is_in_the_first_part_that_takes_a_focus(self):
        """Kodi goes to 0 only for the first such part. It must be Play's, as before: another one before it would take the big picture away from a press up to Play."""
        parts = list(self.page.find(".//control[@id='9900']"))
        first = next(part for part in parts if part.findall(".//control[@type='button']"))
        ids = [one.get('id') for one in first.iter('control') if one.get('type') == 'button']
        self.assertEqual(ids[0], '9897')
        self.assertIn('9008', ids)
        was = ET.fromstring(PLAIN).find(".//control[@id='9900']")
        self.assertEqual(parts.index(first), next(n for n, part in enumerate(was) if part.findall(".//control[@type='button']")))

    def test_arrows_lead_on_from_it(self):
        top = self.page.find(".//control[@id='9897']")
        self.assertEqual([top.findtext('onup')] + [one.text for one in top.findall('ondown')], ['9001', '9008', '9002'])

    def test_pages_with_the_tabs_forget_the_show(self):      # the same show opened afresh from Home
        self.assertIn('<onload>ClearProperty(KodiIOS.PageShow,home)</onload>', portrait.window('', '<controls><control id="9200" /></controls>', '1'))

    def test_windows_page_is_left_as_it_was(self):
        self.assertNotIn('9897', PLAIN)
        self.assertNotIn('PageShow', PLAIN)


if __name__ == '__main__':
    unittest.main()
