"""Refresh a visible Library when completed phone or Drive entries change. No startup/network work off-page."""
import json,os,threading,time

HANDS=5      # TMDb requests at once (Sir, iPhone, 1408: "drive is slow to populate metadata"): one after another 25 posters took over a minute
PAUSE=15     # seconds before a title that failed is asked again

def art_titles(params,local,cloud):
 """Exactly the artwork identities used by the displayed local/Drive rows, once per title."""
 kind='tv' if params.get('type')=='tv' else 'movie';seen=set()
 # A show page (phone, Drive or both) takes its header art from the show (ios_library.episode_rows).
 if kind=='tv' and params.get('show') and (params.get('folder') or params.get('local')=='1' or params.get('merge')=='1'):
  seen.add((kind,params['show'],''));yield (kind,params['show'],'')
 for source,entries in (('local',local),('drive',cloud)):
  for entry in entries:
   title=entry.get('title','');year=entry.get('year','')
   if source=='local' and (params.get('local')=='1' or params.get('merge')=='1'):
    if params.get('merge')=='1':continue  # the show identity above is the one the page shows
    if title.casefold()!=params.get('show','').casefold() or year!=params.get('year',''):continue
   if source=='drive' and params.get('folder'):
    if params.get('loose')=='1' and (title.casefold()!=params.get('show','').casefold() or year!=params.get('year','')):continue
    title=params.get('show') or title;year=''
   identity=(kind,title,year)
   if title and identity not in seen:seen.add(identity);yield identity

def together(jobs,go,hands=HANDS):
 """Run the jobs in their order, `hands` at a time, and come back when all have ended. None starts once go() is false."""
 left=iter(list(jobs));hold=threading.Lock()
 def work():
  while go():
   with hold:job=next(left,None)
   if job is None:return
   job()
 others=[threading.Thread(target=work,name='library details',daemon=True) for _ in range(min(hands,len(jobs))-1)]
 for thread in others:thread.start()
 work()
 for thread in others:thread.join()

def hydrate_artwork(params,local,cloud,drive,state_dir,key,get,active,clock=time.monotonic,budget=4,max_titles=18,log=lambda text:None,on_screen=lambda:(),notes=None,hands=HANDS):
 """Fill one batch of missing art while the Library is idle and visible; never run inside its listing. True when something new was saved.
 on_screen() gives the names the page shows now: those are asked first. notes is the caller's dict, kept between batches: notes['more'] says whether the next batch may
 follow at once, notes['failed'] holds which titles failed and when (they wait PAUSE seconds).
 A show page asks for its episode names, plots and stills FIRST, with a longer budget and request wait (owner log 7447d6e3, iPhone 16:
 Crime in Progress showed 'Episode 1/2/3' with no plots or stills; the 4 s batch spent itself on artwork and its 2 s requests timed out silently)."""
 notes={} if notes is None else notes;notes['more']=False;waiting=notes.setdefault('failed',{})
 if not key or not active():return False
 path=os.path.join(state_dir,'drive-library-art.json');cache=drive.load_json(path,{})
 show=params.get('show');show_page=params.get('type')=='tv' and show and (params.get('folder') or params.get('local')=='1' or params.get('merge')=='1')
 if show_page:budget=max(budget,12)
 cap=5 if show_page else 2
 before=dict(cache);deadline=clock()+budget;attempted=[];failed=[]
 go=lambda:clock()<deadline and active()
 def request(url):
  remaining=deadline-clock()
  if remaining<=0 or not active():raise TimeoutError('Library artwork yielded')
  try:return get(url,min(cap,remaining))
  except Exception as error:failed.append(type(error).__name__);raise
 def missing():
  """[(slot, how to ask for it)] of what the page lacks, without what failed a moment ago."""
  out=[]
  if show_page:
   slot='tv:%s:'%show.lower();tmdb=(cache.get(slot) or {}).get('tmdb_id')
   if not tmdb:return [] if slot in cache or not free(slot) else [(slot,lambda:drive.artwork('tv',show,'',key,cache,request))]
   out.append(('show:%s'%tmdb,lambda:drive.show_details(tmdb,key,cache,request)))
   for number in sorted({int(e.get('season') or 0) for e in list(local)+list(cloud) if e.get('season')}):
    out.append(('season:%s:%s'%(tmdb,number),lambda number=number:drive.season(tmdb,number,key,cache,request)))
  for kind,title,year in art_titles(params,local,cloud):
   out.append(('%s:%s:%s'%(kind,title.lower(),year),lambda kind=kind,title=title,year=year:drive.artwork(kind,title,year,key,cache,request)))
  return [(slot,ask) for slot,ask in dict(reversed(out)).items() if slot not in cache and free(slot)][::-1]
 def free(slot):return slot not in waiting or clock()-waiting[slot]>=PAUSE
 def job(slot,ask):
  def run():
   attempted.append(slot);ask()
   if slot in cache:waiting.pop(slot,None)
   elif active() and clock()<deadline:waiting[slot]=clock()      # a real failure, not a batch that had to stop
  return run
 jobs=missing()
 if show_page and len(jobs)==1 and jobs[0][0].startswith('tv:'):
  together([job(*jobs[0])],go);jobs=missing()      # the show's number first: everything else is asked with it
 elif len(jobs)>1 and not show_page:
  names={str(name).casefold() for name in on_screen() if name}
  jobs.sort(key=lambda found:found[0].split(':',1)[1].rsplit(':',1)[0].casefold() not in names)
 together([job(*found) for found in (jobs if show_page else jobs[:max_titles])],go,hands)
 if attempted:log('Library details: %d asked, %d failed (%s), %.1f s'%(len(attempted),len(failed),','.join(sorted(set(failed))) or 'none',budget-(deadline-clock())))
 updates={k:v for k,v in cache.items() if k not in before or before[k]!=v}
 notes['more']=bool((updates or not active()) and missing())
 if not updates:return False
 # Preserve any results written while these requests were in flight.
 latest=drive.load_json(path,{});latest.update(updates);drive.save_json(path,latest)
 return True

