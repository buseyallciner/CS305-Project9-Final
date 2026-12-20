"""Small, synthetic M5 fixtures. Run from the project root with unittest."""

import csv
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import count_features as counter


class FeatureFixtures(unittest.TestCase):
    def test_cpp_literals_comments_and_identifiers(self):
        source = r'''
#define JUMP goto macro; \
    goto also_macro;
// goto comment; \
goto still_comment;
const auto a = u8R"marker(goto fake; [[fallthrough]]; "quoted")marker";
const auto b = "escaped \" goto fake;";
const auto c = '\'';
const auto n = 1'000'000;
int goto_count = 0;
goto /* preserve comment */ done;
goto
    done;
'''
        hits = list(counter.find_matches(source, "C++"))
        self.assertEqual([(h["feature"], h["line"], h["end_line"], h["source"]) for h in hits], [
            ("goto", 11, 11, "goto /* preserve comment */ done;"),
            ("goto", 12, 13, "goto\n    done;"),
        ])

    def test_cpp_nested_switch_and_exclusive_attributes(self):
        source = '''
switch (x) {
  case 0:
  case 1: work(); // implicit
  case 2: work(); [[fallthrough /* annotation */]];
  case 3: if (flag) break; // still a possible fall-through
  case 4: { return; }
  case 5: switch (y) {
    case 0: work(); [[fallthrough]];
    case 1: break;
  }
  case (x > 0 ? 6 : 7): work();
  default: break;
}
'''
        hits = list(counter.find_matches(source, "C++"))
        self.assertEqual([(h["feature"], h["source"], h["target_source"]) for h in hits], [
            ("implicit_fallthrough_candidate", "case 1:", "case 2:"),
            ("cpp_fallthrough_attribute", "[[fallthrough /* annotation */]];", ""),
            ("implicit_fallthrough_candidate", "case 3:", "case 4:"),
            ("implicit_fallthrough_candidate", "case 5:", "case (x > 0 ? 6 : 7):"),
            ("cpp_fallthrough_attribute", "[[fallthrough]];", ""),
            ("implicit_fallthrough_candidate", "case (x > 0 ? 6 : 7):", "default:"),
        ])
        self.assertEqual((hits[0]["line"], hits[0]["target_line"]), (4, 5))

    def test_cpp_termination_and_null_labels(self):
        source = '''
switch (x) {
  case 1: break;
  case 2: return;
  case 3: throw x;
  case 4: continue;
  case 5: goto out;
  case 6: ;
  case 7: work();
}
int named = fallthrough;
[[gnu::fallthrough]];
'''
        self.assertEqual([h["feature"] for h in counter.find_matches(source, "C++")], ["goto"])

    def test_cpp_case_expression_can_contain_member_access(self):
        source = """
struct Item { int code; };
constexpr Item item{1};
constexpr auto ptr = &item;
void f(int x) {
    switch (x) {
        case ptr->code: ++x;
        default: break;
    }
}
"""
        [hit] = list(counter.find_matches(source, "C++"))
        self.assertEqual(hit["feature"], "implicit_fallthrough_candidate")
        self.assertEqual((hit["source"], hit["target_source"]), ("case ptr->code:", "default:"))

    def test_csharp_literals_and_distinct_gotos(self):
        source = r'''
#error goto directive_only;
var a = @"verbatim "" goto nope;";
var b = """
    goto case 8; goto default; break outer;
    """;
var c = $$"""
    goto fake; {{12}}
    """;
var d = $"nested {Format("a")} goto not_code; continue outer;";
var e = $@"nested {Format(@"a")} goto not_code;";
var f = @$"doubled braces {{ goto fake; }}";
int @goto = 0;
switch (x) {
    case 1: goto /* this is a case jump */ case (2 + 3);
    case 5: goto default;
    default: goto @case;
}
break outer;
continue outer;
'''
        hits = list(counter.find_matches(source, "C#"))
        self.assertEqual([(h["feature"], h["source"]) for h in hits], [
            ("goto_case", "goto /* this is a case jump */ case (2 + 3);"),
            ("goto_default", "goto default;"),
            ("goto", "goto @case;"),
            ("labelled_break", "break outer;"),
            ("labelled_continue", "continue outer;"),
        ])

    def test_java_switch_forms_text_blocks_and_labelled_jumps(self):
        source = r'''
String example = """
    break fake; continue fake; \""" not the end: break other;
    """;
outer: while (true) {
    switch (n) {
        case 0:
        case 1: print("break outer;");
        case 2: if (n > 1) break outer;
        default: continue /* to loop */ outer;
    }
    switch (n) {
        case 1 -> print("continue outer;");
        default -> {}
    }
    int result = switch (n) {
        case 0: yield (5);
        default: yield 6;
    };
    break;
}
// break outer;
'''
        hits = list(counter.find_matches(source, "Java"))
        self.assertEqual([(h["feature"], h["source"], h["target_source"]) for h in hits], [
            ("implicit_fallthrough_candidate", "case 1:", "case 2:"),
            ("implicit_fallthrough_candidate", "case 2:", "default:"),
            ("labelled_break", "break outer;", ""),
            ("labelled_continue", "continue /* to loop */ outer;", ""),
        ])

    def test_manifest_coverage_csv_and_hash(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            repo = root / "repositories" / "llvm"
            repo.mkdir(parents=True)
            (repo / "a.cpp").write_bytes(b"// comment\r\ngoto\r\n end;\r\n")
            (repo / "b with space.cpp").write_text("int x;\n")
            (repo / "extra.cpp").write_text("goto ignored;\n")
            out = root / "data" / "corpus" / "llvm"
            out.mkdir(parents=True)
            manifest = b"./a.cpp\n./b with space.cpp\n"
            (out / "files.txt").write_bytes(manifest)
            with patch.object(counter.corpus, "ROOT", root), patch.object(
                counter.corpus, "selected_paths", return_value=manifest
            ), patch("sys.argv", ["count_features.py", "llvm"]):
                counter.main()
                (out / "files.txt").write_bytes(b"./extra.cpp\n")
                with self.assertRaisesRegex(ValueError, "differs from"):
                    counter.main()
            with (out / "feature_files.csv").open(encoding="utf-8-sig", newline="") as stream:
                self.assertEqual([(r["path"], r["goto"]) for r in csv.DictReader(stream)], [
                    ("a.cpp", "1"), ("b with space.cpp", "0"),
                ])
            with (out / "feature_occurrences.csv").open(encoding="utf-8-sig", newline="") as stream:
                [hit] = list(csv.DictReader(stream))
                self.assertEqual((hit["line"], hit["end_line"], hit["source"]), ("2", "3", "goto\r\n end;"))
            meta = json.loads((out / "feature_run.json").read_text())
            self.assertEqual(meta["manifest_sha256"], hashlib.sha256(manifest).hexdigest())
            self.assertEqual(meta["files_processed"], 2)


if __name__ == "__main__":
    unittest.main()
