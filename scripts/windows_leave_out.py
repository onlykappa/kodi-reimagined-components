"""1.6, smaller: parts of the packed add-ons that no page of ours shows stay out of the Windows package (Sir, 2026-12-28: "account for every mb").

Only what Sir decided is in here (vault: Version 1.5/Smaller app 1.5.md, "Decided by Sir"). run() takes a part out while the package is built; asked() then reads every page and every
program file, and the build stops when one of them still names a part that is gone. An update takes the old copies away too: windows_installer.REMOVED reads FILES from here."""
from pathlib import Path
import re
import shutil

FONT = 'resource.font.robotocjksc'
# 72 MB. Japanese and Chinese come from the two Inter-Unicode files beside them, which both of the skin's sets name; these six are named by nobody.
FONTS = ('RobotoCJKSC-Bold.ttf', 'RobotoCJKSC-Light.ttf', 'RobotoCJKSC-Regular.ttf', 'RobotoCondensedCJK-Bold.ttf', 'RobotoCondensedCJK-Light.ttf', 'RobotoCondensedCJK-Regular.ttf')
CJK = ('Inter-Unicode-Bold.ttf', 'Inter-Unicode-Regular.ttf')      # these two have to stay
FILES = tuple('%s/resources/%s' % (FONT, name) for name in FONTS)      # under addons/
READ = ('.xml', '.py', '.json', '.xsp', '.js')


def asked(addons, names):
    """{name: [files that still name it]}, over every page and program file of the package."""
    found = {}
    for path in sorted(Path(addons).rglob('*')):
        if path.suffix.lower() in READ and path.is_file():
            data = path.read_bytes().lower()
            for name in names:
                if name.lower().encode() in data:
                    found.setdefault(name, []).append(path.relative_to(addons).as_posix())
    return found


def run(addons):
    """Takes the files out. A file that is not there any more means the add-on changed: then somebody has to look again."""
    addons = Path(addons)
    missing = [name for name in FILES + tuple('%s/resources/%s' % (FONT, name) for name in CJK) if not (addons / name).is_file()]
    if missing:
        raise ValueError('The font add-on changed, look at windows_leave_out.py again: ' + ', '.join(missing))
    for name in FILES:
        (addons / name).unlink()
    no_second_engine(addons)
    no_weather(addons)
    no_splash(addons)      # after the weather pages, which draw its lightning
    no_helpers(addons)


def check(addons):
    still = asked(addons, FONTS + WHOLE)
    if still:
        raise ValueError('Left out of the package but still asked for: ' + '; '.join('%s in %s' % (name, ', '.join(where[:3])) for name, where in sorted(still.items())))
    needed = needs(addons)
    if needed:
        raise ValueError('Left out of the package but an add-on needs it: ' + '; '.join(needed[:6]))


# --- weather and the old start pictures: whole add-ons, with the old skin's pages for them ------------------------------------------------------------------------------------------

SKIN = 'skin.arctic.fuse.3'
WEATHER, SPLASH = 'resource.images.arctic.weather', 'resource.images.arctic.splash'
WHOLE = (WEATHER, SPLASH)      # windows_installer.RETIRED takes the old copies away
SIDES = ('1080i', 'portrait')      # the pages, and the phone's, from which the Windows ones are made
BLOCK = r'(?m)^([ \t]*)<(include|variable|expression) name="%s"[^>\n]*>.*?\n\1</\2>[ \t]*\r?\n'


def _gone(skin, page):
    for side in SIDES:
        path = skin / side / page
        if path.is_file():
            path.unlink()
    for side in SIDES:
        path = skin / side / 'Includes.xml'
        if path.is_file():
            data = path.read_bytes()
            path.write_bytes(re.sub(rb'[ \t]*<include file="%s" />\r?\n' % re.escape(page.encode()), b'', data))


def _cut(path, pattern, new='', times=1):
    """One place of a page; the build stops when the old skin does not have it as it was."""
    text = path.read_bytes().decode('utf-8')
    text, n = re.subn(pattern, new, text, flags=re.S)
    if n != times:
        raise ValueError('%s changed (%d of %d places), look at windows_leave_out.py again: %s' % (path.name, n, times, pattern[:60]))
    path.write_bytes(text.encode('utf-8'))


def names_in(skin, pages):
    """The includes, variables and expressions these pages bring."""
    found = set()
    for page in pages:
        found |= set(re.findall(r'<(?:include|variable|expression) name="([^"]+)"', (skin / '1080i' / page).read_text(encoding='utf-8')))
    return found


