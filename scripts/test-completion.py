#!/usr/bin/env python3
"""Check completion over stdio, with the real standard library. Each case ends at the cursor."""
import argparse
from pathlib import Path
import signal
import tempfile

from client import Client, fixture

ROOT = Path(__file__).resolve().parents[1]
TYPES = """namespace demo

pub struct Size {
    /// In cells.
    pub width: u64
}
pub struct Panel { pub size: Size, pub tags: Vec<str> }
pub enum LoadError { Missing, TooBig { limit: u64 } }
pub trait Measured { fn total(t: Self) -> u64 }
pub impl Measured for Panel { fn total(t: Self) -> u64 { t.size.width } }
"""
# Body up to the cursor, a label that must be offered, and its detail (None: any).
CASES = [
    ("std.sys.Stdio.", "write_out", None),
    ("panel.", "size", "pub size: Size"),
    ("panel.", "total", "fn total(t: Self) -> u64"),
    ("panel.size.", "width", "pub width: u64"),
    ("panel.tags.", "push", None),
    ("fail .", "TooBig", "TooBig { limit: u64 }"),
    ("if panel.tags.get_cloned(0) is .", "Some", "Some { value: T }"),
    ("ret", "return", None),
    ("panel.total()\n}\n\npu", "pub", None),
]


def check(server, body, label, detail):
    head = TYPES + "\npub fn load(mut panel: Panel) -> u64 fails { LoadError } {\n    "
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        # Index a version that compiles, then type the incomplete one.
        fixture(root, head + "panel.total()\n}\n")
        with Client(server, root) as client:
            client.start(head + "panel.total()\n}\n")
            client.query("hover", 2, 12)
            text = head + body
            client.change(text)
            line = text.count("\n")
            items = client.query("completion", line, len(text.rsplit("\n", 1)[-1]), context={"triggerKind": 1}) or []
    if isinstance(items, dict):
        items = items["items"]
    found = {item["label"]: item.get("detail") for item in items}
    if label not in found or detail not in (None, found[label]):
        raise AssertionError(f"{body!r}: expected {label!r} with {detail!r}, got {found}")
    print(f"ok {body}{label}")


def check_rootless(server):
    # Without a workspace folder, each request must focus its own package,
    # including Analyzer requests that the stock Blood server doesn't handle.
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        with Client(server, root) as client:
            client.ask("initialize", dict(processId=None, rootUri=None, capabilities={}))
            client.send("initialized", {})
            docs = {}
            for name in ("first", "second"):
                package = root / name
                package.mkdir()
                text = f"namespace demo\npub fn caller() -> u64 {{ {name}() }}\n"
                fixture(package, text)
                (package / "peer.blood").write_text(f"namespace demo\npub fn {name}() -> u64 {{ 23 }}\n")
                docs[name] = {"uri": (package / "main.blood").as_uri()}
                client.send("textDocument/didOpen", dict(textDocument={
                    **docs[name], "version": 1, "languageId": "blood", "text": text,
                }))
            for name in docs:
                client.doc = docs[name]
                items = client.query("completion", 1, 25, context={"triggerKind": 1})
                labels = {item["label"] for item in (items["items"] if isinstance(items, dict) else items)}
                assert labels.intersection(docs) == {name}, labels
            client.doc = docs["first"]
            refs = client.query("references", 1, 26, context={"includeDeclaration": True})
            assert {ref["uri"] for ref in refs} == {client.doc["uri"], (root / "first/peer.blood").as_uri()}, refs
    print("ok rootless completion and references across packages")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--server", type=Path, default=ROOT / "local/dev/blood")
    args = parser.parse_args()
    signal.alarm(600)
    check_rootless(args.server)
    failed = 0
    for case in CASES:
        try:
            check(args.server, *case)
        except AssertionError as error:
            failed += 1
            print(f"FAILED {error}")
    raise SystemExit(1 if failed else 0)


if __name__ == "__main__":
    main()