def progress_stamp(path):
 """Cheap revision of the local Continue Watching store, checked only on an idle visible show page."""
 try:
  stat=os.stat(path);return (stat.st_mtime_ns,stat.st_size)
 except FileNotFoundError:return None

def _premiumize(kind,params,state_dir):
 """The Premiumize cloud's entries for the page being watched (the saved list; the service and a Library refresh scan again)."""
 if params.get('folder') or params.get('local')=='1' or params.get('merge')=='1':return []
 try:
  import premiumize_library as pm
  return pm.listing(kind,state_dir,stale_ok=True)[0] if pm.signed(state_dir) else []
 except Exception as error:
  _quiet('library_watch:pm',error);return []

def watch(info,busy,refresh,wait,page,drive,state_dir,clock=time.monotonic,every=5,cloud_every=30,hydrate=None,art_every=PAUSE,art_busy=lambda:False,progress_signature=None,home=None,
          more=lambda:False,poll=None,background=lambda job:job()):
 """more(): the last batch of hydrate brought something and titles are still missing, so the next one follows at once. poll: while waiting, a Library page that opens is seen after
 this many seconds. background(job): where Drive is looked through; on a phone that took 11 s, and the posters of the page opened meanwhile must not wait for it."""
 last_path=None;last=None;cloud_at=-1e9;art_at=-1e9;cloud=[];cache_seen=False;art_pending=False;looking=[];found=[]
 def rest(seconds):
  if poll is None:return wait(seconds)
  while seconds>0:
   if wait(min(poll,seconds)):return True
   seconds-=poll;path=info()
   if found or path!=last_path and page.current_params(path) is not None:return False
  return False
 def entries(params,kind,**how):
  if params.get('show') and hasattr(page,'cloud_entries'):out=page.cloud_entries(params,drive,state_dir,**({'fresh':True} if 'fresh' in how else {}))
  else:out=[] if params.get('local')=='1' or (params.get('merge')=='1' and not params.get('folder')) else drive.listing(kind,state_dir,params.get('folder'),strict=True,**how)[0]
  if not params.get('show'):out=list(out)+_premiumize(kind,params,state_dir)   # a Premiumize cloud change refreshes the page too (scanned by its own timer, not each look)
  return out
 def look(path,params,kind):
  try:found.append((path,entries(params,kind,fresh=True)))
  except Exception as error:_quiet('library_watch:51',error)  # offline Drive must not hide a newly completed phone download
  finally:looking.clear()
 def arrived(path,cloud,cache_seen,art_at):
  while found:
   place,listed=found.pop(0)
   if place!=path:continue
   if listed!=cloud:art_at=-1e9      # films the page did not know: their posters need not wait for the pause
   cloud=listed;cache_seen=os.path.exists(os.path.join(state_dir,'drive-library.json'))
  return cloud,cache_seen,art_at
 while not rest(.5 if last_path is not None and more() else every):
  path=info();params=page.current_params(path)
  if params is None:
   last_path=None;last=None
   if home is not None:
    try:home()      # Home's row Local library follows the files as well
    except Exception as error:_quiet('library_watch:home',error)
   continue
  if busy():continue
  kind='tv' if params.get('type')=='tv' else 'movie';entered=path!=last_path
  if entered:
   last=None;cloud_at=-1e9;art_at=-1e9;last_path=path;cloud=[];cache_seen=False;art_pending=False
   if hydrate is not None:      # the list the page itself was drawn from, for its posters, before Drive is looked through
    try:cloud=entries(params,kind,stale_ok=True)
    except Exception as error:_quiet('library_watch:saved',error)
  cloud,cache_seen,art_at=arrived(path,cloud,cache_seen,art_at)
  try:
   local=[] if params.get('folder') and not params.get('show') and params.get('merge')!='1' else page.local_entries(kind,drive)
   if params.get('show'):
    local=[entry for entry in local if (page.show_key(entry.get('title')) if hasattr(page,'show_key') else entry.get('title','').casefold())==
           (page.show_key(params['show']) if hasattr(page,'show_key') else params['show'].casefold())]
   # Art is cosmetic; only media membership/paths need to refresh the page.
   progress=progress_signature() if (params.get('show') or kind=='movie') and progress_signature is not None else None
  except Exception:continue  # preserve the working page during an offline/failed check
  signature=lambda:json.dumps([local,cloud,progress],sort_keys=True)
  def show_again():
   if signature()==last and not (art_pending and not art_busy()):return last,art_pending
   # Also refresh on entry: a previous cached empty listing must not remain empty for five minutes.
   if busy() or info()!=path:return last,art_pending
   refresh('Container.Refresh');return signature(),False
  if hydrate is not None and (clock()-art_at>=art_every or (more() and not entered)) and not busy() and not art_busy() and info()==path:
   art_at=clock()
   try:art_pending=hydrate(params,local,cloud) or art_pending
   except Exception as error:_quiet('library_watch:60',error)  # cosmetic metadata must not interrupt completed-download discovery
   if art_pending:last,art_pending=show_again()
   if more():continue      # the other posters first, then Drive
  if not looking and (clock()-cloud_at>=cloud_every or (cache_seen and not os.path.exists(os.path.join(state_dir,'drive-library.json')))):
   cloud_at=clock();looking.append(path);background(lambda path=path,params=params,kind=kind:look(path,params,kind))
  cloud,cache_seen,art_at=arrived(path,cloud,cache_seen,art_at)
  last,art_pending=show_again()

