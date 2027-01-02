"""What a phone's page shows in a given state, worked out from its XML: for tests without a phone. Conditions, groups, slides and lists are followed; zooms, fades and the font's own width are not."""
import re
import xml.etree.ElementTree as ET
from collections import namedtuple

HEIGHT = 2090
Seen = namedtuple('Seen', 'kind id x y w h text fill ink picture font align')


class State(object):
    """properties: {name: words}; labels: {control id: words}; shown: the ids Kodi itself shows; lines: {unseen counter's id: lines}; words: {Kodi's number: words}."""
    def __init__(self, properties=None, labels=None, shown=(), lines=None, words=None, focus=0, aspect=''):
        self.properties, self.labels, self.shown = dict(properties or {}), dict(labels or {}), set(shown)
        self.lines, self.words, self.focus = dict(lines or {}), {**{222: 'Cancel', 15067: 'Close', 117: 'Delete'}, **(words or {})}, focus
        self.aspect = aspect

    def say(self, text):
        text = text or ''
        text = re.sub(r'\$INFO\[(.+?)\](?![\w)])', lambda m: self.value(m.group(1)), text)
        text = re.sub(r'\$LOCALIZE\[(\d+)\]', lambda m: self.words.get(int(m.group(1)), ''), text)
        return re.sub(r'\[/?B\]', '', text)

    def value(self, name):
        name = name.strip()
        if name == 'Skin.AspectRatio':
            return self.aspect
        found = re.match(r'Window(?:\((\w*)\))?\.Property\((.+)\)$', name)
        if found:
            return str(self.properties.get(found.group(2), ''))
        found = re.match(r'Control\.GetLabel\((\d+)\)', name)
        if found:
            return str(self.labels.get(int(found.group(1)), ''))
        found = re.match(r'\$LOCALIZE\[(\d+)\]$', name)
        return self.words.get(int(found.group(1)), '') if found else name

    def atom(self, name, inner):
        if name in ('true', 'false'):
            return name == 'true'
        one, _, two = split(inner)
        if name == 'String.IsEmpty':
            return not self.value(one)
        if name == 'String.IsEqual':
            return self.value(one).lower() == self.value(two).lower()
        if name == 'String.Contains':
            return self.value(two).lower() in self.value(one).lower()
        if name == 'String.StartsWith':
            return self.value(one).lower().startswith(self.value(two).lower())
        if name == 'Integer.IsGreaterOrEqual':
            counter = re.match(r'Container\((\d+)\)\.NumPages', one)
            left = self.lines.get(int(counter.group(1)), 1) if counter else int(self.value(one) or 0)
            return left >= int(self.value(two) or 0)
        if name == 'Control.IsVisible':
            return int(one) in self.shown
        if name == 'Control.HasFocus':
            return int(one) == self.focus
        raise ValueError('a condition this helper does not know: %s(%s)' % (name, inner))

    def true(self, condition):
        """Kodi's conditions: ! before, + for and, | for or, [ ] around."""
        out, at, text = [], 0, condition or 'true'
        while at < len(text):
            sign = text[at]
            if sign in ' +|![]':
                out.append({'+': ' and ', '|': ' or ', '!': ' not ', '[': '(', ']': ')', ' ': ' '}[sign])
                at += 1
                continue
            name = re.match(r'[\w.]+', text[at:]).group(0)
            at += len(name)
            inner = ''
            if at < len(text) and text[at] == '(':
                end = closing(text, at)
                inner, at = text[at + 1:end], end + 1
            out.append(str(self.atom(name, inner)))
        return bool(eval(''.join(out).strip(), {'__builtins__': {}}))      # only True, False, and, or, not and brackets can be in it


def closing(text, at):
    deep = 0
    for n in range(at, len(text)):
        deep += {'(': 1, ')': -1}.get(text[n], 0)
        if not deep:
            return n
    raise ValueError('an open bracket: ' + text)


def split(inner):
    deep = 0
    for n, sign in enumerate(inner):
        deep += {'(': 1, '[': 1, ')': -1, ']': -1}.get(sign, 0)
        if sign == ',' and not deep:
            return inner[:n], ',', inner[n + 1:]
    return inner, '', ''


def number(node, tag, other=0):
    found = re.match(r'-?\d+', node.findtext(tag) or '')
    return int(found.group(0)) if found else other


def visible(node, state):
    return all(state.true(v.text) for v in node.findall('visible') if v.text)


def moved(node, state):
    x = y = 0
    for one in node.findall('animation'):
        if one.get('effect') == 'slide' and one.text == 'Conditional' and state.true(one.get('condition')):
            dx, dy = (one.get('end') or '0,0').split(',')
            x, y = x + int(dx), y + int(dy)
    return x, y


def drawn(xml, state, height=HEIGHT):
    """-> [Seen] in the order they are drawn."""
    out = []

    def walk(node, x, y, w, h):
        if not visible(node, state):
            return
        wide, high = number(node, 'width', w), number(node, 'height', h)
        dx, dy = moved(node, state)
        left = x + number(node, 'left') + dx
        top = (y + h - high - number(node, 'bottom') if node.find('bottom') is not None else y + number(node, 'top')) + dy
        kind = node.get('type')
        if kind == 'group':
            for child in node.findall('control'):
                walk(child, left, top, wide, high)
        elif kind == 'grouplist':
            upright = node.findtext('orientation') == 'vertical'
            children = [c for c in node.findall('control') if visible(c, state)]
            gap, size = number(node, 'itemgap'), 'height' if upright else 'width'
            whole = sum(number(c, size) for c in children) + gap * max(len(children) - 1, 0)
            room = high if upright else wide
            at = {'right': room - whole, 'center': (room - whole) // 2}.get(node.findtext('align'), 0)
            for child in children:
                walk(child, left + (0 if upright else at), top + (at if upright else 0), wide, high)
                at += number(child, size) + gap
        else:
            texture = node.find('texture') if kind == 'image' else node.find('texturenofocus')
            picture = state.say(texture.text).rsplit('/', 1)[-1] if texture is not None else ''
            out.append(Seen(kind, int(node.get('id') or 0), left, top, wide, high, state.say(node.findtext('label')), texture.get('colordiffuse', '') if texture is not None else '',
                            node.findtext('textcolor') or '', picture, node.findtext('font') or '', node.findtext('align') or 'left'))

    root = ET.fromstring(xml.encode('utf-8') if isinstance(xml, str) else xml)
    for control in (root.find('controls') if root.find('controls') is not None else root).findall('control'):
        walk(control, 0, 0, 1080, height)
    return out
