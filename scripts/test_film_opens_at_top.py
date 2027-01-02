"""The film's page opens at its top, also when the last film was left further down (iPhone, run 53259067689: no picture, no Play, and two seconds later nothing had the focus).

Kodi keeps the page in memory with its place, and takes it to the top by giving Play the focus. The page named Play, but kept the wide page's Object_DefaultControl, and that one names
8000, a part the upright page does not have. Kodi takes the last one it reads (CGUIWindow::LoadXML) and says nothing about a part that is not there. This reads the made page; that a phone
moves is for the phones' looks."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401
import sys
import unittest
import xml.etree.ElementTree as ET
import shared_files

sys.path.insert(0, str(shared_files.LIB))
import portrait

WIDE = ('<window type="dialog"><include content="Object_DefaultControl"><param name="always">true</param><param name="defaultcontrol">8000</param></include>'
        '<menucontrol>9000</menucontrol><include>DialogInfo_Onload</include><onload>SetProperty(BaseID,x)</onload><controls /></window>')      # Fuse's DialogVideoInfo.xml, its head


def first(page):
    """The part Kodi gives the focus to when the page opens: the last default it reads, with Fuse's include written out."""
    found = []
    for node in page:
        if node.tag == 'defaultcontrol':
            found.append(node.text)
        elif node.get('content') == 'Object_DefaultControl':
            found.append(node.find("param[@name='defaultcontrol']").text)
    return found[-1]


class FilmOpensAtTop(unittest.TestCase):
    def setUp(self):
        self.page = ET.fromstring(portrait.video_info(WIDE))

    def test_play_gets_the_first_focus(self):
        self.assertEqual(first(self.page), '8')

    def test_it_is_there_and_in_the_first_part_of_the_page(self):      # only for that part Kodi goes to 0
        parts = self.page.findall(".//control[@id='5100']/control")
        self.assertIsNotNone(parts[0].find(".//control[@id='8']"))

    def test_the_rest_of_the_wide_page_s_head_stays(self):
        self.assertIn('DialogInfo_Onload', [one.text for one in self.page.findall('include')])
        self.assertIn('SetProperty(BaseID,x)', [one.text for one in self.page.findall('onload')])


if __name__ == '__main__':
    unittest.main()
