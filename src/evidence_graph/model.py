# SPDX-License-Identifier: Apache-2.0
# (c) 2026 norxs Technology LLC
"""Project file and items.

The project file names the kinds of item and how they have to be linked. The items are in
further TOML files, one table per item. Names of tables and keys are checked strictly: a typing
error in a safety document must not go unnoticed.
"""

from __future__ import annotations

import re
import tomllib
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Any

from evidence_graph.errors import InputError

PROJECT_FILE = "evidence.toml"

_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")
_PROJECT_KEYS = {"project", "kinds"}
_PROJECT_TABLE_KEYS = {"name", "items", "lock"}
_KIND_KEYS = {"parents", "children", "result"}
_ITEM_KEYS = {"id", "title", "text", "parents", "files", "packages", "result"}


@dataclass(frozen=True)
class Kind:
    """Rules for one kind of item."""

    name: str
    parents: tuple[str, ...]
    """An item needs at least one parent, and all its parents are of these kinds."""
    children: tuple[str, ...]
    """An item needs at least one child of each of these kinds."""
    has_result: bool
    """An item of this kind is evidence: it needs a passed result."""


@dataclass(frozen=True)
class Item:
    """One hazard, requirement, piece of design, test or whatever the project defines."""

    id: str
    kind: str
    title: str
    text: str
    parents: tuple[str, ...]
    files: tuple[str, ...]
    """Patterns relative to the project directory."""
    packages: tuple[str, ...]
    """Third-party packages that the item uses, by the names of the bill of materials."""
    result: str
    """Name of the test case in the result file. Empty if the kind has no result."""
    source: str
    """File that defines the item."""


@dataclass(frozen=True)
class Project:
    """Everything that is read from the project directory."""

    root: Path
    name: str
    lock_path: Path
    kinds: Mapping[str, Kind]
    items: Mapping[str, Item]

    def is_evidence(self, item: Item) -> bool:
        """Tell whether the item needs a result."""
        return self.kinds[item.kind].has_result


def _read_toml(path: Path) -> dict[str, Any]:
    """Read a TOML file and turn every problem into an InputError."""
    try:
        with path.open("rb") as stream:
            return tomllib.load(stream)
    except OSError as error:
        raise InputError(f"{path}: {error.strerror}") from error
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as error:
        raise InputError(f"{path}: {error}") from error


def _check_keys(table: Mapping[str, Any], allowed: set[str], place: str) -> None:
    unknown = sorted(set(table) - allowed)
    if unknown:
        raise InputError(f"{place}: unknown key {', '.join(unknown)}")


def _text(table: Mapping[str, Any], key: str, place: str, *, required: bool = False) -> str:
    value = table.get(key, "")
    if not isinstance(value, str):
        raise InputError(f"{place}: {key} has to be a string")
    if required and not value.strip():
        raise InputError(f"{place}: {key} is missing")
    return value


def _names(table: Mapping[str, Any], key: str, place: str) -> tuple[str, ...]:
    value = table.get(key, [])
    if not isinstance(value, list) or not all(isinstance(v, str) and v for v in value):
        raise InputError(f"{place}: {key} has to be a list of strings")
    if len(set(value)) != len(value):
        raise InputError(f"{place}: {key} names something twice")
    return tuple(value)


def _check_pattern(pattern: str, place: str) -> None:
    """Refuse patterns that lead out of the project directory or are ambiguous."""
    path = PurePosixPath(pattern)
    outside = path.is_absolute() or PureWindowsPath(pattern).drive or ".." in path.parts
    if outside or "\\" in pattern:
        raise InputError(f"{place}: {pattern} has to be a path below the project directory, with /")
    if path.name == "**" or pattern != path.as_posix():
        # What a final ** matches depends on the version of Python.
        raise InputError(f"{place}: {pattern} has to end with the name of a file, or with *")