def page_open(xbmc):
 """True while one of the app's Library pages is on the screen (asked once a second while the start is still going on, so nothing is loaded for it)."""
 if not xbmc.getCondVisibility('Window.IsActive(videos)'):return False
 path=xbmc.getInfoLabel('Container.FolderPath')
 return path.startswith('plugin://plugin.video.kodi.ios.watch/') and 'action=library' in path

def run(xbmc,xbmcaddon,xbmcvfs,monitor,profile):
 """Started 20 s after the app, or as soon as a Library page opens (page_open). Started early, Home's row keeps its 20 s: the start's seconds are Home's."""
 import sys,drivelibrary
 import web_name
 home_from=time.monotonic()+(20 if page_open(xbmc) else 0)
 try:
  addon=xbmcvfs.translatePath(xbmcaddon.Addon('plugin.video.kodi.ios.watch').getAddonInfo('path'))
  lib=os.path.join(addon,'resources','lib')
  if lib not in sys.path:sys.path.append(lib)
  import ios_library
  state_dir=str(profile/'addon_data/service.kodi.ios.bootstrap')
  info=lambda:xbmc.getInfoLabel('Container.FolderPath') if xbmc.getCondVisibility('Window.IsActive(videos)') else ''
  busy=lambda:xbmc.Player().isPlayingVideo() or xbmc.getCondVisibility('System.HasActiveModalDialog') or xbmc.getCondVisibility('Container.IsUpdating')
  # Owner (build 145): downloaded movies stayed grey. Notices.Active is 'true' for as long as any Elementum download
  # runs, so posters waited for every download to end. Art is a few small TMDb requests, cached once per title;
  # it now runs during downloads too (still never during playback, a dialog or a page load: busy()).
  art_busy=lambda:False
  try:key=drivelibrary.tmdb_key(xbmcvfs.translatePath(xbmcaddon.Addon('plugin.video.themoviedb.helper').getAddonInfo('path')))
  except Exception:key=''
  xbmc.log('Kodi iOS Library artwork: TMDb key %s'%('found' if key else 'missing'),xbmc.LOGINFO)   # PC #102: grey posters and no log line, so the key being empty could not be ruled out
  def get(url,timeout):
   with web_name.urlopen(url,timeout=timeout) as response:return response.read(1024*1024)
  notes={}
  def on_screen():
   return [xbmc.getInfoLabel('Container.ListItemPosition(%d).Label'%place) for place in range(24)]
  def hydrate(params,local,cloud):
   active=lambda:not monitor.abortRequested() and not busy() and not art_busy() and ios_library.current_params(info())==params
   return hydrate_artwork(params,local,cloud,drivelibrary,state_dir,key,get,active,log=lambda text:xbmc.log('Kodi iOS '+text,xbmc.LOGINFO),on_screen=on_screen,notes=notes)
  row=home_row(xbmc,ios_library,drivelibrary,state_dir,key,get,monitor,busy)
  progress_path=xbmcvfs.translatePath('special://profile/addon_data/plugin.video.kodi.ios.watch/continue.json')
  watch(info,busy,
        xbmc.executebuiltin,monitor.waitForAbort,ios_library,drivelibrary,
        state_dir,hydrate=hydrate,art_busy=art_busy,progress_signature=lambda:progress_stamp(progress_path),
        home=lambda:time.monotonic()>=home_from and row(),more=lambda:bool(notes.get('more')),poll=1,
        background=lambda job:threading.Thread(target=job,name='library drive look',daemon=True).start())
 except Exception as error:xbmc.log('Kodi iOS Library refresh unavailable: '+type(error).__name__,xbmc.LOGWARNING)

