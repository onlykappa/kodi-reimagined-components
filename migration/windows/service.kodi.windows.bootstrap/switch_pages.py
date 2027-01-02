"""Customisation and Streaming pages of the Windows Settings (IOSWinCustom.xml, IOSWinTabs.xml, IOSWinRows.xml, IOSWinStreaming.xml, IOSWinBadges.xml, IOSWinInfo.xml, IOSWinControls.xml, IOSWinViews.xml, drawn by
migration/windows/ui/customise.py). Compatible with Kodi's embedded Python 3.8.

The rows are the phone's own (settings_page.py lists: the same skin settings and names), so a choice made here is the choice the phone makes. Row kinds:
  switch  a skin setting that is on or off (some are stored inverted); a click runs Skin.ToggleSetting and the row's follow-up (the Tabs rows run tabs_sync so the tab bar follows)
  radio   one of several ways to show something (View types): a click runs the row's builtins, a tick shows the one that is set
  action  runs the phone's builtins (Hide controls after, the rows of a tab); the value on the right is read from the skin
  open    opens another of these pages (the Customisation list), or a Kodi window / script
Window property cu.N is the state of row N: '1' on or ticked, otherwise '0' (action rows: the value text).
"""
import sys

FIRST_ROW = 9920
CLOSE = 9900
RESET = 9890                   # "Reset to defaults" under a page's rows, "Reset all to defaults" on the Customisation page (boards v1.7/custom-01 and custom-02)
PAGES = {'custom': ('Customisation', 'IOSWinCustom.xml'), 'menu': ('Menu', 'IOSWinTabs.xml'), 'rows': ('Rows', 'IOSWinRows.xml'), 'streaming': ('Streaming', 'IOSWinStreaming.xml'),
         'badges': ('Poster badges', 'IOSWinBadges.xml'), 'info': ('Info page', 'IOSWinInfo.xml'), 'controls': ('Video controls', 'IOSWinControls.xml'), 'views': ('View types', 'IOSWinViews.xml')}
TWO = {'custom': 2, 'streaming': 2}     # full two-column pages: how many groups go in the left column (owner 2026-12-18, the README's Customise board); the others stay sheets
# The Customisation page (board v1.7/custom-01): (name, grey line, glyph, tint, what it opens).
HUB = [('Look', [('Colour', 'The colour of buttons and marks', 'palette.png', 'FFE0508F', 'colour'),
                  ('Layout', 'How pages and rows are laid out', 'table-cells-large.png', 'FFBF5AF2', 'layout'), ('View types', 'Size and shape of lists', 'grip.png', 'FFBF5AF2', 'views'), ('Poster badges', 'Marks on posters', 'circle-check.png', 'FFFF9F0A', 'badges')]),
       ('Options', [('Info page', 'What a film or show page lists', 'circle-info.png', 'FF636366', 'info'), ('Video controls', 'Buttons while playing', 'circle-play.png', 'FF30D158', 'controls')]),
       ('Menu and rows', [('Menu', 'The buttons and their order', 'bars.png', 'FF0A84FF', 'menu'), ('Rows', 'What is on Home, Movies and TV', 'list.png', 'FF0A84FF', 'rows'),
                          ('Start page', 'What opens first', 'house.png', 'FF30D158', 'start')]),
       ('More', [('Skin settings', 'The rest of the look', 'paintbrush.png', 'FFBF5AF2', 'RunScript(service.kodi.ios.bootstrap,skin_settings_page)'),
                 ('TMDb Helper', 'Fills the Home rows', 'film.png', 'FF01B4E4', 'Addon.OpenSettings(plugin.video.themoviedb.helper)')])]
RESETS = ('colour', 'layout', 'views', 'badges', 'info', 'controls', 'menu', 'rows', 'start')      # what "Reset all" puts back
FRESH_ON = ('OSD.InfoOverlay.DisablePlotRatingsOnInfo',)      # skin settings that are on in a new app (player_osd.DEFAULT_ONLOAD)
HIDE, HIDE_FRESH = 'OSD_Timeout', '3'                         # as set_extra.HIDE


def _builtins(actions):
    return [a for a in str(actions).split('\x00') if a and not a.startswith(('SetProperty(', 'SetFocus('))]


# Version 1.1: on the PC "Download with the app itself" is the normal route (it is what makes Where downloads go govern the Download button), so it is no longer "(testing)" and
# does not promise Drive. The phone's page keeps its words (settings_page.STREAM); only this PC page is reworded.
WORDS = {'Downloads (testing)': 'Downloads', 'Tap a quality, it goes to Drive': 'Tap a quality, it saves where you chose',
         'Off: Elementum finds the download as before. On: the app searches and shows the quality card. Peers still use Elementum.':
         'On: the app searches, shows the quality card and saves to Where downloads go. Off: Elementum finds it. Peers use Elementum.'}


def _say(text):
    return WORDS.get(text, text)