def _read_kinds(table: Any, place: str) -> dict[str, Kind]:
    if not isinstance(table, dict) or not table:
        raise InputError(f"{place}: at least one kind is needed")
    kinds: dict[str, Kind] = {}
    for name, content in table.items():
        where = f"{place}, kind {name}"
        if not isinstance(content, dict):
            raise InputError(f"{where}: a table is needed")
        _check_keys(content, _KIND_KEYS, where)
        has_result = content.get("result", False)
        if not isinstance(has_result, bool):
            raise InputError(f"{where}: result has to be true or false")
        kinds[name] = Kind(
            name, _names(content, "parents", where), _names(content, "children", where), has_result
        )
    for kind in kinds.values():
        for other in (*kind.parents, *kind.children):
            if other not in kinds:
                raise InputError(f"{place}, kind {kind.name}: there is no kind {other}")
    return kinds


def _read_item(table: Any, kind: Kind, source: str) -> Item:
    if not isinstance(table, dict):
        raise InputError(f"{source}: {kind.name} has to be a list of tables, [[{kind.name}]]")
    identifier = _text(table, "id", f"{source}, {kind.name}", required=True)
    place = f"{source}, {identifier}"
    if not _ID.fullmatch(identifier):
        raise InputError(f"{place}: an id has letters, digits, dots, hyphens and underscores only")
    _check_keys(table, _ITEM_KEYS, place)
    files = _names(table, "files", place)
    for pattern in files:
        _check_pattern(pattern, place)
    result = _text(table, "result", place)
    if kind.has_result and not result:
        raise InputError(f"{place}: result is missing, the name of the test case")
    if result and not kind.has_result:
        raise InputError(f"{place}: a {kind.name} has no result")
    return Item(
        id=identifier,
        kind=kind.name,
        title=_text(table, "title", place, required=True),
        text=_text(table, "text", place),
        parents=_names(table, "parents", place),
        files=files,
        packages=_names(table, "packages", place),
        result=result,
        source=source,
    )


def _read_items(path: Path, source: str, kinds: Mapping[str, Kind]) -> list[Item]:
    items: list[Item] = []
    for name, tables in _read_toml(path).items():
        if name not in kinds:
            raise InputError(f"{source}: there is no kind {name}")
        if not isinstance(tables, list):
            raise InputError(f"{source}: {name} has to be a list of tables, [[{name}]]")
        items.extend(_read_item(table, kinds[name], source) for table in tables)
    return items


def load_project(root: Path) -> Project:
    """Read the project file and all items.

    Raises:
        InputError: A file is missing or malformed. Wrong links are not an error here; they
            are findings of the check.

    """
    path = root / PROJECT_FILE
    content = _read_toml(path)
    _check_keys(content, _PROJECT_KEYS, PROJECT_FILE)
    table = content.get("project")
    if not isinstance(table, dict):
        raise InputError(f"{PROJECT_FILE}: the table [project] is missing")
    place = f"{PROJECT_FILE}, project"
    _check_keys(table, _PROJECT_TABLE_KEYS, place)
    kinds = _read_kinds(content.get("kinds"), PROJECT_FILE)
    lock = _text(table, "lock", place, required=True)
    _check_pattern(lock, place)

    patterns = _names(table, "items", place)
    if not patterns:
        raise InputError(f"{place}: items is missing, the files with the items")
    items: dict[str, Item] = {}
    seen: set[Path] = set()
    for pattern in patterns:
        _check_pattern(pattern, place)
        # Paths of Windows are compared without upper and lower case. Their parts give the same
        # order of the items on every system.
        paths = sorted(
            (p for p in root.glob(pattern) if p.is_file()),
            key=lambda p: p.relative_to(root).parts,
        )
        if not paths:
            raise InputError(f"{place}: no file matches {pattern}")
        for file in paths:
            if file in seen:
                continue
            seen.add(file)
            for item in _read_items(file, file.relative_to(root).as_posix(), kinds):
                if item.id in items:
                    raise InputError(
                        f"{item.source}: {item.id} exists already in {items[item.id].source}"
                    )
                items[item.id] = item
    return Project(root, _text(table, "name", place, required=True), root / lock, kinds, items)
