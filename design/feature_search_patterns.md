# M5 feature counting

The counter uses Python 3.9+ and its standard library. It reads the existing M4 manifest and verifies it against `design/corpus.py` before scanning. It scans every listed file once and never searches other checkout files. Path selection and cloc settings stay in M4.

## What counts as one occurrence

| Feature ID | Languages | Counting rule |
|---|---|---|
| `goto` | C++, C# | One `goto identifier;` statement. C# `goto case` and `goto default` have their own IDs. |
| `implicit_fallthrough_candidate` | C++, Java | One inferred transition from a nonempty colon-style switch section to the next label in the same switch body. See the heuristic below. |
| `cpp_fallthrough_attribute` | C++ | One null statement with the unqualified standard `fallthrough` attribute, including when it appears in a comma-separated attribute list. |
| `goto_case` | C# | One `goto case expression;` statement. |
| `goto_default` | C# | One `goto default;` statement. |
| `labelled_break` | Java, C# syntax | One `break identifier;` statement. Plain `break;` is excluded. |
| `labelled_continue` | Java, C# syntax | One `continue identifier;` statement. Plain `continue;` is excluded. |

C# labelled jumps are recognized as source syntax for C# 15 and later. The C# 14 M3 results still apply to that language version. Java reserves `goto`, C++ has no labelled break or continue, and C# forbids implicit fall-through from a nonempty switch section. In the CSV, zeros in inapplicable columns represent no eligible search. [C# jump statements](https://learn.microsoft.com/en-us/dotnet/csharp/language-reference/statements/jump-statements) · [C# switch termination](https://learn.microsoft.com/en-us/dotnet/csharp/language-reference/compiler-messages/jump-statement-errors) · [Java SE 17 statements](https://docs.oracle.com/javase/specs/jls/se17/html/jls-14.html)

The lexer treats comments and string or character literals as opaque, including common C++ raw strings, C# verbatim, interpolated and raw strings, and Java text blocks. It matches whole tokens and accepts whitespace or comments between them. It skips C++ and C# preprocessor directive lines. Each C# goto statement has a single category. An explicit C++ attribute excludes the implicit candidate from its enclosing section. A jump used conditionally and a possible implicit transition on another path are distinct occurrences with different source anchors.

## Implicit fall-through heuristic

1. Find a braced `switch (...) { ... }` and its immediate `case` and `default` labels. Inspect nested switches independently. Skip Java arrow-rule switches.
2. Check each colon-style section with a following label. Consecutive labels and sections containing only bare semicolons count as shared labels. There is no transition after the final label.
3. Skip sections that contain a recognized standard C++ fall-through attribute owned by that switch. Skip sections with an obvious unconditional terminator at statement level, including a jump inside an unconditional standalone block. A conditional jump alone leaves a candidate because another path can reach the next label.
4. Record one row per remaining candidate. The source excerpt is the starting label through its colon. The target excerpt is the next label through its colon. These two locations bracket the body for manual review.

## Run commands for Eren

Run the fixture suite from `~/Desktop/CS305-Project9`:

```sh
python3 -B -m unittest discover -s analysis -p 'test_count_features.py' -v
```

For the official run after the M4 checkouts and manifests are ready, run cloc and feature counting against the same saved manifests:

```sh
for repo in llvm runtime tomcat; do
  python3 design/corpus.py loc "$repo" || break
  python3 -B analysis/count_features.py "$repo" || break
done
```

Use the M4 setup and manifest commands to prepare a missing checkout or manifest. Preserve each `files.txt` with the resulting data. If the counter reports an invalid manifest, a changed checkout, or a source decoding error, resolve it before accepting any outputs. A failed scan can leave the last successful output on disk.

## Outputs for Buse

Each run writes to `data/corpus/<repo>/` alongside M4's `files.txt` and cloc output.

| File | Contents |
|---|---|
| `feature_occurrences.csv` | Repository, language, repository-relative path, feature ID, one-based physical start and end lines, and original matched source. Implicit candidates also include the next label and its start line. |
| `feature_files.csv` | One row per manifest path, including files with zero hits, with one integer column per feature. |
| `feature_run.json` | Snapshot commit, SHA-256 of the manifest and counter, Python version, file coverage total, and totals by feature. |

The CSVs use UTF-8 with a BOM for Excel. Source fields can span multiple lines and use standard CSV quoting. In Python, open the CSV with `encoding="utf-8-sig"` and `newline=""`. Join the per-file CSV to cloc by repository and path after removing cloc's optional `./` prefix. Confirm both path sets agree, including zero-hit files.

## Limits to keep with the data

- This is a source-level scan. It checks token shapes without resolving labels, validating compilation, or evaluating reachability. Names in conditional compilation branches are scanned even when those branches are inactive. Macro expansions, C++ line-spliced keywords and Java Unicode escapes that change lexical structure are outside the lexer.
- Implicit rows are candidates. Branches that all exit, infinite loops, `try/finally`, non-returning calls, and jumps to ordinary labels can make the heuristic overcount or undercount. Case labels inside nested blocks in C++ and switches whose source shape depends on macros can be missed. Empty braces can be flagged as a section, even if they do no meaningful work.
- The standard C++ attribute is the explicit category. GNU computed gotos and vendor or macro fall-through annotations are outside it. An unrecognized annotation can leave an implicit candidate. An explicit standard annotation on one branch suppresses the whole section's implicit candidate, even if another branch can fall through without it.
- Interpolation contents are masked with the literal. Complex C# raw/interpolated delimiters and format text can exceed the lightweight lexer. A non-UTF-8 source fails the run rather than being dropped. Source-level differences between projects and language versions still apply.

Review representative candidate rows and ambiguous sections before treating the implicit candidate total as a measure of true fall-through. The M5 checks used only synthetic fixtures.
