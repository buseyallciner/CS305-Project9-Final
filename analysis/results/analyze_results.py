"""Build the quantitative tables and figures.

Install Matplotlib, then run from the project root:
python3 analysis/results/analyze_results.py
"""

import argparse
from collections import Counter
import csv
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt


REPOSITORIES = {"llvm": "LLVM", "runtime": ".NET Runtime", "tomcat": "Apache Tomcat"}
FEATURES = {
    "goto": "Plain goto",
    "implicit_fallthrough_candidate": "Implicit fall-through candidate",
    "cpp_fallthrough_attribute": "C++ fall-through attribute",
    "goto_case": "Goto case",
    "goto_default": "Goto default",
    "labelled_break": "Labelled break",
    "labelled_continue": "Labelled continue",
}
CATEGORIES = (
    "Error handling and cleanup", "Breaking out of nested loops",
    "State machines", "Other",
)
VALIDATION_COMMIT = "74db00a7d8bd2611cb59a2731e84ade48983eaba"
COLORS = ("#375a7f", "#288878", "#a34d2c")


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def write_csv(path, headings, rows):
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(headings)
        writer.writerows(rows)


def summarize_precision(repository, population, review, evidence):
    summaries = []
    for feature in FEATURES:
        decisions = Counter(
            row["decision"].strip().lower() or "pending"
            for row in review if row["feature"] == feature
        )
        confirmed, rejected, uncertain, pending = (
            decisions[key] for key in ("confirmed", "rejected", "uncertain", "pending")
        )
        sampled = sum(decisions.values())
        decided = confirmed + rejected
        precision = confirmed / decided if decided else None
        summaries.append({
            "repository": repository,
            "feature": feature,
            "population": population[feature],
            "sampled": sampled,
            "confirmed": confirmed,
            "rejected": rejected,
            "uncertain": uncertain,
            "pending": pending,
            "decided": decided,
            "precision": precision,
            "review_record": evidence,
            "decision_coverage": (
                "No sample" if not sampled else
                "Awaiting decisions" if not decided else
                "Some decisions unresolved" if decided < sampled else
                "All sample rows decided"
            ),
        })
    return summaries


def grouped_chart(output, filename, title, xlabel, labels, series, limit=None):
    fig, ax = plt.subplots(figsize=(9, 4.6), layout="constrained")
    offsets = (-0.24, 0, 0.24)
    for (repo, values), offset, color in zip(series.items(), offsets, COLORS):
        ax.barh([i + offset for i in range(len(labels))], values, height=0.22,
                color=color, label=REPOSITORIES[repo])
    ax.set_yticks(range(len(labels)), labels)
    ax.invert_yaxis()
    ax.set(xlabel=xlabel, title=title, xlim=limit)
    ax.grid(axis="x", alpha=0.25)
    ax.set_axisbelow(True)
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, -0.27), ncol=3, frameon=False)
    fig.savefig(output / filename, dpi=180, facecolor="white")
    plt.close(fig)


def precision_chart(output, rows, title, filename):
    measured = [row for row in rows if row["precision"] is not None]
    labels = [f'{REPOSITORIES[row["repository"]]} · {FEATURES[row["feature"]]}' for row in measured]
    fig, ax = plt.subplots(figsize=(10, 5.4), layout="constrained")
    for index, row in enumerate(measured):
        percent = 100 * row["precision"]
        ax.hlines(index, 0, percent, color="#b5c7d9", linewidth=3)
        ax.scatter(percent, index, color="#375a7f", zorder=3)
        ax.text(percent + 2, index, f'{row["confirmed"]}/{row["decided"]}', va="center")
    ax.set_yticks(range(len(labels)), labels)
    ax.invert_yaxis()
    ax.set(xlim=(-3, 116), xlabel="Confirmed detections among decided rows (%)",
           title=title)
    ax.set_xticks(range(0, 101, 20))
    ax.grid(axis="x", alpha=0.25)
    ax.set_axisbelow(True)
    fig.savefig(output / filename, dpi=180, facecolor="white")
    plt.close(fig)


