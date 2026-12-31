# How an edit becomes a hover

The native server runs inside `blood lsp`. VS Code and Zed start the process and speak the Language Server Protocol over standard input and output. The compiler owns name resolution, types and borrow analysis.

## Follow one request

Open [the inbox example](../examples/inbox/main.blood) and hover `mark`. Then replace `inbox.reads += 1` with `inbox.messages.push("hello")` without saving. The path in **May change** should follow the edit.

1. [transport.blood](../server/compiler/lsp/transport.blood) reads framed JSON-RPC messages. [server.blood](../server/compiler/lsp/server.blood) tracks open documents and turns requests into `LspAction` values. [text.blood](../server/compiler/lsp/text.blood) converts editor positions to and from byte offsets.
2. In [handlers.blood](../server/compiler/drive/lsp/handlers.blood), `lsp_backend_handle` updates the open document and calls `lsp_refresh`. When several document notifications arrive together, only the last one calls it. The compiler checks the unsaved text alongside the rest of the project. [recovery.blood](../server/compiler/drive/lsp/recovery.blood) identifies damaged declarations while an edit is incomplete.
3. During refresh, [inlay.blood](../server/compiler/drive/lsp/inlay.blood) collects hints and calls `analyzer_ownership` in [ownership.blood](../server/compiler/drive/lsp/ownership.blood). It reads the compiler’s checked summary, maps parameter paths to names when it can and records possible reads, mutations and returned borrows.
4. The `.Hover` branch resolves the symbol under the cursor. [index.blood](../server/compiler/lsp/index.blood) builds Markdown for the editor. VS Code can also turn the report into an inline hint using [footprints.cjs](../vscode/footprints.cjs).

## Where a fix belongs

| Symptom | Start with | Check |
| --- | --- | --- |
| Wrong range after an emoji | [Position conversion](../server/compiler/lsp/text.blood) | [Encoding tests](../server/compiler/lsp/lsp_tests.blood) |
| Suggestions disappear after a dot | [Completion](../server/compiler/drive/lsp/completion.blood) and [recovery](../server/compiler/drive/lsp/recovery.blood) | [Backend tests](../server/compiler/drive/lsp/lsp_tests.blood) and [test-completion.py](../scripts/test-completion.py) |
| No hover on a field, variant or method | [Fields](../server/compiler/drive/lsp/fields.blood) | [Hover fixtures](../tests/hover) with [test-hover.py](../scripts/test-hover.py) |
| A keyword is missing from completion, or its hover is wrong | [Keywords](../server/compiler/drive/lsp/keywords.blood) | [Backend tests](../server/compiler/drive/lsp/lsp_tests.blood) with `-k 'lsp keywords'` |
| A reference points at a shadowed local | [References](../server/compiler/drive/lsp/references.blood) and [locals](../server/compiler/drive/lsp/locals.blood) | [Protocol checks](../scripts/protocol.py) |
| Go to type or implementations misses one | [Goto](../server/compiler/drive/lsp/goto.blood) | [Backend tests](../server/compiler/drive/lsp/lsp_tests.blood) |
| A caller is missing | [Call hierarchy](../server/compiler/drive/lsp/calltree.blood) | [Protocol checks](../scripts/protocol.py) |
| A signature quick fix is missing or misplaced | [Signature fixes](../server/compiler/drive/lsp/signature.blood) | [Backend tests](../server/compiler/drive/lsp/lsp_tests.blood) and [test-fixes.py](../scripts/test-fixes.py) |
| A `mut`, `move` or missing field fix is wrong | [Call fixes](../server/compiler/drive/lsp/callfix.blood) | [Backend tests](../server/compiler/drive/lsp/lsp_tests.blood) and [test-fixes.py](../scripts/test-fixes.py) |
| Missing `match` arms are wrong | [Arms](../server/compiler/drive/lsp/arms.blood) | [Backend tests](../server/compiler/drive/lsp/lsp_tests.blood) and [test-fixes.py](../scripts/test-fixes.py) |
| A name fix changes the wrong word | [Name fixes](../server/compiler/drive/lsp/namefix.blood) | [Backend tests](../server/compiler/drive/lsp/lsp_tests.blood) and [test-fixes.py](../scripts/test-fixes.py) |
| A parameter is marked `mut` or `move` wrongly | [Parameter fixes](../server/compiler/drive/lsp/paramfix.blood) | [Backend tests](../server/compiler/drive/lsp/lsp_tests.blood) and [test-fixes.py](../scripts/test-fixes.py) |
| Expand Selection skips a step | [Selection](../server/compiler/drive/lsp/selection.blood) | [Backend tests](../server/compiler/drive/lsp/lsp_tests.blood) |
| A warning survives an edit | [Lint](../server/compiler/drive/lsp/lint.blood) and [actions](../server/compiler/drive/lsp/actions.blood) | [VS Code host test](../scripts/verify-host.cjs) |
| Hover is right, inline hint is wrong | [VS Code summaries](../vscode/footprints.cjs) | [Hint tests](../tests/footprints.test.cjs) |
| Server fails to start | [VS Code installer](../vscode/install.cjs) or [Zed adapter](../zed/src/lib.rs) | [Editor setup](../CONTRIBUTING.md#editor-clients) |

## Boundaries to preserve

- Changes to an unsaved document belong to the editor session. Keep the source files and project store untouched.
- Track symbol identity across files. Two declarations that share a spelling can have different callers.
- Treat a missing ownership summary as unknown. Damaged declarations can still be incomplete, and an old report can mislead someone editing the function.
- Reserve stdout for the protocol. Send debugging output to stderr.

## Source and generated files

[server/compiler](../server/compiler) contains both complete LSP modules and the extra compiler files this project changes. [scripts/server](../scripts/server) fetches the [pinned revision](../server/upstream) of Anomaly’s Blood, then assembles a working tree in `local/blood/`. It records the result in that checkout’s Git index. Run `git -C local/blood diff --cached` to see the difference from upstream.

To work on another compiler file, run `./scripts/server prepare` and copy it from `local/blood/compiler/…` to the matching path in `server/compiler/…`. Edit the tracked copy here. If you accidentally change the generated checkout, save your edits back to this repository and move the generated directory aside before retrying.

[Back to the contributor guide](../CONTRIBUTING.md)
