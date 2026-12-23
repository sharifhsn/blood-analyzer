from client import Client,fixture
import pathlib,sys,tempfile,signal
signal.alarm(90)
src='''namespace demo
pub struct Inbox { pub messages: Vec<str>, pub reads: u64 }
pub fn mark(mut inbox: Inbox) { inbox.reads += 1 }
pub fn borrow(s: str) -> view str from { s } { s }
pub fn emit(text: str) needs { std.sys.Stdio } fails { std.sys.IoError } {
    std.sys.Stdio.write_out(text)?
}
pub fn bounded(n: u64) -> u64 requires n < 100 { n + 1 }
'''
with tempfile.TemporaryDirectory() as tmp:
    d=pathlib.Path(tmp).resolve()
    fixture(d,src)
    with Client(sys.argv[1],d) as c:
        c.start(src)
        def hover(name):
            line=next(i for i,s in enumerate(src.splitlines()) if 'fn '+name+'(' in s)
            h=c.query('hover',line,src.splitlines()[line].index(name)+1)
            text=h['contents']['value'] if h else ''
            print(name,repr(text),flush=True)
            return text
        first=hover('mark')
        b=hover('borrow')
        e=hover('emit')
        rule=hover('bounded')
        c.change(src.replace('inbox.reads += 1','inbox.messages.push("new")'))
        after=hover('mark')
        print('diagnostics',[(m['version'],[v['code'] for v in m['diagnostics']]) for m in c.out])
        assert 'inbox.reads' in first and 'inbox.messages' in after
        assert 'inbox.reads' not in after
        assert 'Result may borrow' in b and 'needs' in e and 'fails' in e and 'requires n < 100' in rule
        violation=src+'pub fn caller() -> u64 { bounded(120) }\n'
        c.change(violation)
        hover('bounded')
        assert any(d['code']=='contract_violation_static' for m in c.out if m.get('version')==c.version for d in m['diagnostics'])
        c.change(violation.replace('120','12'))
        hover('bounded')
        assert c.out[-1].get('version')==c.version and not c.out[-1]['diagnostics']
        print('Verified contract violation and clearing after edit.')
