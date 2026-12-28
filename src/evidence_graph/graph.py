# SPDX-License-Identifier: Apache-2.0
# (c) 2026 norxs Technology LLC
"""Links between items."""

from __future__ import annotations

from collections import deque
from collections.abc import Iterable, Mapping

from evidence_graph.model import Item, Project


class Graph:
    """Parents and children of all items. Links to items that do not exist are left out."""

    def __init__(self, project: Project) -> None:
        """Build both directions of the links."""
        self._project = project
        self.parents: dict[str, tuple[str, ...]] = {
            item.id: tuple(p for p in item.parents if p in project.items)
            for item in project.items.values()
        }
        children: dict[str, list[str]] = {identifier: [] for identifier in project.items}
        for identifier, parents in self.parents.items():
            for parent in parents:
                children[parent].append(identifier)
        self.children: dict[str, tuple[str, ...]] = {k: tuple(v) for k, v in children.items()}

    @staticmethod
    def _reach(start: Iterable[str], links: Mapping[str, tuple[str, ...]]) -> set[str]:
        """Return everything that can be reached over the links, without the start itself."""
        found: set[str] = set()
        queue = deque(start)
        while queue:
            for other in links[queue.popleft()]:
                if other not in found:
                    found.add(other)
                    queue.append(other)
        return found

    def ancestors(self, identifier: str) -> set[str]:
        """Return parents, their parents and so on."""
        return self._reach([identifier], self.parents)

    def descendants(self, identifier: str) -> set[str]:
        """Return children, their children and so on."""
        return self._reach([identifier], self.children)

    def cycles(self) -> list[str]:
        """Return the items that are their own ancestors."""
        return sorted(i for i in self.parents if i in self.ancestors(i))

    def inputs(self, evidence: Item) -> set[str]:
        """Return the items on which a piece of evidence depends.

        These are the evidence itself, everything it is derived from, and whatever else is
        derived from its parents. For a test that means: the requirement it verifies, the
        hazard behind the requirement, and the design that fulfills the requirement. Other
        evidence is left out: one test does not depend on another.
        """
        found = {evidence.id} | self.ancestors(evidence.id)
        for parent in self.parents[evidence.id]:
            found |= {
                other
                for other in self.descendants(parent)
                if not self._project.is_evidence(self._project.items[other])
            }
        return found

    def path(self, start: str, evidence: Item) -> list[str]:
        """Return the shortest chain of links from an item to a piece of evidence.

        The chain explains to the user why the evidence is affected.
        """
        allowed = self.inputs(evidence)
        queue = deque([[start]])
        seen = {start}
        while queue:
            chain = queue.popleft()
            if chain[-1] == evidence.id:
                return chain
            for other in sorted((*self.parents[chain[-1]], *self.children[chain[-1]])):
                if other in allowed and other not in seen:
                    seen.add(other)
                    queue.append([*chain, other])
        raise ValueError(f"{start} is not an input of {evidence.id}")
