# Contributing to Blood Analyzer

[Fork Blood Analyzer](https://github.com/sharifhsn/blood-analyzer/fork) and send a pull request to `main` here. A single PR can change the compiler, protocol and both editors. The build fetches the rest of Blood automatically.

[First issues](https://github.com/sharifhsn/blood-analyzer/contribute) · [Architecture and file map](docs/architecture.md) · [Report a bug](https://github.com/sharifhsn/blood-analyzer/issues/new?template=bug.yml) · [Suggest a feature](https://github.com/sharifhsn/blood-analyzer/issues/new?template=feature.yml)

## Choose a starting point

Run commands from the root of your clone. Pick the row that matches your change.

| Change | Code | First check |
| --- | --- | --- |
| Completion, references or diagnostics | [Compiler integration](server/compiler/drive/lsp) | `./scripts/server test -k 'recover completion scopes'` |
| Positions or wire format | [Protocol](server/compiler/lsp) | `./scripts/server test -k 'lsp text'` |
| Hover output | [Snapshots](tests/hover) | `./scripts/server dev` |
| VS Code summaries | [Inline hints](vscode/footprints.cjs) | `npm --prefix vscode test` |
| Zed | [Adapter](zed/src/lib.rs) | `cd zed && cargo fmt --check` |
| Checkout and build tools | [Setup script](scripts/server) | `python3 scripts/test-server-workflow.py` |
| Documentation | [README](README.md) and [guides](docs/) | Preview the Markdown and try any changed commands |

Small fixes and regression tests are welcome. For a bigger change, describe the editor behavior in an issue first so others can help refine the scope. Check the issue for a linked PR before starting, and leave a comment if you plan to work on it.

## Native server

Install Git 2.23+, Python 3.9+, curl and tar. On Apple Silicon, use Xcode Command Line Tools with Apple Clang 17+. On Linux, use Clang 16+ for x86-64 or Clang 18+ for ARM64. See [Blood’s platform requirements](https://github.com/anomalyco/blood/tree/c28f09053cb2fdabfd3bd6ee6aa8222ad3614309#get-started).

```sh
git switch -c my-change
./scripts/server test -k 'recover completion scopes'
```

The first run fetches [upstream Blood](server/upstream). If you do not have Blood 0.0.30 on PATH, it downloads the [official release](https://github.com/anomalyco/blood/releases/tag/v0.0.30), checks the SHA-256 digest and unpacks it under `local/`. The first build can take several minutes. Later runs reuse the checkout, toolchain and incremental store.

Edit **server/compiler/**. Find an adjacent [backend test](server/compiler/drive/lsp/lsp_tests.blood) or [protocol test](server/compiler/lsp/lsp_tests.blood). Run a focused test with `-k` as you iterate.

```sh
./scripts/server test
./scripts/server check
./scripts/server lint
```

The 0.1.0 code has existing lint warnings. Lint can exit with a nonzero status. Compare findings on your changed lines with the base branch. Keep unrelated cleanup separate.

### Add a hover regression

1. Copy [mutation.txt](tests/hover/mutation.txt) to a new `.txt` file under `tests/hover/`.
2. Above `===`, put a minimal Blood program with one `$0` at the cursor. Below it, write the Markdown you expect the editor to receive.
3. Run `./scripts/server dev`. It builds the server, prepares its standard library and runs the snapshots over stdio. A mismatch prints a diff. Review that diff before changing the expectation.

To rerun just one case without recompiling, use the command below. Rebuild after editing Blood source.

```sh
python3 scripts/test-hover.py tests/hover/mutation.txt
```

Run `python3 scripts/test-assistance.py` for the UTF-8 and UTF-16 editing suite. It exercises the built server with temporary workspaces and checks that edits stay in memory. The development and release builds run it automatically.

Quick fixes work the same way with [test-fixes.py](scripts/test-fixes.py). A case under [tests/fixes](tests/fixes/fails.txt) holds a program with one `$0`, a line with `===` and the title of the fix, and the program after it.

You can also use `--server /absolute/path/to/blood` with another Blood Analyzer build. For a change that affects live edits or multiple files, add a scenario to [protocol.py](scripts/protocol.py) or [ownership.py](scripts/ownership.py). [How an edit becomes a hover](docs/architecture.md) traces the code behind the example.

## Editor clients

### VS Code

With Node.js 24 and npm, the hint tests run without installing dependencies. To compile or package the extension, install the locked dependencies.

```sh
npm --prefix vscode test
npm --prefix vscode ci
npm --prefix vscode run package
```

Open the repository root in VS Code and press **F5** with **Blood Analyzer in VS Code** selected. The launch configuration builds the client and opens [examples/inbox](examples/inbox) in a separate extension host. Trust the sample if you have reviewed it. Hover `mark` and `peek`, then change the function body and check the new hover before saving.

The client normally downloads the released server. To try your local compiler, run `./scripts/server dev`, then set `bloodAnalyzer.serverPath` in the **test window’s user settings** to the absolute path of `local/dev/blood`. Run **Blood Analyzer: Restart Server** after rebuilding. Clear the setting to return to the release.

### Zed

Use stable Rust with rustfmt and Clippy. The adapter targets WASI Preview 2.

```sh
cd zed
rustup target add wasm32-wasip2
cargo fmt --check
cargo clippy --lib --locked --target wasm32-wasip2 -- -D warnings
cargo build --release --locked --target wasm32-wasip2
```

Follow [Zed setup](zed/README.md) to exercise the dev extension. The adapter looks for `blood-analyzer` on PATH before downloading a release.

## Send the change

- Keep the diff focused. Follow the surrounding style and add a regression case for behavior changes.
- Describe what you did, what the editor showed and what it should show. Include the commands you ran and any checks you could not run.
- Send changes to [this repository](https://github.com/sharifhsn/blood-analyzer/compare). GitHub runs [native checks](.github/workflows/native.yml) and [editor checks](.github/workflows/editors.yml). A maintainer may need to approve a first-time contributor’s run.
- Keep generated files in `local/` and release artifacts in `release/`. See the [release build notes](docs/releasing.md) if you are working on packaging.

Please follow the [code of conduct](CODE_OF_CONDUCT.md). Use [private reporting](SECURITY.md) for security concerns.
