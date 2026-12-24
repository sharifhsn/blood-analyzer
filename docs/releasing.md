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
- The [publishing workflow](../.github/workflows/publish.yml) verifies the released VSIX against `SHA256SUMS` and checks its publisher, name and version. VS Code uses Trusted Publishing from the main-only `blood-marketplace` environment. Open VSX is manual and requires `OVSX_PAT`. Pull requests have no publishing privileges.

## Following upstream

[Follow Blood releases](../.github/workflows/blood.yml) checks the latest stable Anomaly release every four hours. A manual run defaults to a dry run. It skips versions already packaged according to `vscode/package.json`. The source pin in `server/upstream` can advance before a release finishes.

To release new features on the Blood version that is already packaged, list them under `## Unreleased` in the [changelog](../vscode/CHANGELOG.md) and run the workflow by hand with **features** selected. The release takes that section as its notes and raises the minor version. If a new Blood version arrives first, its scheduled update includes them.

The detector pins the commit and SHA-256 digests. Each runner applies the same three-way update to tracked compiler overrides. A conflict, changed release digest, failed test or concurrent change to main stops publication. Resolve any conflicts in the tracked source and update the compiler pins before retrying. Do not change the packaged version by hand to silence a failed run.

On success, the workflow builds both native archives and regenerates the editor and installer hashes. The publish job checks out the same revision, verifies the source trees and packages, and pushes one commit and tag together. It creates a GitHub release from those assets. A successful release job triggers VS Code publication. A dry run or a check with no new release skips it.

The [pinned-project regression](../scripts/test-pinned.py) launches the real server with a toolchain pin and checks completion, references and ownership. For another toolchain version, the project pin still takes precedence. The server reports a handoff to stderr so a client can distinguish stock Blood from the enhanced server.
