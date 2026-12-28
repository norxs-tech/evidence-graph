# SPDX-License-Identifier: Apache-2.0
# (c) 2026 norxs Technology LLC
"""Acceptance of test results as evidence for the present state."""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path

from evidence_graph.check import current_inputs
from evidence_graph.errors import InputError
from evidence_graph.fingerprint import Files
from evidence_graph.graph import Graph
from evidence_graph.lock import Lock
from evidence_graph.model import Project
from evidence_graph.results import Outcome, Results


def newer_files(project: Project, files: Files, result_files: Iterable[Path]) -> list[str]:
    """Return the files that were modified after the oldest result file.

    A result that is older than the code it tests says nothing about that code. The files with
    the items count as well, because a requirement may have changed after the test. A file that
    is modified while the tests run is not noticed.
    """
    try:
        oldest = min(path.stat().st_mtime_ns for path in result_files)
        paths = {
            path
            for item in project.items.values()
            for matches in files.of(item).values()
            for path in matches
        }
        paths |= {project.root / item.source for item in project.items.values()}
        return sorted(files.relative(p) for p in paths if p.stat().st_mtime_ns > oldest)
    except OSError as error:
        raise InputError(str(error)) from error


def accept(
    project: Project, graph: Graph, files: Files, results: Results
) -> tuple[Lock, list[str]]:
    """Build a new lock from the results.

    Only passed results are taken over. Items without a passed result lose their entry, even
    if an older result was accepted before.

    Returns:
        The lock and one line for each item that is not in it.

    """
    entries = {}
    problems = []
    for item in project.items.values():
        if not project.is_evidence(item):
            continue
        outcome = results.outcome(item.result)
        if outcome is Outcome.PASSED:
            entries[item.id] = current_inputs(project, graph, files, item)
        elif outcome is None:
            problems.append(f"{item.id}: the results have no test case {item.result}")
        else:
            problems.append(f"{item.id}: the test case {item.result} has {outcome.value}")
    return Lock(entries), problems
