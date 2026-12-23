# Release builds

For everyday changes use [the development build](../CONTRIBUTING.md#add-a-hover-regression). The steps below produce the downloadable packages.

## Native archives

Build the same commit on Apple Silicon and Linux x86-64. Pick a fresh output directory on each machine.

```sh
./scripts/build-server.sh "$PWD/local/build"
BLOOD_SEED="$(scripts/server seed)" BLOOD_LSP="$PWD/local/build/server/blood" LSP_ENCODING=utf-8 python3 scripts/protocol.py
```

The build script fetches the pinned sources, builds the release compiler, seals its matching standard library and runs the default UTF-16 protocol, ownership and hover checks. The second command covers UTF-8. Keep each compiler and its `std-store` together.

On Linux, put the contents of the two `local/build/server/` outputs in `release/darwin-arm64/` and `release/linux-x64/` respectively. Check the version in the [launcher](../scripts/blood-analyzer), [installer template](../scripts/install.sh.in), [VS Code manifest](../vscode/package.json), [Zed manifest](../zed/extension.toml) and [Rust package](../zed/Cargo.toml). Update lockfiles alongside version changes.

```sh
python3 scripts/package.py
node scripts/check-download.cjs
npm --prefix vscode ci
npm --prefix vscode run package
```

Run the packager with **both** platforms present. It writes the two archives, pins their hashes in `vscode/servers.json` and generates `scripts/install.sh`. Review those changes before tagging. The download check exercises checksum rejection, extraction and cache reuse on the current platform.

## Editor packages

- In a disposable VS Code profile, install the packaged VSIX and try [the inbox example](../examples/inbox). The [host test](../scripts/verify-host.cjs) uses a fresh `blood new demo` project and edits its unsaved buffer.
- Build and test the [Zed adapter](../CONTRIBUTING.md#zed). Package the tracked contents of `zed/` with `extension.toml` at the root of the extracted folder.
- Include the VSIX, Zed source archive, installer, both native archives and `SHA256SUMS` in the GitHub release. Check a fresh installation from the public URLs.
- The [manual publishing workflow](../.github/workflows/publish.yml) retrieves the released VSIX and verifies it against `SHA256SUMS`. Keep publishing credentials in the store’s authorized secret storage. Pull request checks need no publisher credentials.
