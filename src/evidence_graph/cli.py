# SPDX-License-Identifier: Apache-2.0
# (c) 2026 norxs Technology LLC
"""Command line.

Exit codes: 0 if everything is in order, 1 if there are findings, 2 if the input cannot be
used.
"""

from __future__ import annotations

import argparse
import io
import sys
from collections.abc import Sequence
from pathlib import Path

from evidence_graph import __version__
from evidence_graph.accept import accept, newer_files
from evidence_graph.check import check_all, check_links
from evidence_graph.errors import InputError
from evidence_graph.fingerprint import Files
from evidence_graph.graph import Graph
from evidence_graph.impact import analyse, changed_files
from evidence_graph.lock import Lock
from evidence_graph.model import PROJECT_FILE, Project, load_project
from evidence_graph.report import (
    as_csv,
    as_markdown,
    as_mermaid,
    as_sarif,
    evidence_states,
    impact_as_json,
    impact_as_text,
)
from evidence_graph.results import read_results

EXIT_OK = 0
EXIT_FINDINGS = 1
EXIT_INPUT = 2


def _write(path: Path, text: str) -> None:
    try:
        path.write_text(text, encoding="utf-8", newline="\n")
    except OSError as error:
        raise InputError(f"{path}: {error.strerror}") from error


def _check(options: argparse.Namespace, project: Project) -> int:
    graph, files = Graph(project), Files(project)
    if options.links_only:
        findings = check_links(project, graph, files)
    else:
        findings = check_all(project, graph, files, Lock.read(project.lock_path))
    for finding in findings:
        print(f"{finding.source}: {finding.rule.value}: {finding.message}")
    if options.sarif:
        _write(options.sarif, as_sarif(findings))
    evidence = sum(project.is_evidence(item) for item in project.items.values())
    print(f"{len(project.items)} items, {evidence} of them evidence: {len(findings)} finding(s)")
    return EXIT_FINDINGS if findings else EXIT_OK


def _accept(options: argparse.Namespace, project: Project) -> int:
    graph, files = Graph(project), Files(project)
    results = read_results(options.results)
    findings = check_links(project, graph, files)
    if findings:
        for finding in findings:
            print(f"{finding.source}: {finding.rule.value}: {finding.message}")
        print("nothing accepted: the links have to be corrected first")
        return EXIT_FINDINGS
    newer = newer_files(project, files, options.results)
    if newer:
        print(f"nothing accepted: modified after the tests: {', '.join(newer)}")
        return EXIT_FINDINGS
    lock, problems = accept(project, graph, files, results)
    lock.write(project.lock_path)
    for problem in problems:
        print(problem)
    print(f"{len(lock.entries)} result(s) accepted, {len(problems)} missing")
    return EXIT_FINDINGS if problems else EXIT_OK


def _impact(options: argparse.Namespace, project: Project) -> int:
    paths = [Path(path).as_posix() for path in options.files]
    if options.since:
        paths += changed_files(project.root, options.since)
    if not paths and not options.package and not options.since:
        raise InputError("name at least one file, --since or --package")
    impact = analyse(project, Graph(project), Files(project), paths, options.package)
    print(impact_as_json(impact) if options.json else impact_as_text(impact), end="")
    return EXIT_OK


def _report(options: argparse.Namespace, project: Project) -> int:
    graph, files, lock = Graph(project), Files(project), Lock.read(project.lock_path)
    states = evidence_states(project, lock, check_all(project, graph, files, lock))
    formats = {"markdown": as_markdown, "csv": as_csv, "mermaid": as_mermaid}
    text = formats[options.format](project, graph, states)
    if options.output:
        _write(options.output, text)
    else:
        print(text, end="")
    return EXIT_OK


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="evidence-graph", description="Finds out which safety evidence a change invalidates."
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument(
        "-C",
        "--directory",
        type=Path,
        default=Path(),
        help=f"directory with {PROJECT_FILE} (default: the current one)",
    )
    commands = parser.add_subparsers(dest="command", required=True)

    check = commands.add_parser("check", help="check links and evidence")
    check.add_argument("--links-only", action="store_true", help="do not look at the evidence")
    check.add_argument("--sarif", type=Path, metavar="FILE", help="write the findings as SARIF")
    check.set_defaults(run=_check)

    accept_ = commands.add_parser("accept", help="accept test results for the present state")
    accept_.add_argument("results", type=Path, nargs="+", help="result files, JUnit XML")
    accept_.set_defaults(run=_accept)

    impact = commands.add_parser("impact", help="show what a change makes necessary")
    impact.add_argument("files", nargs="*", help="changed files, relative to the project")
    impact.add_argument("--since", metavar="REVISION", help="files changed since a Git revision")
    impact.add_argument(
        "--package", action="append", default=[], metavar="NAME", help="third-party package"
    )
    impact.add_argument("--json", action="store_true", help="write JSON")
    impact.set_defaults(run=_impact)

    report = commands.add_parser("report", help="write the traceability matrix")
    report.add_argument("--format", choices=["markdown", "csv", "mermaid"], default="markdown")
    report.add_argument("--output", type=Path, metavar="FILE", help="default: standard output")
    report.set_defaults(run=_report)
    return parser


def main(arguments: Sequence[str] | None = None) -> int:
    """Run the program and return the exit code."""
    options = _parser().parse_args(arguments)
    try:
        project = load_project(options.directory)
        return int(options.run(options, project))
    except InputError as error:
        print(f"evidence-graph: {error}", file=sys.stderr)
        return EXIT_INPUT


def run() -> None:
    """Run the program and end the process.

    The output is UTF-8 on every system, like the files. Windows would otherwise use its code page
    for a redirected output and stop at the first character that is not in it. Bytes of a file name
    that are no text are shown as escape sequences.
    """
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, io.TextIOWrapper):
            stream.reconfigure(encoding="utf-8", errors="backslashreplace")
    sys.exit(main())
