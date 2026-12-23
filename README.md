# Blood Analyzer

A native language server for [Blood](https://github.com/anomalyco/blood), maintained by [Sharif](https://github.com/sharifhsn). This independent distribution extends Anomaly’s compiler in Blood itself. Editor features use the compiler’s symbol identities, inferred types, diagnostics and ownership analysis.

[Download v0.1.0](https://github.com/sharifhsn/blood-analyzer/releases/tag/v0.1.0) · [Native LSP source](server/compiler/drive/lsp) · [Contribute](CONTRIBUTING.md) · [Benchmarks](benchmarks/) · [Report a problem](https://github.com/sharifhsn/blood-analyzer/issues)

## See what a function can change

```blood
namespace demo

pub struct Inbox { pub messages: Vec<str>, pub reads: u64 }

pub fn mark(mut inbox: Inbox) {
    inbox.reads += 1
}
```

Hover `mark`. The server reports **May read** `inbox.reads` and **May change** `inbox.reads`. Change the body to `inbox.messages.push("hello")` and the report follows the edit. A function returning a view can also show **Result may borrow** with the input path.

- Complete identifiers and members while typing, including after an unfinished dot.
- Find references across files and rename symbols with scope and collision checks.
- See types, parameter names, signatures, declared effects and preconditions. Jump to definitions or highlight reads and writes.
- Get compiler errors and lint warnings on unsaved edits. Apply quick fixes where the server offers them.

## VS Code

Install [Blood Analyzer from the Visual Studio Marketplace](https://marketplace.visualstudio.com/items?itemName=sharifhsn.blood-analyzer) or run `code --install-extension sharifhsn.blood-analyzer`.

For manual installation, download the [VSIX](https://github.com/sharifhsn/blood-analyzer/releases/download/v0.1.0/blood-analyzer-0.1.0.vsix). Run **Extensions: Install from VSIX…** and open a trusted Blood package folder. Disable competing Blood language servers first. Opening a `.blood` file downloads and checks the matching server on Apple Silicon or Linux x86-64. Enable `bloodAnalyzer.functionHints` for compact inline summaries. [Settings and offline use](vscode/README.md).

## Zed

Download and unpack the [Zed extension source](https://github.com/sharifhsn/blood-analyzer/releases/download/v0.1.0/blood-analyzer-zed-0.1.0.zip). Use **Install Dev Extension** and select the extracted directory with `extension.toml`. Zed builds the adapter with Rust and loads the pinned Tree-sitter grammar. [Prerequisites and configuration](zed/README.md).

## Standalone

Run the following in a terminal on Apple Silicon or Linux x86-64. Inspect the [installer](scripts/install.sh) before running it.

```sh
curl -fsSLO https://github.com/sharifhsn/blood-analyzer/releases/download/v0.1.0/install.sh
sh install.sh
"$HOME/.local/bin/blood-analyzer" --version
```

Set your editor’s LSP command to `blood-analyzer` with no arguments. The installer verifies the release archive and links the launcher in `~/.local/bin`. It leaves your `blood` command alone. For manual installation, extract a server archive in its own directory and keep the launcher, compiler and `std-store` together. macOS builds are not notarized. The release targets Blood 0.0.19.

## Scope

Ownership information comes from the compiler’s checked summaries for open functions. It describes possible access, including paths into collections. Deeper or unavailable layouts can appear as `#0` or `[*]`. Reports are capped at twelve paths per category. An absent report means there is no summary to display. This release surfaces existing compiler checks and declared contracts. It adds no new proof rules. Some features need a valid surrounding declaration and a project root.

## Contribute

**Fork this repository once.** Edit [compiler features](server/compiler/drive/lsp) or the [LSP protocol](server/compiler/lsp) and open a PR here. The test command fetches the rest of Blood from the [pinned upstream revision](server/upstream) and downloads a matching compiler if needed.

```sh
./scripts/server test
```

[Contributor guide](CONTRIBUTING.md) · [Backend tests](server/compiler/drive/lsp/lsp_tests.blood) · [Full compiler tree for the 0.1.0 release](https://github.com/sharifhsn/blood/tree/460e551fb4ce97c3ffa1bd0137df09f127a8196c)

## Build and package

```sh
scripts/build-server.sh "$PWD/local/build"
BLOOD_SEED="$(scripts/server seed)" BLOOD_LSP="$PWD/local/build/server/blood" LSP_ENCODING=utf-8 python3 scripts/protocol.py
(cd vscode && npm ci && npm run package)
(cd zed && cargo build --release --locked --target wasm32-wasip2)
```

The [VS Code host test](scripts/verify-host.cjs) runs against a disposable `blood new demo` folder. For release packaging, place the tested compiler and matching store under each `release/<target>/` directory, then run `python3 scripts/package.py` on Linux before packaging the VSIX. This regenerates the pinned hashes for both installers.

## Attribution

Copyright © 2026 Sharif (sharifhsn) for Blood Analyzer additions. Copyright © 2026 Anomaly for Blood, its standard library and original editor support. Distributed under the [MIT license](LICENSE) with [third-party notices](THIRD-PARTY-NOTICES.md). Development included AI assistance.
