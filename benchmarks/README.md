# Blood language server comparison

One synthetic run per server and package size on a shared Linux x86-64 host, December 23, 2026. These measurements describe the responses to this script. They do not measure typing performance in an editor. The machine was also running other builds. File caches, startup order and host load can affect these numbers.

## Round trips in milliseconds

| Server | Package | First hover | Warm hover | Edit then hover |
| --- | --- | ---: | ---: | ---: |
| [Blood Analyzer 0.1.0](analyzer.json) | small | 191.547 | 0.057 | 78.346 |
| [Blood Analyzer 0.1.0](analyzer.json) | large | 305.972 | 0.065 | 223.977 |
| [Blood 0.0.19](upstream.json) | small | 163.255 | 0.064 | 53.256 |
| [Blood 0.0.19](upstream.json) | large | 212.454 | 0.061 | 150.009 |
| [LegacyCodeHQ 0.0.2](legacy.json) | small | 8.407 | 0.048 | 0.103 |
| [LegacyCodeHQ 0.0.2](legacy.json) | large | 30.641 | 2.970 | 3.062 |

First hover includes process startup, initialization and opening the document. Other columns are medians of 12 requests. The script alternates warm queries and replacing the whole file with a changed trailing comment followed immediately by a hover on an unchanged call. This measures the response containing the function name. A server may answer before its background diagnostics finish. Each JSON file includes the executable digest and individual samples.

The small package has three source files and a manifest. The large one adds 34 unopened files with 3,400 functions across 10,234 additional lines. Only one document is opened.

## What the servers returned

Both package sizes gave the same outcomes.

| Check | Analyzer | Blood 0.0.19 | LegacyCodeHQ 0.0.2 |
| --- | --- | --- | --- |
| References to demo.greet, declaration excluded | Both expected calls | Unadvertised | Both calls plus other.greet’s caller |
| Complete an unfinished point. with width and size | Both | Unadvertised | Empty list |
| Hover greet in a separate function while point. is unfinished | Returned | Returned | Returned |

LegacyCodeHQ responded fastest to the comment edits. Blood Analyzer spent more time on them than stock Blood and answered both extra queries correctly here. These fixtures cover a narrow set of properties. An unadvertised request is skipped. Results apply to the specific versions tested.

## Reproduce

The comparison uses [LegacyCodeHQ’s language server](https://github.com/LegacyCodeHQ/tree-sitter-blood/tree/main/blood-language-server) and [Anomaly’s compiler](https://github.com/anomalyco/blood). Use the matching standard library next to each Blood compiler. Run from the repository root with Python 3 on Linux.

```sh
python3 scripts/benchmark.py /path/to/analyzer/blood
python3 scripts/benchmark.py /path/to/stock/blood
python3 scripts/benchmark.py /path/to/blood-language-server --legacy
```

[Benchmark script](../scripts/benchmark.py) · [Protocol checks](../scripts/protocol.py) · [Ownership and contract checks](../scripts/ownership.py)
