"""Synthetic decisions and occurrence rows used only to test the workflow."""

import json
from pathlib import Path
import tempfile
import unittest

import validate_features as validation


class ValidationFixtures(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.source = self.root / "input"
        self.source.mkdir()
        manifest = b"./llvm/lib/F.cpp\n"
        (self.source / "files.txt").write_bytes(manifest)
        self.spec = {"commit": "fixture-only", "cloc_language": "C++"}
        hit = {
            "repository": "llvm", "language": "C++", "path": "llvm/lib/F.cpp",
            "feature": "goto", "line": 2, "end_line": 3, "source": "goto\n  end;",
            "target_line": "", "target_source": "",
        }
        self.hits = [hit.copy() for _ in range(4)]  # Identical output rows still represent separate hits.
        self.hits.append({
            **hit, "feature": "implicit_fallthrough_candidate", "line": 7, "end_line": 7,
            "source": "case 1:", "target_line": 10, "target_source": "case 2:",
        })
        validation.write_csv(self.source / "feature_occurrences.csv", validation.HIT_COLUMNS, self.hits)
        record = {
            "repository": "llvm", "commit": self.spec["commit"], "language": "C++",
            "manifest_sha256": validation.sha256(manifest), "counter_sha256": "fixture-only",
            "feature_counts": {feature: sum(hit["feature"] == feature for hit in self.hits)
                               for feature in validation.FEATURES},
        }
        (self.source / "feature_run.json").write_text(json.dumps(record), encoding="utf-8")

    def draw(self, name="review", per_feature=3):
        folder = self.root / name
        count = validation.sample("llvm", self.spec, self.source, folder, 305, per_feature)
        return folder, count

    def test_deterministic_sampling_and_blank_template(self):
        first, count = self.draw("first")
        second, _ = self.draw("second")
        self.assertEqual(count, 4)
        self.assertEqual((first / "sample.csv").read_bytes(), (second / "sample.csv").read_bytes())
        columns = validation.SAMPLE_COLUMNS + validation.REVIEW_COLUMNS
        rows = list(validation.read_csv(first / "review.csv", columns))
        self.assertEqual(len({row["sample_id"] for row in rows}), 4)
        self.assertTrue(all(not row["decision"] for row in rows))
        self.assertEqual(sum(row["feature"] == "implicit_fallthrough_candidate" for row in rows), 1)
        template = Path(__file__).resolve().parents[1] / "design/manual_validation_template.csv"
        self.assertEqual(list(validation.read_csv(template, columns)), [])

    def test_precision_and_confirmed_export(self):
        folder, _ = self.draw()
        columns = validation.SAMPLE_COLUMNS + validation.REVIEW_COLUMNS
        review = folder / "review.csv"
        rows = list(validation.read_csv(review, columns))
        for row, decision in zip(rows, ("confirmed", "rejected", "uncertain")):
            row.update(decision=decision, reviewer="Fixture Reviewer", notes="Synthetic test decision")
        validation.write_csv(review, columns, reversed(rows))
        self.assertEqual(validation.precision(folder), 1)
        scores = {r["feature"]: r for r in validation.read_csv(folder / "precision.csv", validation.SUMMARY_COLUMNS)}
        self.assertEqual((scores["goto"]["precision"], scores["goto"]["status"]), ("0.500000", "provisional"))
        implicit = scores["implicit_fallthrough_candidate"]
        self.assertEqual((implicit["pending"], implicit["precision"]), ("1", ""))
        self.assertEqual(scores["goto_case"]["status"], "no_sample")
        confirmed = list(validation.read_csv(folder / "confirmed_occurrences.csv", columns))
        self.assertEqual([row["sample_id"] for row in confirmed], [rows[0]["sample_id"]])

    def test_rejects_edited_missing_and_duplicate_evidence(self):
        folder, _ = self.draw()
        columns = validation.SAMPLE_COLUMNS + validation.REVIEW_COLUMNS
        review = folder / "review.csv"
        rows = list(validation.read_csv(review, columns))
        for bad_rows, message in (
            ([{**rows[0], "path": "changed.cpp"}, *rows[1:]], "evidence was edited"),
            (rows[1:], "missing sample rows"),
            ([*rows, rows[0]], "duplicate sample ID"),
            ([{**rows[0], "decision": "confirmed"}, *rows[1:]], "reviewer and notes"),
        ):
            with self.subTest(message=message):
                validation.write_csv(review, columns, bad_rows)
                with self.assertRaisesRegex(ValueError, message):
                    validation.precision(folder)

    def test_rejects_stale_manifest_and_existing_review_directory(self):
        self.draw()
        with self.assertRaises(FileExistsError):
            self.draw()
        (self.source / "files.txt").write_bytes(b"./llvm/lib/Other.cpp\n")
        with self.assertRaisesRegex(ValueError, "pinned corpus and manifest"):
            self.draw("stale")


if __name__ == "__main__":
    unittest.main()
