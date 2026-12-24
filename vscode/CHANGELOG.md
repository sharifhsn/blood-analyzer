# Changelog

## Unreleased

- Hover describes struct fields, enum variants, trait and `impl` methods, error types, and standard library and built-in types.
- Go to Definition works on fields, variants and methods, and on a declaration's own name.
- Completion follows chains such as `panel.size.` and calls such as `inbox.first().`, and includes methods from `impl` blocks.
- Completion after `fail .` offers the variants of the function's error types.
- Completion shows the written type and docs of fields and variants.

## 0.1.2

Updated the native server and standard library to Blood 0.0.21.

## 0.1.1

Updated the native server and standard library to Blood 0.0.20.

## 0.1.0

Initial release with automatic server installation, completion, references, rename, signature help, inlay hints, live diagnostics, quick fixes and ownership information on hover.