def analyze(project, output):
    output.mkdir(parents=True, exist_ok=True)
    repository_rows, feature_rows, precision_rows = [], [], []
    rates = {}
    for repo in REPOSITORIES:
        folder = project / "data" / "corpus" / repo
        loc = json.loads((folder / "cloc-by-file.json").read_text())["SUM"]
        run = json.loads((folder / "feature_run.json").read_text())
        hits = Counter(row["feature"] for row in read_csv(folder / "feature_occurrences.csv"))
        if {feature: hits[feature] for feature in FEATURES} != run["feature_counts"]:
            raise ValueError(f"Raw feature counts disagree for {repo}")
        repository_rows.append([
            repo, run["language"], run["commit"], loc["nFiles"],
            loc["code"], loc["comment"], loc["blank"], sum(hits.values()),
        ])
        rates[repo] = [1000 * hits[feature] / loc["code"] for feature in FEATURES]
        for (feature, label), rate in zip(FEATURES.items(), rates[repo]):
            feature_rows.append([repo, feature, label, hits[feature], loc["code"], f"{rate:.6f}"])
        review_path = project / "data" / "validation" / repo / "review.csv"
        published_review = read_csv(review_path)
        precision_rows.extend(summarize_precision(
            repo, hits, published_review, f"Published repository review at {VALIDATION_COMMIT}",
        ))

    write_csv(output / "repository_comparison.csv",
              ["repository", "language", "commit", "files", "code_loc", "comment_lines",
               "blank_lines", "raw_detections"], repository_rows)
    write_csv(output / "feature_frequencies.csv",
              ["repository", "feature", "feature_label", "raw_detections", "code_loc",
               "detections_per_1000_code_loc"], feature_rows)
    precision_columns = list(precision_rows[0])
    write_csv(output / "detection_precision.csv", precision_columns, (
        [f'{row[key]:.6f}' if key == "precision" and row[key] is not None else row[key]
         for key in precision_columns] for row in precision_rows
    ))

    classified = read_csv(project / "classification-final" / "classification-final.csv")
    ids = {row["classification_id"] for row in classified}
    if len(classified) != 30 or len(ids) != 30:
        raise ValueError("Expected 30 distinct classification IDs")
    for row in classified:
        if row["final_category"] not in CATEGORIES or not row["resolved_by"]:
            raise ValueError(f'Unresolved classification: {row["classification_id"]}')
    totals = Counter(row["repository"] for row in classified)
    counts = Counter((row["repository"], row["final_category"]) for row in classified)
    distribution = {
        repo: [100 * counts[repo, category] / totals[repo] for category in CATEGORIES]
        for repo in REPOSITORIES
    }
    category_rows = []
    for category in CATEGORIES:
        for repo in (*REPOSITORIES, "all"):
            count = counts[repo, category] if repo != "all" else sum(counts[r, category] for r in REPOSITORIES)
            total = totals[repo] if repo != "all" else len(classified)
            category_rows.append([repo, category, count, total, f"{100 * count / total:.2f}"])
    write_csv(output / "classification_percentages.csv",
              ["repository", "category", "count", "classified_sample_size", "percentage"], category_rows)

    grouped_chart(output, "feature_frequencies.png", "Control-flow detection frequencies by repository",
                  "Detections per 1,000 lines of code", list(FEATURES.values()), rates)
    grouped_chart(output, "classification_distribution.png", "Purpose of the classified transfers",
                  "Share of each repository sample (%)", CATEGORIES, distribution, (0, 100))
    precision_chart(output, precision_rows, "Detection precision · Eren-approved review",
                    "detection_precision.png")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path, default=Path.cwd())
    parser.add_argument("--output", type=Path, default=Path(__file__).resolve().parent)
    args = parser.parse_args()
    analyze(args.project, args.output)
