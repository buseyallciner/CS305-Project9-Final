"""Exercise M6-to-M7 sampling using synthetic hits and decisions only."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import sample_classification as m7
import validate_features as m6


class ClassificationFixtures(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.specs = {
            repo: {"commit": f"synthetic-{repo}", "cloc_language": language}
            for repo, language in (("llvm", "C++"), ("runtime", "C#"), ("tomcat", "Java"))
        }
        for repo, spec in self.specs.items():
            folder = self.root / "data/corpus" / repo
            folder.mkdir(parents=True)
            path = f"src/{repo}.fixture"
            manifest = f"./{path}\n".encode()
            (folder / "files.txt").write_bytes(manifest)
            feature = "labelled_break" if repo == "tomcat" else "goto"
            rows = [{
                "repository": repo, "language": spec["cloc_language"], "path": path,
                "feature": feature, "line": line, "end_line": line, "source": "synthetic;",
                "target_line": "", "target_source": "",
            } for line in [*range(1, 19), 1]]
            m6.write_csv(folder / "feature_occurrences.csv", m6.HIT_COLUMNS, rows)
            (folder / "feature_run.json").write_text(json.dumps({
                "repository": repo, "commit": spec["commit"], "language": spec["cloc_language"],
                "manifest_sha256": m6.sha256(manifest), "counter_sha256": "synthetic",
                "feature_counts": {name: len(rows) if feature == name else 0 for name in m6.FEATURES},
            }))
            review_folder = self.root / "data/validation" / repo
            m6.sample(repo, spec, folder, review_folder, 305, 20)
            self.edit_review(repo, lambda row: {
                "15": "rejected", "16": "uncertain", "17": "", "18": "confirmed",
            }.get(row["line"], "confirmed"))
            m6.precision(review_folder)

    def edit_review(self, repo, decision):
        folder = self.root / "data/validation" / repo
        path = folder / "review.csv"
        columns = m6.SAMPLE_COLUMNS + m6.REVIEW_COLUMNS
        rows = list(m6.read_csv(path, columns))
        for row in rows:
            row.update(decision=decision(row), reviewer="Fixture only", notes="Synthetic fixture")
        m6.write_csv(path, columns, rows)
        return folder

    def test_reproducible_balanced_sample_and_blank_fields(self):
        first, second, third = (self.root / name for name in ("first", "second", "third"))
        self.assertEqual(m7.draw(self.root, self.specs, 7305, first), 30)
        m7.draw(self.root, self.specs, 7305, second)
        m7.draw(self.root, self.specs, 7306, third)
        self.assertEqual((first / "sample.csv").read_bytes(), (second / "sample.csv").read_bytes())
        self.assertNotEqual((first / "sample.csv").read_bytes(), (third / "sample.csv").read_bytes())
        columns = m7.EVIDENCE_COLUMNS + m7.CLASSIFICATION_COLUMNS
        rows = list(m6.read_csv(first / "classification.csv", columns))
        for repo in self.specs:
            chosen = [row for row in rows if row["repository"] == repo]
            self.assertEqual(len(chosen), 10)
            self.assertEqual(len({row["line"] for row in chosen}), 10)
            self.assertTrue(all(row["line"] not in ("15", "16", "17") for row in chosen))
        self.assertTrue(all(not row[col] for row in rows for col in m7.CLASSIFICATION_COLUMNS))
        meta = json.loads((first / "sample_run.json").read_text())
        self.assertEqual(meta["repositories"]["llvm"]["eligible_unique_rows"], 15)
        self.assertEqual(meta["sample_sha256"], m6.sha256((first / "sample.csv").read_bytes()))
        template = Path(__file__).resolve().parents[1] / "design/classification_template.csv"
        self.assertEqual(list(m6.read_csv(template, columns)), [])
        with self.assertRaises(FileExistsError):
            m7.draw(self.root, self.specs, 7305, first)

    def test_conflicting_decisions_exclude_the_shared_anchor(self):
        folder = self.edit_review("llvm", lambda row: (
            "rejected" if row["sample_id"] == "llvm-00000019" else "confirmed"
        ))
        m6.precision(folder)
        pool, audit = m7.confirmed_pool(self.root, "llvm", self.specs["llvm"])
        self.assertEqual(audit["confirmed_rows"], 18)
        self.assertEqual(len(pool), 17)
        self.assertNotIn("1", {row["line"] for row in pool})

    def test_shortfall_stops_before_creating_outputs(self):
        folder = self.edit_review("tomcat", lambda row: "confirmed" if int(row["line"]) < 10 else "")
        m6.precision(folder)
        output = self.root / "shortfall"
        with self.assertRaisesRegex(ValueError, "tomcat: 9/10 eligible"):
            m7.draw(self.root, self.specs, 7305, output)
        self.assertFalse(output.exists())

    def test_rejects_stale_confirmation_and_changed_m5_frame(self):
        folder = self.edit_review("llvm", lambda row: "rejected" if row["line"] == "1" else "")
        with self.assertRaisesRegex(ValueError, "confirmed export is stale"):
            m7.draw(self.root, self.specs, 7305, self.root / "stale")
        m6.precision(folder)
        with (self.root / "data/corpus/llvm/feature_occurrences.csv").open("ab") as stream:
            stream.write(b"\n")
        with self.assertRaisesRegex(ValueError, "does not match the pinned"):
            m7.draw(self.root, self.specs, 7305, self.root / "changed")


if __name__ == "__main__":
    unittest.main()
