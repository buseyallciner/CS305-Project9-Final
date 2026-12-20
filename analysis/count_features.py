"""Count source-level control-flow features on the verified M4 manifest."""

import argparse
from bisect import bisect_right
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from typing import NamedTuple

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "design"))
import corpus


FEATURES = (
    "goto", "implicit_fallthrough_candidate", "cpp_fallthrough_attribute",
    "goto_case", "goto_default", "labelled_break", "labelled_continue",
)
IDENTIFIER = re.compile(r"@?(?:[^\W\d]|\$)[\w$]*")
COMMON = r"""
    (?P<skip>\s+|//[^\r\n]*|/\*[\s\S]*?(?:\*/|\Z))
  | (?P<literal>"(?:\\[\s\S]|[^"\\\r\n])*"|'(?:\\[\s\S]|[^'\\\r\n])*')
  | (?P<word>@?(?:[^\W\d]|\$)[\w$]*)
  | (?P<number>[0-9][\w.]*)
  | (?P<symbol>::|->|\?\?|\?\.|.)
"""
LEXERS = {
    "C++": re.compile(r"""
        (?P<directive>^[ \t]*\#(?:[^\r\n\\]|\\(?:\r?\n|[^\r\n]))*)
      | (?P<line_comment>//(?:[^\r\n\\]|\\(?:\r?\n|[^\r\n]))*)
      | (?P<raw>(?:u8|u|U|L)?R"(?P<delimiter>[^\s()\\]{0,16})\()
      | (?P<cpp_number>[0-9][\w.]*(?:'[\w.]+)*)
      |
    """ + COMMON, re.MULTILINE | re.VERBOSE),
    "C#": re.compile(
        r'(?P<directive>^[ \t]*\#[^\r\n]*)|'
        r'(?P<cs_raw>\$*"{3,})|(?P<cs_string>\$@"|@\$"|\$"|@")|' + COMMON,
        re.VERBOSE | re.MULTILINE,
    ),
    "Java": re.compile(r'(?P<text_block>""")|' + COMMON, re.VERBOSE),
}
PAIRS = {"(": ")", "[": "]", "{": "}"}
ABRUPT = {"break", "continue", "return", "throw", "goto"}
JAVA_TEXT_END = re.compile(r'\\[\s\S]|"""')


class Token(NamedTuple):
    text: str
    start: int
    end: int


class Match(NamedTuple):
    feature: str
    first: int
    last: int
    target: tuple = ()


def literal_end(source, match):
    kind = match.lastgroup
    end = match.end()
    if kind == "raw":
        closing = ")" + match["delimiter"] + '"'
        index = source.find(closing, end)
        return len(source) if index == -1 else index + len(closing)
    if kind == "cs_raw":
        closing = match[0].lstrip("$")
        index = source.find(closing, end)
        return len(source) if index == -1 else index + len(closing)
    if kind == "text_block":
        for closing in JAVA_TEXT_END.finditer(source, end):
            if closing[0] == '"""':
                return closing.end()
        return len(source)
    if kind == "cs_string":
        return csharp_string_end(source, end, "@" in match[0], "$" in match[0])
    return end


def csharp_string_end(source, pos, verbatim, interpolated):
    while pos < len(source):
        char = source[pos]
        pair = source[pos:pos + 2]
        if (verbatim and pair == '""') or (interpolated and pair in ("{{", "}}")):
            pos += 2
        elif char == "\\" and not verbatim:
            pos += 2
        elif char == '"':
            return pos + 1
        elif char == "{" and interpolated:
            pos = csharp_hole_end(source, pos + 1)
        else:
            pos += 1
    return len(source)


def csharp_hole_end(source, pos):
    """Skip brace-balanced interpolation, including nested literals and comments."""
    depth = 1
    while pos < len(source) and depth:
        match = LEXERS["C#"].match(source, pos)
        if match[0] == "{":
            depth += 1
        elif match[0] == "}":
            depth -= 1
        pos = literal_end(source, match)
    return pos