def home_row(xbmc,ios_library,drive,state_dir,key,get,monitor,busy):
 """ios_here.Follow for this Kodi: Home's row Local library loads again when a download finished or went, and its missing posters are asked for while Home is on the screen."""
 import ios_here,xbmcgui
 window=xbmcgui.Window(10000)
 shown=lambda:xbmc.getCondVisibility('Window.IsActive(home)') and not busy()
 active=lambda:not monitor.abortRequested() and shown()
 def fill(files):
  return any([hydrate_artwork({'type':kind},files[kind],[],drive,state_dir,key,get,active,max_titles=6,log=lambda text:xbmc.log('Kodi iOS '+text,xbmc.LOGINFO)) for kind in ios_here.KINDS])
 return ios_here.Follow(window.getProperty,window.setProperty,shown,lambda:ios_here.found(drive),fill)

def _quiet(where,error,_seen=set()):
 """Log an error that is deliberately not shown on screen, once per place and kind (loops run every second)."""
 key=(where,type(error).__name__)
 if key in _seen:return
 _seen.add(key)
 try:
  import xbmc,diagnostics;xbmc.log('Kodi iOS %s: %s: %s'%(where,type(error).__name__,diagnostics.error_text(error)),xbmc.LOGWARNING)
 except Exception:pass
