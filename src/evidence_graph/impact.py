# SPDX-License-Identifier: Apache-2.0
# (c) 2026 norxs Technology LLC
"""Impact of a change: which items are touched and which evidence has to be repeated."""

from __future__ import annotations

import subprocess
from collections.abc import Iterable
from dataclasses import dataclass
from fnmatch import fnmatchcase
from pathlib import Path

from evidence_graph.errors import InputError
from evidence_graph.fingerprint import Files
from evidence_graph.graph import Graph
from evidence_graph.model import Item, Project


@dataclass(frozen=True)
class Repeat:
    """Evidence that has to be repeated, with the chain of links that leads to it."""

    item: Item
    path: tuple[str, ...]


@dataclass(frozen=True)
class Impact:
    """Result of an impact analysis."""

    touched: tuple[Item, ...]
    """Items whose files, packages or definition are part of the change."""
    context: tuple[Item, ...]
    """Items from which the touched ones are derived. They say why the change matters."""
    repeat: tuple[Repeat, ...]
    unassigned: tuple[str, ...]
    """Changed files that belong to no item."""


def changed_files(root: Path, revision: str) -> list[str]:
    """Return the files that differ from a Git revision, including new ones.

    Raises:
        InputError: Git is missing, or the revision does not exist.

    """
    if revision.startswith("-"):
        raise InputError(f"{revision} is not a revision")
    names: set[str] = set()
    for command in (
        ["git", "diff", "--name-only", "--relative", "-z", revision, "--"],
        ["git", "ls-files", "--others", "--exclude-standard", "-z"],
    ):
        try:
            result = subprocess.run(  # noqa: S603  (fixed commands, checked revision)
                command, cwd=root, capture_output=True, check=False
            )
        except OSError as error:
            raise InputError(f"git: {error.strerror}") from error
        if result.returncode != 0:
            message = result.stderr.decode("utf-8", "replace").strip()
            raise InputError(f"git: {message or 'failed'}")
        names |= {n.decode("utf-8", "surrogateescape") for n in result.stdout.split(b"\0") if n}
    return sorted(names)


def analyse(
    project: Project,
    graph: Graph,
    files: Files,
    paths: Iterable[str] = (),
    packages: Iterable[str] = (),
) -> Impact:
    """Find everything that depends on some files or packages.

    Deleted files count as well: they are compared with the patterns, not with the directory.

    Raises:
        InputError: No item uses one of the packages.

    """
    touched: dict[str, Item] = {}
    unassigned: list[str] = []
    for name in sorted(set(paths)):
        owners = [
            item
            for item in project.items.values()
            if item.source == name or any(_matches(name, pattern) for pattern in item.files)
        ]
        if not owners:
            unassigned.append(name)
        touched.update((item.id, item) for item in owners)
    for package in packages:
        users = [item for item in project.items.values() if package in item.packages]
        if not users:
            raise InputError(f"no item uses the package {package}")
        touched.update((item.id, item) for item in users)

    repeat: list[Repeat] = []
    for item in project.items.values():
        if project.is_evidence(item):
            reasons = sorted(graph.inputs(item) & touched.keys())
            if reasons:
                chains = sorted((graph.path(r, item) for r in reasons), key=lambda c: (len(c), c))
                repeat.append(Repeat(item, tuple(chains[0])))
    above: set[str] = set()
    for identifier in touched:
        above |= graph.ancestors(identifier)
    context = [project.items[i] for i in sorted(above - touched.keys())]
    return Impact(
        tuple(touched[i] for i in sorted(touched)),
        tuple(context),
        tuple(sorted(repeat, key=lambda r: r.item.id)),
        tuple(unassigned),
    )


def _matches(name: str, pattern: str) -> bool:
    """Compare a path with a pattern in the same way as Path.glob()."""
    return _match_parts(tuple(name.split("/")), tuple(pattern.split("/")))


def _match_parts(name: tuple[str, ...], pattern: tuple[str, ...]) -> bool:
    if not pattern:
        return not name
    if pattern[0] == "**":
        return any(_match_parts(name[i:], pattern[1:]) for i in range(len(name) + 1))
    return bool(name) and fnmatchcase(name[0], pattern[0]) and _match_parts(name[1:], pattern[1:])
