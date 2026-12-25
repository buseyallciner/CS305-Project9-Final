# CS305 Project 9 handover

## Source repository and validation records

This repository imports the tracked files from [CS305-Project9 main at `5711830`](https://github.com/buseyallciner/CS305-Project9/tree/57118300bdc2d58eadda8b0e081eada339322661). The analysis reads the three local `data/validation/<repo>/review.csv` files. They match the [published reviews at `74db00a`](https://github.com/buseyallciner/CS305-Project9/tree/74db00a7d8bd2611cb59a2731e84ade48983eaba/data/validation) byte for byte. The commit identifies the evidence source, and analysis runs from the copied files with the new repository history.

## M17 analysis handover for Ömer

The corpus measurements, detection validation, quantitative analysis, and purpose classification are complete for the three pinned snapshots. The team confirmed that the independent spot check matched the preliminary totals. The original reviewer worksheets have not been archived.

| File | Use in report preparation |
|---|---|
| [M15 interpretation notes](analysis/interpretation/M15-interpretation-notes.txt) | Repository findings, feature differences, purpose categories, and references to the original Dijkstra and Knuth readings |
| [M16 limitations and evidence guide](analysis/interpretation/M16-limitations-and-handover.txt) | Scope, sampling, detector limitations, DEBUG eligibility, and spot-check evidence |
| [Repository comparison](analysis/results/repository_comparison.csv) and [feature frequencies](analysis/results/feature_frequencies.csv) | Pinned commits, code LOC, raw counts, and detections per 1,000 code LOC |
| [Detection precision](analysis/results/detection_precision.csv) and [validation record comparison](analysis/results/validation_record_comparison.csv) | Published reviewer decisions, per-feature denominators, and provenance of the earlier handoff draft |
| [Final classification](classification-final/classification-final.csv), [category percentages](analysis/results/classification_percentages.csv), and [original reviewer agreement](classification-final/original-reviewer-agreement.csv) | The 30 approved classifications, category results, and original 21/30 agreement |
| [Frequency chart](analysis/results/feature_frequencies.png), [precision chart](analysis/results/detection_precision.png), and [purpose chart](analysis/results/classification_distribution.png) | Figures with English labels |
| [Analysis script](analysis/results/analyze_results.py) | Regenerate four result tables and the three charts. The record-comparison table documents the comparison with the earlier external handoff. |

- Experimental and validation baseline is commit `74db00a7d8bd2611cb59a2731e84ade48983eaba`. It records Eren Kaman's review and approval of the prior validation draft. All 143 sampled detections have decisions, with 118 confirmed and 25 rejected. The original experiment and reviewer records remain in [data/](data/).
- All 30 purpose classifications are complete. The 21 agreed records retain their original resolutions. Buse approved the nine proposals and is recorded as their adjudicator. The [proposal](CS305-proposed-adjudication-for-Buse.csv) documents the reasoning supplied for review.
- On 22 December 2026, Eren Kaman reported that Omer Faruk Akmercan independently found two true positives, two false positives and no observed misses across six files (850 physical lines). These totals agree with the preliminary diagnostic. File-level agreement remains unverified. See the [reported totals](data/spotcheck/summary-final.csv) and [scope](data/spotcheck/README.md).
- The three snapshots cover selected source trees in different domains. Equal classification quotas give each repository ten examples. The detector uses source-level heuristics, and LLVM's implicit fall-through sample yielded 0/20 confirmed. DEBUG-only source is eligible under the group decision and does not establish runtime execution. Frequency and purpose categories do not measure readability, writability, reliability, or whether a transfer benefits the code.

To regenerate the derived tables and charts from the project root, use Python 3.9 or later in an environment with Matplotlib installed. The archived charts were created with Matplotlib 3.9.4; other versions can change PNG rendering and metadata while preserving the numerical results.

```sh
python3 analysis/results/analyze_results.py
python3 -B -m unittest discover -s analysis -p 'test_*.py' -v
```

## Experiment reproduction

The following sections describe the original experiment workflow. To reproduce inputs or reviews, direct outputs to a separate checkout or scratch directory.

## 1. Install and clone

The corpus workflow needs Git, Python 3.9+, Perl, and **cloc 2.12**, with no Python packages to install. The clone command below targets this final repository. If access is restricted, request access from Buse and sign in with GitHub CLI.

```sh
# macOS with Homebrew
brew install gh git python perl

# Ubuntu, including Ubuntu on Windows via WSL
sudo apt-get update
sudo apt-get install -y gh git python3 perl curl ca-certificates
```

For Windows, use Ubuntu on WSL and keep the checkout in the Linux home directory. From an administrator PowerShell session, install it with `wsl --install -d Ubuntu` if needed. macOS is the audited platform. Linux and WSL are the intended alternative shell environments. Native Windows and Linux were not tested in M8. [WSL installation](https://learn.microsoft.com/en-us/windows/wsl/install)

```sh
mkdir -p "$HOME/.local/bin"
curl -fLsS https://raw.githubusercontent.com/AlDanial/cloc/v2.12/cloc -o "$HOME/.local/bin/cloc"
chmod +x "$HOME/.local/bin/cloc"
export PATH="$HOME/.local/bin:$PATH"
git --version
python3 --version
cloc --version                  # must print 2.12
gh auth login --hostname github.com --git-protocol https
gh repo clone buseyallciner/CS305-Project9-Final
cd CS305-Project9-Final
python3 -B -m unittest discover -s analysis -p 'test_*.py' -v
```

[cloc 2.12 upstream release](https://github.com/AlDanial/cloc/releases/tag/v2.12)

### Optional M3 recheck

The original seven files in `logs/` are preserved. To recheck the probes without overwriting them, use `g++` in C++17 mode, a JDK 17 compiler and runtime, Node.js, the .NET 11 SDK with its 11.0.0 runtime and reference pack, and Python **3.9.6** on PATH as `python3`. Roslyn is forced to C# 14. Use the exact builds in [the tool log](logs/tool_versions.log) to reproduce historical diagnostics. The .NET 11 pack and Python pin apply only to the probe runner. Original logs contain historical machine and temporary paths. The runner finds tools on PATH and derives the SDK directory from `dotnet --list-sdks`.

```sh
probe_logs=$(mktemp -d)
python3 -B probes/run_m3.py --log-dir "$probe_logs"
```

M8 reproduced 25 probe outcomes on macOS. Fourteen probes ran successfully and eleven failed as expected. The expected failures were C++ labelled break and continue, Java and JavaScript `goto`, C# nonempty implicit fall-through and both labelled jumps, and Python `goto`, `match` and both labelled jumps. The original early C# SDK failure is logged separately. It was a setup failure rather than a language result.

## 2. Run the approved corpus workflow

Run from the project root, after approval. The configuration pins the upstream tags and commits. Shallow upstream checkouts go under `repositories/`, which Git ignores. The manifest is generated once for each snapshot. cloc checks its reported paths against it, and M5 verifies and reads that same manifest.

```sh
(
  set -e
  for repo in llvm runtime tomcat; do
    python3 -B design/corpus.py setup "$repo"
    python3 -B design/corpus.py manifest "$repo"
    python3 -B design/corpus.py loc "$repo"
    python3 -B analysis/count_features.py "$repo"
  done
)
```

Keep `data/corpus/<repo>/files.txt` and the cloc and M5 files together. Treat M5 output as detections awaiting review. [Scope and exclusions](design/repository_corpus_scope.md) · [Search patterns](design/feature_search_patterns.md)

## 3. Validate, sample, and classify

```sh
(
  set -e
  for repo in llvm runtime tomcat; do
    python3 -B design/corpus.py verify "$repo"
    python3 -B analysis/validate_features.py sample "$repo" --seed 305 --per-feature 20
  done
)
```

Review `data/validation/<repo>/review.csv` at the pinned checkout, editing only decision, reviewer, and notes. Use `confirmed`, `rejected`, or `uncertain`. For fall-through, read both labels and trace whether any feasible path reaches the next label without an explicit transfer. Leave unfinished rows blank. Keep the sample and its recorded hashes. Precision covers detected hits only. Inspect independently selected source, including zero-hit files, to spot possible misses. [Validation method](design/validation_method.md)

After reviewing, regenerate the precision and confirmed-only exports, then draw the final classification sample.

```sh
(
  set -e
  for repo in llvm runtime tomcat; do
    python3 -B analysis/validate_features.py precision "$repo"
  done
  python3 -B analysis/sample_classification.py --seed 7305
)
```

The proposed draw requires ten eligible, distinct confirmations per repository. If any pool is short, preserve the earlier review and seek approval to extend it before redrawing. Two reviewers work independently and reconcile decisions by `classification_id`. Use **Error handling and cleanup**, **Breaking out of nested loops**, **State machines**, or **Other**. Leave unresolved final categories blank. [Codebook and adjudication](design/sampling_classification.md)

## 4. Deliver to Buse

| Location | Keep |
|---|---|
| `data/corpus/<repo>/` | `files.txt`, `cloc-by-file.json`, cloc command and diagnostics, `feature_occurrences.csv`, `feature_files.csv`, `feature_run.json` |
| `data/validation/<repo>/` | `sample.csv`, `sample_run.json`, `review.csv`, `precision.csv`, `confirmed_occurrences.csv` |
| `data/classification/` | Frozen `sample.csv`, `sample_run.json`, and the completed `classification.csv` with both reviewers and final decisions |

Buse should join file-level results on repository and path, removing an optional `./` prefix from cloc paths, and join review evidence by the saved IDs. Keep unresolved and unsampled rows distinguishable from confirmed rows. Record the project commit and tool versions alongside the run.

Before starting, approve the snapshot and file filters, the cloc denominator, the review seed and cap, eligibility and precision criteria, and the M7 allocation and seed. Agree on the shortfall procedure, the codebook priorities, reviewer assignments, and adjudication. The lightweight detector cannot establish complete control flow or macro expansion. The M7 sample describes the confirmed pool and can omit rare features.
