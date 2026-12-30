#!/usr/bin/env python3
"""Edit a two-namespace Blood package through stdio and check the editor's actual edits."""
import argparse
import hashlib
from pathlib import Path
import signal
import tempfile

from client import Client, fixture

ROOT = Path(__file__).resolve().parents[1]
TYPES = """namespace demo
pub struct Size { pub width: u64, pub height: u64 }
pub struct Panel { pub title: str, pub size: Size, pub active: bool }
pub enum State { Pending, Done(u64), Failed { why: str } }
pub fn Panel.new(move title: str) -> Panel { Panel { title, size: Size { width: 5, height: 10 }, active: true } }
pub fn Panel.is_active(p: Panel) -> bool { p.active }
pub fn Panel.make_label(p: Panel) -> str { p.title.clone() }
pub fn Panel.height(p: Panel) -> u64 { p.size.height }
pub fn set_width(mut panel: Panel, width: u64) { panel.size.width = width }
pub fn label(title: str) -> str { title.clone() }
pub fn done() -> State { .Done(5) }
"""
PEER = """namespace extra.tools
pub fn nice_label() -> str { "nice" }
priv fn nice_secret() -> str { "" }
pub fn capped(n: u64) -> u64 requires n < 10 { n }
"""
HEAD = TYPES + """
pub fn edit(mut panel: Panel, count: u64, title: str, ok: bool) -> u64 {
    let page = count + 1
    let state = done()
    let _ = state
    let _ = page
    let _ = title
    let _ = ok
    let _ = panel.active
    """
END = "\n}\n"
CLEAN = HEAD + "count" + END


