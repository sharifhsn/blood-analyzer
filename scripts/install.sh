#!/bin/sh
set -eu
version=0.1.2
case "$(uname -s)-$(uname -m)" in
  Darwin-arm64) target=darwin-arm64; hash=ece561cba7e403962b794c18a97057dcc3b27828a582c0c42405b3f896956fab ;;
  Linux-x86_64) target=linux-x64; hash=14aeea40e2040a0741f7e5288efc8451e8e5171ca24565f316b732998870d4ac ;;
  *) echo "Supported platforms are Apple Silicon and Linux x86-64." >&2; exit 1 ;;
esac
prefix=${XDG_DATA_HOME:-"$HOME/.local/share"}/blood-analyzer
dest="$prefix/$version-$target"
bin="$HOME/.local/bin/blood-analyzer"
mkdir -p "$prefix" "$(dirname "$bin")"
if [ -e "$bin" ] || [ -L "$bin" ]; then
  case "$(readlink "$bin" || true)" in
    "$prefix"/*/blood-analyzer) ;;
    *) echo "An existing command occupies $bin. Leaving it unchanged." >&2; exit 1 ;;
  esac
fi
tmp=$(mktemp -d "$prefix/.install.XXXXXXXX")
trap 'rm -rf "$tmp"' EXIT
if [ ! -e "$dest" ]; then
  file="blood-analyzer-$target.tar.gz"
  url="https://github.com/sharifhsn/blood-analyzer/releases/download/v$version/$file"
  curl --proto '=https' --proto-redir '=https' -fsSL "$url" -o "$tmp/$file"
  (cd "$tmp"
   if command -v sha256sum >/dev/null; then
     printf '%s  %s\n' "$hash" "$file" | sha256sum -c -
   else
     printf '%s  %s\n' "$hash" "$file" | shasum -a 256 -c -
   fi)
  mkdir "$tmp/server"
  tar -xzf "$tmp/$file" -C "$tmp/server"
  "$tmp/server/blood-analyzer" --version
  mv "$tmp/server" "$dest"
fi
"$dest/blood-analyzer" --version
ln -sfn "$dest/blood-analyzer" "$bin"
echo "Installed $bin. Add $HOME/.local/bin to PATH if needed."
