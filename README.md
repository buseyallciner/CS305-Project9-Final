# CS305 Project 9 — Is goto still considered harmful?

**Work in progress.** Corpus runs, validation exports, quantitative analysis, and all 30 final purpose classifications are complete. The team reported that the [independent spot check](data/spotcheck/README.md) matched the preliminary totals. The original reviewer worksheets and the report are not included in this revision.

The project examines `goto`, switch fall-through, and labelled control flow. The repository experiment is scoped to LLVM (C++), .NET Runtime (C#), and Apache Tomcat (Java).

## Project structure

| Path | Contents |
|---|---|
| `probes/` | Control-flow probes and the M3 runner |
| `logs/` | Original probe output, commands, exit codes, and tool versions |
| `design/` | Feature comparison, corpus configuration, search rules, validation method, classification codebook, and blank CSV templates |
| `analysis/` | Feature counting, validation, and sampling scripts with synthetic fixtures |
| `repositories/` | Local upstream checkouts, excluded from Git |
| `data/` | Archived corpus outputs, validation records, and original classification and spot-check records |
| `classification-final/` | Final classifications and original reviewer agreement |
| `analysis/results/` | Analysis script, result tables, and charts |
| `report/` | Location for the team's academic write-up |

## Team responsibilities

| Member | Responsibility |
|---|---|
| Irmak | Experiment Design |
| Eren | Running Experiments |
| Buse | Analysis |
| Ömer | Write-up |

For analysis results and report preparation, start with [the handover](HANDOVER.md). For details, see the [corpus setup](design/repository_corpus_scope.md), [search patterns](design/feature_search_patterns.md), [validation method](design/validation_method.md), and [sampling and classification instructions](design/sampling_classification.md).

Run the synthetic fixture suite from the repository root with Python 3.9 or later.

```sh
python3 -B -m unittest discover -s analysis -p 'test_*.py' -v
```
