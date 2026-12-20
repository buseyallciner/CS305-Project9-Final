"""Draw 30 unique, manually confirmed occurrences for M7 classification."""

import argparse
from collections import Counter
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory

from validate_features import (
    REVIEW_COLUMNS, SAMPLE_COLUMNS, corpus, normalized, precision, read_csv, sha256, write_csv,
)

PER_REPOSITORY = 10
EVIDENCE_COLUMNS = ("classification_id", "commit", *SAMPLE_COLUMNS)
CLASSIFICATION_COLUMNS = (
    "reviewer_1", "category_1", "notes_1", "reviewer_2", "category_2", "notes_2",
    "final_category", "resolved_by", "resolution_notes",
)


def occurrence_key(row):
    # M5 has line spans and excerpts but no columns. Collapse indistinguishable anchors.
    return tuple(normalized(row[field]) for field in (
        "path", "line", "end_line", "source", "target_line", "target_source",
    ))


def confirmed_pool(root, repo, spec):
    source = root / "data/corpus" / repo
    folder = root / "data/validation" / repo
    record = json.loads((folder / "sample_run.json").read_text(encoding="utf-8"))
    if (
        record["repository"] != repo or record["commit"] != spec["commit"]
        or record["manifest_sha256"] != sha256((source / "files.txt").read_bytes())
        or record["occurrences_sha256"] != sha256((source / "feature_occurrences.csv").read_bytes())
    ):
        raise ValueError(f"{repo}: M6 review does not match the pinned M4/M5 inputs")

    columns = SAMPLE_COLUMNS + REVIEW_COLUMNS
    # Reuse M6's evidence and decision checks in a scratch copy.
    with TemporaryDirectory(prefix="m7-review-") as directory:
        scratch = Path(directory)
        for name in ("sample_run.json", "sample.csv", "review.csv"):
            shutil.copyfile(folder / name, scratch / name)
        precision(scratch)
        fresh = list(read_csv(scratch / "confirmed_occurrences.csv", columns))
        saved = list(read_csv(folder / "confirmed_occurrences.csv", columns))
        if sorted(fresh, key=lambda row: row["sample_id"]) != sorted(saved, key=lambda row: row["sample_id"]):
            raise ValueError(f"{repo}: confirmed export is stale. Rerun M6 precision.")
        reviews = list(read_csv(scratch / "review.csv", columns))
        blocked = {occurrence_key(row) for row in reviews if row["decision"].strip().lower() != "confirmed"}
        review_hash = sha256((scratch / "review.csv").read_bytes())

    unique = {}
    for row in sorted(fresh, key=lambda row: row["sample_id"]):
        key = occurrence_key(row)
        if key in unique and unique[key]["feature"] != row["feature"]:
            blocked.add(key)
        unique.setdefault(key, row)
    pool = [row for key, row in unique.items() if key not in blocked]
    audit = {
        "commit": spec["commit"], "manifest_sha256": record["manifest_sha256"],
        "occurrences_sha256": record["occurrences_sha256"],
        "m6_sample_sha256": record["sample_sha256"], "m6_review_sha256": review_hash,
        "m6_counter_sha256": record["counter_sha256"],
        "confirmed_rows": len(fresh), "eligible_unique_rows": len(pool),
        "eligible_by_feature": dict(sorted(Counter(row["feature"] for row in pool).items())),
    }
    return pool, audit


def draw(root, specs, seed, output):
    selected = []
    audit = {}
    shortfalls = []
    for repo, spec in specs.items():
        pool, record = confirmed_pool(root, repo, spec)
        if len(pool) < PER_REPOSITORY:
            shortfalls.append(f"{repo}: {len(pool)}/{PER_REPOSITORY} eligible")
        ranked = sorted(pool, key=lambda row: (
            sha256(f"{seed}:{spec['commit']}:{row['sample_id']}".encode()), row["sample_id"],
        ))
        chosen = ranked[:PER_REPOSITORY]
        record["selected_by_feature"] = dict(sorted(Counter(row["feature"] for row in chosen).items()))
        audit[repo] = record
        for row in chosen:
            selected.append({
                "classification_id": f"M7-{len(selected) + 1:02d}", "commit": spec["commit"],
                **{field: row[field] for field in SAMPLE_COLUMNS},
            })
    if shortfalls:
        raise ValueError("Insufficient distinct confirmations: " + ", ".join(shortfalls))

    output.mkdir(parents=True, exist_ok=False)
    sample = output / "sample.csv"
    write_csv(sample, EVIDENCE_COLUMNS, selected)
    write_csv(output / "classification.csv", EVIDENCE_COLUMNS + CLASSIFICATION_COLUMNS, selected)
    record = {
        "seed": seed, "per_repository": PER_REPOSITORY, "sample_size": len(selected),
        "sample_sha256": sha256(sample.read_bytes()), "repositories": audit,
    }
    (output / "sample_run.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    return len(selected)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, required=True)
    args = parser.parse_args()
    output = corpus.ROOT / "data" / "classification"
    size = draw(corpus.ROOT, corpus.CONFIG["repositories"], args.seed, output)
    print(f"Selected {size} confirmed occurrences in {output}")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, OSError) as error:
        raise SystemExit(str(error))
