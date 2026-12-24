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
    ("panel.", "size", "pub size: Size"),
    ("panel.", "total", "fn total(t: Self) -> u64"),
    ("panel.size.", "width", "pub width: u64"),
    ("panel.tags.", "push", None),
    ("fail .", "TooBig", "TooBig { limit: u64 }"),
    ("if panel.tags.get_cloned(0) is .", "Some", "Some { value: T }"),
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--server", type=Path, default=ROOT / "local/dev/blood")
    args = parser.parse_args()
    signal.alarm(600)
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
