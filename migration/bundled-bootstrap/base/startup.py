"""Serialize Fuse activation and real helper generation; never accept a skin dialog."""
import json,traceback,xml.etree.ElementTree as ET
from pathlib import Path
LOCK='KodiIOS.Activating'
FUSE='skin.arctic.fuse.3'

def generate(skin,current_skin,invoke,wait,skinuser='',stage=lambda value:None,timeout=45,rebuild_stamp=''):
 skin=Path(skin)
 for name in ['skinvariables-splash.json','skinvariables-build-templates.json','skinvariables-generator.json','skinviewtypes.json']:
  json.loads((skin/'shortcuts'/name).read_text())
 def ready(path,required=(),views=False):
  try:
   root=ET.parse(path).getroot()
   if root.tag!='includes':return False
   names={e.get('name') for e in root}
   if views:return bool(root.findall('expression')) and 'Exp_ViewTypes_RebuildPending' not in names
   return set(required)<=names
  except (OSError,ET.ParseError):return False
 def stamp(path):
  try:return (path.stat().st_mtime_ns,path.stat().st_size)
  except OSError:return None
 def poll(path,before,required=(),views=False):
  # A count-based bounded wait is deterministic in tests and aborts on skin changes.
  for _ in range(int(timeout/0.25)):
   if current_skin()!=FUSE:raise RuntimeError('Active skin changed during generation')
   if stamp(path)!=before and ready(path,required,views):return
   if wait(0.25):raise RuntimeError('Startup generation cancelled')
  raise RuntimeError('Generated include verification timed out: '+path.name)
 if current_skin()!=FUSE:raise RuntimeError('Fuse is not active before generation')
 stage('build_views')
 views=skin/'1080i/script-skinviewtypes-includes.xml';before=stamp(views)
 invoke('RunScript(script.skinvariables,action=buildviews,force=true,no_reload=true)')
 poll(views,before,views=True)
 stage('build_shortcuts')
 meta=json.loads((skin/'shortcuts/skinvariables-generator.json').read_text())
 output=meta['output'].format(skinuser=skinuser)
 if Path(output).name!=output:raise ValueError('Unsafe generated filename')
 folder=meta.get('folder','1080i')
 if folder!='1080i':raise ValueError('Unexpected generated folder')
 target=skin/folder/output;before=stamp(target)
 # script.skinvariables hashes every parameter it is given. Fuse's Home asks for this same build with lastbuildtime=<Skin.String(Shortcuts.RebuildDateTime)>; this call used to say a fixed
 # 'ios-touch-navigation-r2', so the hashes never matched and the first Home load rebuilt everything again (7 to 13 s on the iPhone 7, twice at once) and reloaded the skin (ISSUE-697).
 import re
 stamp_arg=(',lastbuildtime='+rebuild_stamp) if re.fullmatch(r'[A-Za-z0-9._-]+',rebuild_stamp or '') else ''
 invoke('RunScript(script.skinvariables,action=buildtemplate,force=true,no_reload=true,background=true%s)'%stamp_arg)
 poll(target,before,['skinvariables-homewidgets-standard','skinvariables-homewidgets-standard-onunload','skinvariables-homewidgets-combined-info'])
 stage('generation_verified')
 return {'views_verified':True,'shortcuts_verified':True,'phone_navigation_verified':False}

def as_home_asks(skin,label,invoke):
 """Tell script.skinvariables that its rows file is the one Home will ask for. False: nothing said, Home builds it once more as before.

 Each time Home loads it asks for the build again and compares one sum: what it asks with, the template, the profile's name and the file as it is now. A build with no_reload leaves the sum
 of the file as it was BEFORE it, so after every first set-up the next Home built the rows again (3 to 7 s) and loaded the skin a fourth time (iPhone 1408, three first starts of three).
 Call it when nothing changes the file any more, before the skin is loaded. The sum as in script.skinvariables 2.2.10 (template.py update_xml): another version only builds once more."""
 import hashlib
 skin=Path(skin)
 try:
  route=json.loads((skin/'shortcuts/skinvariables-build-templates.json').read_text(encoding='utf-8'))['actions'][0]
  if not route.startswith('route='):return False
  asked=route[6:].replace('{skinstring_lastbuildtime}',label('Skin.String(Shortcuts.RebuildDateTime)') or '')
  asks={key:value.strip("'").strip('"') or None for key,value in (part.split('=',1) for part in asked.split('&'))}
  if asks.pop('background',None) is None or set(asks)!={'action','lastbuildtime'}:return False
  text=(skin/'shortcuts/skinvariables-generator.json').read_bytes().decode('utf-8');meta=json.loads(text)
  user=label('Skin.String(SkinVariables.SkinUser)') or ''
  made=(skin/meta['folder']/meta['output'].format(skinuser=user)).read_bytes().decode('utf-8')
 except (OSError,ValueError,LookupError,AttributeError,TypeError):return False
 full='_'.join(['_'.join('%s.%s'%pair for pair in asks.items()),'',text,label('System.ProfileName') or ''])+'--'+made
 invoke('Skin.SetString(script-skinvariables-generator%s-hash,%s)'%(user,hashlib.md5(full.encode('utf-8')).hexdigest()))
 return True

def failure(error,stage):
 # No exception message, locals or absolute paths: those may contain account data.
 frames=traceback.extract_tb(error.__traceback__)
 return {'status':'FAILED','stage':stage,'error_type':type(error).__name__,
         'frames':[{'file':Path(f.filename).name,'line':f.lineno,'function':f.name} for f in frames],
         'device_success':False}
