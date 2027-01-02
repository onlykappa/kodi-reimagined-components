"""Shift, the second kind of Home, Movies and TV (Settings > Customisation > Layout, board v1.7/custom-03): the row one is on always stands in the same place, its art fills the screen, the
words above it tell of the picked poster, and the rows before and after it peek in. Drawn only for a person who chose it (home_rows.py); the package's Home knows nothing of it.

How the row comes to stand in the same place: every row's group is as high as the whole strip (TOP to the bottom of the screen), and the groups overlap by a negative gap. Kodi scrolls a column
until the chosen child lies wholly inside, and a child as high as the column lies wholly inside in one place only. What stands before and after it shows through the overlap.
Which row that is stands in Portrait.Shift.<tab> (an id, written when a row gets the focus); until then it is the first row that has something."""
import portrait as p

SIZES = {'normal': dict(small=(192, 288), big=(234, 351), title=('wd_pe_name', 84), facts=('wd_v12_body', 42), row=('wd_shift_row', 51), plot=True),
         'small': dict(small=(156, 234), big=(189, 284), title=('wd_shift_title_s', 69), facts=('wd_shift_facts_s', 36), row=('wd_shift_row_s', 42), plot=True),
         'large': dict(small=(246, 369), big=(297, 446), title=('wd_shift_title_l', 102), facts=('wd_shift_facts_l', 51), row=('wd_shift_row_l', 60), plot=False)}
FONTS = [('wd_shift_row', 'Inter-Bold.ttf', 38), ('wd_shift_title_s', 'Inter-Bold.ttf', 54), ('wd_shift_facts_s', 'Inter-Regular.ttf', 29), ('wd_shift_row_s', 'Inter-Bold.ttf', 29),
         ('wd_shift_title_l', 'Inter-Bold.ttf', 84), ('wd_shift_facts_l', 'Inter-Regular.ttf', 41), ('wd_shift_row_l', 'Inter-Bold.ttf', 48),
         # the small pictures of the Layout page (layoutpage.py)
         ('wd_lp_12', 'Inter-Bold.ttf', 12), ('wd_lp_text', 'Inter-Regular.ttf', 14), ('wd_lp_head', 'Inter-Bold.ttf', 16), ('wd_lp_title', 'Inter-Bold.ttf', 28),
         ('wd_lp_text_s', 'Inter-Regular.ttf', 12), ('wd_lp_head_s', 'Inter-Bold.ttf', 12), ('wd_lp_title_s', 'Inter-Bold.ttf', 23),
         ('wd_lp_text_l', 'Inter-Regular.ttf', 17), ('wd_lp_head_l', 'Inter-Bold.ttf', 20), ('wd_lp_title_l', 'Inter-Bold.ttf', 36),
         # the smaller ones of the View types page (viewtypes.py)
         ('wd_vt_head', 'Inter-Bold.ttf', 13), ('wd_vt_name', 'Inter-Bold.ttf', 10), ('wd_vt_small', 'Inter-Regular.ttf', 8)]
KINDS = ('normal', 'small', 'large')      # contextmenu.SHIFT: where the hold menu opens
LEFT, GAP, PAD, TEXT_W = 66, 30, 16, 1158
BOTTOM, NEXT = 882, 909                 # where the posters of the chosen row end, where the next row's title begins
HEAD = 21                               # from a row's title to the top of its big poster, without the title's own line
ABOVE = 78                              # how much of the row before shows over the title
RISE = 72                               # the next row's posters stand this much closer under their title: the big one is not among them
INFO = 138
BESIDE = dict(left=168, info=78)        # with the menu at the side: 54 from it, and the words higher, for no bar is above them
PICTURES = {'shift_left.png': (256, 4, lambda x, y: (0, 0, 0, _left(x / 255))), 'shift_bottom.png': (4, 256, lambda x, y: (0, 0, 0, _bottom(1 - y / 255)))}


def _left(at):
    return int(238 + (153 - 238) * at / .42) if at < .42 else int(153 * (.70 - at) / .28) if at < .70 else 0


def _bottom(up):
    return 255 if up < .18 else int(255 * (.66 - up) / .48) if up < .66 else 0


def prop(key):
    return 'Portrait.Shift.%s' % key


def _when(*parts):
    return '<visible>%s</visible>' % ' + '.join(part for part in parts if part)


def conditions(home, key, ids):
    """[(the row is the one shown, it stands after it)] for each row."""
    now = 'Window(Home).Property(%s)' % prop(key)
    out = []
    for n, ident in enumerate(ids):
        first = ' + '.join(['!' + home.seen(i) for i in ids[:n]] + [home.seen(ident)])
        here = '[String.IsEqual(%s,%d) | [String.IsEmpty(%s) + %s]]' % (now, ident, now, first)
        out.append((here, '[Integer.IsLess(%s,%d) + !%s]' % (now, ident, here)))
    return out


