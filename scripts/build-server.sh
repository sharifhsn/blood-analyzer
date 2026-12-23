#!/bin/sh
# Usage: scripts/build-server.sh /absolute/new/build/directory
set -eu
root=$(CDPATH='' cd -- "$(dirname "$0")/.." && pwd)
target=${1:?Pass a new absolute working directory}
case "$target" in /*) ;; *) echo "Use an absolute path" >&2; exit 2;; esac
mkdir "$target"
seed=$(command -v blood)
"$seed" --version | grep -F "blood 0.0.19 "
git init -q "$target/compiler"
cd "$target/compiler"
git fetch -q --depth=1 https://github.com/anomalyco/blood.git "$(cat "$root/server/upstream")"
git checkout -q --detach FETCH_HEAD
git apply --index "$root/server/analyzer.patch"
mkdir "$target/server"
case $(uname -s) in
  Darwin) opt=3; lto=thin ;;
  Linux) opt=2; lto=off ;;
  *) echo "Use Linux x86-64 or Apple Silicon" >&2; exit 2 ;;
esac
"$seed" build --release --opt "$opt" --lto "$lto" blood.drive.main -o "$target/server/blood"
BLOOD_STD_STORE=0 "$target/server/blood" build --std-store "$target/server/std-store"
cp "$root/scripts/blood-analyzer" "$root/LICENSE" "$root/THIRD-PARTY-NOTICES.md" "$root/UNICODE-LICENSE.txt" "$target/server/"
BLOOD_SEED="$seed" BLOOD_LSP="$target/server/blood" python3 "$root/scripts/protocol.py"
python3 "$root/scripts/ownership.py" "$target/server/blood"