def tokenize(source, language):
    scanner = LEXERS[language]
    pos = 0
    while pos < len(source):
        match = scanner.match(source, pos)
        kind = match.lastgroup
        end = literal_end(source, match)
        if kind not in ("skip", "directive", "line_comment"):
            text = "<literal>" if kind in ("literal", "raw", "cs_raw", "cs_string", "text_block") else match[0]
            yield Token(text, pos, end)
        pos = end


def closing_tokens(tokens):
    stack = []
    ends = {}
    for index, word in enumerate(tokens):
        if word in PAIRS:
            stack.append(index)
        elif stack and word == PAIRS[tokens[stack[-1]]]:
            ends[stack.pop()] = index
    return ends


def direct_tokens(start, stop, ends):
    """Iterate a range, jumping over balanced parenthesized and braced subranges."""
    while start < stop:
        yield start
        start = ends.get(start, start) + 1


def switch_labels(words, direct, language):
    separators = {":", "->"} if language == "Java" else {":"}
    labels = []
    start = None
    ternary = 0
    for index in direct:
        word = words[index]
        if word == "case" or (word == "default" and words[index + 1] in separators):
            start = index
            ternary = 0
        elif start is not None:
            if word == "?":
                ternary += 1
            elif word == ":" and ternary:
                ternary -= 1
            elif word in separators and ternary == 0:
                labels.append((start, index))
                start = None
    return labels


def can_reach_end(words, ends, start, stop, language):
    """Recognize direct jumps and standalone blocks, without resolving branches."""
    beginning = True
    for index in direct_tokens(start, stop, ends):
        word = words[index]
        if beginning and (word in ABRUPT or (language == "C++" and word == "co_return")):
            return False
        if beginning and language == "Java" and word == "yield" and words[index + 1] not in (
            ".", "[", "=", ":", "+", "-", "*", "/", "%", "&", "|", "^", ";",
        ):
            return False
        if word == "{" and index in ends:
            if beginning and not can_reach_end(words, ends, index + 1, ends[index], language):
                return False
            beginning = True
        else:
            beginning = word == ";"
    return True


def fallthrough_attributes(words, ends):
    for index, word in enumerate(words):
        close = ends.get(index)
        if word != "[" or close is None or words[index + 1] != "[":
            continue
        if ends.get(index + 1) != close - 1 or words[close + 1:close + 2] != [";"]:
            continue
        item = []
        for part in direct_tokens(index + 2, close - 1, ends):
            if words[part] == ",":
                if item == ["fallthrough"]:
                    break
                item = []
            else:
                item.append(words[part])
        if item == ["fallthrough"]:
            yield Match("cpp_fallthrough_attribute", index, close + 1)


def implicit_matches(words, ends, attributes, language):
    switches = []
    for index, word in enumerate(words):
        if word != "switch" or words[index + 1:index + 2] != ["("] or index + 1 not in ends:
            continue
        body = ends[index + 1] + 1
        if words[body:body + 1] == ["{"] and body in ends:
            switches.append((body, ends[body]))

    # Associate each explicit attribute with its innermost recognized switch.
    explicit_by_switch = {}
    for match in attributes:
        for start, stop in reversed(switches):
            if start < match.first < stop:
                explicit_by_switch.setdefault(start, []).append(match.first)
                break

    for start, stop in switches:
        labels = switch_labels(words, direct_tokens(start + 1, stop, ends), language)
        if any(words[last] == "->" for _, last in labels):
            continue
        for (first, last), (target, target_end) in zip(labels, labels[1:]):
            body_start = last + 1
            # Consecutive labels and null-only placeholders do not transfer work.
            if not any(word != ";" for word in words[body_start:target]):
                continue
            if any(body_start <= mark < target for mark in explicit_by_switch.get(start, ())):
                continue
            if can_reach_end(words, ends, body_start, target, language):
                yield Match("implicit_fallthrough_candidate", first, last, (target, target_end))


