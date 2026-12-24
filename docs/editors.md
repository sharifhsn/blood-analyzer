# Neovim and Helix

Install the [standalone server](../README.md#standalone) first. Check that `blood-analyzer --version` works in your terminal. If it doesn't, add `~/.local/bin` to `PATH` or use the full path below.

## Neovim

Tested with 0.13.0. Add to `init.lua`:

```lua
vim.filetype.add({ extension = { blood = "blood" } })
vim.lsp.config("blood_analyzer", {
  cmd = { "blood-analyzer" },
  filetypes = { "blood" },
  root_markers = { "workspace.blood", "package.blood" },
})
vim.lsp.enable("blood_analyzer")
```

`:checkhealth vim.lsp` shows whether the server is attached. Inlay hints are off by default. Turn them on with `vim.lsp.inlay_hint.enable(true)`.

## Helix

Tested with 25.07.1. Add to `~/.config/helix/languages.toml`:

```toml
[language-server.blood-analyzer]
command = "blood-analyzer"

[[language]]
name = "blood"
scope = "source.blood"
file-types = ["blood"]
roots = ["workspace.blood", "package.blood"]
comment-token = "//"
indent = { tab-width = 4, unit = "    " }
language-servers = ["blood-analyzer"]
```

`hx --health blood` shows whether Helix can find the server.

### Syntax highlighting

You need `git` and a C compiler. Add this line at the top of `languages.toml`, so Helix fetches and builds only this grammar:

```toml
use-grammars = { only = ["blood"] }
```

Add the grammar at the end:

```toml
[[grammar]]
name = "blood"
source = { git = "https://github.com/anomalyco/tree-sitter-blood", rev = "53868306130cb4039580b2d12bf9d57684f93ab8" }
```

Then build it and download the highlighting rules:

```sh
hx --grammar fetch
hx --grammar build
mkdir -p ~/.config/helix/runtime/queries/blood
curl -fsSL -o ~/.config/helix/runtime/queries/blood/highlights.scm https://raw.githubusercontent.com/sharifhsn/blood-analyzer/v0.1.2/zed/languages/blood/highlights.scm
```
