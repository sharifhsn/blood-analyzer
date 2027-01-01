# Changelog

## 0.6.0

Updated the native server and standard library to Blood 0.0.30.

- Changing several files at once, as a rename does, runs one check instead of one per file. The false errors that appeared between those checks are gone. Thanks to @DavidT58.
- Shortened VS Code hints keep emoji whole. Thanks to @albatrossflyon-coder, who also added tests for read-only hovers and long ownership lists.
- Hover and Go to Definition work on variables inside strings, such as `"hi $name"`.
- Completion offers the operations of standard library services such as `std.sys.Stdio` before you write `needs`, and suggests variables in scope after a trailing space.
- Loop variables over a range show their type in completion.
- Completion follows the new `impl` rules in Blood 0.0.29. It no longer suggests `impl` after `pub`, or `pub` and `priv` inside an `impl` or `layer`.

## 0.5.0

- Completion ranks visible names by spelling, expected type and scope. It offers missing fields and match arms, understands initials, and inserts call arguments with `mut` and `move`.
- Type `$todo` in an expression to see its expected type and matching locals. Quick fixes check each replacement with the compiler.
- Inspect nested ownership paths on calls. Follow links from diagnostics to the earlier move or the declaration involved.
- Find fields and variant payloads in the outline and workspace search. Rename resolved struct fields across files, including shorthand initializers.
- Add an inferred type, complete required fields, handle or propagate errors, and apply checked collection and arena fixes.
- In VS Code, jump into read-only standard library source and follow changes to other files on disk. Turn on call hints and reference counts in settings.

## 0.4.2

Updated the native server and standard library to Blood 0.0.28.

## 0.4.1

Updated the native server and standard library to Blood 0.0.26.

## 0.4.0

Updated the native server and standard library to Blood 0.0.25.

- Completion offers the keywords that fit where you are typing, such as `pub` at the top of a file, `return` in a body and `needs` after a parameter list.
- Hover on a keyword explains it. Hover on `Self` shows the type it stands for.
- A declaration's hover shows on its name. Its keywords, spaces and comment no longer show it.
- The `blood-analyzer` command accepts `--stdio`, which some editors add to every server they start.

The keyword help and narrower hovers are adapted from [Natalie Perret's](https://github.com/natalie-o-perret) work: [keyword help](https://github.com/natalie-o-perret/blood/commit/10bc01fb88ce45a8328b314e95143b247d945d65) and [hover ranges](https://github.com/natalie-o-perret/blood/commit/3a717c31ed95400fbc0e40eab1d4b55ed24fec13).

## 0.3.1

Updated the native server and standard library to Blood 0.0.23.

## 0.3.0

- Run tests from the button beside each `test`, or from the Testing view. A failure shows on the line where it happened.
- Run Tests That Reach This Function, in the editor's right-click menu, runs only the tests that call a function, directly or through others.
- Format Document and Format Selection correct indentation and remove trailing spaces. They keep your line breaks, and leave a file alone while a bracket is missing.
- Fix a mistake everywhere in a file at once, such as every old `let mut` or every missing `mut` at a call. The Fix All command applies every fix that has only one right answer, and `"editor.codeActionsOnSave": { "source.fixAll.blood": "explicit" }` does it when you save.
- Parameter names are left out of calls that already say them, such as `set_width(80)`.

## 0.2.0

- Hover describes struct fields, enum variants, trait and `impl` methods, error types, and standard library and built-in types.
- Go to Definition works on fields, variants and methods, and on a declaration's own name.
- Go to Type Definition leads from a value, field or call to its type. Go to Implementations lists the `impl` blocks of a trait, a trait method or a type.
- Show Call Hierarchy lists the callers of a function and the functions it calls.
- Quick fixes add a missing error to a function's `fails`, or a missing service to its `needs`. Others write the missing arms of a `match`, add a missing struct field, correct `mut` and `move` on an argument or a parameter, copy a value that is used after it was given away, or correct a misspelled name.
- Hovers and Go to Definition work in a file that already has an error when you open it.
- Expand Selection grows from a name to its chain, call, argument, statement and block.
- Completion follows chains such as `panel.size.` and calls such as `inbox.first().`, and includes methods from `impl` blocks.
- Completion after `fail .` offers the variants of the function's error types.
- Completion shows the written type and docs of fields and variants.
- Signature help works while you type a call on a chained field or a call result, and for `impl` methods.
- Hover on `?` lists the errors the call can fail with.
- Function hints show what a function may change, and no longer repeat the `needs`, `fails`, `requires` and `from` clauses beside them.
- Edits refresh faster, including new functions in a project that `blood check` has already checked.

## 0.1.3

Updated the native server and standard library to Blood 0.0.22.

## 0.1.2

Updated the native server and standard library to Blood 0.0.21.

## 0.1.1

Updated the native server and standard library to Blood 0.0.20.

## 0.1.0

Initial release with automatic server installation, completion, references, rename, signature help, inlay hints, live diagnostics, quick fixes and ownership information on hover.
