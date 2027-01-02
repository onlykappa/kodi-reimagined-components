"""Host regression tests; these do not establish iPhone runtime success."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json,sys,tempfile,unittest,xml.etree.ElementTree as ET
from pathlib import Path
import shared_files
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(shared_files.LIB))
from startup import generate,failure,FUSE
from navigation import patch_window
class Startup(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.skin=Path(self.tmp.name)
  (self.skin/'shortcuts').mkdir();(self.skin/'1080i').mkdir();self.calls=[]
  for name in ['skinvariables-splash.json','skinvariables-build-templates.json','skinviewtypes.json']:(self.skin/'shortcuts'/name).write_text('{}')
  (self.skin/'shortcuts/skinvariables-generator.json').write_text(json.dumps({'folder':'1080i','output':'script-skinvariables-generator-includes-{skinuser}.xml'}))
 def invoke(self,command):
  self.calls.append(command)
  if 'buildviews' in command:
   (self.skin/'1080i/script-skinviewtypes-includes.xml').write_text('<includes><expression name="ready">true</expression></includes>')
  else:
   (self.skin/'1080i/script-skinvariables-generator-includes-.xml').write_text('<includes>'+''.join('<include name="'+n+'"/>' for n in ['skinvariables-homewidgets-standard','skinvariables-homewidgets-standard-onunload','skinvariables-homewidgets-combined-info'])+'</includes>')
 def test_order_no_reload(self):
  result=generate(self.skin,lambda:FUSE,self.invoke,lambda _:False)
  self.assertTrue(result['shortcuts_verified']);self.assertFalse(result['phone_navigation_verified'])
  self.assertIn('buildviews',self.calls[0]);self.assertIn('buildtemplate',self.calls[1]);self.assertTrue(all('no_reload=true' in c for c in self.calls))
 def test_set_up_build_hashes_the_same_as_the_one_fuse_home_asks_for(self):
  # ISSUE-697: script.skinvariables hashes the parameters it is not told to ignore. The set-up build said lastbuildtime=ios-touch-navigation-r2 while Fuse's Home asks with the skin string
  # (r11), so every first Home load rebuilt the shortcuts (7-13 s on the iPhone 7) and reloaded the skin.
  from urllib.parse import parse_qsl
  stamp='ios-touch-navigation-r11'
  generate(self.skin,lambda:FUSE,self.invoke,lambda _:False,rebuild_stamp=stamp)
  ours=[c for c in self.calls if 'buildtemplate' in c][0]
  params=[tuple(x.split('=',1)) for x in ours[ours.index('script.skinvariables,')+len('script.skinvariables,'):-1].split(',')]
  fuse=parse_qsl('action=buildtemplate&background=true&lastbuildtime='+stamp)
  ignored={'force','no_reload','genxml','background'}
  self.assertEqual([p for p in params if p[0] not in ignored],[p for p in fuse if p[0] not in ignored])
 def home_asks(self,kept,labels):
  """Would Fuse's Home build its rows again? The sum script.skinvariables 2.2.10 makes (template.py update_xml, script.py map_args), with the real rule file's line."""
  import hashlib
  rule=json.loads((self.skin/'shortcuts/skinvariables-build-templates.json').read_text())['actions'][0][len('route='):].format(skinstring_lastbuildtime=labels.get('Skin.String(Shortcuts.RebuildDateTime)',''))
  params={k:(v or None) for k,v in (x.split('=',1) for x in rule.split('&'))};params.pop('background')
  text=(self.skin/'shortcuts/skinvariables-generator.json').read_bytes().decode()
  made=(self.skin/'1080i/script-skinvariables-generator-includes-.xml').read_bytes().decode()
  full='_'.join(['_'.join('%s.%s'%p for p in params.items()),'',text,labels['System.ProfileName']])+'--'+made
  return kept.get('script-skinvariables-generator-hash')!=hashlib.md5(full.encode()).hexdigest()
 def test_home_does_not_build_its_rows_again_after_set_up(self):
  # iPhone 1408 (simulator, three first starts): the first time Home loaded after the checklist it built its rows once more (3 to 7 s) and loaded the skin a fourth time, once under a
  # show's open page. The set-up's quiet build (no_reload) leaves the sum of the file as it was BEFORE the build.
  import re,startup
  rule={'infolabels':{'skinstring_lastbuildtime':'Skin.String(Shortcuts.RebuildDateTime)'},'actions':['route=action=buildtemplate&background=true&lastbuildtime={skinstring_lastbuildtime}']}
  (self.skin/'shortcuts/skinvariables-build-templates.json').write_text(json.dumps(rule))
  for stamp in ('ios-touch-navigation-r11','2026-10-08_09:27:36',''):
   labels={'Skin.String(Shortcuts.RebuildDateTime)':stamp,'System.ProfileName':'Master user'};kept={'script-skinvariables-generator-hash':'of the file before'}
   def invoke(command):
    found=re.fullmatch(r'Skin\.SetString\(([^,]+),(\w+)\)',command)
    if found:kept[found[1]]=found[2]
    else:self.invoke(command)
   generate(self.skin,lambda:FUSE,invoke,lambda _:False,rebuild_stamp=stamp)
   self.assertTrue(self.home_asks(kept,labels),stamp)
   self.assertTrue(startup.as_home_asks(self.skin,lambda label:labels.get(label,''),invoke))
   self.assertFalse(self.home_asks(kept,labels),stamp)
   target=self.skin/'1080i/script-skinvariables-generator-includes-.xml';target.write_text(target.read_text().replace('</includes>','<include name="new"/></includes>'))
   self.assertTrue(self.home_asks(kept,labels),'a changed file is built again as before')
 def test_a_rule_we_do_not_know_changes_nothing(self):
  import startup
  generate(self.skin,lambda:FUSE,self.invoke,lambda _:False);self.calls=[]
  for rule in ('{}','{"actions":["RunScript(x)"]}','{"actions":["route=action=buildtemplate&genxml=x"]}','no json'):
   (self.skin/'shortcuts/skinvariables-build-templates.json').write_text(rule)
   self.assertFalse(startup.as_home_asks(self.skin,lambda label:'',self.calls.append),rule)
  self.assertEqual(self.calls,[])
 def test_the_service_says_so_right_before_its_one_reload(self):
  text=(shared_files.BOOT/'service.py').read_text(encoding='utf-8')
  part=text[text.index('# Exactly one reload after verified generation'):text.index('# The Getting ready screen covers that reload too')]
  self.assertEqual([part.count(x) for x in ('as_home_asks(',"invoke('ReloadSkin()')")],[1,1]);self.assertLess(part.index('as_home_asks('),part.index("invoke('ReloadSkin()')"))
 def test_odd_stamp_is_left_out_not_passed(self):
  generate(self.skin,lambda:FUSE,self.invoke,lambda _:False,rebuild_stamp='a b,c)')
  self.assertNotIn('lastbuildtime',[c for c in self.calls if 'buildtemplate' in c][0])
 def test_wrong_skin_refused(self):
  with self.assertRaises(RuntimeError):generate(self.skin,lambda:'skin.estuary',self.invoke,lambda _:False)
  self.assertEqual([],self.calls)
 def test_skin_change_aborts(self):
  def invoke(c):self.invoke(c);self.current='skin.estuary'
  self.current=FUSE
  with self.assertRaises(RuntimeError):generate(self.skin,lambda:self.current,invoke,lambda _:False)
  self.assertEqual(1,len(self.calls))
 def test_bad_json_before_invocation(self):
  (self.skin/'shortcuts/skinvariables-splash.json').write_text('')
  with self.assertRaises(ValueError):generate(self.skin,lambda:FUSE,self.invoke,lambda _:False)
  self.assertEqual([],self.calls)
 def test_stale_valid_xml_does_not_pass(self):
  self.invoke('buildviews');self.calls=[]
  with self.assertRaises(RuntimeError):generate(self.skin,lambda:FUSE,lambda c:self.calls.append(c),lambda _:False,timeout=.5)
  self.assertEqual(1,len(self.calls))
 def test_partial_output_waits(self):
  def invoke(c):(self.skin/'1080i/script-skinviewtypes-includes.xml').write_text('<includes>')
  with self.assertRaises(RuntimeError):generate(self.skin,lambda:FUSE,invoke,lambda _:False,timeout=.5)
 def test_cancel(self):
  with self.assertRaises(RuntimeError):generate(self.skin,lambda:FUSE,lambda c:None,lambda _:True)
 def test_upgrade_guards_helpers_and_remains_idempotent(self):
  source=b'<window><onload>RunScript(script.skinvariables)</onload><onload>AlarmClock(x,ReloadSkin(),00:00,silent)</onload><include>Action_BuildViews</include><controls/></window>'
  first=patch_window(source,'Home.xml');self.assertEqual(first,patch_window(first,'Home.xml'))
  root=ET.fromstring(first)
  for n in list(root.findall('onload'))[:2]+root.findall('include'):self.assertIn('KodiIOS.Activating',n.get('condition',''))
  old=first.replace(b'ios-touch-navigation-r11',b'ios-touch-navigation-r10');new=patch_window(old,'Home.xml')
  self.assertEqual(1,len(ET.fromstring(new).findall("controls/control[@id='98200']")));self.assertEqual(new,first)
 def asked(self,page,service,cover):
  """Which of Fuse's own first-run work a Home asks for when Kodi opens it: with the service's property up or not, with the first open's cover up or not."""
  facts={'true':True,'!Skin.HasSetting(Home.FirstRun)':True,'String.IsEmpty(Window(Home).Property(KodiIOS.Activating))':not service,'!Skin.HasSetting(Portrait.FirstCover)':not cover}
  found=[]
  for node in ET.fromstring(page):
   if node.text and ('script.skinvariables' in node.text or 'ReloadSkin' in node.text or 'Action_Build' in node.text):
    terms=node.get('condition','true').replace('[','').replace(']','').split(' + ');self.assertLessEqual(set(terms),set(facts))
    if all(facts[t] for t in terms):found.append(node.text)
  return found
 def test_a_home_opened_before_our_service_leaves_the_skin_alone(self):
  """A slow first start (package 1409 on an iPad, 2027-01-01): Home stood 1.5 s before the service did, and Fuse built into the skin that was about to be copied."""
  source=(b'<window><include>Action_BuildViews</include><include condition="true">Action_BuildShortcuts_OnLoad</include>'
          b'<onload condition="!Skin.HasSetting(Home.FirstRun)">AlarmClock(reloadskin,ReloadSkin(),00:00,silent)</onload><controls/></window>')
  page=patch_window(source,'Home.xml')
  self.assertEqual([],self.asked(page,service=False,cover=True))      # the first open, the service not there yet
  self.assertEqual([],self.asked(page,service=True,cover=True));self.assertEqual([],self.asked(page,service=True,cover=False))
  self.assertEqual(3,len(self.asked(page,service=False,cover=False)))      # every later start: Fuse looks after its files as before
  self.assertEqual(page,patch_window(page,'Home.xml'))
 def test_the_cover_is_up_before_home_and_goes_after_the_set_up(self):
  import portrait
  page=portrait.STARTUP.decode();self.assertIn('Skin.SetBool(Portrait.FirstCover)',page)
  first=[l for l in ET.fromstring(page).findall('onload') if 'ReplaceWindow' in (l.text or '')]
  self.assertEqual(['Skin.HasSetting(Portrait.FuseStartupDone)'],[l.get('condition') for l in first])      # a first open does not go to Home from here: Fuse's script does, later
 def test_error_evidence_does_not_leak_message(self):
  try:raise RuntimeError('https://private.invalid token=SECRET account@example.com')
  except RuntimeError as e:receipt=failure(e,'build_views')
  self.assertNotIn('SECRET',json.dumps(receipt));self.assertEqual('RuntimeError',receipt['error_type']);self.assertTrue(receipt['frames'])
if __name__=='__main__':unittest.main()