def _poster(look, home, ident, big):
    (w, h), (_, full) = look['big'] if big else look['small'], look['big']
    y = PAD + full - h
    out = p.image(PAD, y, w, h, p.MEDIA + 'white.png', p.SURFACE, diffuse=p.MEDIA + 'poster_mask.png')      # a film without a picture, or one whose picture is on its way, is a grey card as on the Big picture
    out += p.image(PAD, y, w, h, '$INFO[ListItem.Art(poster)]', aspect='>scale', diffuse=p.MEDIA + 'poster_mask.png', background=True)
    out += ('<control type="progress"><left>%d</left><top>%d</top><width>%d</width><height>9</height><visible>Integer.IsGreater(ListItem.PercentPlayed,0)</visible>'
            '<info>ListItem.PercentPlayed</info><texturebg colordiffuse="59FFFFFF">%swhite.png</texturebg><midtexture colordiffuse="FF0A84FF">%swhite.png</midtexture></control>'
            % (PAD + 15, y + h - 24, w - 30, p.MEDIA, p.MEDIA))
    if big:
        out += p.image(PAD - 10, y - 10, w + 20, h + 20, p.MEDIA + 'show_ring_posters.png', p.WHITE, _when(home.marked(ident)))
    return out


def _opens(home, ident):
    """OK on a movie opens its page (board: Shift has no Info button); everything else does what it does on the Big picture."""
    plays = '<onclick condition="String.IsEqual(Container(%d).ListItem.DBType,movie)">PlayMedia($ESCINFO[Container(%d).ListItem.FileNameAndPath])</onclick>' % (ident, ident)
    clicks = home.movie_click(ident)
    if plays not in clicks:
        raise ValueError('home.movie_click no longer says what a movie does')
    return clicks.replace(plays, plays[:plays.index('>') + 1] + 'Action(Info)</onclick>')


def _list(look, home, key, ident, source, target, here, up, down, extra):
    (w, h), (bw, bh) = look['small'], look['big']
    high = bh + 2 * PAD
    layout = lambda tag, wide, when, body: '<%s width="%d" height="%d"%s>%s</%s>' % (tag, wide, high, ' condition="%s"' % when if when else '', body, tag)
    return ('<control type="list" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height>%s%s%s<orientation>horizontal</orientation>'
            '<scrolltime tween="cubic" easing="out">220</scrolltime>%s%s%s<content target="%s">%s</content></control>'
            % (ident, look['left'] - PAD, ABOVE + look['row'][1] + HEAD - PAD, 1920 - look['left'] + PAD, high, extra, up, down,
               layout('itemlayout', w + GAP, '', _poster(look, home, ident, False)), layout('focusedlayout', bw + GAP, here, _poster(look, home, ident, True)),
               layout('focusedlayout', w + GAP, '!' + here, _poster(look, home, ident, False)), target, source if source.startswith('$') else home.escape(source)))


def _told(look, ident, here):
    """The art and the words of the picked poster of one row."""
    item = 'Container(%d).ListItem' % ident
    art = ''
    for name, when in (('fanart', '!String.IsEmpty(%s.Art(fanart))' % item), ('tvshow.fanart', 'String.IsEmpty(%s.Art(fanart)) + !String.IsEmpty(%s.Art(tvshow.fanart))' % (item, item)),
                       ('landscape', 'String.IsEmpty(%s.Art(fanart)) + String.IsEmpty(%s.Art(tvshow.fanart))' % (item, item))):
        art += p.image(0, 0, 1920, 1080, '$INFO[%s.Art(%s)]' % (item, name), extra='<fadetime>250</fadetime>' + _when(when), aspect='>scale', background=True)
    (font, line), (small, step) = look['title'], look['facts']
    y = look['info'] + line + 9
    left = '%s.Property(KodiIOS.Left)' % item
    words = p.label(look['left'], look['info'], TEXT_W, line, '[B]$INFO[%s.Label][/B]' % item, font, p.WHITE, 'left', '<scroll>false</scroll>')
    words += p.label(look['left'], y, TEXT_W, step, '$INFO[%s]' % left, small, 'FFD1D1D6', 'left', _when('!String.IsEmpty(%s)' % left))
    words += p.label(look['left'], y, TEXT_W, step, '$INFO[%s.Genre]$INFO[%s.Year,  ·  ]$INFO[%s.MPAA,  ·  ]' % (item, item, item), small, 'FFD1D1D6', 'left', _when('String.IsEmpty(%s)' % left))
    if look['plot']:
        words += p.textbox(look['left'], y + step + 9, TEXT_W, 2 * step + 12, '$INFO[%s.Plot]' % item, small, 'FFE5E5EA')
    wrap = lambda body: '<control type="group">%s%s</control>' % (_when(here), body)
    return wrap(art), wrap(words)


