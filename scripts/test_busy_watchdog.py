"""A busy dialog nobody lowers is closed after a few seconds; one belonging to a video that is opening is never touched."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys,unittest
from pathlib import Path
import shared_files
sys.dont_write_bytecode=True
sys.path.insert(0,str(shared_files.LIB))
import busy_watchdog as bw

class Dog(unittest.TestCase):
    def make(self,up=('busydialognocancel',),video=False):
        self.t=[0.0];self.closed=[];self.logs=[];self.up=set(up);self.video=[video]
        return bw.Watchdog(lambda n:n in self.up,lambda:self.video[0],self.closed.append,self.logs.append,clock=lambda:self.t[0])
    def at(self,dog,t):self.t[0]=t;return dog.tick()
    def test_a_dialog_up_for_longer_than_the_grace_is_closed_once(self):
        dog=self.make()
        self.assertEqual(self.at(dog,0.0),[]);self.assertEqual(self.at(dog,bw.GRACE-0.1),[])
        self.assertEqual(self.at(dog,bw.GRACE),['busydialognocancel']);self.assertEqual(self.closed,['busydialognocancel'])
        self.up.clear();self.assertEqual(self.at(dog,bw.GRACE+1),[])
    def test_a_short_flash_is_left_alone_and_the_clock_restarts(self):
        dog=self.make();self.at(dog,0.0);self.up.clear();self.at(dog,2.0);self.up.add('busydialognocancel')
        self.at(dog,3.0);self.assertEqual(self.at(dog,3.0+bw.GRACE-0.5),[])   # up again since 3.0, not since 0.0
    def test_nothing_is_closed_while_a_video_is_opening_or_playing(self):
        dog=self.make(video=True);self.at(dog,0.0);self.assertEqual(self.at(dog,60.0),[]);self.assertEqual(self.closed,[])
        self.video[0]=False;self.assertEqual(self.at(dog,61.0),[])           # the clock starts when the video is over
        self.assertEqual(self.at(dog,61.0+bw.GRACE),['busydialognocancel'])
    def test_both_dialog_names_are_watched_and_errors_are_not_fatal(self):
        dog=self.make(up=('busydialog','busydialognocancel'));self.at(dog,0.0)
        self.assertEqual(sorted(self.at(dog,10.0)),['busydialog','busydialognocancel'])
        bad=bw.Watchdog(lambda n:1/0,lambda:1/0,self.closed.append);self.assertEqual(bad.tick(),[])
class PageLoading(unittest.TestCase):
 def test_a_plugin_page_still_loading_keeps_its_busy_dialog_longer(self):
  import busy_watchdog as bw
  now=[0.0];closed=[]
  dog=bw.Watchdog(lambda n:n=='busydialog',lambda:False,closed.append,clock=lambda:now[0],loading=lambda:True)
  for t in (0,3,10,19):
   now[0]=t;dog.tick()
  self.assertEqual(closed,[]);now[0]=21;dog.tick();self.assertEqual(closed,['busydialog'])
 def test_without_a_loading_page_it_still_closes_after_the_short_grace(self):
  import busy_watchdog as bw
  now=[0.0];closed=[]
  dog=bw.Watchdog(lambda n:n=='busydialog',lambda:False,closed.append,clock=lambda:now[0])
  dog.tick();now[0]=3;dog.tick();self.assertEqual(closed,['busydialog'])


class Play(unittest.TestCase):
    """The circle after Play. iPhone 1408: closed 2.5 s after the tap, whatever was still to come; on a slow phone the Stream or Download card needs up to 7 s."""
    def run_to(self,end,card=None,kodi_over=None,up=('busydialog',),top=None):
        """Half-second looks. `card`: when a card or a message opens over the circle; `kodi_over`: when Kodi takes its circle away (Back, or the script is over)."""
        now=[0.0];closed=[];names=set(up)
        def see(condition):      # as Kodi answers it
            topmost=top or ('' if card is not None and now[0]>=card else 'busydialognocancel' if 'busydialognocancel' in names else 'busydialog' if 'busydialog' in names else '')
            return any(all(('busydialog' in names) if part=='Window.IsActive(busydialog)' else part=='Window.IsModalDialogTopmost(%s)'%topmost for part in one.split(' + ')) for one in condition.split(' | '))
        dog=bw.Watchdog(lambda n:n in names,lambda:False,lambda n:(closed.append((n,now[0])),names.discard(n)),clock=lambda:now[0],waited_for=lambda:bw.kodi_waits(see))
        while now[0]<=end:
            if kodi_over is not None and now[0]>=kodi_over:names.clear()
            dog.tick();now[0]+=.5
        return closed
    def test_it_stays_until_the_card_is_there(self):
        self.assertEqual(self.run_to(6.5),[])
        self.assertEqual(self.run_to(12,card=7),[('busydialog',7.0)])      # under the card it goes, as before
        self.assertEqual(self.run_to(12,card=1),[('busydialog',2.5)])
    def test_our_own_circle_over_kodi_s_stays_too(self):      # back_shield raises it while the card opens
        self.assertEqual(self.run_to(6.5,up=('busydialog','busydialognocancel')),[])
    def test_back_or_the_end_of_the_script_leaves_nothing_to_close(self):
        self.assertEqual(self.run_to(40,kodi_over=5),[])
    def test_a_circle_nobody_waits_behind_goes_after_the_short_time(self):      # Crew's, build 616
        self.assertEqual(self.run_to(6,up=('busydialognocancel',)),[('busydialognocancel',2.5)])
    def test_a_script_that_hangs_does_not_keep_it_for_ever(self):
        self.assertEqual(self.run_to(60),[('busydialog',bw.PLAY_GRACE)])
    def test_the_service_asks_it(self):
        text=(shared_files.BOOT/'service.py').read_text(encoding='utf-8')
        self.assertIn('waited_for=lambda:busy_watchdog.kodi_waits(xbmc.getCondVisibility)',text)


if __name__=='__main__':unittest.main()
