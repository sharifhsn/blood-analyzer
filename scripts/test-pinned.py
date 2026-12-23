"""Exercise toolchain dispatch from a pinned package using the actual stdio binary."""
import json
from pathlib import Path
import signal
import sys
import tempfile

from client import Client, fixture

signal.alarm(90)
version = json.loads((Path(__file__).resolve().parents[1] / 'server/toolchain.json').read_text())['version']
source = '''namespace demo
pub fn greet() -> str { "hello" }
pub fn caller() -> str { greet() }
pub struct Inbox { pub reads: u64 }
pub fn mark(mut inbox: Inbox) { inbox.reads += 1 }
'''
with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp).resolve()
    fixture(root, source)
    (root / 'package.blood').write_text('Package { name: "demo", toolchain: "' + version + '" }\n')
    with Client(sys.argv[1], root) as c:
        c.start(source)
        for method in ('hover', 'definition', 'references', 'completion', 'rename', 'inlayHint'):
            key = method + 'Provider'
            assert key in c.cap and c.cap[key] is not False, key
        assert 'inbox.reads' in str(c.query('hover', 4, 8))
        refs = c.query('references', 1, 9, context={'includeDeclaration': False})
        assert [r['range']['start']['line'] for r in refs] == [2], refs
        items = c.query('completion', 2, 27, context={'triggerKind': 1})
        if isinstance(items, dict):
            items = items['items']
        assert any(item['label'] == 'greet' for item in items)
        print(f'Blood {version}: pinned project retained completion, references and ownership')
