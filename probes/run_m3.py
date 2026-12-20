"""Run each M3 probe in isolation and record its commands and raw output."""

import argparse
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parent.parent
os.chdir(ROOT)

CASES = "Case 1\nCase 2\n"
FIRST = "Case 1\n"
JUMP = "Start\nEnd\n"
BREAK = "0,0\nDone\n"
CONTINUE = "0,0\n1,0\nDone\n"

failures = []
passed = 0


def run(log, *command):
    log.write(("$ " + shlex.join(map(str, command)) + "\n").encode())
    log.flush()
    result = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    log.write(result.stdout)
    log.write(f"[exit {result.returncode}]\n".encode())
    return result


def probe(log, compile_command, execute_command=None, *, output=None, diagnostic=None):
    global passed
    result = run(log, *compile_command)
    if diagnostic:
        success = result.returncode == 1 and re.search(diagnostic, result.stdout) is not None
    elif result.returncode == 0:
        result = run(log, *execute_command)
        success = result.returncode == 0 and result.stdout.replace(b"\r\n", b"\n") == output.encode()
    else:
        success = False
    if success:
        passed += 1
    else:
        failures.append(shlex.join(map(str, compile_command)))


def main(build, log_dir):
    os.environ["LC_ALL"] = "C"
    os.environ["DOTNET_CLI_HOME"] = str(build / "dotnet-home")
    os.environ["DOTNET_CLI_TELEMETRY_OPTOUT"] = "1"
    os.environ["PYTHONPYCACHEPREFIX"] = str(build / "pycache")
    with (log_dir / "tool_versions.log").open("wb") as log:
        for command in [
            ("g++", "--version"), ("javac", "-version"), ("java", "-version"),
            ("node", "--version"), ("dotnet", "--info"), ("python3", "--version"),
        ]:
            result = run(log, *command)
            if result.returncode != 0:
                raise RuntimeError(shlex.join(command))
        if result.stdout.strip() != b"Python 3.9.6":
            raise RuntimeError("M3 requires Python 3.9.6")
        sdk = run(log, "dotnet", "--version").stdout.decode().strip()
        installed = run(log, "dotnet", "--list-sdks").stdout.decode().splitlines()
        sdk_root = next(line.split("[", 1)[1].rstrip("]") for line in installed
                        if line.startswith(sdk + " ["))
        compiler = Path(sdk_root, sdk, "Roslyn", "bincore", "csc.dll")
        if run(log, "dotnet", compiler, "-version").returncode != 0:
            raise RuntimeError("Could not identify the Roslyn compiler version")

    with (log_dir / "cpp.log").open("wb") as log:
        for name, expected in [
            ("goto", JUMP), ("fallthrough", CASES), ("explicit_fallthrough", CASES),
            ("labelled_break", None), ("labelled_continue", None),
        ]:
            binary = build / name
            diagnostic = rb"expected ';' (after|before)" if expected is None else None
            probe(log, ("g++", "-std=c++17", "-pedantic-errors", "-Wimplicit-fallthrough",
                        f"probes/cpp/{name}_test.cpp", "-o", binary),
                  (binary,), output=expected, diagnostic=diagnostic)

    with (log_dir / "java.log").open("wb") as log:
        for name, expected in [
            ("GotoTest", None), ("FallthroughTest", CASES), ("ArrowSwitchTest", FIRST),
            ("LabelledBreakTest", BREAK), ("LabelledContinueTest", CONTINUE),
        ]:
            diagnostic = b"illegal start of expression" if expected is None else None
            probe(log, ("javac", "--release", "17", "-d", build, f"probes/java/{name}.java"),
                  ("java", "-cp", build, name), output=expected, diagnostic=diagnostic)

    with (log_dir / "javascript.log").open("wb") as log:
        for name, expected in [
            ("goto", None), ("fallthrough", CASES), ("switch_break", FIRST),
            ("labelled_break", BREAK), ("labelled_continue", CONTINUE),
        ]:
            source = f"probes/javascript/{name}_test.js"
            diagnostic = b"SyntaxError" if expected is None else None
            probe(log, ("node", "--check", source), ("node", source),
                  output=expected, diagnostic=diagnostic)

    framework_version = "11.0.0"
    references = Path(sdk_root).parent / "packs/Microsoft.NETCore.App.Ref" / framework_version / "ref/net11.0"
    runtime_config = build / "Probe.runtimeconfig.json"
    runtime_config.write_text(json.dumps({"runtimeOptions": {
        "tfm": "net11.0",
        "framework": {"name": "Microsoft.NETCore.App", "version": framework_version},
    }}))
    with (log_dir / "csharp.log").open("wb") as log:
        for name, expected, diagnostic in [
            ("goto", JUMP, None), ("fallthrough", None, b"CS0163"),
            ("explicit_fallthrough", CASES + "Default\n", None),
            ("labelled_break", None, b"CS9327"), ("labelled_continue", None, b"CS9327"),
        ]:
            assembly = build / f"csharp_{name}.dll"
            source = f"probes/csharp/{name}_test.cs"
            probe(log, ("dotnet", compiler, "-nologo", "-langversion:14.0",
                        f"-r:{references / 'System.Runtime.dll'}",
                        f"-r:{references / 'System.Console.dll'}",
                        f"-out:{assembly}", source),
                  ("dotnet", "exec", "--runtimeconfig", runtime_config, assembly),
                  output=expected, diagnostic=diagnostic)

    with (log_dir / "python.log").open("wb") as log:
        for name, expected in [
            ("goto", None), ("match_syntax", None), ("if_elif", FIRST),
            ("labelled_break", None), ("labelled_continue", None),
        ]:
            source = f"probes/python/{name}_test.py"
            diagnostic = b"SyntaxError" if expected is None else None
            probe(log, ("python3", "-m", "py_compile", source), ("python3", source),
                  output=expected, diagnostic=diagnostic)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--log-dir", type=Path, default=ROOT / "logs",
                        help="Write fresh probe logs here (default: project logs/)")
    args = parser.parse_args()
    args.log_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="cs305-m3-") as scratch:
        main(Path(scratch), args.log_dir)
    print(f"{passed} probes matched expectations")
    for command in failures:
        print(f"Unexpected result: {command}")
    raise SystemExit(bool(failures))
