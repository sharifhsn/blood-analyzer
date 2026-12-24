# Blood Analyzer for VS Code

Open a folder with a `package.blood` or `workspace.blood`, then open a Blood file. On Apple Silicon and x86-64 Linux, the extension downloads a matching native compiler and standard library from the [GitHub release](https://github.com/sharifhsn/blood-analyzer/releases/tag/v0.1.3). It checks the archive's SHA-256 digest before unpacking it in VS Code's extension storage. Your terminal installation stays in place.

Try **Find All References** on a function, type a dot after a value, or hover a function name. For example, hover `record` here and look for `inbox.reads` under **May change**.

```blood
namespace demo

pub struct Inbox { pub messages: Vec<str>, pub reads: u64 }

pub fn record(mut inbox: Inbox) {
    inbox.reads += 1
}
```

The compiler can show what a function reads, what it might change and which inputs a returned view can borrow. Hovers show declared effects and preconditions where available. Missing summaries mean the data is unavailable. Deep projections may contain numbered fields such as `#0`.

**Blood Analyzer: Inspect Function** opens hover at the cursor. **Show Server Status** lists active projects and executable paths. **Restart Server** reloads the current projects. Enable `bloodAnalyzer.functionHints` to show what a function may change beside its declaration, and what its result may borrow when the signature does not say. VS Code’s inlay hint settings control overall visibility.

Use a trusted local folder and disable other Blood language servers to avoid duplicate suggestions. For an offline setup, set `bloodAnalyzer.serverPath` in user settings to the absolute path of a compatible **blood** executable supporting `blood lsp`. Features depend on that build. The bundled release is based on Blood 0.0.22. macOS downloads are not notarized.

Published by [Sharif](https://github.com/sharifhsn). Independent MIT-licensed work based on [Anomaly's Blood compiler](https://github.com/anomalyco/blood). [Source, tests and issue tracker](https://github.com/sharifhsn/blood-analyzer).