class Workspace:
    def __init__(self, client, encoding, snippets=False, options=None):
        self.c = client
        self.codec = 'utf-8' if encoding == 'utf-8' else 'utf-16-le'
        self.unit = 1 if encoding == 'utf-8' else 2
        self.text = CLEAN
        caps = {'general': {'positionEncodings': [encoding]},
                'textDocument': {'publishDiagnostics': {'relatedInformation': True}}}
        if snippets:
            caps['textDocument']['completion'] = {'completionItem': {'snippetSupport': True}}
        self.c.start(CLEAN, caps, options)
        assert self.c.cap['positionEncoding'] == encoding

    def pos(self, at):
        line = self.text.count('\n', 0, at)
        start = self.text.rfind('\n', 0, at) + 1
        return dict(line=line, character=len(self.text[start:at].encode(self.codec)) // self.unit)

    def offset(self, pos):
        lines = self.text.split('\n')
        line, count = pos['line'], pos['character'] * self.unit
        raw = lines[line].encode(self.codec)
        assert count <= len(raw)
        return sum(len(s) + 1 for s in lines[:line]) + len(raw[:count].decode(self.codec))

    def change(self, text):
        self.text = text
        self.c.change(text)

    def query(self, method, at, **extra):
        p = self.pos(at)
        return self.c.query(method, p['line'], p['character'], **extra)

    def edit(self, edits):
        out = self.text
        limit = len(out)
        for e in sorted(edits, key=lambda e: self.offset(e['range']['start']), reverse=True):
            lo, hi = (self.offset(e['range'][k]) for k in ('start', 'end'))
            assert 0 <= lo <= hi <= limit, e
            out = out[:lo] + e['newText'] + out[hi:]
            limit = lo
        return out

    def errors(self):
        self.query('hover', 0)
        for msg in reversed(self.c.out):
            if msg['uri'] == self.c.doc['uri']:
                return [d for d in msg['diagnostics'] if d['severity'] == 1]
        return []

    def actions(self, at, only):
        pos = self.pos(at)
        return self.c.ask('textDocument/codeAction', dict(
            textDocument=self.c.doc, range=dict(start=pos, end=pos),
            context=dict(diagnostics=[], only=[only]))) or []

    def hints(self):
        return self.c.ask('textDocument/inlayHint', dict(
            textDocument=self.c.doc,
            range=dict(start=self.pos(0), end=self.pos(len(self.text))))) or []

    def complete(self, body, head=HEAD, end=END):
        left, right = body.split('|')
        self.change(head + left + right + end)
        rows = self.query('completion', len(head + left), context={'triggerKind': 1}) or []
        if isinstance(rows, dict):
            rows = rows['items']
        keys = [row['sortText'] for row in rows]
        assert keys == sorted(keys), body
        by_name = {i['label']: i for i in rows}
        assert len(rows) == len(by_name), body
        return by_name


def ranking(ws):
    complete = ws.complete
    for text, want in [('if |', 'ok'), ('let caption: str = |', 'title'),
                       ('let width: u64 = |', 'page'), ('if panel.|', 'active')]:
        names = list(complete(text))
        assert names and names[0] == want, (text, names[:12])
    assert complete('set_wi|')['set_width']['textEdit']['newText'] == 'set_width'
    names = list(complete('set_width(mut panel, |'))
    assert set(names[:2]) == {'page', 'count'}, names[:8]
    names = complete('set_width(mut panel, panel.|')
    assert next(iter(names)) == 'height', list(names)
    assert 'push_bytes' not in complete('let values: Vec<str> = []\n    values.|')
    assert 'push_bytes' in complete('let values: Vec<u8> = []\n    values.|')
    assert 'new' not in complete('panel.|') and 'new' in complete('Panel.|')
    assert 'make_label' in complete('panel.ML|')
    assert 'is_active' in complete('panel.ia|')
    assert not complete('// panel.|') and not complete('"panel.|"')
    assert not complete('if false { let hidden = 1; () }\n    hid|')
    assert list(complete('panel.size.wi|')) == ['width']
    assert set(complete('let x: State = .|')) == {'Pending', 'Done', 'Failed'}
    assert set(complete('match state {\n        .Pending => 0\n        .|', end='')) == {'Done', 'Failed'}
    assert 'Pending' in complete('match state {\n        .Pending if ok => 0\n        .|', end='')
    values = complete('Panel { title, |')
    assert set(values) == {'size', 'active'}, list(values)
    assert values['size']['textEdit']['newText'] == 'size: '
    assert complete('Panel { ti|')['title']['textEdit']['newText'] == 'title'
    assert {'Vec', 'Option', 'Panel', 'u64'} <= set(complete('let value: |'))
    assert 'tools' in complete('extra.|')
    assert 'text' in complete('std.|')
    items = complete('let _ = "🎨"; let _ = nic|xyz(); count')
    assert 'extra.tools.nice_secret' not in items
    edit = items['extra.tools.nice_label']['textEdit']
    changed = ws.edit([edit])
    assert 'let _ = extra.tools.nice_label(); count' in changed
    ws.change(changed)
    assert not ws.errors(), ws.errors()
    strings = complete('title.|')
    assert {'len', 'split', 'trim'} <= set(strings)
    assert not {'Ascii', 'Builder', 'join', 'from_utf8'}.intersection(strings), list(strings)
    choices = complete('if |', 'pub fn choose(text: str, ok: bool, count: u64) -> bool { ', '')
    assert next(iter(choices)) == 'ok', list(choices)
    print('ok ordered completion, scope, receivers, types, missing fields and variants')


def holes(ws):
    head = TYPES + '\npub fn read(count: u64, other: str) -> u64 {\n    '
    body = 'let width = count + 1; let _ = "🎨"; $todo'
    rows = ws.complete(body + '|', head)
    assert list(rows) == ['width', 'count'], rows
    hole = ws.text.index('$todo')
    hover = ws.query('hover', hole + 1)
    assert '$todo: u64' in hover['contents']['value'] and '`width`' in hover['contents']['value'], hover
    assert hover['range'] == {'start': ws.pos(hole), 'end': ws.pos(hole + 5)}
    hints = [h for h in ws.hints() if h['position'] == ws.pos(hole+5)]
    assert len(hints) == 1 and hints[0]['label'] == ': u64' and not hints[0].get('textEdits')
    actions = ws.actions(hole, 'quickfix')
    assert {a['title'] for a in actions} == {'Use width', 'Use count'}, actions
    assert not ws.actions(hole, 'source.fixAll.blood')
    changed = ws.edit([rows['width']['textEdit']])
    assert ws.edit(actions[0]['edit']['changes'][ws.c.doc['uri']]) == changed
    assert changed == ws.text.replace('$todo', 'width')
    ws.change(changed)
    assert not ws.errors()
    assert not ws.complete('let count = "hidden"; $todo|', head)
    rows = ws.complete('let v: str = $text; let _ = v; $total|: u64', head)
    assert list(rows) == ['count']
    assert ws.edit([rows['count']['textEdit']]) == ws.text.replace('$total: u64', 'count')
    at = ws.text.index('$text')
    first = ws.query('completion', at+3, context={'triggerKind': 1})
    assert [r['label'] for r in first] == ['other'], first
    assert not ws.complete('let x = $unknown|; count', head)
    assert not ws.complete('let _ = "$todo|"; count', head)
    # A read parameter has the right type but cannot be given away.
    ws.change('namespace demo\npub fn own(name: str) -> str { $value }\n')
    assert not ws.actions(ws.text.index('$value'), 'quickfix')
    print('ok typed holes, shadowing, explicit annotations and invalidation')


def inferred(ws):
    ws.change('namespace demo\npub fn next(id: u64) -> u64 { let page = id + 1; page }\n')
    index = ws.text.index('page')
    hints = [h for h in ws.hints() if h['kind'] == 1]
    assert len(hints) == 1 and hints[0]['position'] == ws.pos(index+4), hints
    hint = hints[0]
    assert hint['tooltip'] == 'Inferred type'
    after = ws.edit(hint['textEdits'])
    assert 'let page: u64 = id' in after, after
    for at in (index, ws.text.rindex('page')):
        actions = ws.actions(at, 'refactor.rewrite')
        assert [a['title'] for a in actions] == ['Add type to page']
        assert ws.edit(actions[0]['edit']['changes'][ws.c.doc['uri']]) == after
        assert not ws.actions(at, 'quickfix')
    ws.change(after)
    assert not ws.errors()
    assert not ws.actions(index, 'refactor')
    assert not [h for h in ws.hints() if h['kind'] == 1]
    src = 'pub fn total(n: u64) -> str { let more = n + 1; "more $more" }'
    ws.change(src)
    at = src.rindex('more')
    assert 'more: u64' in ws.query('hover', at)['contents']['value']
    assert ws.query('definition', at)['range']['start'] == ws.pos(src.index('more'))
    assert ws.query('hover', src.index('more $')) is None
    print('ok inlay edits, interpolation, type refactoring and code action filters')


def access(ws):
    source = TYPES + """pub struct Wrap<T> { pub inner: T }
pub struct Hidden { priv secret: Size }
pub fn grow(mut wrap: Wrap<Panel>) { wrap.inner.size.height += 1 }
pub fn hide(mut h: Hidden) { h.secret.width = 10 }
pub fn name(p: Panel) -> view str from { p } { p.title }
pub fn use_it(mut box: Panel) {
    set_width(mut box, 7)
    let title = name(box)
    let _ = title
}
"""
    def hover(phrase):
        at = ws.text.index(phrase) + 1
        return ws.query('hover', at)['contents']['value']
    ws.change(source)
    assert not ws.errors(), ws.errors()
    assert '**May change** `panel.size.width`' in hover('set_width(mut panel')
    assert '**May change** `wrap.inner.size.height`' in hover('grow(mut wrap')
    assert 'secret' not in hover('hide(mut h')
    assert '**May change** `box.size.width`' in hover('set_width(mut box')
    assert '**Result may borrow** `box`' in hover('name(box)')
    changed = source.replace('panel.size.width = width', 'panel.size.height = width')
    ws.change(changed)
    updated = hover('set_width(mut box')
    assert 'box.size.height' in updated and 'box.size.width' not in updated
    ws.change(changed.replace('panel.size.height = width', 'panel.size.height = true'))
    assert any(d['code'] == 'type_mismatch' for d in ws.errors())
    assert '**May change**' not in hover('set_width(mut box')
    print('ok nested paths, substitutions, private fields, call effects and invalidation')


def snippets(ws):
    for body, name, snippet in [
            ('set_wi|', 'set_width', 'set_width(mut ${1:panel}, ${2:width})$0'),
            ('panel.make_l|', 'make_label', 'make_label()$0'),
            ('Panel.ne|', 'new', 'new(move ${1:title})$0'),
            ('don|', 'done', 'done()$0')]:
        item = ws.complete(body)[name]
        assert item.get('insertTextFormat') == 2 and item['textEdit']['newText'] == snippet, item
    for after in ['(mut panel, 0)', ' (mut panel, 0)', '<u64>()']:
        item = ws.complete('set_wi|' + after)['set_width']
        assert item['textEdit']['newText'] == 'set_width' and 'insertTextFormat' not in item
    print('ok capability-gated snippets, mut and move, receiver and existing arguments')


def links(ws):
    use = """namespace demo
pub fn take(move s: str) -> str { s }
pub fn wrong() -> str {
    let label = "test"
    let _ = "🌱"; let value = take(move label)
    let _ = value
    label
}
"""
    for shift in ['', '// Shift\r\n']:
        ws.change(shift + use)
        errors = ws.errors()
        assert len(errors) == 1 and errors[0]['code'] == 'use_after_move', errors
        info = errors[0]['relatedInformation']
        site = ws.text.index('label)')
        assert any(i['location']['uri'] == ws.c.doc['uri'] and
                   i['location']['range']['start'] == ws.pos(site) and
                   'moved' in i['message'] for i in info), info
    ws.change('namespace demo\npub fn caller() -> u64 { extra.tools.capped(99) }\n')
    error, = ws.errors()
    assert error['code'] == 'contract_violation_static'
    link, = error['relatedInformation']
    assert link['location']['uri'] == (ws.c.root / 'peer.blood').as_uri()
    assert link['location']['range']['start'] == {'line': 3, 'character': 7}
    ws.change(ws.text.replace('99', '3'))
    assert not ws.errors()
    print('ok ownership causes, moved ranges and cross-file contracts')


def symbols(ws):
    text = TYPES + """pub trait Draw { fn draw(p: Self) -> u64 }
impl Draw for Panel { fn draw(p: Panel) -> u64 { p.size.width } }
pub fn recheck() {}
pub fn check() {}
pub fn check_status() {}
pub fn early() {}
"""
    ws.change(text)
    def outline():
        return ws.c.ask('textDocument/documentSymbol', dict(textDocument=ws.c.doc))
    def search(query):
        return ws.c.ask('workspace/symbol', dict(query=query))
    def select(at):
        return ws.text[ws.offset(at['start']):ws.offset(at['end'])]
    def children(name):
        return {c['name']: c for c in next(r for r in outline() if r['name'] == name)['children']}
    panel = children('Panel')
    assert list(panel) == ['title', 'size', 'active'], panel
    assert select(panel['size']['selectionRange']) == 'size'
    assert select(panel['size']['range']).endswith('size: Size')
    failed = children('State')['Failed']
    why, = failed['children']
    assert why['name'] == 'why' and select(why['selectionRange']) == 'why'
    assert 'draw' in children('Draw')
    assert [s['name'] for s in search('check')][:3] == ['demo.check', 'demo.check_status', 'demo.recheck']
    assert 'demo.Panel.make_label' in [s['name'] for s in search('ML')]
    hit, = search('state why')
    assert hit['name'] == 'demo.State.Failed.why' and select(hit['location']['range']) == 'why', hit
    assert search('panel active')[0]['name'] == 'demo.Panel.active'
    ws.change('// 🎨\n' + text.replace('pub active:', 'pub engaged:').replace('p.active', 'p.engaged').replace('active: true', 'engaged: true'))
    assert 'engaged' in children('Panel') and 'active' not in children('Panel')
    hit, = search('Panel.engaged')
    assert select(hit['location']['range']) == 'engaged'
    ws.change('namespace demo\n' + ''.join(f'pub fn x_{i}_needle() {{}}\n' for i in range(265)) +
              'pub fn needle() {}\npub fn read() { need }\n')
    ranked = search('needle')
    assert len(ranked) == 200 and ranked[0]['name'] == 'demo.needle', ranked[:2]
    start = ws.text.index(' need }') + 1
    many = ws.query('completion', start, context={'triggerKind': 1})
    assert many['isIncomplete'] and len(many['items']) == 256, str(many)[:200]
    print('ok outline, nested fields, ranked workspace search and large result lists')


def preferences(ws):
    assert ws.c.cap['experimental']['bloodAnalyzerHints']
    assert 'codeLensProvider' in ws.c.cap
    text = """namespace demo
pub struct Gauge { pub value: u64 }
pub fn raise(mut gauge: Gauge, amount: u64) {
    gauge.value += amount
}
pub fn tick(mut current: Gauge) {
    let next = 1u64
    raise(mut current, 3)
    raise(mut current, next)
}
"""
    ws.change(text)
    assert not ws.errors(), ws.errors()
    def lenses():
        return ws.c.ask('textDocument/codeLens', {'textDocument': ws.c.doc})
    items = lenses()
    lens, = [l for l in items if l['range']['start']['line'] == 2]
    assert lens['command']['title'] == '2 references', items
    assert lens['command']['command'] == 'bloodAnalyzer.showReferences'
    assert lens['command']['arguments'] == [dict(uri=ws.c.doc['uri'], version=ws.c.version,
                                                position=ws.pos(text.index('raise(')))]
    hints = ws.hints()
    assert [i['label'] for i in hints] == [
        'may change gauge.value', 'may change current.value',
        'may change current.value', 'may change current.value'], hints
    assert [i['position']['line'] for i in hints] == [2, 5, 7, 8], hints
    assert all(i['paddingLeft'] and i['tooltip'] for i in hints)
    ws.change(text.replace('    raise(mut current, 3)\n',''))
    assert next(l for l in lenses() if l['range']['start']['line'] == 2)['command']['title'] == '1 reference'
    item = ws.complete('set_wi|')['set_width']
    assert item['textEdit']['newText'] == 'set_width' and 'insertTextFormat' not in item
    print('ok configurable hints, snippets and reference counts')


OPTIONS = dict(bloodAnalyzer=dict(functionHints=True, callHints=True, typeHints=False,
                                  parameterHints=False, referenceLens=True, callSnippets=False))


def repairs(ws):
    prefix = """namespace demo
pub enum Mistake { Missing, Bad }
pub fn read() -> str fails { Mistake } { fail .Bad }
"""
    for clause in ('', ' fails { Mistake }'):
        text = prefix + 'pub fn load() -> str' + clause + ' { read() }\n'
        ws.change(text)
        actions = {a['title']: a for a in ws.actions(text.rindex('read()'), 'quickfix')}
        assert {'Propagate Mistake', 'Add catch arms'} <= set(actions), (actions, ws.errors())
        propagate = ws.edit(actions['Propagate Mistake']['edit']['changes'][ws.c.doc['uri']])
        caught = ws.edit(actions['Add catch arms']['edit']['changes'][ws.c.doc['uri']])
        assert propagate == prefix + 'pub fn load() -> str fails { Mistake } { read()? }\n', propagate
        ws.change(propagate)
        assert not ws.errors()
        assert 'Mistake.Missing => $todo' in caught and 'Mistake.Bad => $todo2' in caught
        ws.change(caught)
        assert [d['code'] for d in ws.errors()] == ['typed_hole'] * 2, ws.errors()
        ws.change(caught.replace('$todo2', '"bad"').replace('$todo', '"missing"'))
        assert not ws.errors(), ws.errors()
    for nl, literal in [('\n', 'Profile { id }'), ('\r\n', 'Profile {\n        id,\n    }')]:
        text = ('namespace demo\npub struct Profile { pub id: u64, pub name: str, pub age: u64 = 0, pub active: bool }\n'
                'pub fn make(id: u64) -> Profile {\n    ' + literal + '\n}\n').replace('\n', nl)
        ws.change(text)
        items = ws.actions(text.rindex('Profile {'), 'quickfix')
        fills = [a for a in items if a['title'] == 'Add 2 missing fields']
        assert len(fills) == 1, (items, ws.errors())
        fixed = ws.edit(fills[0]['edit']['changes'][ws.c.doc['uri']])
        assert 'name: $name' in fixed and 'active: $active' in fixed and '$age' not in fixed, fixed
        if nl == '\r\n':
            assert '\n' not in fixed.replace(nl, ''), fixed
        ws.change(fixed.replace('$name', '"name"').replace('$active', 'true'))
        assert not ws.errors(), ws.errors()
    print('ok propagation, catch arms, required fields, defaults and line endings')


def rewrites(ws):
    cases = [
        ('pub fn simple(n: u64) -> u64 { provide { std.mem.Arena } { n } }',
         'provide', 'Remove unused arena', 'n'),
        ('pub fn size(xs: Vec<str>) -> u64 { match xs.get_cloned(0) { .Some(v) => v.len(), .None => 0 } }',
         'get_cloned', 'Borrow with get_view', 'xs.get_view(0)'),
        ('pub fn size(xs: Map<u64, str>, key: u64) -> u64 { if xs.get_cloned(key) is .Some(v) { v.len() } else { 0 } }',
         'get_cloned', 'Borrow with get_view', 'xs.get_view(key)'),
    ]
    for body, marker, title, expected in cases:
        text = 'namespace demo\n// 🎨\n' + body + '\n'
        ws.change(text)
        actions = ws.actions(text.index(marker), 'quickfix')
        matching = [a for a in actions if a['title'] == title]
        assert len(matching) == 1, (body, actions, ws.c.out[-1])
        applied = ws.edit(matching[0]['edit']['changes'][ws.c.doc['uri']])
        assert marker not in applied and expected in applied, applied
        ws.change(applied)
        assert not ws.errors(), ws.errors()
        assert not ws.actions(applied.index(expected), 'quickfix')
    # Keeping an owned result is different from only reading a matched value.
    owned = 'namespace demo\npub fn copy(xs: Vec<str>) -> Option<str> { xs.get_cloned(0) }\n'
    ws.change(owned)
    assert not ws.actions(owned.index('get_cloned'), 'quickfix')
    print('ok compiler-planned arena and collection rewrites, and owned-result exclusion')


def field_uses(ws):
    text = """namespace demo
pub struct Size { pub width: u64, pub height: u64 }
pub struct Other { pub width: u64 }
pub struct Card { pub size: Size }
pub fn make(width: u64) -> Size { Size { width, height: 1 } }
pub fn read(card: Card) -> u64 { card.size.width }
pub fn other(v: Other) -> u64 { v.width }
pub fn inc(mut v: Size) { v.width += 1 }
pub fn total(x: u64) -> u64 { make(x).width }
pub fn explicit() -> Size { Size { width: 3, height: 0 } }
"""
    peer = 'namespace demo\npub fn more(p: Size) -> u64 { p.width }\n'
    f = ws.c.root / 'extra.blood'
    f.write_text(peer)
    try:
        ws.change(text)
        assert not ws.errors(), ws.errors()
        decl = text.index('width:')
        def refs(at):
            answer = ws.query('references', at, context={'includeDeclaration': True})
            return sorted((Path(r['uri']).name, r['range']['start']['line'], r['range']['start']['character'])
                          for r in answer)
        wanted = [('extra.blood', 1, peer.splitlines()[1].index('width'))]
        for line in [1, 4, 5, 7, 8, 9]:
            wanted.append(('main.blood', line, text.splitlines()[line].rindex('width')))
        for at in [decl, text.index('size.width')+5, text.index('v.width +=')+2, text.index('make(x).width')+8]:
            assert refs(at) == wanted, (at, refs(at), wanted)
        assert len(refs(text.index('v.width }')+2)) == 2
        assert len(refs(text.index('width, height'))) == 2
        highlights = ws.query('documentHighlight', decl+1)
        assert len(highlights) == 6 and any(h['range']['start']['line'] == 7 and h['kind'] == 3 for h in highlights)
        assert ws.query('prepareRename', decl+1) == dict(start=ws.pos(decl), end=ws.pos(decl+5))
        edits = ws.query('rename', decl+1, newName='columns')['changes']
        assert set(edits) == {ws.c.doc['uri'], f.as_uri()}
        main = ws.edit(edits[ws.c.doc['uri']])
        assert 'Size { columns: width, height: 1 }' in main and 'make(width: u64)' in main
        assert 'v.width }' in main and 'card.size.columns' in main and 'make(x).columns' in main
        assert 'pub columns: u64' in main and 'Size { columns: 3' in main
        assert len(edits[f.as_uri()]) == 1 and edits[f.as_uri()][0]['newText'] == 'columns'
        local = ws.query('rename', text.index('make(width')+5, newName='amount')['changes']
        changed = ws.edit(local[ws.c.doc['uri']])
        assert 'make(amount: u64)' in changed and 'Size { width: amount,' in changed
        try:
            ws.query('rename', decl, newName='height')
            raise AssertionError('accepted field collision')
        except RuntimeError as exc:
            assert exc.args[0][1]['code'] == -32803
        ws.change(main)
        f.write_text(peer.replace('.width', '.columns'))
        ws.change(main + '\n')
        assert not ws.errors(), ws.errors()
        print('ok field identity, shorthand expansion, highlights, collision checks and cross-file rename')
    finally:
        f.unlink()


def watched(ws):
    c = ws.c
    path = c.root / 'changing.blood'
    peer = dict(uri=path.as_uri())
    original = 'namespace demo\npub fn external() -> u64 { 1 }\n'
    broken = 'namespace demo\npub fn external() -> bool { true }\n'
    def notify(kind):
        c.send('workspace/didChangeWatchedFiles', dict(changes=[dict(type=kind, **peer)]))
    source = 'namespace demo\npub fn local() -> u64 { external() }\n'
    ws.change(source)
    version = c.version
    assert any(d['code'] == 'unbound_name' for d in ws.errors())
    try:
        path.write_text(original)
        notify(1)
        assert not ws.errors(), ws.errors()
        assert ws.query('definition', source.index('external'))['uri'] == path.as_uri()
        path.write_text(broken)
        notify(2)
        assert [d['code'] for d in ws.errors()] == ['type_mismatch']
        c.send('textDocument/didOpen', dict(textDocument=dict(**peer, text=original, version=1, languageId='blood')))
        assert not ws.errors()
        notify(2)
        assert not ws.errors() and path.read_text() == broken
        c.send('textDocument/didClose', dict(textDocument=peer))
        assert [d['code'] for d in ws.errors()] == ['type_mismatch']
        path.unlink()
        notify(3)
        assert any(d['code'] == 'unbound_name' for d in ws.errors())
        assert c.version == version
        print('ok external file creation, replacement, unsaved overlay, close and removal')
    finally:
        path.unlink(missing_ok=True)


def library(ws):
    text = """namespace demo
pub fn first(xs: Vec<str>) -> Option<view str> from { xs } {
    xs.get_view(0)
}
pub fn write(msg: str) needs { std.sys.Stdio } fails { std.sys.IoError } {
    std.sys.Stdio.write_out(msg)?
}
pub fn words(msg: str) -> Vec<str> { std.text.split(msg, " ") }
"""
    ws.change(text)
    assert not ws.errors(), ws.errors()
    def browse(uri):
        return ws.c.ask('blood/standardLibrary', dict(textDocument=dict(uri=uri)))
    assert browse(ws.c.doc['uri']) is None
    assert browse('blood-std:/unknown/entry.blood') is None
    for name in ['get_view', 'Vec', 'Option', 'write_out', 'split']:
        answer = ws.query('definition', text.index(name)+1)
        assert answer and answer['uri'].startswith('blood-std:/'), (name, answer)
        source = browse(answer['uri'])
        assert source and name in source, (name,source)
        r = answer['range']
        saved = ws.text
        ws.text = source
        token = source[ws.offset(r['start']):ws.offset(r['end'])]
        ws.text = saved
        assert token == name, (name,token)
        assert browse(answer['uri']) == source
        print('ok library', name, answer['uri'][-35:], r['start'])
    ws.change('namespace demo\npub struct Vec { pub count: u64 }\npub fn read(xs: Vec) -> u64 { xs.count }\n')
    assert ws.query('definition', ws.text.rindex('Vec'))['uri'] == ws.c.doc['uri']
    print('ok local name shadows prelude')


def snapshot(root):
    return {p.relative_to(root): p.read_bytes() for p in root.rglob('*') if p.is_file()}


def run(server, encoding):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        fixture(root, CLEAN)
        (root / 'peer.blood').write_text(PEER)
        before = snapshot(root)
        with Client(server, root) as c:
            ws = Workspace(c, encoding)
            assert not ws.errors(), ws.errors()
            assert "codeLensProvider" not in c.cap
            ranking(ws)
            holes(ws)
            inferred(ws)
            access(ws)
            links(ws)
            symbols(ws)
            repairs(ws)
            rewrites(ws)
            field_uses(ws)
            watched(ws)
        with Client(server, root) as c:
            snippets(Workspace(c, encoding, snippets=True))
        with Client(server, root) as c:
            preferences(Workspace(c, encoding, snippets=True, options=OPTIONS))
        with Client(server, root) as c:
            library(Workspace(c, encoding, options=dict(bloodAnalyzer=dict(standardLibrary=True))))
        assert snapshot(root) == before
        print('ok', encoding, 'unchanged workspace')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--server', type=Path, default=ROOT / 'local/dev/blood')
    parser.add_argument('--encoding', choices=['utf-16', 'utf-8'])
    args = parser.parse_args()
    print('server', hashlib.sha256(args.server.read_bytes()).hexdigest())
    for encoding in [args.encoding] if args.encoding else ['utf-16', 'utf-8']:
        signal.alarm(300)
        run(args.server.resolve(), encoding)
