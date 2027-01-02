"""The rows that know the person (1.7, section 6), from their saved titles: nothing on the network is asked here, so a row is on the page as fast as a file is read.

plugin://plugin.video.kodi.ios.watch/?action=row&row=NAME&page=home|movies|tv|anime&stamp=...

Names, files and rules are in the bootstrap's row_lists.py; its service makes the titles (row_worker.py) and changes the stamp when there are others. A list with no titles is empty and ends
well, so the page hides the row; its state is in Home's property KodiIOS.RowState.NAME.PAGE (ready, making, nothing, sign_in)."""
import sys,time

STATE='KodiIOS.RowState.'

def directory(handle,params):
 import xbmc,xbmcaddon,xbmcgui,xbmcplugin,xbmcvfs
 import ios_cache
 began=time.monotonic();row,page=params.get('row') or '',params.get('page') or 'home'
 found={'items':[],'state':'','age':None,'source':''}
 try:
  sys.path.append(xbmcvfs.translatePath(xbmcaddon.Addon('service.kodi.ios.bootstrap').getAddonInfo('path'))+'/resources/lib')
  import row_lists
  found=row_lists.shown(xbmcvfs.translatePath('special://profile/'),row,page)
  rows=[]
  for item in found['items']:
   try:rows.append((item['path'],ios_cache.list_item(xbmcgui,item),bool(item.get('folder'))))
   except Exception:continue
  xbmcplugin.addDirectoryItems(handle,rows,len(rows))
  kind=ios_cache.content(found['items'])
  if kind:xbmcplugin.setContent(handle,kind)
  xbmcgui.Window(10000).setProperty('%s%s.%s'%(STATE,row,page),found['state'])
 except Exception as error:xbmc.log('Kodi iOS rows: %s on %s could not be listed: %s'%(row[:30],page[:10],type(error).__name__),xbmc.LOGWARNING)
 xbmcplugin.endOfDirectory(handle,succeeded=True,cacheToDisc=False)
 xbmc.log('Kodi iOS rows: %s on %s, %d titles (%s, %s), %d minutes old, in %.1f ms'%(row[:30],page[:10],len(found['items']),found['state'],found['source'],(found['age'] or 0)/60,1000*(time.monotonic()-began)),xbmc.LOGINFO)
 return len(found['items'])
