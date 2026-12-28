# SPDX-License-Identifier: Apache-2.0
# (c) 2026 norxs Technology LLC
"""Fingerprints of items.

The fingerprint of an item covers its definition and the content of its files. Two states of a
project with the same fingerprints are the same as far as the evidence is concerned.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from evidence_graph.errors import InputError
from evidence_graph.model import Item, Project

# Goes into every fingerprint. A change of the method changes all fingerprints.
METHOD = "evidence-graph fingerprint 1"


class Files:
    """Files of the items. Each file is read once."""

    def __init__(self, project: Project) -> None:
        """Remember the project. Nothing is read yet."""
        self._root = project.root
        self._digests: dict[Path, str] = {}

    def of(self, item: Item) -> dict[str, list[Path]]:
        """Return the files that match each pattern of an item."""
        return {
            pattern: sorted(p for p in self._root.glob(pattern) if p.is_file())
            for pattern in item.files
        }

    def digest(self, path: Path) -> str:
        """Return the SHA-256 digest of a file."""
        if path not in self._digests:
            try:
                self._digests[path] = hashlib.sha256(path.read_bytes()).hexdigest()
            except OSError as error:
                raise InputError(f"{path}: {error.strerror}") from error
        return self._digests[path]

    def relative(self, path: Path) -> str:
        """Return the path as it is shown and stored."""
        return path.relative_to(self._root).as_posix()

    def fingerprint(self, item: Item) -> str:
        """Return the fingerprint of an item.

        The place of the definition is not part of it: an item may move to another file. The
        order of parents and packages does not matter either.
        """
        paths = {path for matches in self.of(item).values() for path in matches}
        content = {
            "method": METHOD,
            "id": item.id,
            "kind": item.kind,
            "title": item.title,
            "text": item.text,
            "parents": sorted(item.parents),
            "packages": sorted(item.packages),
            "result": item.result,
            "files": {self.relative(path): self.digest(path) for path in sorted(paths)},
        }
        data = json.dumps(content, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
        return hashlib.sha256(data.encode("ascii")).hexdigest()
