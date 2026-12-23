#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
# (c) 2026 norxs Technology LLC
"""Runs all checks of the tool and writes docs/test-report.md from their results.

Every number in the report comes from a run that this program has just done. The mutation check
takes longer; its results are read from a file of tools/mutate.py, and the file is refused if the
sources have changed since.

Usage: make_report.py --mutants FILE [--python PROGRAM ...] [--repeat N]

--python names further Python interpreters with pytest and pytest-cov. The report gets one row for
each. The interpreter that runs this program is always the first.

Exit code 0: every check has passed. 1: at least one has not. The report is written either way.
"""

from __future__ import annotations

import argparse
import datetime
import json
import os
import pathlib
import platform
import subprocess
import sys
import time
import tomllib
import xml.etree.ElementTree as ET
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass

from mutate import explanations, tree_digest

ROOT = pathlib.Path(__file__).resolve().parent.parent
BEGIN = "<!-- results: written by tools/make_report.py -->"
END = "<!-- end of results -->"


@dataclass(frozen=True)
class TestRun:
    """Result of all tests with one interpreter."""

    python: str
    cases: Counter[str]
    failed: int
    passed: bool
    coverage: dict[str, tuple[int, int]]
    results: pathlib.Path


def run(command: Sequence[object], **environment: str) -> subprocess.CompletedProcess[str]:
    """Run a command in the repository."""
    return subprocess.run(
        [str(part) for part in command],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
        env={**os.environ, "PYTHONPATH": str(ROOT / "src"), **environment},
    )


def run_tests(python: str, work: pathlib.Path) -> TestRun:
    """Run the tests with one interpreter and measure statements and branches."""
    results, coverage = work / "results.xml", work / "coverage.json"
    command = [
        python,
        "-m",
        "pytest",
        "-q",
        "--cov",
        f"--cov-report=json:{coverage}",
        f"--junit-xml={results}",
    ]
    outcome = run(command, COVERAGE_FILE=str(work / "coverage"))
    totals = json.loads(coverage.read_text(encoding="utf-8"))["totals"]
    cases = list(ET.parse(results).iter("testcase"))
    failed = [case for case in cases if len(case) > 0]
    return TestRun(
        python=run([python, "--version"]).stdout.strip(),
        cases=Counter(str(case.get("classname")).rsplit(".", 1)[1] for case in cases),
        failed=len(failed),
        passed=outcome.returncode == 0 and not failed,
        coverage={
            "statements": (totals["covered_lines"], totals["num_statements"]),
            "branches": (totals["covered_branches"], totals["num_branches"]),
        },
        results=results,
    )


def measure_large_project(work: pathlib.Path) -> tuple[int, float]:
    """Check a project with thousands of items. Return their number and the seconds."""
    size = 1000
    root = work / "large"
    root.mkdir(exist_ok=True)
    lines = ["[[goal]]\nid = 'G'\ntitle = 'goal'\n"]
    cases = []
    for i in range(size):
        (root / f"f{i}.c").write_text(f"{i}\n", encoding="utf-8")
        lines.append(f"[[requirement]]\nid = 'R{i}'\ntitle = 'r'\nparents = ['G']\n")
        lines.append(
            f"[[design]]\nid = 'D{i}'\ntitle = 'd'\nparents = ['R{i}']\nfiles = ['f{i}.c']\n"
        )
        lines.append(f"[[test]]\nid = 'T{i}'\ntitle = 't'\nparents = ['R{i}']\nresult = 't{i}'\n")
        cases.append(f'<testcase name="t{i}"/>')
    (root / "items.toml").write_text("".join(lines), encoding="utf-8")
    (root / "evidence.toml").write_text(
        "[project]\nname = 'large'\nitems = ['items.toml']\nlock = 'lock'\n[kinds.goal]\n"
        "[kinds.requirement]\nparents = ['goal']\n[kinds.design]\nparents = ['requirement']\n"
        "[kinds.test]\nparents = ['requirement']\nresult = true\n",
        encoding="utf-8",
    )
    (root / "results.xml").write_text(f"<testsuite>{''.join(cases)}</testsuite>", encoding="utf-8")
    tool = [sys.executable, "-m", "evidence_graph", "-C", root]
    accepted = run([*tool, "accept", root / "results.xml"])
    start = time.monotonic()
    checked = run([*tool, "check"])
    seconds = time.monotonic() - start
    if accepted.returncode != 0 or checked.returncode != 0:
        raise RuntimeError(accepted.stdout + checked.stdout + checked.stderr)
    return 3 * size + 1, seconds


