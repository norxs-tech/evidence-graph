# SPDX-License-Identifier: Apache-2.0
# (c) 2026 norxs Technology LLC
"""Test results in the JUnit XML format, as written by CTest, pytest and others."""

from __future__ import annotations

import enum
import re
import xml.etree.ElementTree as ET
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path

from evidence_graph.errors import InputError


class Outcome(enum.Enum):
    """Result of one test case."""

    PASSED = "passed"
    FAILED = "failed"
    SKIPPED = "skipped"


# A group of cases has the worst outcome of its members.
_RANK = {Outcome.PASSED: 0, Outcome.SKIPPED: 1, Outcome.FAILED: 2}


def _worst(outcomes: Iterable[Outcome]) -> Outcome:
    return max(outcomes, key=lambda outcome: _RANK[outcome])


@dataclass
class Results:
    """Outcomes of all test cases, by class name and name."""

    cases: dict[tuple[str, str], Outcome] = field(default_factory=dict)

    def add(self, group: str, name: str, outcome: Outcome) -> None:
        """Add a case. If it occurs several times, it has passed only if it has passed each time."""
        known = self.cases.get((group, name), Outcome.PASSED)
        self.cases[group, name] = _worst((known, outcome))

    def outcome(self, wanted: str) -> Outcome | None:
        """Return the outcome of a case or a group of cases.

        Args:
            wanted: Name of a case, or class name and name joined by a dot. A "*" stands for any
                text, so "tests.test_brake.*" is all cases of one test file.

        Returns:
            The worst outcome of all matching cases, or None if there is no such case.

        """
        pattern = re.compile(".*".join(re.escape(part) for part in wanted.split("*")), re.DOTALL)
        matching = [
            outcome
            for (group, name), outcome in self.cases.items()
            if pattern.fullmatch(name) or pattern.fullmatch(f"{group}.{name}")
        ]
        return _worst(matching) if matching else None


class _DoctypeError(Exception):
    """The file has a document type."""


class _Builder(ET.TreeBuilder):
    """Builds the tree and stops at a document type.

    Entities can blow up a small file to gigabytes, and result files do not need them. The parser
    calls this method before it reads the first entity, whatever the encoding of the file is.
    """

    def doctype(self, *_: object) -> None:
        raise _DoctypeError


def _outcome(case: ET.Element) -> Outcome:
    if case.find("failure") is not None or case.find("error") is not None:
        return Outcome.FAILED
    # CTest marks tests that did not run in the attribute "status".
    if case.find("skipped") is not None or case.get("status") in {"notrun", "disabled"}:
        return Outcome.SKIPPED
    if case.get("status") == "fail":
        return Outcome.FAILED
    return Outcome.PASSED


def read_results(paths: Iterable[Path]) -> Results:
    """Read all test cases of one or more files.

    Raises:
        InputError: A file is missing, is not JUnit XML or holds no test case.

    """
    results = Results()
    for path in paths:
        try:
            data = path.read_bytes()
        except OSError as error:
            raise InputError(f"{path}: {error.strerror}") from error
        try:
            root = ET.fromstring(data, ET.XMLParser(target=_Builder()))  # noqa: S314  (see _Builder)
        except _DoctypeError as error:
            raise InputError(f"{path}: a document type is not accepted") from error
        except ET.ParseError as error:
            raise InputError(f"{path}: {error}") from error
        cases = list(root.iter("testcase"))
        if not cases:
            raise InputError(f"{path}: no test case found")
        for case in cases:
            name = case.get("name")
            if not name:
                raise InputError(f"{path}: a test case has no name")
            results.add(case.get("classname", ""), name, _outcome(case))
    return results