def groups(kind, lib=None):
    """[(caption, [row dict, ...]), ...] for a page, in the phone's order."""
    if lib and lib not in sys.path:
        sys.path.insert(0, lib)
    if kind == 'custom':
        return [(caption, [{'kind': 'open', 'text': text, 'line': line, 'glyph': glyph, 'tint': tint, 'target': target} for text, line, glyph, tint, target in rows]) for caption, rows in HUB]
    import settings_page as sp
    source = {'rows': sp.tab_page(True)[1:], 'streaming': sp.STREAM, 'badges': sp.BADGES, 'info': sp.INFO_PC, 'controls': sp.OSD, 'views': sp.VIEWS}[kind]      # Menu: menu_page.py
    out = []
    for caption, rows, _ in source:
        made = []
        for row in rows:
            if isinstance(row, dict):
                made.append(dict(row, kind='switch'))
            elif row[0] == 'radio':
                made.append({'kind': 'radio', 'text': row[1][1], 'actions': _builtins(row[1][2]), 'cond': row[2]})
            elif row[0] == 'value' and _builtins(row[1][2]):
                made.append({'kind': 'action', 'text': row[1][1], 'actions': _builtins(row[1][2]), 'value': row[1][5]})
            elif row[0] == 'value' and row[1][5] and '$' not in str(row[1][5]):
                made.append({'kind': 'fixed', 'text': row[1][1], 'value': row[1][5]})     # the phone's 'Always on' tabs: shown, nothing to click
        if made:
            out.append((_say(caption), [dict(r, sub=_say(r['sub'])) if r.get('sub') else r for r in made]))
    return out


def notes(kind, lib=None):
    """{caption: the phone's grey line under that group} (settings_page lists), for the two-column pages."""
    if kind not in ('rows', 'streaming', 'badges', 'info', 'controls', 'views'):
        return {}
    if lib and lib not in sys.path:
        sys.path.insert(0, lib)
    import settings_page as sp
    source = {'rows': sp.tab_page(True)[1:], 'streaming': sp.STREAM, 'badges': sp.BADGES, 'info': sp.INFO_PC, 'controls': sp.OSD, 'views': sp.VIEWS}[kind]
    return {_say(caption): _say(note) for caption, _, note in source if note}


def flat(kind, lib=None):
    return [r for _, rows in groups(kind, lib) for r in rows]


def info_value(expr, get):
    """The text of an `$INFO[label,prefix,suffix]` value (get(label) reads one skin label); '' when the label is empty."""
    expr = str(expr or '')
    if not expr.startswith('$INFO[') or not expr.endswith(']'):
        return expr
    parts = expr[6:-1].split(',')
    value = get(parts[0])
    if not value:
        return ''
    return (parts[1] if len(parts) > 1 else '') + value + (parts[2] if len(parts) > 2 else '')


def resets(kind, lib=None):
    """The builtins that put a page of switches back to how it is in a new app."""
    out, after, picked = [], [], False
    for row in flat(kind, lib):
        if row['kind'] == 'switch':
            out.append('Skin.%s(%s)' % ('SetBool' if row['setting'] in FRESH_ON else 'Reset', row['setting']))
            if row.get('then') and row['then'] not in after:
                after.append(row['then'])
        elif row['kind'] == 'radio' and not picked:      # the first choice is the one a new app has
            picked = True
            out += row['actions']
        elif row['kind'] == 'action' and HIDE in ' '.join(row['actions']):
            out.append('Skin.SetString(%s,%s)' % (HIDE, HIDE_FRESH))
    return out + after


def reset_words(kind):
    """(question, grey line) of the card that asks first."""
    from shared import t
    if kind == 'custom':
        return t('Reset all to defaults?'), t('Every page goes back to how it was when new. Sign-ins and favourites stay.')
    if kind == 'menu':
        return t('Reset %s?') % t('Menu'), t('Back to Sports, in the usual order.')
    if kind == 'layout':
        return t('Reset %s?') % t('Layout'), t('Back to the normal look.')
    if kind == 'colour':
        return t('Reset %s?') % t('Colour'), t('Back to the normal look.')
    return t('Reset %s?') % t('Start page' if kind == 'start' else PAGES[kind][0]), (
        t('Back to the rows the app came with.') if kind == 'rows' else t('Back to Home.') if kind == 'start' else t('This page goes back to how it was when new.'))


def reset_rows(xbmc, profile, skin):
    """Home, Movies and TV get the rows the app came with (rows_editor keeps a copy before the first change), then the pages are drawn again."""
    import rows_editor
    changed = [rows_editor.restore(profile, lst) for _, _, lst in rows_editor.TABS]
    if any(changed):
        xbmc.executebuiltin('RunScript(service.kodi.windows.bootstrap,home_rows)')      # page and lists together
        xbmc.executebuiltin('RunScript(service.kodi.ios.bootstrap,customise_counts)')
    return any(changed)


