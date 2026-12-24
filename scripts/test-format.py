#!/usr/bin/env python3
"""Format real Blood files over stdio. Formatting may move only white space at the ends of lines,
must settle in one pass, and should leave well-kept code alone. Prints the files it changes."""
import argparse
from pathlib import Path
import tempfile

from client import Client, fixture


def apply(text, edits):
    lines = text.split("\n")
    for edit in reversed(edits):
        start, end = edit["range"]["start"], edit["range"]["end"]
        assert start["line"] == end["line"], edit
        # Positions count UTF-16 code units.
        line = lines[start["line"]].encode("utf-16-le")
        lines[start["line"]] = (line[:2 * start["character"]] + edit["newText"].encode("utf-16-le") + line[2 * end["character"]:]).decode("utf-16-le")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--server", type=Path, required=True)
    parser.add_argument("--most", type=float, default=100, help="fail when more than this percentage of lines changes")
    parser.add_argument("paths", nargs="+", type=Path)
    args = parser.parse_args()
    files = [f for p in args.paths for f in (sorted(p.rglob("*.blood")) if p.is_dir() else [p])]
    changed = lines = 0
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        fixture(root, "namespace demo\n")
        with Client(args.server, root) as client:
            client.start("namespace demo\n")
            def formatted(text):
                client.change(text)
                return apply(text, client.ask("textDocument/formatting", dict(textDocument=client.doc, options=dict(tabSize=4, insertSpaces=True))) or [])
            for file in files:
                text = file.read_bytes().decode()
                once = formatted(text)
                before, after = text.split("\n"), once.split("\n")
                assert [x.strip() for x in before] == [x.strip() for x in after], f"{file}: more than white space changed"
                assert formatted(once) == once, f"{file}: a second pass changes it again"
                count = sum(a != b for a, b in zip(before, after))
                lines += len(before)
                changed += count
                if count:
                    first = next(i for i, (a, b) in enumerate(zip(before, after)) if a != b)
                    print(f"{file}:{first + 1}: {count} lines")
    print(f"{changed} of {lines} lines changed in {len(files)} files")
    if lines and 100 * changed / lines > args.most:
        raise SystemExit("Formatting changes too much")


if __name__ == "__main__":
    main()
