
# CS305 - Project 9
## Language Feature Comparison

| Language | Goto | Implicit Fall-through | Labelled Break | Labelled Continue |
|---|---|---|---|---|
| C++17 | Yes | Yes | No | No |
| Java 17 | No (reserved keyword) | Yes (traditional switch) | Yes | Yes |
| JavaScript (Node.js v24.19.0) | No | Yes | Yes | Yes |
| C# 14 | Yes | No | No | No |
| Python 3.9.6 | No | Not applicable | No | No |

## Observed behavior

- C++17 printed both cases with and without `[[fallthrough]]`. The implicit probe emitted a warning with `-Wimplicit-fallthrough`. The explicit probe compiled without that warning.
- Java 17 printed both cases with colon-style labels and only the selected case with arrow-style rules.
- JavaScript printed both cases in the implicit probe. Adding `break` ended the switch after the selected case.
- C# 14 rejected implicit transfer out of a nonempty switch section with CS0163. The explicit probe printed Case 1, Case 2, and Default using `goto case` and `goto default`.
- Python 3.9.6 rejected the `match` syntax probe. The `if/elif/else` alternative printed only the selected branch. Implicit switch fall-through is inapplicable.
- C++ and C# label jumps printed Start and End. Java, JavaScript, and Python rejected the tested `goto` statements.
- In Java and JavaScript, labelled `break` exited both loops after `0,0`. Labelled `continue` produced `0,0` and `1,0` before reaching Done.

## References

- C++: https://eel.is/c++draft/stmt
- Java: https://docs.oracle.com/javase/specs/jls/se17/html/jls-14.html
- JavaScript: https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Statements/label
- C#: https://learn.microsoft.com/en-us/dotnet/csharp/language-reference/statements/jump-statements
- Python: https://docs.python.org/3.9/reference/simple_stmts.html

## M3 verification

Run `python3 probes/run_m3.py` from the project root. The runner validates the runtime output and expected compiler or parser failures. Each language log in `logs/` records the exact commands, unedited combined stdout and stderr, and exit codes. See [tool_versions.log](../logs/tool_versions.log) for version output. Generated binaries and build files use a temporary directory.

| Language | Local tool and version selection |
|---|---|
| C++17 | Apple Clang 21.0.0 via `g++ -std=c++17 -pedantic-errors -Wimplicit-fallthrough` |
| Java 17 | Temurin 17.0.21.1+2 via `javac --release 17` and the installed Java 17 runtime |
| JavaScript | Node.js v24.19.0 via `node --check` and `node` |
| C# 14 | Roslyn 5.12.0-1.26529.118 from .NET SDK 11.0.100 with `-langversion:14.0`, using the installed .NET 11.0.0 reference assemblies and runtime |
| Python 3.9.6 | Installed Python 3.9.6 via `python3 -m py_compile` and `python3` |

The C# 14 labelled-jump probes produced CS9327. Microsoft documents labelled `break` and `continue` for C# 15, which is outside the M3 run. [C# 15 feature specification](https://learn.microsoft.com/en-us/dotnet/csharp/language-reference/proposals/csharp-15.0/labeled-break-continue)

The initial `dotnet build` attempt failed when the SDK tried to write a home-directory setup file. A retry with a temporary CLI home stalled and was interrupted. The completed run invoked the installed Roslyn compiler directly. [First C# attempt](../logs/csharp_first_attempt.log)

The C++ implicit probe contained a second `main` identical to the existing explicit probe. The duplicate was removed before compilation. The pre-existing Java class file was preserved. Each Java run uses the class files built in the temporary directory.