def reset(kind, lib=None):
    import xbmc
    import xbmcvfs
    for name in RESETS if kind == 'custom' else (kind,):
        if name == 'rows':
            reset_rows(xbmc, xbmcvfs.translatePath('special://profile/'), xbmcvfs.translatePath('special://skin/'))
        elif name == 'start':
            import set_extra
            set_extra.set_page_key(xbmc, '')
        elif name == 'colour':
            import look_colour
            look_colour.reset(xbmc)
        elif name == 'layout':
            import layout_page
            layout_page.reset(xbmc, xbmcvfs.translatePath('special://profile/'))
        elif name == 'menu':
            import menu_order
            menu_order.reset(xbmc)
        else:
            for action in resets(name, lib):
                xbmc.executebuiltin(action)
    xbmc.sleep(200)


def ask_reset(kind, lib=None):
    """True when the person said yes and it was done."""
    import set_controls
    title, line = reset_words(kind)
    if not set_controls.ask(title, line, 'Cancel', 'Reset', risky=True):
        return False
    reset(kind, lib)
    return True


def is_on(switch, has):
    """True when the row shows on: `has(setting)` is the skin setting; an inverted setting is on while the skin setting is off."""
    return bool(has(switch['setting'])) != bool(switch.get('inverted'))


def show(kind):
    if kind == 'start':
        import start_page
        start_page.show()
        return
    if kind == 'colour':
        import look_colour
        look_colour.show()
        return
    if kind == 'layout':
        import layout_page
        layout_page.show()
        return
    if kind == 'views':
        import view_types
        view_types.show()
        return
    if kind == 'rows':
        import rows_board
        rows_board.show()
        return
    if kind == 'menu':
        import menu_page
        menu_page.show()
        return
    if kind == 'controls':
        return __import__('video_controls').show()      # Version 1.7: its own page, with an example beside it (ui/controlspage.py)
    import time
    import xbmc
    import xbmcgui
    import xbmcaddon
    path = xbmcaddon.Addon('service.kodi.ios.bootstrap').getAddonInfo('path')
    lib = path.rstrip('/\\') + '/resources/lib'
    rows = flat(kind, lib)
    has = lambda setting: xbmc.getCondVisibility('Skin.HasSetting(%s)' % setting)

    class Sheet(xbmcgui.WindowXMLDialog):
        def onInit(self):
            self.draw()
            self.setFocusId(FIRST_ROW + next(n for n, r in enumerate(rows) if r['kind'] != 'fixed'))   # an 'Always on' row has no button

        def draw(self):
            for n, row in enumerate(rows):
                if row['kind'] == 'switch':
                    value = '1' if is_on(row, has) else '0'
                elif row['kind'] == 'radio':
                    value = '1' if xbmc.getCondVisibility(row['cond']) else '0'
                elif row['kind'] == 'action':
                    value = info_value(row.get('value'), xbmc.getInfoLabel)
                elif row.get('target') == 'start':
                    import set_extra
                    from shared import t
                    value = t(set_extra.START_NAMES[set_extra.opens_on(xbmc)])
                elif row.get('target') == 'colour':
                    import look_colour
                    from shared import t
                    now = look_colour.chosen(xbmc)
                    value = t(now['name']) if now else ''
                elif row.get('target') == 'layout':
                    import layout_choice
                    import layout_page
                    import xbmcvfs
                    value = layout_page.value(layout_choice.load(xbmcvfs.translatePath('special://profile/')))
                elif row.get('target') == 'views':
                    import view_types
                    value = view_types.value(xbmc)
                elif row.get('target') == 'menu':
                    import menu_order
                    from shared import t
                    value = ', '.join(t(menu_order.pick_name(key)) for key in menu_order.picks(xbmc))
                else:
                    value = ''
                self.setProperty('cu.%d' % n, value)

        def onClick(self, control):
            if control in (CLOSE, 9001):      # 9001: the chevron of the Customisation page
                self.close()
                return
            if control == RESET:
                if ask_reset(kind, lib):
                    self.draw()
                return
            n = control - FIRST_ROW
            if not 0 <= n < len(rows):
                return
            row = rows[n]
            if row['kind'] == 'open':
                if row['target'] in PAGES or row['target'] in ('start', 'colour', 'layout'):
                    show(row['target'])
                    self.draw()
                else:
                    xbmc.executebuiltin(row['target'])
                return
            if row['kind'] == 'switch':
                xbmc.executebuiltin('Skin.ToggleSetting(%s)' % row['setting'])
                if row.get('then'):
                    xbmc.executebuiltin(row['then'])
            else:
                for action in row['actions']:
                    xbmc.executebuiltin(action)
            time.sleep(0.2)
            self.draw()

        def onAction(self, action):
            if action.getId() in (9, 10, 92):
                self.close()

    sheet = Sheet(PAGES[kind][1], path, 'Default', '1080i')
    sheet.doModal()
    del sheet
