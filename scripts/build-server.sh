#!/bin/sh
# Usage: scripts/build-server.sh /absolute/new/build/directory
set -eu
root=$(CDPATH='' cd -- "$(dirname "$0")/.." && pwd)
target=${1:?Pass a new absolute working directory}
case "$target" in /*) ;; *) echo "Use an absolute path" >&2; exit 2;; esac
seed=$("$root/scripts/server" seed)
version=$(python3 -c 'import sys,json; print(json.load(open(sys.argv[1]))["version"])' "$root/server/toolchain.json")
"$seed" --version | grep -F "blood $version "
mkdir -p "$(dirname "$target")"
mkdir "$target"
if [ "${2-}" = --reuse ]; then
  "$root/scripts/server" prepare
  cd "$root/local/blood"
else
  "$root/scripts/server" prepare --dir "$target/compiler"
  cd "$target/compiler"
fi
mkdir "$target/server"
case $(uname -s) in
  Darwin) opt=3; lto=thin ;;
  Linux) opt=2; lto=off ;;
  *) echo "Use Linux x86-64 or Apple Silicon" >&2; exit 2 ;;
esac
"$seed" build --release --opt "$opt" --lto "$lto" blood.drive.main -o "$target/server/blood"
"$target/server/blood" --version | grep -F "blood $version "
BLOOD_STD_STORE=0 "$target/server/blood" build --std-store "$target/server/std-store"
cp "$root/scripts/blood-analyzer" "$root/LICENSE" "$root/THIRD-PARTY-NOTICES.md" "$root/UNICODE-LICENSE.txt" "$target/server/"
BLOOD_SEED="$seed" BLOOD_LSP="$target/server/blood" python3 "$root/scripts/protocol.py"
python3 "$root/scripts/test-pinned.py" "$target/server/blood-analyzer"
python3 "$root/scripts/ownership.py" "$target/server/blood"
python3 "$root/scripts/test-hover.py" --server "$target/server/blood"
python3 "$root/scripts/test-completion.py" --server "$target/server/blood"
python3 "$root/scripts/test-fixes.py" --server "$target/server/blood"
python3 "$root/scripts/test-assistance.py" --server "$target/server/blood"
