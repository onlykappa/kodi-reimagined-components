"""Version 1.1 board download-4: the confirm and notice card replaces Kodi's yes/no and OK boxes on the download path (Windows)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import importlib.util,re,sys,unittest
from pathlib import Path
from unittest import mock
import shared_files

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(shared_files.LIB))
import win_dialogs
spec=importlib.util.spec_from_file_location('confirmsheet',ROOT/'migration/windows/ui/confirmsheet.py')
sheet=importlib.util.module_from_spec(spec);spec.loader.exec_module(sheet)


class Real(object):
    def __init__(self):self.calls=[]
    def yesno(self,*a,**k):self.calls.append('yesno');return True
    def ok(self,*a,**k):self.calls.append('ok');return True
    def select(self,*a,**k):return 3


class ConfirmCard(unittest.TestCase):
    def test_xml_has_the_pills_for_every_size_and_ids_match(self):
        xml,vpn,all_=sheet.window(),len(sheet.SHAPES),len(sheet.HEADS)*len(sheet.BODIES)
        ids=re.findall('<control type="button" id="([0-9]+)"',xml)
        self.assertEqual([sum(i[-1]==n for i in ids) for n in '123'],[3*all_+vpn,2*all_+vpn,all_])      # one, two and three pills
        self.assertEqual(len(ids),len(set(ids)))      # the same number twice: Kodi gives the focus to a hidden one, and no ring is seen
        self.assertEqual({i for i in ids if i[0]=='4'},{str(win_dialogs.pill_id('%d-%d-%d-%d'%s,2,n)) for s in sheet.SHAPES for n in (1,2)})
        self.assertIn(str(win_dialogs.pill_id(win_dialogs.shape('a','b'),3,win_dialogs.THIRD)),ids)
        self.assertEqual((win_dialogs.WINDOW,win_dialogs.BODIES),(sheet.FILE,sheet.BODIES))
        self.assertLessEqual(sheet.height_of(2,sheet.BODIES[-1],3),1080)

    def test_the_ring_comes_although_kodi_refuses_a_pill_that_is_not_drawn_yet(self):
        class Window(object):
            asked,focus=0,0
            def setFocusId(self,ident):
                self.asked+=1
                if self.asked>=3:self.focus=ident
            def getFocusId(self):
                if not self.focus:raise RuntimeError('nothing has the focus')
                return self.focus
        window=Window()
        self.assertTrue(win_dialogs.ring_on(window,31121,pause=0))
        self.assertEqual((window.asked,window.focus),(3,31121))

    def test_card_grows_with_the_text(self):
        self.assertEqual([win_dialogs.shape('a',' '.join(['word']*n)) for n in (1,10,30,60,500)],['1-1','1-2','1-4','1-8','1-8'])
        self.assertEqual(win_dialogs.shape('Delete all the episodes of this show?','a'),'2-1')

    def test_only_close_not_now_cancel_and_delete_are_red(self):
        """Board v1.7/error-01, the owner's words: red only on those four; where one deletes, its Cancel is grey."""
        red=win_dialogs.red_of
        self.assertEqual(red(['Continue','Continue, don\'t ask again in this arc','Cancel']),'3')
        self.assertEqual(red(['Download again','Cancel']),'2')
        self.assertEqual(red(['Delete Dune: Part Two','Cancel']),'1')
        self.assertEqual([red(['OK']),red(['Stop','Keep']),red(['Remove','Cancel']),red(['Delete','Cancel']),red(['Delete Them','Keep Them']),red(['Get them','Not now']),red(['Try again','Close',''])],['','','2','1','1','2','2'])

    def test_red_is_found_in_another_language(self):
        words={'Cancel':'Abbrechen','Delete %s':'%s löschen','Delete':'Löschen'}
        with mock.patch.object(win_dialogs,'t',side_effect=lambda x:words.get(x,x)):
            self.assertEqual(win_dialogs.red_of(['Dune löschen','Abbrechen']),'1')
            self.assertEqual(win_dialogs.red_of(['Herunterladen','Abbrechen']),'2')
            self.assertEqual(win_dialogs.start_of('Dune löschen'),1)

    def test_the_remote_starts_on_the_safe_pill_where_something_goes(self):
        self.assertEqual([win_dialogs.start_of(x) for x in ('Continue','Download again','Get them','Delete Dune','Remove','Stop','Clear','Yes')],[0,0,0,1,1,1,1,1])

    def test_a_card_that_cannot_open_falls_back_to_the_real_box(self):
        real=Real()
        with mock.patch.object(win_dialogs,'card',side_effect=RuntimeError('no xml')),mock.patch.object(win_dialogs,'_log'):
            d=win_dialogs.Dialog(real)
            d.yesno('a','b');d.ok('a','b')
        self.assertEqual(real.calls,['yesno','ok'])

    def test_answers(self):
        d=win_dialogs.Dialog(Real())
        with mock.patch.object(win_dialogs,'card',return_value=0):self.assertTrue(d.yesno('a','b'));self.assertTrue(d.retry('a','b'))
        with mock.patch.object(win_dialogs,'card',return_value=1):self.assertFalse(d.yesno('a','b'));self.assertFalse(d.retry('a','b'))

    def test_other_dialogs_pass_through_and_phone_is_untouched(self):
        real=Real()
        self.assertEqual(win_dialogs.Dialog(real).select('t',['a']),3)
        with mock.patch.object(win_dialogs.os,'name','posix'):self.assertIs(win_dialogs.wrap(real),real)

    def test_download_path_uses_it(self):
        for rel in ('migration/bundled-bootstrap/download.py','migration/bundled-bootstrap/resources/lib/provider_fallback_hooks.py'):
            self.assertIn('win_dialogs',(shared_files.path(rel)).read_text(encoding='utf-8'))


if __name__=='__main__':unittest.main()
