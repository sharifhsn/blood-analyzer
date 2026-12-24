#!/usr/bin/env python3
"""Check quick fixes over stdio. Each case contains Blood, `=== Title` and the program after that fix."""
import argparse
from difflib import unified_diff
from pathlib import Path
import signal
import tempfile

from client import Client, fixture

ROOT = Path(__file__).resolve().parents[1]


def index(text, at):
    """The offset of an LSP position. Cases are ASCII, so code units and characters agree."""
    return sum(len(line) for line in text.splitlines(True)[:at["line"]]) + at["character"]


def errors(client):
    latest = [batch for batch in client.out if batch["uri"] == client.doc["uri"]]
    return [d for d in (latest[-1]["diagnostics"] if latest else []) if d.get("severity") == 1]


def check(server, case):
    source, title, expected = [], None, []
    for line in case.read_text(encoding="ascii").splitlines():
        if line.startswith("=== "):
            title = line[4:]
        else:
            (source if title is None else expected).append(line)
    text, expected = "\n".join(source) + "\n", "\n".join(expected) + "\n"
    if title is None or text.count("$0") != 1:
        raise ValueError(f"{case}: expected one $0 cursor and a fix after ===")
    at = text.index("$0")
    text = text.replace("$0", "")
    cursor = dict(line=text.count("\n", 0, at), character=at - (text.rfind("\n", 0, at) + 1))
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        fixture(root, text)
        with Client(server, root) as client:
            client.start(text)
            actions = client.ask("textDocument/codeAction", dict(
                textDocument=client.doc, range=dict(start=cursor, end=cursor),
                context=dict(diagnostics=[]))) or []
            offered = [action["title"] for action in actions]
            if title not in offered:
                raise AssertionError(f"{case}: {title!r} is not in {offered}: {errors(client)}")
            actual = text
            edits = actions[offered.index(title)]["edit"]["changes"][client.doc["uri"]]
            for edit in sorted(edits, key=lambda e: index(text, e["range"]["start"]), reverse=True):
                lo, hi = (index(text, edit["range"][end]) for end in ("start", "end"))
                actual = actual[:lo] + edit["newText"] + actual[hi:]
            if actual != expected:
                raise AssertionError("\n".join(unified_diff(
                    expected.splitlines(), actual.splitlines(),
                    fromfile=str(case), tofile="after the fix", lineterm="")))
            # The result must compile, apart from holes left to fill.
            client.change(actual)
            client.query("hover", 0, 0)
            left = [d for d in errors(client) if d.get("code") != "typed_hole"]
            if left:
                raise AssertionError(f"{case}: the fixed program is refused: {left}")
    print(f"ok {case.name}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--server", type=Path, default=ROOT / "local/dev/blood")
    parser.add_argument("cases", nargs="*", type=Path)
    args = parser.parse_args()
    if not args.server.is_file():
        parser.error("Run ./scripts/server dev first or pass --server /path/to/blood")
    cases = args.cases or sorted((ROOT / "tests/fixes").glob("*.txt"))
    if not cases:
        parser.error("No quick fix cases found")
    for case in cases:
        signal.alarm(60)
        check(args.server, case)
        signal.alarm(0)


if __name__ == "__main__":
    main()
