# SPDX-License-Identifier: Apache-2.0
# (c) 2026 norxs Technology LLC
"""Checks of the links and of the evidence."""

from __future__ import annotations

import enum
from collections.abc import Mapping
from dataclasses import dataclass

from evidence_graph.fingerprint import Files
from evidence_graph.graph import Graph
from evidence_graph.lock import Lock
from evidence_graph.model import Item, Project


class Rule(enum.Enum):
    """Kinds of finding. The value is the name that reports show."""

    UNKNOWN_PARENT = "unknown-parent"
    WRONG_PARENT = "wrong-parent"
    MISSING_PARENT = "missing-parent"
    MISSING_CHILD = "missing-child"
    CYCLE = "cycle"
    NO_FILE = "no-file"
    SHARED_RESULT = "shared-result"
    MISSING_EVIDENCE = "missing-evidence"
    STALE_EVIDENCE = "stale-evidence"
    ORPHANED_EVIDENCE = "orphaned-evidence"


RULE_TEXTS: Mapping[Rule, str] = {
    Rule.UNKNOWN_PARENT: "An item names a parent that does not exist.",
    Rule.WRONG_PARENT: "An item names a parent of a kind that the project does not permit.",
    Rule.MISSING_PARENT: "An item is not derived from anything.",
    Rule.MISSING_CHILD: "An item is not covered by a kind of item that the project requires.",
    Rule.CYCLE: "An item is derived from itself.",
    Rule.NO_FILE: "A pattern of an item matches no file.",
    Rule.SHARED_RESULT: "Two items use the same test case as evidence.",
    Rule.MISSING_EVIDENCE: "No result has been accepted for an item that needs one.",
    Rule.STALE_EVIDENCE: "Something has changed since the result was accepted.",
    Rule.ORPHANED_EVIDENCE: "The lock file has a result for an item that does not exist.",
}


@dataclass(frozen=True)
class Finding:
    """One problem."""

    rule: Rule
    item: str
    source: str
    """File that has to be corrected or looked at."""
    message: str


def _check_parents(project: Project, graph: Graph, item: Item) -> list[Finding]:
    """Check that an item is derived from something, and from the right kinds."""
    kind = project.kinds[item.kind]
    findings = []
    for parent in item.parents:
        if parent not in project.items:
            rule, message = Rule.UNKNOWN_PARENT, f"{item.id}: there is no {parent}"
        elif project.items[parent].kind not in kind.parents:
            other = project.items[parent].kind
            rule = Rule.WRONG_PARENT
            message = f"{item.id}: a {item.kind} cannot be derived from {parent}, a {other}"
        else:
            continue
        findings.append(Finding(rule, item.id, item.source, message))
    if kind.parents and not graph.parents[item.id]:
        message = f"{item.id}: not derived from any {' or '.join(kind.parents)}"
        findings.append(Finding(Rule.MISSING_PARENT, item.id, item.source, message))
    return findings


def _check_children(project: Project, graph: Graph, item: Item) -> list[Finding]:
    """Check that an item is covered by all kinds of item that the project requires."""
    present = {project.items[child].kind for child in graph.children[item.id]}
    return [
        Finding(
            Rule.MISSING_CHILD,
            item.id,
            item.source,
            f"{item.id}: no {wanted} covers this {item.kind}",
        )
        for wanted in project.kinds[item.kind].children
        if wanted not in present
    ]


def _check_results(project: Project) -> list[Finding]:
    """Check that no test case is the evidence of two items."""
    findings = []
    owners: dict[str, str] = {}
    for item in project.items.values():
        if item.result:
            first = owners.setdefault(item.result, item.id)
            if first != item.id:
                message = f"{item.id}: the test case {item.result} is the evidence of {first}"
                findings.append(Finding(Rule.SHARED_RESULT, item.id, item.source, message))
    return findings


def check_links(project: Project, graph: Graph, files: Files) -> list[Finding]:
    """Check that all items are linked as the project requires."""
    findings: list[Finding] = []
    for item in project.items.values():
        findings += _check_parents(project, graph, item)
        findings += _check_children(project, graph, item)
        findings += [
            Finding(Rule.NO_FILE, item.id, item.source, f"{item.id}: no file matches {pattern}")
            for pattern, matches in files.of(item).items()
            if not matches
        ]
    findings += _check_results(project)
    findings += [
        Finding(Rule.CYCLE, i, project.items[i].source, f"{i}: derived from itself")
        for i in graph.cycles()
    ]
    return findings


def current_inputs(project: Project, graph: Graph, files: Files, item: Item) -> dict[str, str]:
    """Return the present fingerprints of everything a piece of evidence depends on."""
    return {i: files.fingerprint(project.items[i]) for i in sorted(graph.inputs(item))}


def describe_changes(accepted: Mapping[str, str], current: Mapping[str, str]) -> str:
    """Name the inputs that differ."""
    parts = []
    changed = sorted(i for i in accepted.keys() & current.keys() if accepted[i] != current[i])
    added = sorted(current.keys() - accepted.keys())
    removed = sorted(accepted.keys() - current.keys())
    for title, names in (("changed", changed), ("new", added), ("removed", removed)):
        if names:
            parts.append(f"{title}: {', '.join(names)}")
    return "; ".join(parts)


def check_evidence(project: Project, graph: Graph, files: Files, lock: Lock) -> list[Finding]:
    """Check that each result was accepted for the present state."""
    findings = []
    for item in project.items.values():
        if not project.is_evidence(item):
            continue
        accepted = lock.entries.get(item.id)
        if accepted is None:
            findings.append(
                Finding(
                    Rule.MISSING_EVIDENCE, item.id, item.source, f"{item.id}: no accepted result"
                )
            )
            continue
        current = current_inputs(project, graph, files, item)
        if accepted != current:
            findings.append(
                Finding(
                    Rule.STALE_EVIDENCE,
                    item.id,
                    item.source,
                    f"{item.id}: has to be repeated ({describe_changes(accepted, current)})",
                )
            )
    lock_name = files.relative(project.lock_path)
    for identifier in sorted(lock.entries):
        known = project.items.get(identifier)
        if known is None or not project.is_evidence(known):
            findings.append(
                Finding(
                    Rule.ORPHANED_EVIDENCE,
                    identifier,
                    lock_name,
                    f"{identifier}: the lock file has a result, the project has no such item",
                )
            )
    return findings


def check_all(project: Project, graph: Graph, files: Files, lock: Lock) -> list[Finding]:
    """Run all checks."""
    return check_links(project, graph, files) + check_evidence(project, graph, files, lock)
