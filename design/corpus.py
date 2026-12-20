"""Prepare a pinned M4 corpus or check the cloc input and output file sets."""

import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import shlex
import subprocess

ROOT = Path(__file__).resolve().parents[1]
CONFIG = json.loads((ROOT / "design/corpus_scope.json").read_text(encoding="utf-8"))


def git(repo, *args):
    command = ["git", "-C", str(repo), *args]
    return subprocess.check_output(command)


def within(path, prefixes):
    return any(path == prefix or path.startswith(prefix + "/") for prefix in prefixes)


def check_snapshot(repo, spec):
    for ref in ("HEAD", f"refs/tags/{spec['tag']}"):
        commit = git(repo, "rev-parse", f"{ref}^{{commit}}").decode().strip()
        if commit != spec["commit"]:
            raise ValueError(f"{repo.name}: {ref} resolved to {commit}, expected {spec['commit']}")
    if git(repo, "status", "--porcelain", "--untracked-files=no"):
        raise ValueError(f"{repo.name}: tracked files have local changes")
    origin = git(repo, "remote", "get-url", "origin").decode().strip()
    if origin != spec["url"]:
        raise ValueError(f"{repo.name}: unexpected origin {origin}")


def setup(repo, spec):
    if not repo.exists():
        repo.mkdir(parents=True)
        git(repo, "init", "--quiet")
        git(repo, "config", "core.autocrlf", "false")
        git(repo, "remote", "add", "origin", spec["url"])
        tag_ref = f"refs/tags/{spec['tag']}"
        git(repo, "fetch", "--quiet", "--depth=1", "--no-tags", "origin", f"{tag_ref}:{tag_ref}")
        commit = git(repo, "rev-parse", f"{tag_ref}^{{commit}}").decode().strip()
        if commit != spec["commit"]:
            raise ValueError(f"{repo.name}: fetched tag resolved to {commit}, expected {spec['commit']}")
        git(repo, "checkout", "--quiet", "--detach", commit)
    check_snapshot(repo, spec)
    print(f"{repo.name}: {spec['commit']}")


def selected_paths(repo, spec):
    check_snapshot(repo, spec)
    excluded_dirs = set(CONFIG["excluded_directory_names"])
    excluded_dirs.update(spec.get("exclude_directory_names", []))
    generated_name = tuple(CONFIG["generated_filename_suffixes"])
    generated_header = re.compile(CONFIG["generated_header_regex"], re.IGNORECASE)
    entries = git(repo, "ls-tree", "-r", "-z", "HEAD", "--", *spec["roots"])
    paths = []
    for entry in entries.split(b"\0"):
        if not entry:
            continue
        metadata, raw_path = entry.split(b"\t", 1)
        mode, _, blob = metadata.split()
        if mode not in (b"100644", b"100755"):
            continue
        path = raw_path.decode("utf-8")
        relative = PurePosixPath(path)
        if relative.suffix not in spec["extensions"] or within(path, spec["exclude_paths"]):
            continue
        if (
            excluded_dirs.intersection(part.lower() for part in relative.parts[:-1])
            or relative.name.lower().endswith(generated_name)
        ):
            continue
        if any(char in path for char in '\r\n\t"\\') or path != path.rstrip():
            raise ValueError(f"Cannot safely represent path in cloc inputs: {path!r}")
        source = repo / path
        if not source.is_file() or source.is_symlink():
            raise ValueError(f"Expected a regular checkout file at {path}")
        content = source.read_bytes()
        git_blob = hashlib.sha1(f"blob {len(content)}\0".encode() + content).hexdigest()
        if git_blob != blob.decode():
            raise ValueError(f"Checkout bytes differ from the pinned Git blob at {path}")
        if not content:
            continue
        header = content.decode("utf-8-sig", errors="replace").splitlines()[:CONFIG["generated_header_lines"]]
        if not any(generated_header.search(line) for line in header):
            paths.append(raw_path)
    if not paths:
        raise ValueError(f"No source files selected for {repo.name}")
    return b"".join(b"./" + path + b"\n" for path in sorted(paths))


def count_lines(repo, spec, folder, manifest, expected_paths):
    version = subprocess.check_output(["cloc", "--version"], text=True).strip()
    if version != CONFIG["cloc_version"]:
        raise ValueError(f"Expected cloc {CONFIG['cloc_version']}, got {version}")
    config_file = folder / "cloc-options.txt"
    config_file.write_text("", encoding="utf-8")
    command = [
        "cloc", f"--config={config_file}", f"--list-file={manifest}", "--skip-uniqueness",
        "--by-file", "--json", "--timeout=0", f"--ignored={folder / 'cloc-ignored.json'}",
    ]
    command.extend(f"--force-lang={spec['cloc_language']},{ext[1:]}" for ext in spec["extensions"])
    (folder / "cloc-command.txt").write_text(
        f"cd {shlex.quote(str(repo))}\n{shlex.join(command)}\n", encoding="utf-8"
    )
    with (folder / "cloc-stderr.log").open("wb") as errors:
        result = subprocess.run(command, cwd=repo, stdout=subprocess.PIPE, stderr=errors)
    (folder / "cloc-by-file.json").write_bytes(result.stdout)
    result.check_returncode()
    rows = json.loads(result.stdout)
    observed = {name.removeprefix("./"): row for name, row in rows.items()
                if name not in ("header", "SUM")}
    expected = {line.removeprefix("./") for line in expected_paths.decode("utf-8").split("\n") if line}
    if observed.keys() != expected:
        missing = sorted(expected - observed.keys())
        extra = sorted(observed.keys() - expected)
        raise ValueError(f"cloc file set differs. Missing: {missing[:10]}. Extra: {extra[:10]}.")
    if any(row["language"] != spec["cloc_language"] for row in observed.values()):
        raise ValueError("cloc reported a file under the wrong language")
    if len(expected) != rows["SUM"]["nFiles"] or sum(row["code"] for row in observed.values()) != rows["SUM"]["code"]:
        raise ValueError("cloc totals do not match the verified per-file rows")
    print(f"{repo.name}: verified {len(expected)} files against cloc output")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("setup", "manifest", "verify", "loc"))
    parser.add_argument("repository", choices=CONFIG["repositories"])
    args = parser.parse_args()
    spec = CONFIG["repositories"][args.repository]
    repo = ROOT / "repositories" / args.repository
    if args.action == "setup":
        setup(repo, spec)
        return
    expected_paths = selected_paths(repo, spec)
    folder = ROOT / "data" / "corpus" / args.repository
    manifest = folder / "files.txt"
    if args.action == "manifest":
        folder.mkdir(parents=True, exist_ok=True)
        manifest.write_bytes(expected_paths)
        print(f"{manifest}: {len(expected_paths.splitlines())} files")
    elif manifest.read_bytes() != expected_paths:
        raise ValueError(f"{manifest} differs from the current pinned scope")
    elif args.action == "loc":
        count_lines(repo, spec, folder, manifest, expected_paths)
    else:
        print(f"{manifest}: verified against pinned scope")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        raise SystemExit(str(error))