def nobody_asks(skin, names):
    """No page and no menu of the skin names a piece that went with its page."""
    still, pattern = [], re.compile(r'(?<![\w])(%s)(?![\w])' % '|'.join(sorted(map(re.escape, names), key=len, reverse=True)))
    for path in sorted(skin.rglob('*')):
        if path.suffix in ('.xml', '.json', '.xmltemplate') and path.is_file():
            still += ['%s in %s' % (name, path.relative_to(skin).as_posix()) for name in sorted(set(pattern.findall(path.read_text(encoding='utf-8', errors='replace'))))]
    if still:
        raise ValueError('The old skin still asks for a piece that is gone: ' + '; '.join(still[:6]))


def _whole(addons, name):
    _cut(addons / SKIN / 'addon.xml', r'[ \t]*<import addon="%s"[^>]*/>\r?\n' % re.escape(name))
    if (addons / name).is_dir():      # the build does not fetch it (windows_payload.py)
        shutil.rmtree(addons / name)


WEATHER_PAGES = ('MyWeather.xml', 'Custom_1161_Dialog_Weather.xml', 'Custom_1196_WeatherCards.xml', 'Dialog_DialogWeather.xml', 'Includes_Weather.xml', 'Includes_Weather_Test.xml')
TILE = r'Skin\.String\(OptionsTiles\.0\$PARAM\[item\]\.Include'


def no_weather(addons):
    """The weather pictures, every weather page, and the menu entries that opened one (Sir, 2026-12-28)."""
    skin = Path(addons) / SKIN
    names, pages = names_in(skin, [p for p in WEATHER_PAGES if p.startswith(('Dialog_', 'Includes_'))]), skin / '1080i'
    for page in WEATHER_PAGES:
        _gone(skin, page)
    _cut(pages / 'Includes_ButtonMenu.xml', BLOCK % 'ButtonMenu_Weather')
    _cut(pages / 'Includes_ButtonMenu.xml', r'(?m)^([ \t]*)<include content="ButtonMenu_Weather" [^>\n]*>.*?\n\1</include>[ \t]*\r?\n')
    _cut(pages / 'Includes_Hubs.xml', BLOCK % 'Hub_Weather_Widget')
    _cut(pages / 'Includes_Hubs.xml', r'[ \t]*<item>\s*<label>\$LOCALIZE\[400\]</label>\s*<property name="guid">weather</property>.*?</item>[ \t]*\r?\n')
    # The menu's four tiles: the one that showed the weather shows who is signed in, and choosing a tile steps over it.
    _cut(pages / 'Dialog_DialogShortcuts.xml', r'(<onclick condition="%s,NowPlaying\)">Skin\.SetString\(OptionsTiles\.0\$PARAM\[item\]\.Include,)Weather\)' % TILE, r'\1SystemInfo)')
    _cut(pages / 'Dialog_DialogShortcuts.xml', r'[ \t]*<onclick condition="%s,Weather\)">[^\n]*\n' % TILE)
    tile = r'([ \t]*)<onload condition="String\.IsEmpty\(Skin\.String\(OptionsTiles\.03\.Include\)\)">Skin\.SetString\(OptionsTiles\.03\.Include,Weather\)</onload>'
    _cut(pages / 'Includes_Actions.xml', tile, r'\1<onload condition="String.IsEmpty(Skin.String(OptionsTiles.03.Include)) | Skin.String(OptionsTiles.03.Include,Weather)">'
         r'Skin.SetString(OptionsTiles.03.Include,Profile)</onload>')
    _cut(skin / 'shortcuts/skinvariables-shortcut-config.json', r'[ \t]*\{\s*"name": "Weather",\s*"path": "ActivateWindow\((?:weather|1161)\)",[^{}]*\},\r?\n', times=2)
    _cut(skin / 'shortcuts/generator/data/setup/widgets_row.xml', r'[ \t]*<rule>\s*<condition>\{item_path\}==Weather</condition>.*?</rule>[ \t]*\r?\n', times=2)
    nobody_asks(skin, names | {'ButtonMenu_Weather', 'Hub_Weather_Widget', 'MyWeather', 'ActivateWindow(weather)', 'ActivateWindow(1161)', 'ActivateWindow(1196)'})
    _whole(Path(addons), WEATHER)


SPLASH_PAGES = ('Custom_1191_Test.xml', 'Includes_StartUp_Test.xml', 'Includes_StartUp_Foliage.xml', 'Includes_StartUp_Weather.xml')
OWN_PICTURE = 'Exp_StartUp_CustomImage'      # a person's own start picture: that stays


