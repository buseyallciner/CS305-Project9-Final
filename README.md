# CS305 Project 9 — Is goto still considered harmful?

**Work in progress.** M1–M8 technical preparation is complete. Corpus runs and validation exports are complete. Classification reconciliation and independent spot-check review are pending.

The project examines `goto`, switch fall-through, and labelled control flow. The repository experiment is scoped to LLVM (C++), .NET Runtime (C#), and Apache Tomcat (Java).

## Project structure

| Path | Contents |
|---|---|
| `probes/` | Control-flow probes and the M3 runner |
| `logs/` | Original probe output, commands, exit codes, and tool versions |
| `design/` | Feature comparison, corpus configuration, search rules, validation method, classification codebook, and blank CSV templates |
| `analysis/` | Feature counting, validation, and sampling scripts with synthetic fixtures |
| `repositories/` | Local upstream checkouts, excluded from Git |
| `data/` | Location for experiment outputs once the team runs the official workflow |
| `report/` | Location for the team's academic write-up |

## Team responsibilities

| Member | Responsibility |
|---|---|
| Irmak | Experiment Design |
| Eren | Running Experiments |
| Buse | Analysis |
| Ömer | Write-up |

Eren should start with [the handover](HANDOVER.md). For details, see the [corpus setup](design/repository_corpus_scope.md), [search patterns](design/feature_search_patterns.md), [validation method](design/validation_method.md), and [sampling and classification instructions](design/sampling_classification.md).

Run the synthetic fixture suite from the repository root with Python 3.9 or later.

```sh
python3 -B -m unittest discover -s analysis -p 'test_*.py' -v
```
