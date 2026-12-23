"""Compare actual stdio servers on identical synthetic packages."""
import argparse, hashlib, json, pathlib, statistics, tempfile, time, signal
from client import Client, fixture

source = '''namespace demo
pub fn greet() -> str { "hi" }
pub fn caller() -> str { greet() }
pub struct Point { pub width: u64 }
pub fn Point.size(point: Point) -> u64 { point.width }
pub fn sample(point: Point) -> u64 { point.width }
'''
def ms(start):
    return round((time.perf_counter()-start)*1000, 3)

def trial(exe, legacy, size):
    with tempfile.TemporaryDirectory() as tmp:
        root = pathlib.Path(tmp).resolve()
        fixture(root, source)
        (root/'peer.blood').write_text('namespace demo\npub fn peer() -> str { greet() }\n')
        (root/'other.blood').write_text('namespace other\npub fn greet() -> str { "other" }\npub fn call() -> str { greet() }\n')
        for i in range(size):
            text = 'namespace demo\n'
            for j in range(100):
                text += f'pub fn extra_{i}_{j}(n: u64) -> u64 {{\n    n + {j}\n}}\n'
            (root/f'extra_{i}.blood').write_text(text)
        start = time.perf_counter()
        with Client(exe, root, legacy) as c:
            c.start(source)
            def hit():
                return 'greet' in str(c.query('hover',2,27))
            cold_ok = hit()
            cold = ms(start)
            times, edits = [], []
            for i in range(12):
                start = time.perf_counter()
                ok = hit()
                times.append(ms(start) if ok else None)
                start = time.perf_counter()
                c.change(source+f'// edit {i}\n')
                ok = hit()
                edits.append(ms(start) if ok else None)
            refs = None
            if c.cap.get('referencesProvider'):
                locs = c.query('references',1,8,context={'includeDeclaration':False}) or []
                refs = sorted((pathlib.Path(l['uri']).name,l['range']['start']['line']) for l in locs)
            point = source.rsplit('width',1)[0]
            c.change(point)
            members = None
            if c.cap.get('completionProvider') is not None:
                items = c.query('completion',5,len(point.splitlines()[-1]),context={'triggerKind':1}) or []
                if isinstance(items,dict):items = items['items']
                members = sorted({i['label'] for i in items})
            partial = hit()
            return dict(cold_ms=cold,cold_hit=cold_ok,warm_ms=times,edit_ms=edits,
                exact_references=None if refs is None else refs==[('main.blood',2),('peer.blood',1)],
                member_completion=None if members is None else {'width','size'}<=set(members) and 'greet' not in members,
                partial_hover=partial,reference_locations=refs,member_labels=members)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('server', type=pathlib.Path)
    parser.add_argument('--legacy',action='store_true')
    args=parser.parse_args()
    signal.alarm(300)
    print(json.dumps(dict(sha256=hashlib.sha256(args.server.read_bytes()).hexdigest(),
        small=trial(args.server,args.legacy,0),large=trial(args.server,args.legacy,34)),indent=2))