def find_matches(source, language):
    tokens = list(tokenize(source, language))
    words = [token.text for token in tokens]
    ends = closing_tokens(words)
    matches = []
    for index, word in enumerate(words):
        if index + 2 >= len(words):
            break
        target, following = words[index + 1:index + 3]
        if word == "goto" and language in ("C++", "C#"):
            if language == "C#" and target == "case":
                for stop in direct_tokens(index + 2, len(words), ends):
                    if words[stop] in (";", "{", "}"):
                        if words[stop] == ";" and stop > index + 2:
                            matches.append(Match("goto_case", index, stop))
                        break
            elif language == "C#" and target == "default" and following == ";":
                matches.append(Match("goto_default", index, index + 2))
            elif target not in ("case", "default") and IDENTIFIER.fullmatch(target) and following == ";":
                matches.append(Match("goto", index, index + 2))
        elif (
            language in ("C#", "Java") and word in ("break", "continue")
            and IDENTIFIER.fullmatch(target) and following == ";"
        ):
            matches.append(Match("labelled_" + word, index, index + 2))

    attributes = list(fallthrough_attributes(words, ends)) if language == "C++" else []
    matches.extend(attributes)
    if language in ("C++", "Java"):
        matches.extend(implicit_matches(words, ends, attributes, language))

    line_breaks = [match.end() for match in re.finditer(r"\r\n|\r|\n", source)]
    for match in sorted(matches, key=lambda item: item.first):
        start, end = tokens[match.first].start, tokens[match.last].end
        target_line = target_source = ""
        if match.target:
            first, last = match.target
            target_start = tokens[first].start
            target_line = bisect_right(line_breaks, target_start) + 1
            target_source = source[target_start:tokens[last].end]
        yield {
            "feature": match.feature,
            "line": bisect_right(line_breaks, start) + 1,
            "end_line": bisect_right(line_breaks, end - 1) + 1,
            "source": source[start:end],
            "target_line": target_line,
            "target_source": target_source,
        }


def count_manifest(repo, folder, repository, spec, manifest):
    paths = [line[2:] for line in manifest.decode("utf-8").split("\n") if line]
    language = spec["cloc_language"]
    totals = Counter()
    with TemporaryDirectory(prefix=".features-", dir=folder) as staging:
        temp = Path(staging)
        with (temp / "feature_occurrences.csv").open("w", encoding="utf-8-sig", newline="") as hits, (
            temp / "feature_files.csv"
        ).open("w", encoding="utf-8-sig", newline="") as files:
            occurrences = csv.DictWriter(hits, [
                "repository", "language", "path", "feature", "line", "end_line",
                "source", "target_line", "target_source",
            ])
            coverage = csv.DictWriter(files, ["repository", "language", "path", *FEATURES])
            occurrences.writeheader()
            coverage.writeheader()
            for path in paths:
                keys = {"repository": repository, "language": language, "path": path}
                counts = Counter()
                try:
                    source = (repo / path).read_bytes().decode("utf-8-sig")
                except UnicodeDecodeError as error:
                    raise ValueError(f"{path}: source is not UTF-8 ({error.reason})") from error
                for hit in find_matches(source, language):
                    occurrences.writerow({**keys, **hit})
                    counts[hit["feature"]] += 1
                coverage.writerow({**keys, **{name: counts[name] for name in FEATURES}})
                totals.update(counts)
        manifest_hash = hashlib.sha256(manifest).hexdigest()
        metadata = {
            "repository": repository, "language": language, "commit": spec["commit"],
            "manifest": "files.txt", "manifest_sha256": manifest_hash, "files_processed": len(paths),
            "python_version": sys.version.split()[0],
            "counter_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "feature_counts": {name: totals[name] for name in FEATURES},
        }
        (temp / "feature_run.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
        for path in temp.iterdir():
            path.replace(folder / path.name)
    return metadata


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repository", choices=corpus.CONFIG["repositories"])
    args = parser.parse_args()
    spec = corpus.CONFIG["repositories"][args.repository]
    repo = corpus.ROOT / "repositories" / args.repository
    folder = corpus.ROOT / "data" / "corpus" / args.repository
    manifest = (folder / "files.txt").read_bytes()
    if manifest != corpus.selected_paths(repo, spec):
        raise ValueError("files.txt differs from the verified M4 source manifest")
    result = count_manifest(repo, folder, args.repository, spec, manifest)
    print(f"{args.repository}: processed {result['files_processed']} manifest files")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        raise SystemExit(str(error))
