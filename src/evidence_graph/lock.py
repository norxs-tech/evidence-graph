# SPDX-License-Identifier: Apache-2.0
# (c) 2026 norxs Technology LLC
"""The lock file: which state of the project each piece of evidence belongs to."""

from __future__ import annotations

import json
import os
import tempfile
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from evidence_graph.errors import InputError

VERSION = 1


class Lock:
    """Fingerprints of the inputs at the time when evidence was accepted."""

    def __init__(self, entries: Mapping[str, Mapping[str, str]]) -> None:
        """Take over the entries: evidence id, then input id, then fingerprint."""
        self.entries: dict[str, dict[str, str]] = {k: dict(v) for k, v in entries.items()}

    @classmethod
    def read(cls, path: Path) -> Lock:
        """Read a lock file. A missing file means that nothing has been accepted yet."""
        if not path.exists():
            return cls({})
        try:
            content: Any = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as error:
            raise InputError(f"{path}: {error}") from error
        if not isinstance(content, dict) or content.get("version") != VERSION:
            raise InputError(f"{path}: this is not a lock file of version {VERSION}")
        entries = content.get("evidence")
        if not isinstance(entries, dict) or not all(
            isinstance(inputs, dict) and all(isinstance(f, str) for f in inputs.values())
            for inputs in entries.values()
        ):
            raise InputError(f"{path}: the entries are damaged")
        return cls(entries)

    def write(self, path: Path) -> None:
        """Write the file in one step, so that an interruption leaves the old one intact."""
        content = {"version": VERSION, "evidence": self.entries}
        text = json.dumps(content, indent=1, sort_keys=True) + "\n"
        path.parent.mkdir(parents=True, exist_ok=True)
        handle, name = tempfile.mkstemp(dir=path.parent, prefix=path.name, suffix=".tmp")
        try:
            with os.fdopen(handle, "w", encoding="utf-8", newline="\n") as stream:
                stream.write(text)
            Path(name).chmod(0o644)
            Path(name).replace(path)
        except BaseException:
            Path(name).unlink(missing_ok=True)
            raise
