#!/bin/bash
set -euo pipefail
repo=sharifhsn/blood-analyzer
test "$GITHUB_REPOSITORY" = "$repo"
test "$GITHUB_REF" = refs/heads/main
tag=v$(node -p 'require("./vscode/package.json").version')
blood=$(node -p 'require("./server/toolchain.json").version')
test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
test "$(gh api "repos/$repo/commits/main" --jq .sha)" = "$GITHUB_SHA"
test -s "release/blood-analyzer-${tag#v}.vsix"
git config user.name 'github-actions[bot]'
git config user.email '41898282+github-actions[bot]@users.noreply.github.com'
git commit -m "Release Blood Analyzer ${tag#v} for Blood $blood"
git tag "$tag"
git -c credential.helper= -c 'credential.helper=!gh auth git-credential' push --atomic origin HEAD:main "refs/tags/$tag"
changes=$(awk -v at="## ${tag#v}" '$0 == at {on=1; next} /^## / {on=0} on' vscode/CHANGELOG.md)
gh release create "$tag" --verify-tag --draft --title "Blood Analyzer ${tag#v}" \
  --notes "$changes

For [Blood $blood](https://github.com/anomalyco/blood/releases/tag/v$blood). Includes tested Apple Silicon and Linux x86-64 servers, the VS Code extension and the Zed adapter source. [Installation and usage](https://github.com/$repo/tree/$tag#readme)." \
  release/*.tar.gz release/*.vsix release/*.zip release/install.sh release/SHA256SUMS
gh release edit "$tag" --draft=false --latest
