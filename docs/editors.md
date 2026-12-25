# Neovim, Helix and Zed

For Neovim and Helix, install the [standalone server](../README.md#standalone) first. Check that `blood-analyzer --version` works in your terminal. If it doesn't, add `~/.local/bin` to `PATH` or use the full path below.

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

| To | Press |
| --- | --- |
| Show a hover | `K` |
| Go to the type definition | `grt` |
| List implementations | `gri` |
| List references | `grr` |
| Rename | `grn` |
| Show quick fixes | `gra` |
| Expand or shrink the selection | `an` or `in` in visual mode |

`:lua vim.lsp.buf.format()` corrects the indentation of the file. `gq` does the same for the selected lines. To wrap a long comment, use `gw`. To apply every fix that has only one right answer, run `:lua vim.lsp.buf.code_action({ context = { only = { "source.fixAll" } }, apply = true })`.

`:lua vim.lsp.buf.incoming_calls()` lists the callers of the function under the cursor. `outgoing_calls()` lists the functions it calls.

### Run tests

This needs [Blood](https://github.com/anomalyco/blood) itself, with `blood` on your `PATH`. Add to `init.lua`:

```lua
vim.api.nvim_create_autocmd("FileType", {
  pattern = "blood",
  callback = function()
    vim.bo.makeprg = "blood test %:S"
    vim.bo.errorformat = table.concat({
      "refused %.%#: [check] rejected %m (%.%#) at %f:%l:%c %.%#",
      "%.%#blood trap: %.%# at %f:%l: %m",
      "%E%.%#blood failure: %m in %.%# (%f:%l)",
      "%Z%m",
      "%-G%.%#",
    }, ",")
  end,
})
```

Start Neovim in the project's folder. `:make` runs the tests in the open file and jumps to the first failure. `:copen` lists them all.

`:!blood test <cword>` runs only the tests that reach the function under the cursor.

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

| To | Press |
| --- | --- |
| Show a hover | `Space` `k` |
| Go to the definition | `g` `d` |
| Go to the type definition | `g` `y` |
| List implementations | `g` `i` |
| List references | `g` `r` |
| Rename | `Space` `r` |
| Show quick fixes | `Space` `a` |

`:format` corrects the indentation of the file, and `=` that of the selected lines.

When the same mistake appears more than once, the quick fixes include one ending in **everywhere in this file**.

`:sh blood test %{buffer_name}` runs the tests in the open file and shows the result. This needs [Blood](https://github.com/anomalyco/blood) itself, with `blood` on your `PATH`.

Select a function's name with `m` `i` `w`, and `:sh blood test %{selection}` runs only the tests that reach it.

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

## Zed

Tested with 1.33.0. [Install the extension](../README.md#zed), then open a Blood project.

The extension runs `blood-analyzer` if your login shell finds it on `PATH`. If not, it downloads the server that matches the extension's own version, so update the extension to get a newer server.

| To | Press on Linux | Press on a Mac |
| --- | --- | --- |
| Show a hover | `Ctrl+K` `Ctrl+I` | `Cmd+K` `Cmd+I` |
| Go to the definition | `F12` | `F12` |
| Go to the type definition | `Ctrl+F12` | `Cmd+F12` |
| List implementations | `Shift+F12` | `Shift+F12` |
| List references | `Alt+Shift+F12` | `Alt+Shift+F12` |
| Rename | `F2` | `F2` |
| Show quick fixes | `Ctrl+.` | `Cmd+.` |

To apply every fix that has only one right answer when you save, add to `settings.json`:

```json
"languages": {
  "Blood": {
    "formatter": { "code_action": "source.fixAll.blood" },
    "format_on_save": "on"
  }
}
```

Click the arrow beside a `test` to run it. To run only the tests that reach the function you are in, run `task: spawn` from the command palette (`Alt+Shift+T` on Linux) and choose **run the tests that reach** with your function's name. Zed lists your last run first. This needs [Blood](https://github.com/anomalyco/blood) itself, with `blood` on your `PATH`. A test whose title contains `$` or a backslash has no arrow.