def no_splash(addons):
    """The old skin's start pictures (Sir, 2026-12-28: "Old start up pictures gotta go"). The app has its own start page; where the old skin drew these, its plain dark ground stays."""
    skin = Path(addons) / SKIN
    pages = skin / '1080i'
    names = names_in(skin, SPLASH_PAGES[1:] + ('Includes_StartUp.xml',)) - {OWN_PICTURE}
    for page in SPLASH_PAGES:
        _gone(skin, page)
    for side in SIDES:
        path = skin / side / 'Includes_StartUp.xml'
        if path.is_file():
            kept = re.findall(r'<expression name="%s">[^<]*</expression>' % OWN_PICTURE, path.read_text(encoding='utf-8'))
            if len(kept) != 1:
                raise ValueError('Includes_StartUp.xml changed, look at windows_leave_out.py again')
            path.write_text("<?xml version='1.0' encoding='UTF-8'?>\n<includes>\n    %s\n</includes>\n" % kept[0], encoding='utf-8')
    _cut(pages / 'Includes_Background.xml', r'[ \t]*<include condition="!\$EXP\[Exp_StartUp_CustomImage\]">Background_StartUp_Layered</include>\r?\n')
    _cut(pages / 'Includes_Images.xml', r'[ \t]*<!-- The built-in splash is composited by Background_StartUp_Layered\. -->\r?\n[ \t]*<value>\$VAR\[Image_StartUp_Layer_Sky\]</value>\r?\n')
    _cut(pages / 'Timers.xml', r'[ \t]*<timer>\s*<name>splashtest_autotime</name>.*?</timer>[ \t]*\r?\n?')
    (skin / 'shortcuts/skinvariables-splash-test.json').unlink()
    nobody_asks(skin, names | {'splashtest_autotime', 'skinvariables-splash-test', 'ActivateWindow(1191)'})
    _whole(Path(addons), SPLASH)


# --- helper parts nobody uses -------------------------------------------------------------------------------------------------------------------------------------------------------

# Of the "20 left overs" (Sir, 2026-12-28) the ones no add-on of the package needs: {add-on: the name its Python is imported by}. skinshortcuts is named in one old way of skinvariables
# that no page of ours takes; simpleeval and unidecode were there for it alone. Not in here, because something uses them: resolveurl and jetextractors with their parts (Sports),
# simplejson (requests), typing_extensions (urllib3).
HELPERS = {'script.module.arrow': 'arrow', 'script.module.simplecache': 'simplecache', 'script.module.myconnpy': 'mysql', 'script.module.pytz': 'pytz', 'script.module.tzlocal': 'tzlocal',
           'script.module.tzdata': 'tzdata', 'script.module.backports.zoneinfo': 'backports.zoneinfo', 'script.skinshortcuts': 'skinshorcuts', 'script.module.simpleeval': 'simpleeval',
           'script.module.unidecode': 'unidecode'}


def no_helpers(addons):
    for name in HELPERS:
        if (Path(addons) / name).is_dir():      # the build does not fetch them (windows_payload.py)
            shutil.rmtree(Path(addons) / name)


def needs(addons):
    """['part in file'] for every add-on that names one of them as its need, and every program file that imports one."""
    named = re.compile(rb'<import\s[^>]*addon="(%s)"' % b'|'.join(re.escape(n.encode()) for n in HELPERS))
    used = re.compile(rb'(?m)^[ \t]*(?:import|from)[ \t]+(%s)\b' % b'|'.join(re.escape(n.encode()) for n in HELPERS.values()))
    out = []
    for path in sorted(Path(addons).rglob('*')):
        pattern = named if path.name == 'addon.xml' else used if path.suffix == '.py' else None
        if pattern and path.is_file():
            out += ['%s in %s' % (name.decode(), path.relative_to(addons).as_posix()) for name in sorted(set(pattern.findall(path.read_bytes())))]
    return out


# --- the P2P engine, once -----------------------------------------------------------------------------------------------------------------------------------------------------------

ENGINE = 'plugin.video.elementum'
SECOND = ENGINE + '/resources/bin/windows_x64/elementum.dll'      # 49 MB, and as much again in the profile of everybody who uses P2P: Elementum copies the folder there


def no_second_engine(addons):
    """Elementum's engine lies there twice: as a program, which the app runs, and as a library that runs inside Kodi (Sir, 2026-12-28: "we will fix p2p engine size aswell").
    The library only came into use when the program did not start, or through a setting of Elementum's. Inside Kodi it cannot be stopped or tied (engine_job.py), so that way is closed.
    Elementum itself takes the old copy out of the profile: it deletes there what its own folder no longer has."""
    addons = Path(addons)
    _cut(addons / ENGINE / 'resources/site-packages/elementum/daemon.py', r'force_library = ADDON\.getSetting\("local_force_library"\)', 'force_library = u"false"      # no library in this package')
    _cut(addons / ENGINE / 'resources/settings.xml', r'(<setting id="local_force_library" )(?=[^>]*>)', r'\1visible="false" ')
    if not (addons / SECOND).with_suffix('.exe').is_file():
        raise ValueError('No engine program in the package')
    (addons / SECOND).unlink()