def replace_between(text: str, content: str) -> str:
    """Replace the part of the README that this program writes."""
    start, end = text.index(BEGIN) + len(BEGIN), text.index(END)
    return f"{text[:start]}\n{content}\n{text[end:]}"


def main() -> int:
    """Run all checks and write the report."""
    parser = argparse.ArgumentParser(description="Runs all checks and writes docs/test-report.md.")
    parser.add_argument(
        "--mutants", type=pathlib.Path, required=True, help="result file of tools/mutate.py"
    )
    parser.add_argument("--python", nargs="*", default=[], help="further interpreters")
    parser.add_argument("--repeat", type=int, default=10, help="repeated runs of all tests")
    parser.add_argument(
        "--work", type=pathlib.Path, default=ROOT / "build", help="directory for results"
    )
    options = parser.parse_args()
    options.work.mkdir(parents=True, exist_ok=True)
    failures: list[str] = []

    runs = []
    for python in [*options.python, sys.executable]:
        runs.append(run_tests(python, options.work))
        print(f"{runs[-1].python}: {'passed' if runs[-1].passed else 'FAILED'}", flush=True)
        if not runs[-1].passed:
            failures.append(f"tests with {runs[-1].python}")
    last = runs[-1]
    runs.sort(key=lambda entry: [int(part) for part in entry.python.split()[1].split(".")])
    cases = sum(last.cases.values())

    repeated = sum(
        run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"]).returncode == 0
        for _ in range(options.repeat)
    )
    if repeated != options.repeat:
        failures.append("repeated runs")

    static = {
        "ruff check": ["ruff", "check", "."],
        "ruff format": ["ruff", "format", "--check", "."],
        "mypy, strict": ["mypy"],
    }
    outcomes = {name: run(command).returncode == 0 for name, command in static.items()}
    failures += [name for name, passed in outcomes.items() if not passed]

    tool = [sys.executable, "-m", "evidence_graph"]
    accepted = run([*tool, "accept", last.results])
    own = run([*tool, "check"])
    if accepted.returncode != 0 or own.returncode != 0:
        failures.append("the tool applied to itself")
    run([*tool, "report", "--output", ROOT / "docs" / "traceability.md"])

    content = json.loads(options.mutants.read_text(encoding="utf-8"))
    if content["tree"] != tree_digest():
        failures.append("the mutation check was made with other sources")
    known = explanations()
    survivors = [m for m in content["mutants"] if m["result"] == "survived"]
    unexplained = [m for m in survivors if m["key"] not in known]
    if unexplained:
        failures.append(f"{len(unexplained)} planted errors were not found")
    total = len(content["mutants"])

    items = tomllib.loads((ROOT / "evidence" / "items.toml").read_text(encoding="utf-8"))
    large_items, large_seconds = measure_large_project(options.work)
    version = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"][
        "version"
    ]
    coverage = ", ".join(
        f"{100 * done // count} % of {count} {name}"
        for name, (done, count) in last.coverage.items()
    )
    summary = f"""
| Check | Result |
|---|---|
| Tests | {cases - last.failed} of {cases} passed, with each of {", ".join(r.python for r in runs)} |
| Coverage of `src/` | {coverage} |
| Planted errors | {total - len(survivors)} of {total} found, {len(survivors) - len(unexplained)} without an effect, {len(unexplained)} not found |
| ruff, mypy in strict mode | {"0 findings" if all(outcomes.values()) else "**findings**"} |
| The tool applied to itself | {own.stdout.splitlines()[-1] if own.stdout else "**failed**"} |
"""

    lines = [
        f"""\
# Test report: evidence-graph

| | |
|---|---|
| **Document** | EVG-TR-001 |
| **Version under test** | {version} |
| **SHA-256 over sources and tests** | `{tree_digest()}` |
| **Date of the runs** | {datetime.datetime.now(datetime.UTC):%Y-%m-%d %H:%M} UTC |
| **Host** | {platform.system()} {platform.machine()} |

This report is written by `tools/make_report.py` from the results of the runs. Section 6 says what
was not tested, section 7 is for the review.

## 1. Result

{"**Every check has passed.**" if not failures else f"**{len(failures)} check(s) have failed.**"}
{summary}"""
    ]
    lines += [f"- Failed: {failure}" for failure in failures]
    lines.append("## 2. Tests\n\n| Interpreter | Cases | Result |\n|---|---:|---|")
    for entry in runs:
        lines.append(
            f"| {entry.python} | {sum(entry.cases.values())} | {'passed' if entry.passed else '**failed**'} |"
        )
    lines.append(
        f"\nAll tests were repeated {options.repeat} times with {last.python}; {repeated} runs passed.\n"
    )
    lines.append("| Requirement | Verified by | Cases |\n|---|---|---:|")
    for requirement in items["requirement"]:
        for test in items["test"]:
            if requirement["id"] in test["parents"]:
                name = test["result"].split(".")[1]
                lines.append(
                    f"| {requirement['id']} {requirement['title']} | `tests/{name}.py` | {last.cases[name]} |"
                )
    lines.append(
        """
Two tests compare the tool with itself or with the system instead of with written expectations:

- In 60 random projects, each file is changed once. The impact analysis has to name exactly the
  tests whose fingerprints change.
- The comparison of names with patterns has to agree with the file search of Python.

## 3. Coverage

| Kind | Covered | Existing |
|---|---:|---:|"""
    )
    for name, (done, count) in last.coverage.items():
        lines.append(f"| {name.capitalize()} | {done} | {count} |")
    lines.append(
        """
## 4. Static checks

| Check | Result |
|---|---|"""
    )
    lines += [
        f"| {name} | {'no finding' if passed else '**findings**'} |"
        for name, passed in outcomes.items()
    ]
    lines.append(
        """
## 5. Planted errors

`tools/mutate.py` changes one place at a time: a comparison, `and` and `or`, `not`, a constant, or a
call that is left out. The tests have to notice each change.

| Module | Planted | Found | Without effect |
|---|---:|---:|---:|"""
    )
    for name in sorted({m["file"] for m in content["mutants"]}):
        planted = sum(m["file"] == name for m in content["mutants"])
        survived = sum(m["file"] == name for m in survivors)
        lines.append(f"| `{name}` | {planted} | {planted - survived} | {survived} |")
    lines.append(
        f"""
[mutants.md](mutants.md) explains each change that has no effect.

## 6. What was not tested

- The tests ran on Linux. Windows and macOS were not tried.
- The largest project was generated: {large_items:,} items, checked in {large_seconds:.1f} s. No real project of
  this size was tried.
- Result files were written by the tests in the form of CTest and pytest. Both were also read from
  real runs: CTest from safety-tracing-log, pytest from this repository. Other programs were not
  tried.
- The tool is not qualified for a safety project.

## 7. Review

The fields are empty until a person has done the work.

| Step | Name | Qualification | Date | Result |
|---|---|---|---|---|
| Review of the source code | | | | |
| Review of requirements and tests | | | | |
| Release of this report | | | | |
"""
    )
    (ROOT / "docs" / "test-report.md").write_text("\n".join(lines), encoding="utf-8")
    readme = ROOT / "README.md"
    readme.write_text(
        replace_between(readme.read_text(encoding="utf-8"), summary), encoding="utf-8"
    )
    print(f"{len(failures)} failed check(s)", *failures, sep="\n  ")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
