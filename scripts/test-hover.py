#!/usr/bin/env python3
"""Check hover Markdown over stdio. Each case contains Blood, === and the expected hover."""
import argparse
from difflib import unified_diff
from pathlib import Path
import signal
import tempfile

from client import Client, fixture

ROOT = Path(__file__).resolve().parents[1]


def check(server, case):
    source, sep, expected = case.read_text(encoding="utf-8").partition("\n===\n")
    if not sep or source.count("$0") != 1 or not expected.strip():
        raise ValueError(f"{case}: expected one $0 cursor and a hover after ===")
    before, after = source.split("$0")
    line = before.count("\n")
    # An LSP client without an encoding preference gets UTF-16 code units.
    column = len(before.rsplit("\n", 1)[-1].encode("utf-16-le")) // 2
    text = before + after + "\n"
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        fixture(root, text)
        with Client(server, root) as client:
            client.start(text)
            result = client.query("hover", line, column)
    actual = result["contents"]["value"] if result else "<no hover>"
    if expected.rstrip("\n") != actual:
        diff = unified_diff(expected.splitlines(), actual.splitlines(),
                            fromfile=str(case), tofile="server response", lineterm="")
        raise AssertionError("\n".join(diff))
    print(f"ok {case.name}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--server", type=Path, default=ROOT / "local/dev/blood")
    parser.add_argument("cases", nargs="*", type=Path)
    args = parser.parse_args()
    if not args.server.is_file():
        parser.error("Run ./scripts/server dev first or pass --server /path/to/blood")
    cases = args.cases or sorted((ROOT / "tests/hover").glob("*.txt"))
    if not cases:
        parser.error("No hover fixtures found")
    for case in cases:
        signal.alarm(60)
        check(args.server, case)
        signal.alarm(0)


if __name__ == "__main__":
    main()
