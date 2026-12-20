"""Draw reproducible M5 review samples and summarize manual decisions."""

import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import json
from pathlib import Path
import sys

from count_features import FEATURES, corpus


HIT_COLUMNS = (
    "repository", "language", "path", "feature", "line", "end_line",
    "source", "target_line", "target_source",
)
SAMPLE_COLUMNS = ("sample_id", *HIT_COLUMNS)
REVIEW_COLUMNS = ("decision", "reviewer", "notes")
DECISIONS = ("confirmed", "rejected", "uncertain")
SUMMARY_COLUMNS = (
    "repository", "feature", "population", "sampled", *DECISIONS, "pending",
    "decided", "precision", "status",
)


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def read_csv(path, columns):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, strict=True)
        if reader.fieldnames != list(columns):
            raise ValueError(f"{path}: unexpected CSV columns")
        for row in reader:
            if None in row or any(value is None for value in row.values()):
                raise ValueError(f"{path}: invalid CSV row near line {reader.line_num}")
            yield row


def write_csv(path, columns, rows):
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)


def sample(repo, spec, source, output, seed, per_feature):
    if per_feature < 1:
        raise ValueError("--per-feature must be positive")
    manifest = (source / "files.txt").read_bytes()
    run = json.loads((source / "feature_run.json").read_text(encoding="utf-8"))
    if (
        run["repository"] != repo or run["commit"] != spec["commit"]
        or run["language"] != spec["cloc_language"] or run["manifest_sha256"] != sha256(manifest)
    ):
        raise ValueError("M5 run metadata does not match the pinned corpus and manifest")
    paths = set(manifest.decode("utf-8").splitlines())
    frame = source / "feature_occurrences.csv"
    frame_hash = sha256(frame.read_bytes())
    groups = defaultdict(list)
    population = Counter()
    for index, row in enumerate(read_csv(frame, HIT_COLUMNS), start=1):
        feature = row["feature"]
        if (
            row["repository"] != repo or row["language"] != spec["cloc_language"]
            or feature not in FEATURES or "./" + row["path"] not in paths
        ):
            raise ValueError(f"Occurrence row {index} is outside the declared corpus or feature set")
        sample_id = f"{repo}-{index:08d}"
        # Rank each row by a seeded hash. Row IDs distinguish repeated statements on one line.
        rank = sha256(f"{seed}:{sample_id}".encode())
        groups[feature].append((rank, sample_id, row))
        population[feature] += 1
    if dict(run["feature_counts"]) != {feature: population[feature] for feature in FEATURES}:
        raise ValueError("Occurrence CSV totals differ from M5 run metadata")
    if frame_hash != sha256(frame.read_bytes()):
        raise ValueError("Occurrence CSV changed during sampling")

    selected = [
        {"sample_id": sample_id, **row}
        for feature in FEATURES
        for _, sample_id, row in sorted(groups[feature])[:per_feature]
    ]
    output.mkdir(parents=True, exist_ok=False)
    sample_path = output / "sample.csv"
    write_csv(sample_path, SAMPLE_COLUMNS, selected)
    write_csv(output / "review.csv", SAMPLE_COLUMNS + REVIEW_COLUMNS, selected)
    record = {
        "repository": repo, "commit": run["commit"], "seed": seed, "per_feature": per_feature,
        "manifest_sha256": run["manifest_sha256"], "counter_sha256": run["counter_sha256"],
        "occurrences_sha256": frame_hash, "sample_sha256": sha256(sample_path.read_bytes()),
        "population": {feature: population[feature] for feature in FEATURES},
    }
    (output / "sample_run.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    return len(selected)


def normalized(value):
    return value.replace("\r\n", "\n").replace("\r", "\n")


def precision(folder):
    record = json.loads((folder / "sample_run.json").read_text(encoding="utf-8"))
    sample_path = folder / "sample.csv"
    if sha256(sample_path.read_bytes()) != record["sample_sha256"]:
        raise ValueError("The frozen sample.csv changed")
    sample_rows = {row["sample_id"]: row for row in read_csv(sample_path, SAMPLE_COLUMNS)}
    counts = defaultdict(Counter)
    confirmed = []
    seen = set()
    for row in read_csv(folder / "review.csv", SAMPLE_COLUMNS + REVIEW_COLUMNS):
        sample_id = row["sample_id"]
        if sample_id in seen or sample_id not in sample_rows:
            raise ValueError(f"Unknown or duplicate sample ID: {sample_id}")
        seen.add(sample_id)
        original = sample_rows[sample_id]
        if any(normalized(row[key]) != normalized(original[key]) for key in SAMPLE_COLUMNS):
            raise ValueError(f"Sample evidence was edited for {sample_id}")
        decision = row["decision"].strip().lower()
        reviewer, notes = row["reviewer"].strip(), row["notes"].strip()
        if decision and (decision not in DECISIONS or not reviewer or not notes):
            raise ValueError(f"{sample_id}: use a valid decision and enter a reviewer and notes")
        counts[row["feature"]][decision or "pending"] += 1
        if decision == "confirmed":
            confirmed.append({**original, "decision": decision, "reviewer": reviewer, "notes": notes})
    if seen != sample_rows.keys():
        raise ValueError("Review CSV is missing sample rows. Keep unfinished rows and leave decisions blank.")

    summary = []
    for feature in FEATURES:
        totals = counts[feature]
        decided = totals["confirmed"] + totals["rejected"]
        sampled = sum(totals.values())
        status = "no_sample" if not sampled else "provisional" if decided < sampled else "complete"
        summary.append({
            "repository": record["repository"], "feature": feature,
            "population": record["population"][feature], "sampled": sampled,
            **{key: totals[key] for key in (*DECISIONS, "pending")},
            "decided": decided, "precision": f"{totals['confirmed'] / decided:.6f}" if decided else "",
            "status": status,
        })
    write_csv(folder / "precision.csv", SUMMARY_COLUMNS, summary)
    write_csv(folder / "confirmed_occurrences.csv", SAMPLE_COLUMNS + REVIEW_COLUMNS, confirmed)
    return len(confirmed)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    draw = actions.add_parser("sample", help="Draw a new sample from M5 output")
    draw.add_argument("repository", choices=corpus.CONFIG["repositories"])
    draw.add_argument("--seed", type=int, required=True)
    draw.add_argument("--per-feature", type=int, required=True)
    score = actions.add_parser("precision", help="Summarize reviewer decisions")
    score.add_argument("repository", choices=corpus.CONFIG["repositories"])
    args = parser.parse_args()
    repo = args.repository
    folder = corpus.ROOT / "data" / "validation" / repo
    if args.action == "sample":
        size = sample(repo, corpus.CONFIG["repositories"][repo], corpus.ROOT / "data" / "corpus" / repo,
                      folder, args.seed, args.per_feature)
        print(f"{repo}: selected {size} rows for manual review in {folder}")
    else:
        size = precision(folder)
        print(f"{repo}: exported {size} manually confirmed rows and precision by feature in {folder}")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, csv.Error) as error:
        sys.exit(str(error))