def hub(home, key, hubs, size='normal'):
    """-> (what lies behind the column, the column's children, (its top, the gap between them), what lies before it)."""
    look, base, tab = dict(SIZES[size], kind=(30 if home.side() else 20) + KINDS.index(size), **(BESIDE if home.side() else dict(left=LEFT, info=INFO))), home.HEROES[key], home.TAB_IDS[key]
    target, source = hubs[key]['hero']
    rows = hubs[key]['rows']
    ids = [base + 1001 + n for n in range(len(rows))]
    now = conditions(home, key, ids)
    # The big picture's list and its two buttons stay, unseen: the start waits for the list, and the tabs and Down from the top send the focus to Play. It goes on to the row.
    onward = ''.join('<onfocus condition="%s">SetFocus(%d)</onfocus>' % (here, ident) for (here, _), ident in zip(now, ids))
    ghost = home.content(base, -4, -4, 1, 1, source, 1, 1, lambda focused: '', tab, base + 1, target)
    for ident in (base + 1, base + 2):
        ghost += ('<control type="button" id="%d"><left>-4</left><top>-4</top><width>1</width><height>1</height><label></label><texturefocus /><texturenofocus />%s<onup>%d</onup><ondown>%d</ondown></control>'
                  % (ident, onward, tab, ids[0] if ids else tab))
    arts, words, column = '', '', ''
    step = look['row'][1] + HEAD + look['big'][1] + NEXT - BOTTOM
    top = BOTTOM - look['big'][1] - HEAD - look['row'][1] - ABOVE
    for n, ((title, kind, path, style), ident) in enumerate(zip(rows, ids)):
        here, after = now[n]
        art, told = _told(look, ident, here)
        arts, words = arts + art, words + told
        up = ''.join('<onup condition="%s">%d</onup>' % (home.seen(i), i) for i in ids[:n][::-1]) + home.keyup(tab, ident)
        down = ''.join('<ondown condition="%s">%d</ondown>' % (home.seen(i), i) for i in ids[n + 1:]) + '<ondown>%d</ondown>' % ident
        show = 'Container(%d).ListItem.DBType' % ident
        extra = ('<visible allowhiddenfocus="true">%s%s</visible>' % (home.seen(ident), home.wanted(key)) +
                 '<animation effect="slide" start="0,0" end="0,-%d" time="180" tween="cubic" easing="out" condition="%s">Conditional</animation>' % (RISE, after) +
                 '<animation effect="fade" start="100" end="%d" time="180" condition="%s">Conditional</animation>' % (85, after) +
                 '<animation effect="fade" start="100" end="60" time="180" condition="!%s + !%s">Conditional</animation>' % (here, after) +
                 ''.join('<onfocus>SetProperty(%s,%s,home)</onfocus>' % (name, value) for name, value in ((prop(key), ident), (home.MENU_ROW, ident), (home.MENU_WIDE, look['kind']),
                                                                                                        ('Portrait.MenuSlot', '$INFO[Container(%d).Position]' % ident))) +
                 '<onfocus condition="String.IsEqual(%s,tvshow)">SetProperty(%s,1,home)</onfocus><onfocus condition="!String.IsEqual(%s,tvshow)">ClearProperty(%s,home)</onfocus>'
                 % (show, home.MENU_SHOW, show, home.MENU_SHOW) + _opens(home, ident) + home.to_side(key, ident))
        font, line = look['row']
        names = ''.join(p.label(look['left'], ABOVE, 1200, line, home.maybe(title), font, ink, 'left', _when(home.seen(ident), when)) for ink, when in ((p.WHITE, here), ('FFC7C7CC', after)))
        column += ('<control type="group"><left>0</left><top>0</top><width>1920</width><height>%d</height><visible allowhiddenfocus="true">%s | Container(%d).IsUpdating%s</visible>%s%s</control>'
                   % (1080 - top, home.seen(ident), ident, home.wanted(key), names, _list(look, home, key, ident, path, kind, here, up, down, extra)))
    shade = p.image(0, 0, 1920, 1080, 'special://skin/extras/windows/shift_left.png') + p.image(0, 0, 1920, 1080, 'special://skin/extras/windows/shift_bottom.png')
    return ghost + arts + shade + words, column, (top, step - (1080 - top)), edges(home, key, ids, now, top)


def edges(home, key, ids, now, top):
    """The two strips where the rows before and after peek in: a click or a tap goes there (Kodi gives the pointer to a child of the column only where it lies wholly inside)."""
    out = ''
    for ident, y, high, order in ((910 + home.TAB_ORDER.index(key), NEXT, 1080 - NEXT, 1), (920 + home.TAB_ORDER.index(key), top, ABOVE - 18, -1)):
        goes, any_ = '', []
        for n, row in enumerate(ids):
            others = ids[n + 1:] if order > 0 else ids[:n][::-1]
            for k, other in enumerate(others):
                when = '%s + %s' % (now[n][0], ' + '.join(['!' + home.seen(i) for i in others[:k]] + [home.seen(other)]))
                goes += '<onclick condition="%s">SetFocus(%d)</onclick>' % (when, other)
            if others:
                any_.append('[%s + [%s]]' % (now[n][0], ' | '.join(home.seen(i) for i in others)))
        if any_:
            out += ('<control type="button" id="%d"><left>0</left><top>%d</top><width>1920</width><height>%d</height><label></label><texturefocus /><texturenofocus />%s%s'
                    '<onup>%d</onup><ondown>%d</ondown></control>' % (ident, y, high, _when(home.SHOWN[key], '[%s]' % ' | '.join(any_)), goes, home.HEROES[key] + 1, home.HEROES[key] + 1))
    return out
