# False-negative spot check

The selection used seed 9305 and covered six files (850 physical lines), one with detections and one without detections from each repository.

## Reported outcome

On 22 December 2026, Eren Kaman confirmed that Omer Faruk Akmercan completed an independent review. The [reported totals](summary-final.csv) match the preliminary diagnostic.

| Review | True positives | False positives | Observed misses |
|---|---:|---:|---:|
| Preliminary diagnostic | 2 | 2 | 0 |
| Independent review reported by Eren | 2 | 2 | 0 |

## Evidence and limits

The preliminary diagnostic identified two explicit C# jumps and rejected two inferred fall-through candidates. The original reviewer worksheets have not been supplied, so only the totals can be compared. Keep the draft records and detector output unchanged. Archive the reviewer's original file statuses and occurrences separately when available, then compare the individual decisions.

The positive Tomcat file also appears in M6. Keep this diagnostic separate from the precision tables. Six files cannot establish corpus-wide recall.
