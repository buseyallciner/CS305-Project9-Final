# M6 validation method

Use this procedure on the M5 candidate output before accepting counts for the official experiments. M6 was tested with synthetic rows only. There are no manual decisions for LLVM, .NET Runtime, or Tomcat in this milestone.

## Draw the review sample

From the project root, verify the existing M4 manifest and use the M5 counting command to prepare the candidate output when Eren is ready to collect it. Preserve the M5 `feature_occurrences.csv`, `feature_run.json`, and `files.txt` together.

```sh
cd ~/Desktop/CS305-Project9
python3 -B -m unittest discover -s analysis -p 'test_*.py' -v

# Run after M4 and M5 inputs are ready.
for repo in llvm runtime tomcat; do
  python3 -B design/corpus.py verify "$repo" || break
  python3 -B analysis/validate_features.py sample "$repo" --seed 305 --per-feature 20 || break
done
```

The proposed sample is up to 20 detected rows per repository and feature, with all rows included when a group has fewer than 20. The sampler assigns a unique ID from each original M5 CSV record number and ranks IDs by SHA-256 of the seed and ID. The lowest ranks are selected without replacement. The same seed, cap, and unmodified occurrence CSV reproduce the selection. Record numbers distinguish separate occurrences that happen to produce identical snippets and line numbers. A feature with zero detections has no precision estimate.

Each repository gets a folder under `data/validation/`. Keep `sample.csv` and `sample_run.json` unchanged. They record the selected evidence, seed, cap, snapshot, hashes, and population sizes. Sampling refuses to overwrite an existing review directory. If the detector or corpus changes, preserve the previous folder under a new name and draw from the new frame.

## Record manual decisions

Edit only `decision`, `reviewer`, and `notes` in the generated `review.csv`. `manual_validation_template.csv` shows its columns. Keep all rows and save as comma-delimited UTF-8 CSV, including quoted multiline snippets. Review the actual file under `repositories/<repo>/` at the recorded commit. Check enough surrounding code to identify the enclosing construct and resolve the target.

| Decision | Use when |
|---|---|
| `confirmed` | The source shows an occurrence that meets the M5 category and counting unit. |
| `rejected` | The row is a false positive, a misclassification, or an extra row for the same physical occurrence. |
| `uncertain` | The source context is insufficient or the answer depends on unresolved control flow, macro expansion, or language rules. |
| Blank | The row is waiting for review. |

Put your name or initials in `reviewer` and a short reason in `notes` for every entered decision. For repeated same-line rows, inspect the full line and reconcile the number of physical statements before rejecting any copies. If two reviewers disagree, keep the row uncertain until the group settles the interpretation. Preserve the initial reason in the notes when revising a decision.

### Inspect implicit fall-through candidates

1. Open the lines between `line` and `target_line`, then read enough surrounding code to identify the enclosing switch. Verify that the two labels belong to the same switch and that the source label starts a nonempty colon-style section.
2. Trace paths that start at the first label. Check both arms of conditions, nested loops and switches, labels and jumps, and `try/finally` where relevant. A nested `break` may exit only the inner construct.
3. Confirm when at least one feasible path reaches the next label implicitly. Reject a stacked label, a target in a different switch, an explicit transfer, or a section whose paths all exit before the next label. A fall-through comment may indicate intent but does not change the transfer into an explicit statement. Write down the path or terminating statement that supports the decision. Use uncertain if reachability or macro behavior cannot be established from the available evidence.

## Check precision

```sh
for repo in llvm runtime tomcat; do
  python3 -B analysis/validate_features.py precision "$repo" || break
done
```

For each repository and feature, `precision.csv` reports **confirmed / (confirmed + rejected)**, plus the population, sample size, pending and uncertain rows, and review status. A zero denominator produces a blank estimate. Results with pending or uncertain rows are provisional because the resolved subset can be easier to judge. `confirmed_occurrences.csv` contains only confirmed sample rows with their source evidence and reviewer notes. Original M5 detections, including unreviewed implicit candidates, remain intact. Confirming a sample does not promote the unsampled rows to confirmed occurrences.

## Errors to look for

| M5 feature | Potential false positives | Potential false negatives |
|---|---|---|
| `goto` | A keyword-shaped match exposed by unusual literal syntax, an inactive branch if the study excludes it, or an unresolved target in non-compilable text. | Macro-expanded jumps, line-spliced C++ keywords, or identifier spellings the lexer cannot recognize. GNU computed goto is outside the current counting unit. |
| `implicit_fallthrough_candidate` | Every path exits through an `if/else`, non-returning call, or `finally` that the heuristic cannot resolve. Empty braces can count as work. | Case labels in nested C++ blocks, switches assembled by macros, or an explicit annotation on one branch that suppresses a different implicit path. |
| `cpp_fallthrough_attribute` | Attribute-shaped text the lexer fails to mask, or a standard-looking attribute where it cannot govern a switch transition. | A macro or unusual lexical spelling that expands to the standard attribute. Vendor attributes are outside the current counting unit. |
| `goto_case` | Token sequence in malformed or misread source, or a case expression with no valid target in the enclosing switch. | Real syntax swallowed by a complex interpolated or raw string scan, or an escaped keyword spelling the scanner misses. |
| `goto_default` | Token sequence in malformed or misread source, or a switch with no default target. | Real syntax hidden by the same lexer boundaries or escaped spelling as for `goto_case`. |
| `labelled_break` | The label is missing or cannot be the enclosing target, or the statement is counted under a C# language version that does not support it. | Java Unicode escapes, uncommon identifier spelling, or a lexer boundary error that hides a real statement. |
| `labelled_continue` | The label names a construct that cannot be continued or the C# language version does not support labelled jumps. | Java Unicode escapes, uncommon identifier spelling, or a lexer boundary error that hides a real statement. |

Positive-hit sampling estimates precision and cannot estimate recall. For a separate false-negative spot check, preselect a few files from M4's manifest, including zero-hit files from `feature_files.csv`. Have a reviewer mark all in-scope occurrences in a manageable file or recorded line range before showing the M5 output. Compare their independent list to M5 by feature and source location and record any misses with evidence. Treat this as a diagnostic unless the group designs a representative recall sample.

## Group decisions before review

- Approve the proposed seed and cap before viewing the sample, along with reviewer assignments and who resolves disagreements.
- Agree whether inactive conditional-compilation branches and version-dependent syntax are eligible. Use one rule throughout review. The M5 counter scans source text and does not choose a build configuration.
- Agree what level of precision and unresolved review coverage is sufficient for each category, especially implicit fall-through. If a pattern needs revision, preserve the earlier files, regenerate the candidate frame, and draw a fresh review sample before accepting the revised counts.
- Decide whether a false-negative spot check is sufficient for the project or whether a separate recall study is required. Keep per-feature results separate because the sampling fractions differ.
