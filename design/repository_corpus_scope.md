# M4 repository and corpus scope

## Proposed snapshots and source roots

| Repository | Stable release tag | Pinned commit | Included roots and extensions |
|---|---|---|---|
| [LLVM](https://github.com/llvm/llvm-project/tree/llvmorg-21.1.0) | `llvmorg-21.1.0` | `3623fe661ae35c6c80ac221f14d85be76aa870f1` | `llvm/include/llvm/` and `llvm/lib/`. `.cpp`, `.cc`, `.cxx`, `.C`, `.h`, `.hh`, `.hpp`, `.hxx`. |
| [.NET Runtime](https://github.com/dotnet/runtime/tree/v10.0.0) | `v10.0.0` | `60629d14374c56f1cb51819049ad1fa529307f8d` | `src/libraries/`. `.cs`. |
| [Apache Tomcat](https://github.com/apache/tomcat/tree/11.0.0) | `11.0.0` | `56e547d387ab49f688c93fe9ca082b1b5d94deed` | `java/`. `.java`. |

Use the first stable release of each proposed series, with one shallow, detached checkout per project. The stable tags give identifiable baselines and the full commit IDs prevent a moved tag or default branch from changing the sample. The releases have different dates. The comparison is between these snapshots, with no common-date or historical claim. The M3 language modes describe the probes. They do not impose compiler modes or a build requirement on the repository snapshots.

The roots target production implementation that can be reviewed by location. LLVM covers its core libraries and interfaces, where included headers can contain executable implementations and templates. This scopes out sibling projects such as Clang, plus LLVM tools and standalone tests. Treat the listed headers in these LLVM roots as C++ by convention. Skip lowercase `.c`, LLVM IR, TableGen, and ambiguous `.inc` fragments. The .NET scope covers the managed libraries and shared library code. Runtime engines, installer, separate tools and tests are outside that root. Exclude library `ref` directories because they contain API surfaces rather than implementation. Tomcat's `java/` holds the server and API packages. Its root-level tests, build tooling, web applications, examples and documentation are outside the selection.

## Inclusion and exclusion rules

The executable rules are in `corpus_scope.json`. Apply them to regular tracked files at the pinned commit. This excludes submodules, symlinks, untracked downloads and local build output. Repository paths and extensions are case-sensitive. Directory-name exclusions and generated filename suffixes are case-insensitive.

| Category | Rule and reason |
|---|---|
| Tests and non-production code | Exclude test, benchmark, fuzzing, example and sample trees through the source roots and listed directory names. These often introduce control-flow cases to exercise tooling or behavior. LLVM's `Testing` trees are explicitly excluded because they contain test-support code under normal library roots. |
| Documentation | Exclude documentation trees and non-source extensions. Keep comments in source files so the syntax and original line positions remain intact. cloc accounts for comments separately. |
| Generated code | Exclude generated directories, the configured C# filename suffixes, and files with an explicit generated-file marker in the first 40 lines. This catches checked-in sources such as JavaCC parser output without excluding entire parser directories containing handwritten code. A handwritten generator is eligible when it meets the other rules. |
| Third-party code | Exclude named vendor directories and the explicit upstream imports in the config. Those include LLVM's BLAKE3 directory and xxHash implementation, the copied ASP.NET Core subtree in .NET libraries, and Tomcat's BCEL package. This avoids attributing those imports to the host project. |
| Empty and repeated files | Exclude zero-byte placeholders because cloc 2.12 skips them. Keep blank-only and comment-only files when cloc reports them with zero code lines. Count distinct tracked paths individually even if their contents are identical. |

The generated and third-party filters are reproducible heuristics. Unmarked generated files, adapted third-party fragments, and atypically located tests can survive. Review ambiguous paths before freezing the corpus. Record any approved exceptions in the JSON with a reason in this file, then regenerate the shared manifest. Relevant upstream references include [LLVM's BLAKE3 directory](https://github.com/llvm/llvm-project/tree/llvmorg-21.1.0/llvm/lib/Support/BLAKE3), [LLVM's xxHash implementation](https://github.com/llvm/llvm-project/blob/llvmorg-21.1.0/llvm/lib/Support/xxhash.cpp), [.NET's ASP.NET Core subtree](https://github.com/dotnet/runtime/tree/v10.0.0/src/libraries/Common/src/System/Net/Http/aspnetcore), [.NET Runtime third-party notices](https://github.com/dotnet/runtime/blob/v10.0.0/THIRD-PARTY-NOTICES.TXT), [Tomcat's BCEL package](https://github.com/apache/tomcat/tree/11.0.0/java/org/apache/tomcat/util/bcel), and [Tomcat's generated EL parser](https://github.com/apache/tomcat/blob/11.0.0/java/org/apache/el/parser/ELParser.java).

## Setup for Eren

Use Git, Python 3.9 or later, and cloc **2.12** on macOS or Linux. Check `git --version`, `python3 --version` and `cloc --version`. If the package manager supplies another cloc version, use the standalone Perl script from the pinned upstream release and place it on your PATH as `cloc`. [cloc 2.12 release](https://github.com/AlDanial/cloc/releases/tag/v2.12)

From the project directory, after the group approves the scope:

```sh
cd ~/Desktop/CS305-Project9
for repo in llvm runtime tomcat; do
  python3 design/corpus.py setup "$repo" || break
done
```

Setup fetches the named release tag, verifies the commit, and checks it out in `repositories/<repo>/`. It reuses an existing checkout only when its origin, tag, commit, and tracked worktree pass verification. If a fetch leaves a partial directory, move that directory aside before retrying. The checkout uses `core.autocrlf=false`, and manifest preparation verifies candidate file bytes against the pinned Git blobs so a checkout filter or line-ending conversion cannot silently change the input.

## Measurement contract for the official run

The following commands are for Eren's later run. They were checked on local fixtures only.

```sh
for repo in llvm runtime tomcat; do
  python3 design/corpus.py manifest "$repo" || break
  python3 design/corpus.py loc "$repo" || break
done
```

- `manifest` produces `data/corpus/<repo>/files.txt`, one sorted, repository-relative path per line. Both cloc and the feature counter must read this file and open paths relative to the checkout root. The feature counter must process every listed path, including files with zero matches, and record the per-file coverage. Compare the reported path set with the manifest and fail the run if either missing or extra paths appear. Verify the input again with `python3 design/corpus.py verify <repo>` before feature counting. Keep the manifest and record its SHA-256 in the run record so both outputs can be tied to the same list.
- `loc` uses cloc's physical source-line `code` field as the denominator, excluding blank and comment-only lines by cloc's language rules. It supplies the manifest via `--list-file`, forces the configured language for each target extension, disables content deduplication and per-file timeouts, and uses an empty local cloc config to avoid user-specific defaults.
- Keep the command, per-file JSON, ignored-file diagnostics if emitted, and stderr under `data/corpus/<repo>/`. The wrapper requires exact path-set equality and checks that the code total equals the sum of the per-file values. If cloc or the feature counter cannot process a listed file, resolve the discrepancy before using the results. Any approved exclusion must be applied in the shared config and both measurements rerun.

[cloc 2.12 options and counting behavior](https://github.com/AlDanial/cloc/blob/v2.12/README.md#options)

## Group decisions before the official run

1. Approve the release series and first-stable-release rule. A common-date sample would require new pins.
2. Approve the production roots, especially LLVM core and the .NET managed-library subset, plus the inclusion of LLVM headers and exclusion of `.inc` files, tests, examples and .NET reference assemblies.
3. Approve the generated-file rules and vendor exclusions. Agree on how to handle additional imports or fixtures identified during the scope review.
4. Approve cloc 2.12 physical code lines as the denominator and the one-count-per-tracked-path rule. Freeze the config and manifest before accepting official outputs.
