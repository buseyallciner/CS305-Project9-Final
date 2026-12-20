# M7 sampling and classification

## Sample design

The proposed four-person sample is 30 confirmed occurrences, with 10 each from LLVM, .NET Runtime, and Apache Tomcat. Equal repository quotas give each project the same space in the qualitative review. Within each repository, draw without replacement across all eligible features. There are no feature quotas. The recorded eligible and selected counts by feature show the resulting mix. Rare features can be absent, and repository quotas and M6's per-feature review cap mean this sample cannot estimate corpus-wide category prevalence.

Use seed **7305**, agreed before viewing the draw. Rank each eligible row by SHA-256 of the seed, pinned commit, and M6 sample ID. Select the ten lowest hashes per repository. Identical inputs and seed reproduce the draw. Do not redraw to obtain a preferred feature mix.

The script checks the M6 provenance against the M4 commit and manifest hash and the M5 occurrence CSV hash. It reruns M6 decision checks on a temporary copy and requires the saved confirmed export to agree. Only rows marked confirmed with a reviewer and evidence notes qualify. Rows sharing the same path, line span, source, and target evidence collapse to one within a repository and commit. Conflicting feature labels or an unresolved or rejected review at the same anchor exclude that anchor. M5 does not record columns, so two genuinely distinct statements with indistinguishable same-line evidence may collapse. Identical code at distinct locations counts as distinct uses.

If any repository has fewer than ten eligible rows, the script reports the shortfall and creates no sample. The group should agree on a reproducible extension of the M6 review, such as increasing the cap with the same M6 seed on the same frozen frame, transferring existing decisions by M6 sample ID, and reviewing additional rows. Preserve the earlier review. Run the M7 draw only after the pool is frozen. No repository can fill another repository's quota without an approved change to the design.

## Commands for Eren

From the project root, run the fixtures at any time:

```sh
cd ~/Desktop/CS305-Project9
python3 -B -m unittest discover -s analysis -p 'test_*.py' -v
```

Once the group approves the plan and manual M6 review is ready, verify all three checkouts, refresh the confirmed exports, and draw the sample:

```sh
(
  set -e
  for repo in llvm runtime tomcat; do
    python3 -B design/corpus.py verify "$repo"
    python3 -B analysis/validate_features.py precision "$repo"
  done
  python3 -B analysis/sample_classification.py --seed 7305
)
```

Keep the three files under `data/classification/` together. `sample.csv` is the frozen evidence. `sample_run.json` records the seed, commits, input and sample hashes, eligibility totals, and the feature mix. Edit only the reviewer and resolution columns in `classification.csv`. The sampler refuses to overwrite an existing output directory. Preserve any superseded draw under a different name.

## Classification codebook

Classify the purpose of the sampled transfer. Read the enclosing function, the origin, and the destination. For implicit fall-through, use the M5 target label and the M6 evidence to trace the transition. Assign one final category per occurrence.

| Category | Include | Boundary example |
|---|---|---|
| Error handling and cleanup | The transfer handles failure or routes control to resource release, rollback, or shared teardown. Cleanup can be reached on success or failure. | A jump out of two loops to free resources after a failed operation belongs here. |
| Breaking out of nested loops | The transfer's immediate purpose is to exit at least two enclosing loops to resume work outside them. | An outer labelled break after a successful search qualifies. A continue that resumes an outer loop and exits only one inner loop does not. |
| State machines | The transfer advances, retries, or dispatches between identifiable states or phases of a stateful process. Look for an explicit state variable, documented phases, or repeatable transitions. | Falling through between parser states qualifies. Two switch cases sharing ordinary business logic do not establish a state machine. |
| Other | The purpose is identifiable and falls outside the three categories above. | Straight-line branch reuse or skipping optional processing can belong here. |

Use the immediate purpose shown by the destination and surrounding code. If two purposes are genuinely inseparable, use this priority for the proposed codebook: error handling and cleanup, state machines, breaking out of nested loops, then Other. Record both plausible purposes and the reason for the choice. A feature name alone does not determine purpose. Leave the final category blank when evidence is insufficient and record the unresolved question. Other requires positive evidence of a purpose outside the first three categories.

## Independent review and analysis handoff

- Assign two reviewers to each occurrence. Each reviewer works in a separate copy of the blank generated classification sheet and enters their name, one exact category label, and a reason. Leave category blank and explain missing context when unsure. Merge the two sets of fields into `classification.csv` using `classification_id`, with one row per sampled occurrence. Keep the original reviewer entries.
- For agreement, copy the agreed label into `final_category` and record who finalized it. For disagreement or missing evidence, use an adjudicator who reads the source, sets the final category only when supported, and records the reason in `resolution_notes`. Leave unresolved finals blank.
- Buse can use the UTF-8 CSV in Python or Excel. It carries repository, pinned commit, M6 sample ID, path, physical line span, feature, original excerpt, and optional target evidence. Import source and notes as text and preserve quoted multiline fields. Use `classification_id` as the row key. Compare evidence columns with the frozen sample and count blank final categories as unresolved. Do not replace evidence or add rows during classification.

## Group approval

Approve the ten-per-repository allocation, seed, and absence of feature quotas before drawing. Agree on how to expand the M6 review if any pool is short. Approve the category priority, the rule for labelled continue and loop exits, reviewer assignments, and the adjudication process. Decide how unresolved classifications will be reported before Buse analyzes the data.

Only the synthetic workflow is tested in M7. No official sample or classification decisions are included.
