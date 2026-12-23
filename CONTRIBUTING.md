# Contributing to Blood Analyzer

Fork [sharifhsn/blood-analyzer](https://github.com/sharifhsn/blood-analyzer/fork) and send your PR to `main` here. One PR can change the native Blood server, editor clients and tests together.

## Find the code

| Feature | Start here |
| --- | --- |
| Completion and unfinished code | [completion.blood](server/compiler/drive/lsp/completion.blood), [recovery.blood](server/compiler/drive/lsp/recovery.blood) |
| References and rename | [references.blood](server/compiler/drive/lsp/references.blood), [rename.blood](server/compiler/drive/lsp/rename.blood) |
| Ownership on hover | [ownership.blood](server/compiler/drive/lsp/ownership.blood) |
| Live lint and quick fixes | [lint.blood](server/compiler/drive/lsp/lint.blood), [actions.blood](server/compiler/drive/lsp/actions.blood) |
| Requests, responses and capabilities | [compiler/lsp](server/compiler/lsp), [handlers.blood](server/compiler/drive/lsp/handlers.blood) |
| Editor clients | [VS Code](vscode), [Zed](zed) |

## Run a test

From a clone of your fork, run the following from the repository root.

```sh
git switch -c my-change
./scripts/server test -k 'recover completion scopes'
```

The first run fetches the [pinned upstream Blood source](server/upstream). If Blood 0.0.19 is missing from PATH, the command downloads the [official release](https://github.com/anomalyco/blood/releases/tag/v0.0.19), checks its SHA-256 digest and unpacks it under `local/`. It leaves your global installation alone. Later runs reuse the checkout, compiler and incremental store.

You need Git 2.23+, Python 3.9+, curl and tar. Use Xcode Command Line Tools on Apple Silicon or Clang 16+ on Linux x86-64 or ARM64. See [Blood’s platform requirements](https://github.com/anomalyco/blood/tree/a1bf7ecb095e57b31109cd7173929ccede35d290#get-started).

Edit the files under **server/compiler/**. For example, change completion logic and add a case next to the existing [backend tests](server/compiler/drive/lsp/lsp_tests.blood). Wire format changes belong with the [protocol tests](server/compiler/lsp/lsp_tests.blood). Rerun the focused test, then the full LSP suite.

```sh
./scripts/server test
./scripts/server check
./scripts/server lint
```

For a user-visible fix, include a short example of what you typed and what the editor should show. If you only want to propose an example or small edit, use GitHub’s pencil icon on a source file. The native workflow runs on pull requests.

## Try a rebuilt server

```sh
./scripts/build-server.sh "$PWD/local/build"
```

Use a new destination for each release build. The script builds `blood.drive.main`, seals the matching standard library and runs the [stdio](scripts/protocol.py) and [ownership](scripts/ownership.py) checks. To try it in VS Code, set the user setting `bloodAnalyzer.serverPath` to the absolute path of `local/build/server/blood`. Clear it to go back to the Marketplace server.

## How the source tree fits together

The server is compiled as part of Blood. Both LSP directories here are complete. Files elsewhere under `server/compiler/` replace or add individual files at matching paths in upstream Blood. For a new compiler integration, copy the relevant file from the generated checkout into its matching path here before editing it.

`./scripts/server prepare` assembles the source alone, without installing a compiler. It records the result in the Git index of the generated `local/blood/` checkout. Run `git -C local/blood diff --cached` to review changes against upstream. If you edited that checkout directly, copy your changes back first and move the generated directory aside before retrying. Only commit files in this repository. The generated checkout stays ignored.
