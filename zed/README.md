# Blood Analyzer for Zed

Install as a [development extension](https://zed.dev/docs/extensions/developing-extensions). Install Rust with rustup and add the `wasm32-wasip2` target. Open Zed's Extensions view, choose **Install Dev Extension**, and select the directory containing this file and `extension.toml`. Zed builds the adapter and fetches the pinned Blood grammar.

Open a trusted Blood package folder. The adapter uses `blood-analyzer` on PATH if available. Otherwise it asks Zed to download the matching GitHub release on Apple Silicon or x86-64 Linux. To verify the archive digest yourself, use the [standalone installer](https://github.com/sharifhsn/blood-analyzer#standalone) first.

Try completion after a dot, rename a local or hover a function that takes a mutable parameter. Turn off other Blood servers if you get duplicate results.

Independent extension by [Sharif](https://github.com/sharifhsn). The native language server extends [Blood](https://github.com/anomalyco/blood). Grammar and editor queries derive from [Anomaly's Tree-sitter grammar](https://github.com/anomalyco/tree-sitter-blood) and Blood. MIT licensed.
