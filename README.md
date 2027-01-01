# Blood Analyzer

[![Native LSP](https://github.com/sharifhsn/blood-analyzer/actions/workflows/native.yml/badge.svg?branch=main)](https://github.com/sharifhsn/blood-analyzer/actions/workflows/native.yml)
[![Editors](https://github.com/sharifhsn/blood-analyzer/actions/workflows/editors.yml/badge.svg?branch=main)](https://github.com/sharifhsn/blood-analyzer/actions/workflows/editors.yml)
[![MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

Blood Analyzer brings [Blood](https://github.com/anomalyco/blood)’s compiler into VS Code and Zed. Hover a function to see which fields it can change and where a returned view can borrow from. The server is written in Blood.

**[Install for VS Code](https://marketplace.visualstudio.com/items?itemName=sharifhsn.blood-analyzer)** · [Zed](#zed) · [Standalone](#standalone) · [Contribute](CONTRIBUTING.md) · [Report a bug](https://github.com/sharifhsn/blood-analyzer/issues/new?template=bug.yml)

[![VS Code completes inbox.unread, then updates the fields that mark_all_read may change and shows where peek borrows from.](docs/media/blood-analyzer.webp)](https://raw.githubusercontent.com/sharifhsn/blood-analyzer/main/docs/media/blood-analyzer.mp4)

[Watch the 19-second recording](https://raw.githubusercontent.com/sharifhsn/blood-analyzer/main/docs/media/blood-analyzer.mp4) · [View quick fixes and screenshots](#vs-code)

Watch **May change** as `inbox.unread = 0` is added. The compiler adds `inbox.unread` to the mutation list before the file is saved.

## Try it

Open a trusted folder containing `package.blood` or `workspace.blood`, then open a `.blood` file. The [inbox example](examples/inbox) is a small project you can use. On Apple Silicon and Linux x86-64 the editors can download the server and its matching standard library automatically.

```blood
pub struct Inbox { pub messages: Vec<str>, pub reads: u64 }

pub fn mark(mut inbox: Inbox) {
    inbox.reads += 1
}

pub fn peek(inbox: Inbox) -> Option<view str> from { inbox } {
    inbox.messages.get_view(0)
}
```

| Hover | May read | May change | Result may borrow |
| --- | --- | --- | --- |
| `mark` | `inbox.reads` | `inbox.reads` | — |
| `peek` | `inbox.messages` | — | `inbox` |

Try replacing the body of `mark` with `inbox.messages.push("hello")`. Hover again before saving. The mutation path now points into `inbox.messages`.

These are possible accesses reported by the compiler. Missing information can also mean the analysis is unavailable. Nested fields can appear as `#0` and collection elements as `[*]`. Each category shows up to twelve paths.

## Editor features

- Complete names and members while a statement is unfinished. Expected types and nearby bindings affect the order. Type `ML` to find `make_label`.
- Write `$todo` where an expression belongs. Inspect the expected type and get compiler-checked quick fixes for matching local variables.
- Search for a field by owner and name, such as `Panel width`. Expand structs, traits and variants in the outline. Rename resolved struct fields across files.
- Follow related diagnostics to an earlier move or a called function. Inspect nested ownership paths on calls.
- Turn an inferred type into an annotation. Fill missing fields or choose between propagating an error and handling it locally.
- Jump to definitions, types and implementations. Find references and callers across files, and rename symbols with scope checks.
- Inspect inferred types, call signatures, declared effects and preconditions.
- Format a file. It corrects indentation and keeps your line breaks.
- Run a test from the button beside it in VS Code or Zed. VS Code also shows the failure on its line, and can run just the tests that reach the function you are in.
- See compiler errors and lint warnings as you type. Quick fixes can add a missing error or service to a signature, write the missing arms of a `match`, or correct a misspelled name.

[Benchmarks and limitations](benchmarks/) · [How a hover works](docs/architecture.md) · [Releases](https://github.com/sharifhsn/blood-analyzer/releases)

### VS Code

```sh
code --install-extension sharifhsn.blood-analyzer
```

Use **Go to Definition** on `Vec` or `get_view` to read the declaration from the server’s own standard library. The extension watches Blood files and lint configuration in your project while preserving unsaved buffers.

Enable `bloodAnalyzer.functionHints` for declarations, `bloodAnalyzer.callHints` for individual calls and `bloodAnalyzer.referenceLens` for clickable reference counts. Disable other Blood language servers if you see duplicate results. The extension verifies the server archive’s SHA-256 digest and keeps the compiler in its own storage. [Offline setup and commands](vscode/README.md) · [Download the VSIX](https://github.com/sharifhsn/blood-analyzer/releases/download/v0.6.0/blood-analyzer-0.6.0.vsix)

<details>
<summary>VS Code quick fixes and screenshots</summary>

#### Ownership

Hover a function to see the fields it reads and the ones it may change.

![The mark_all_read hover lists inbox.reads and inbox.unread under May read and May change.](docs/media/ownership.png)

#### Completion

![The completion menu at inbox. offers messages, reads and unread.](docs/media/completion.png)

#### Quick fixes

[![VS Code adds two missing match arms and MailError to fails, then expands the selection and lists the callers of accept.](docs/media/quick-fixes.webp)](https://raw.githubusercontent.com/sharifhsn/blood-analyzer/main/docs/media/quick-fixes.mp4)

#### Tests

[![In VS Code, one test fails with 4 != 3 on its line. After the fix, both tests in the file pass.](docs/media/run-tests.webp)](https://raw.githubusercontent.com/sharifhsn/blood-analyzer/main/docs/media/run-tests.mp4)

#### Returned views

![The peek hover shows May read inbox.messages and Result may borrow inbox.](docs/media/borrow.png)

#### Live diagnostics

![A red underline and diagnostic on true explain that inbox.unread expects u64 and received bool.](docs/media/diagnostic.png)

</details>

### Zed

Unpack the [Zed extension source](https://github.com/sharifhsn/blood-analyzer/releases/download/v0.6.0/blood-analyzer-zed-0.6.0.zip). In **Install Dev Extension**, choose the folder containing `extension.toml`. Zed needs Rust to build the adapter. [Zed setup](zed/README.md)

### Neovim and Helix

Install the standalone server, then add the [Neovim or Helix config](docs/editors.md). The same page lists the keys for Zed.

### Standalone

On Apple Silicon or Linux x86-64, review the [installer](scripts/install.sh) and run it in a terminal.

```sh
curl -fsSLO https://github.com/sharifhsn/blood-analyzer/releases/download/v0.6.0/install.sh
sh install.sh
"$HOME/.local/bin/blood-analyzer" --version
```

Set your editor’s LSP command to `blood-analyzer` with no arguments. The installer checks the archive and adds a launcher to `~/.local/bin`. It leaves your existing `blood` command alone. Keep the launcher, compiler and `std-store` together for manual installs. The 0.6.0 release targets Blood 0.0.30. macOS builds are not notarized.

## Contribute

[Pick a first issue](https://github.com/sharifhsn/blood-analyzer/contribute) or [send a small fix](CONTRIBUTING.md). The [compiler features](server/compiler/drive/lsp), [LSP protocol](server/compiler/lsp), [VS Code extension](vscode) and [Zed adapter](zed) live here. One fork covers all four.

```sh
./scripts/server test -k 'recover completion scopes'
```

The command fetches the pinned upstream sources and a matching compiler if needed. For an editor-only change, [start with the client tests](CONTRIBUTING.md#editor-clients).

[Contributor guide](CONTRIBUTING.md) · [Architecture](docs/architecture.md) · [Code of conduct](CODE_OF_CONDUCT.md) · [Private security reports](SECURITY.md)

## License and credits

Independent project maintained by [Sharif](https://github.com/sharifhsn). Copyright © 2026 Sharif (sharifhsn) for Blood Analyzer additions and © 2026 Anomaly for Blood, its standard library and original editor support. Development included AI assistance.

[MIT license](LICENSE) · [Third-party notices](THIRD-PARTY-NOTICES.md) · [Upstream base](https://github.com/anomalyco/blood/tree/c28f09053cb2fdabfd3bd6ee6aa8222ad3614309) · [Full compiler source for 0.1.0](https://github.com/sharifhsn/blood/tree/460e551fb4ce97c3ffa1bd0137df09f127a8196c)
