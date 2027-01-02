"""Bug 4: completed media appears before cosmetic artwork requests; background work yields to actual use."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import importlib.util,json,sys,tempfile,threading,time,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock
import shared_files

ROOT=Path(__file__).resolve().parents[1];BOOT=shared_files.LIB
sys.path.insert(0,str(ROOT/'migration/import-overlays/plugin.video.kodi.ios.watch/resources/lib'))
sys.path.append(str(shared_files.LIB))   # device_words: the page's boot_path() is fake here
import ios_library as page

def load(name,path):
 spec=importlib.util.spec_from_file_location(name,path);module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);return module

drive=load('art_drive_fixture',BOOT/'drivelibrary.py')
worker=load('art_worker_fixture',BOOT/'library_watch.py')
RESPONSE=json.dumps({'results':[{'id':42,'poster_path':'/poster.jpg','backdrop_path':'/background.jpg'}]}).encode()

def movie(title='Heat',year='1995',**extra):
 return dict(title=title,year=year,season='',episode='',path='/phone/'+title+'.mkv',id=title,name=title+'.mkv',**extra)

import as_phone

def setUpModule():      # the page as on a phone, with its / paths: on a Windows PC it takes the PC's own branches
 patcher=mock.patch.object(page,'os',as_phone.phone_os(paths=True));patcher.start();unittest.addModuleCleanup(patcher.stop)

class CachedForeground(unittest.TestCase):
 def test_actual_directory_uses_cached_only_rows_and_never_overwrites_hydrated_cache(self):
  fixture=load('art_actual_directory_fixture',ROOT/'scripts/test_library_refresh.py').ActualDirectory()
  with mock.patch.object(page,'local_rows',wraps=page.local_rows) as local,mock.patch.object(page,'drive_rows',wraps=page.drive_rows) as remote:
   fixture.render(['/phone/Kodi Downloads/Movies/Heat.1995.mkv'],drive_enabled=True)
  self.assertTrue(local.call_args.kwargs['cached_only']);self.assertTrue(remote.call_args.kwargs['cached_only'])
  remote.call_args.args[3].save_json.assert_not_called()
 def test_local_and_drive_rows_use_existing_art_without_any_missing_art_http(self):
  network=mock.Mock(side_effect=AssertionError('foreground artwork network call'))
  cache={'movie:heat:1995':{'poster':'cached-poster'}}
  local=page.local_rows('movie','','',[movie(),movie('Missing')],drive,cache,'KEY',network,cached_only=True)
  self.assertEqual(local[0][2]['poster'],'cached-poster');self.assertEqual(local[1][2],{})
  with mock.patch.object(drive,'listing',return_value=([movie(),movie('Missing')],'drive')):
   rows=page.drive_rows('movie',None,'',drive,'state',cache,'KEY',network,cached_only=True)
  self.assertEqual(rows[0][2]['poster'],'cached-poster');self.assertFalse(rows[1][2]['poster'])
  network.assert_not_called();self.assertEqual(len(cache),1)
 def test_tv_root_and_episode_rows_also_do_not_fetch_art(self):
  network=mock.Mock(side_effect=AssertionError('foreground artwork network call'))
  entry=dict(movie('Lanterns'),season='1',episode='2')
  for folder in (None,'show-folder'):
   with self.subTest(folder=folder),mock.patch.object(drive,'listing',return_value=([entry],'drive')):
    page.drive_rows('tv',folder,'Lanterns' if folder else '',drive,'state',{},'KEY',network,cached_only=True)
  page.local_rows('tv','','',[entry],drive,{},'KEY',network,cached_only=True)
  page.local_rows('tv','Lanterns','1995',[entry],drive,{},'KEY',network,cached_only=True)
  network.assert_not_called()
 def test_missing_key_does_not_cache_an_empty_result_forever(self):
  cache={};network=mock.Mock(return_value=RESPONSE)
  self.assertEqual(drive.artwork('movie','Heat','1995','',cache,network),{})
  self.assertEqual(cache,{});network.assert_not_called()
  self.assertIn('poster',drive.artwork('movie','Heat','1995','KEY',cache,network));network.assert_called_once()
 def test_spaced_episode_only_filename_uses_parent_show(self):
  import ios_downloaded,posixpath
  with mock.patch.object(ios_downloaded,'completed_files',return_value=['/phone/TV Shows/Lanterns/Season 1/S01 E02.mkv']),\
       mock.patch.object(page.os,'path',posixpath),mock.patch.object(page.os,'sep',posixpath.sep):
   entries=page.local_entries('tv',drive)
  self.assertEqual([(e['title'],e['season'],e['episode']) for e in entries],[('Lanterns','1','2')])

class BackgroundHydration(unittest.TestCase):
 def hydrate(self,tmp,entries,get,**kwargs):
  return worker.hydrate_artwork({'type':'movie'},entries,[],drive,tmp,'KEY',get,lambda:True,**kwargs)
 def test_show_page_asks_for_its_season_first_and_logs(self):
  asked=[];lines=[]
  def network(url,timeout):
   asked.append((url,timeout))
   return json.dumps({'results':[{'id':7,'name':'Lanterns','overview':'x','vote_average':8}],'episodes':[{'episode_number':1,'name':'Pilot','overview':'p','still_path':'/s.jpg'}]}).encode()
  with tempfile.TemporaryDirectory() as tmp:
   worker.hydrate_artwork({'type':'tv','show':'Lanterns','local':'1'},[{'title':'Lanterns','season':'1','episode':'1'}],[],drive,tmp,'KEY',network,lambda:True,log=lines.append)
   cache=drive.load_json(str(Path(tmp)/'drive-library-art.json'),{})
  self.assertEqual(cache['season:7:1']['1']['title'],'Pilot')
  self.assertTrue(any('/season/1' in u for u,t in asked));self.assertTrue(all(t<=5 for u,t in asked))
  self.assertTrue(lines and lines[0].startswith('Library details:'))
 def test_missing_posters_are_saved_once_then_reused(self):
  network=mock.Mock(return_value=RESPONSE)
  with tempfile.TemporaryDirectory() as tmp:
   self.assertTrue(self.hydrate(tmp,[movie()],network));self.assertFalse(self.hydrate(tmp,[movie()],network))
   cache=drive.load_json(str(Path(tmp)/'drive-library-art.json'),{})
   self.assertEqual(cache['movie:heat:1995']['poster'],drive.IMAGE+'w500/poster.jpg')
  network.assert_called_once();self.assertGreater(network.call_args.args[1],0);self.assertLessEqual(network.call_args.args[1],2)
 def test_time_budget_stops_requests_and_caps_each_timeout(self):
  now=[0];timeouts=[];hold=threading.Lock()
  def get(url,timeout):
   with hold:timeouts.append(timeout);now[0]+=1
   return RESPONSE
  with tempfile.TemporaryDirectory() as tmp:
   self.assertTrue(self.hydrate(tmp,[movie('Movie '+str(i)) for i in range(40)],get,clock=lambda:now[0]))
  self.assertLessEqual(len(timeouts),4+4);self.assertTrue(all(0<t<=2 for t in timeouts))   # those already on their way end, none starts after the 4 s
 def test_a_batch_asks_several_titles_at_once_but_never_more_than_six(self):
  together=[0];most=[0];hold=threading.Lock()
  def get(url,timeout):
   with hold:together[0]+=1;most[0]=max(most[0],together[0])
   time.sleep(.03)
   with hold:together[0]-=1
   return RESPONSE
  network=mock.Mock(side_effect=get)
  with tempfile.TemporaryDirectory() as tmp:self.hydrate(tmp,[movie('Movie '+str(i)) for i in range(40)],network)
  self.assertGreaterEqual(most[0],4);self.assertLessEqual(most[0],6)
  self.assertGreater(network.call_count,6);self.assertLessEqual(network.call_count,30)
 def test_the_titles_on_the_screen_are_asked_first(self):
  asked=[];hold=threading.Lock()
  def get(url,timeout):
   with hold:asked.append(url)
   return RESPONSE
  with tempfile.TemporaryDirectory() as tmp:
   self.hydrate(tmp,[movie('Movie '+str(i)) for i in range(40)],get,on_screen=lambda:['Movie 33','Movie 34','Movie 35'],hands=1)
  self.assertEqual([url.split('query=')[1].split('&')[0] for url in asked[:3]],['Movie+33','Movie+34','Movie+35'])
 def test_more_is_said_until_all_are_there_and_no_title_is_asked_twice(self):
  network=mock.Mock(return_value=RESPONSE);notes={};rounds=0
  with tempfile.TemporaryDirectory() as tmp:
   while rounds<10:
    rounds+=1;self.hydrate(tmp,[movie('Movie '+str(i)) for i in range(40)],network,notes=notes)
    if not notes['more']:break
  self.assertEqual(network.call_count,40);self.assertLessEqual(rounds,3)
 def test_a_batch_that_failed_asks_for_the_pause_and_a_failed_title_waits_for_it(self):
  notes={};now=[100]
  with tempfile.TemporaryDirectory() as tmp:
   self.assertFalse(self.hydrate(tmp,[movie('Movie '+str(i)) for i in range(40)],mock.Mock(side_effect=OSError('offline')),notes=notes,clock=lambda:now[0]))
   self.assertFalse(notes['more'])
   notes={};one=lambda url,timeout:(_ for _ in ()).throw(OSError()) if 'Broken' in url else RESPONSE
   network=mock.Mock(side_effect=one);films=[movie('Broken')]+[movie('Film '+str(i)) for i in range(40)]
   for _ in range(4):self.hydrate(tmp,films,network,notes=notes,clock=lambda:now[0])
   self.assertEqual(sum('Broken' in call.args[0] for call in network.call_args_list),1);self.assertFalse(notes['more'])
   now[0]+=15;self.hydrate(tmp,films,network,notes=notes,clock=lambda:now[0])
   self.assertEqual(sum('Broken' in call.args[0] for call in network.call_args_list),2)
 def test_leaving_page_during_a_request_stops_the_batch(self):
  active=[True]
  def get(url,timeout):active[0]=False;return RESPONSE
  network=mock.Mock(side_effect=get)
  with tempfile.TemporaryDirectory() as tmp:
   worker.hydrate_artwork({'type':'movie'},[movie('Movie '+str(i)) for i in range(40)],[],drive,tmp,'KEY',network,lambda:active[0])
  self.assertLessEqual(network.call_count,6)   # only what was on its way
 def test_off_page_busy_or_no_key_does_no_artwork_or_cache_write(self):
  for key,active in (('KEY',False),('',True)):
   with self.subTest(key=key,active=active),tempfile.TemporaryDirectory() as tmp:
    network=mock.Mock(return_value=RESPONSE)
    self.assertFalse(worker.hydrate_artwork({'type':'movie'},[movie()],[],drive,tmp,key,network,lambda:active))
    network.assert_not_called();self.assertEqual(list(Path(tmp).iterdir()),[])
 def test_loose_show_filters_other_shows_and_episode_art_matches_displayed_cache_key(self):
  entries=[movie('Lanterns'),movie('Other')]
  params={'type':'tv','folder':'root','show':'Lanterns','year':'1995','loose':'1'}
  self.assertEqual(list(worker.art_titles(params,[],entries)),[('tv','Lanterns','')])

class ArtworkRefresh(unittest.TestCase):
 def simulate(self,hydration,busy_art=None):
  state={'tick':-1};calls=[];path=[page.page_url({'type':'movie'})];busy_art=busy_art or [False]*4
  def wait(seconds):state['tick']+=1;return state['tick']>=len(busy_art)
  with tempfile.TemporaryDirectory() as tmp:
   worker.watch(lambda:path[0],lambda:False,lambda action:calls.append(state['tick']),wait,
    SimpleNamespace(current_params=page.current_params,local_entries=lambda *a:[]),
    SimpleNamespace(listing=lambda *a,**kw:([],None)),tmp,clock=lambda:state['tick']*5,
    hydrate=lambda *a:hydration(state,path),art_every=5,art_busy=lambda:busy_art[state['tick']])
  return calls
 def test_only_actual_art_change_refreshes_an_unchanged_visible_page(self):
  self.assertEqual(self.simulate(lambda state,path:state['tick']==2),[0,2])
 def test_download_activity_defers_cosmetic_work(self):
  called=[]
  def hydrate(state,path):called.append(state['tick']);return True
  self.assertEqual(self.simulate(hydrate,[True,True,False,False]),[0,2,3]);self.assertEqual(called,[2,3])
 def test_leaving_during_art_lookup_never_refreshes_the_new_page(self):
  def hydrate(state,path):path[0]='plugin://another/';return True
  self.assertEqual(self.simulate(hydrate),[])

class SoonAndWithoutPauses(unittest.TestCase):
 """Sir, iPhone with 1408: "drive is slow to populate metadata and stuff but it plays fast"."""
 def run_page(self,hydrate,more=lambda:False,seconds=40,listing=None,background=None,opens=0,poll=1):
  now=[0.0];log=[];path=page.page_url({'type':'movie'})
  def wait(s):now[0]+=s;return now[0]>=seconds
  args={'background':background} if background else {}
  with tempfile.TemporaryDirectory() as tmp:
   worker.watch(lambda:path if now[0]>=opens else '',lambda:False,lambda action:log.append(('refresh',now[0])),wait,
    SimpleNamespace(current_params=page.current_params,local_entries=lambda *a:[]),
    SimpleNamespace(listing=listing or (lambda *a,**kw:([],None))),tmp,clock=lambda:now[0],
    hydrate=lambda *a:hydrate(now,log,*a),more=more,poll=poll,**args)
  return log
 def test_batches_follow_each_other_while_titles_are_missing_with_one_refresh_each(self):
  left=[3]
  def hydrate(now,log,*a):
   if not left[0]:return False
   left[0]-=1;log.append(('batch',now[0]));return True
  log=self.run_page(hydrate,more=lambda:left[0]>0)
  batches=[at for what,at in log if what=='batch']
  self.assertEqual(len(batches),3);self.assertLess(batches[-1]-batches[0],3)
  self.assertEqual([what for what,at in log],['batch','refresh']*3)
 def test_the_pause_stays_after_a_batch_that_brought_nothing(self):
  tries=[]
  self.run_page(lambda now,log,*a:tries.append(now[0]),seconds=40)
  self.assertGreaterEqual(min(b-a for a,b in zip(tries,tries[1:])),15)
 def test_a_page_that_opens_is_seen_within_a_second(self):
  tries=[]
  self.run_page(lambda now,log,*a:tries.append(now[0]),opens=6.5,seconds=20)
  self.assertLessEqual(tries[0]-6.5,1)
 def test_posters_come_from_the_saved_list_before_drive_is_looked_through(self):
  order=[];saved=[{'title':'Heat','id':'1'}]
  def listing(*a,**kw):
   order.append('drive' if kw.get('fresh') else 'saved');return saved,'drive'
  def hydrate(now,log,params,local,cloud):order.append('posters of %d'%len(cloud));return True
  log=self.run_page(hydrate,listing=listing,seconds=4)
  self.assertEqual(order[:3],['saved','posters of 1','drive']);self.assertEqual(len(log),1)   # Drive said the same: no second refresh
 def test_films_only_drive_knows_get_their_posters_at_once(self):
  tries=[]
  def listing(*a,**kw):return ([{'title':'New','id':'9'}] if kw.get('fresh') else []),'drive'
  self.run_page(lambda now,log,params,local,cloud:tries.append((now[0],len(cloud))),listing=listing,seconds=14)
  self.assertEqual([n for at,n in tries],[0,1]);self.assertLessEqual(tries[1][0]-tries[0][0],5)
 def test_a_slow_drive_check_does_not_hold_up_the_posters_of_the_next_page(self):
  jobs=[];tries=[]
  self.run_page(lambda now,log,*a:tries.append(now[0]),background=jobs.append,seconds=40)
  self.assertEqual(len(jobs),1)          # never a second one beside it
  self.assertGreaterEqual(len(tries),2)

class StartsWithTheFirstLibraryPage(unittest.TestCase):
 def test_deferred_work_starts_at_once_when_it_is_wanted(self):
  gate=load('gate_fixture',BOOT/'startup_gate.py');waits=[]
  def wait(s):waits.append(s);return False
  ran=[]
  gate.after(wait,lambda:False,lambda:None,20,lambda:ran.append(len(waits)),sooner=lambda:len(waits)>=3)()
  self.assertEqual(ran,[3])
 def test_an_open_library_page_is_what_wants_it(self):
  xbmc=SimpleNamespace(getCondVisibility=lambda c:True,getInfoLabel=lambda c:page.page_url({'type':'movie'}))
  self.assertTrue(worker.page_open(xbmc))
  xbmc.getInfoLabel=lambda c:page.ME+'?action=continue';self.assertFalse(worker.page_open(xbmc))
  xbmc.getCondVisibility=lambda c:False;self.assertFalse(worker.page_open(xbmc))

if __name__=='__main__':unittest.main()
