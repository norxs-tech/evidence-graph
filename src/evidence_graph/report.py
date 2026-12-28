# SPDX-License-Identifier: Apache-2.0
# (c) 2026 norxs Technology LLC
"""Output formats: Markdown, CSV, Mermaid and SARIF."""

from __future__ import annotations

import csv
import io
import json
from collections.abc import Iterable, Mapping
from typing import Any

from evidence_graph import __version__
from evidence_graph.check import RULE_TEXTS, Finding, Rule
from evidence_graph.graph import Graph
from evidence_graph.impact import Impact
from evidence_graph.lock import Lock
from evidence_graph.model import Item, Project


def evidence_states(project: Project, lock: Lock, findings: Iterable[Finding]) -> dict[str, str]:
    """Return "valid", "stale" or "missing" for each piece of evidence."""
    stale = {f.item for f in findings if f.rule is Rule.STALE_EVIDENCE}
    states = {}
    for item in project.items.values():
        if project.is_evidence(item):
            if item.id not in lock.entries:
                states[item.id] = "missing"
            else:
                states[item.id] = "stale" if item.id in stale else "valid"
    return states


def _cell(text: str) -> str:
    """Escape a text for a cell of a Markdown table."""
    return " ".join(text.split()).replace("|", "\\|")


def _children_by_kind(project: Project, graph: Graph, item: Item) -> dict[str, list[Item]]:
    result: dict[str, list[Item]] = {}
    for child in graph.children[item.id]:
        other = project.items[child]
        result.setdefault(other.kind, []).append(other)
    return result


def matrix(project: Project, graph: Graph, states: Mapping[str, str]) -> list[dict[str, str]]:
    """Return one row per item that is neither evidence nor design at the end of a chain."""
    rows = []
    for item in project.items.values():
        kind = project.kinds[item.kind]
        if kind.has_result or not kind.children:
            continue
        children = _children_by_kind(project, graph, item)
        row = {
            "id": item.id,
            "kind": item.kind,
            "title": item.title,
            "parents": ", ".join(item.parents),
        }
        for wanted in kind.children:
            row[wanted] = ", ".join(
                f"{c.id} ({states[c.id]})" if c.id in states else c.id
                for c in children.get(wanted, [])
            )
        rows.append(row)
    return rows


def as_markdown(project: Project, graph: Graph, states: Mapping[str, str]) -> str:
    """Write one table per kind."""
    lines = [f"# Traceability of {project.name}", ""]
    counts = {name: list(states.values()).count(name) for name in ("valid", "stale", "missing")}
    lines.append(
        f"Evidence: {counts['valid']} valid, {counts['stale']} stale, {counts['missing']} missing."
    )
    rows = matrix(project, graph, states)
    for kind in project.kinds.values():
        selected = [row for row in rows if row["kind"] == kind.name]
        if not selected:
            continue
        columns = ["id", "title", *(["parents"] if kind.parents else []), *kind.children]
        lines += ["", f"## {kind.name.capitalize()}", ""]
        lines.append("| " + " | ".join(columns) + " |")
        lines.append("|" + "---|" * len(columns))
        lines += ["| " + " | ".join(_cell(row[c]) for c in columns) + " |" for row in selected]
    return "\n".join(lines) + "\n"


def as_csv(project: Project, graph: Graph, states: Mapping[str, str]) -> str:
    """Write one row per link between two items."""
    stream = io.StringIO()
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(["parent", "parent kind", "child", "child kind", "child title", "evidence"])
    for item in project.items.values():
        for child in graph.children[item.id]:
            other = project.items[child]
            writer.writerow(
                [item.id, item.kind, other.id, other.kind, other.title, states.get(other.id, "")]
            )
    return stream.getvalue()


def as_mermaid(project: Project, graph: Graph, states: Mapping[str, str]) -> str:
    """Write a diagram that GitHub draws in Markdown files."""
    names = {identifier: f"n{i}" for i, identifier in enumerate(project.items)}
    lines = ["flowchart LR"]
    for item in project.items.values():
        text = f"{item.id}<br/>{item.title}".replace('"', "'")
        lines.append(f'    {names[item.id]}["{text}"]')
    lines += [
        f"    {names[item.id]} --> {names[child]}"
        for item in project.items.values()
        for child in graph.children[item.id]
    ]
    broken = [names[i] for i, state in states.items() if state != "valid"]
    if broken:
        lines.append("    classDef broken stroke:#c00,stroke-width:3px")
        lines.append(f"    class {','.join(broken)} broken")
    return "\n".join(lines) + "\n"


def as_sarif(findings: Iterable[Finding]) -> str:
    """Write the findings as SARIF 2.1.0."""
    findings = list(findings)
    rules = [rule for rule in Rule if any(f.rule is rule for f in findings)]
    content: dict[str, Any] = {
        "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
        "version": "2.1.0",
        "runs": [
            {
                "tool": {
                    "driver": {
                        "name": "evidence-graph",
                        "version": __version__,
                        "informationUri": "https://github.com/norxs-tech/evidence-graph",
                        "rules": [
                            {"id": rule.value, "shortDescription": {"text": RULE_TEXTS[rule]}}
                            for rule in rules
                        ],
                    }
                },
                "results": [
                    {
                        "ruleId": f.rule.value,
                        "ruleIndex": rules.index(f.rule),
                        "level": "error",
                        "message": {"text": f.message},
                        "locations": [
                            {"physicalLocation": {"artifactLocation": {"uri": f.source}}}
                        ],
                    }
                    for f in findings
                ],
            }
        ],
    }
    return json.dumps(content, indent=2) + "\n"


def impact_as_text(impact: Impact) -> str:
    """Write an impact analysis for a reader."""
    lines = []

    def section(title: str, entries: list[str]) -> None:
        if entries:
            lines.extend([title, *(f"  {entry}" for entry in entries), ""])

    section("Touched:", [f"{i.id}  {i.title}" for i in impact.touched])
    section("Derived from:", [f"{i.id}  {i.title}" for i in impact.context])
    section(
        "To be repeated:",
        [f"{r.item.id}  {r.item.title}\n      {' - '.join(r.path)}" for r in impact.repeat],
    )
    section("Files that belong to no item:", list(impact.unassigned))
    if not impact.repeat:
        lines.append("No evidence is affected.")
    return "\n".join(lines).rstrip() + "\n"


def impact_as_json(impact: Impact) -> str:
    """Write an impact analysis for another program."""
    content = {
        "touched": [i.id for i in impact.touched],
        "derived_from": [i.id for i in impact.context],
        "repeat": [
            {"id": r.item.id, "result": r.item.result, "path": list(r.path)} for r in impact.repeat
        ],
        "unassigned": list(impact.unassigned),
    }
    return json.dumps(content, indent=2) + "\n"
