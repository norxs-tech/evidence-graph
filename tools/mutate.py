#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
# (c) 2026 norxs Technology LLC
"""Plants one error at a time in the tool and checks that the tests notice it.

Each mutant differs from the original in one place: a comparison, "and" and "or", "not", a
Boolean constant, a small number, or a call whose result is not used. A mutant that survives
shows a gap in the tests, or a change without an effect. docs/mutants.md explains the latter; the
program fails if a survivor is not explained there.

Usage: mutate.py [--jobs N] [--output FILE] [modules]
"""

from __future__ import annotations

import argparse
import ast
import concurrent.futures
import copy
import hashlib
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Iterator
from dataclasses import dataclass

ROOT = pathlib.Path(__file__).resolve().parent.parent
PACKAGE = ROOT / "src" / "evidence_graph"
TIME_LIMIT = 300  # seconds; the tests take about ten
MEMORY_LIMIT = 1 << 30  # bytes; an endless search would otherwise use up the machine

OPPOSITE: dict[type[ast.cmpop], type[ast.cmpop]] = {
    ast.Eq: ast.NotEq,
    ast.NotEq: ast.Eq,
    ast.Lt: ast.LtE,
    ast.LtE: ast.Lt,
    ast.Gt: ast.GtE,
    ast.GtE: ast.Gt,
    ast.In: ast.NotIn,
    ast.NotIn: ast.In,
    ast.Is: ast.IsNot,
    ast.IsNot: ast.Is,
}


@dataclass(frozen=True)
class Mutant:
    """One changed module."""

    module: str
    line: int
    text: str
    original: str
    changed: str
    source: str

    @property
    def key(self) -> str:
        """Identify the mutant independently of line numbers."""
        return f"{self.module}, `{self.text}`: `{self.original}` -> `{self.changed}`"


def tree_digest() -> str:
    """SHA-256 over program and tests. It ties a result to the sources it was made with."""
    digest = hashlib.sha256()
    for path in sorted(p for name in ("src", "tests") for p in (ROOT / name).rglob("*.py")):
        digest.update(path.relative_to(ROOT).as_posix().encode() + b"\0")
        digest.update(hashlib.sha256(path.read_bytes()).digest())
    return digest.hexdigest()


def changes(node: ast.AST) -> Iterator[ast.AST]:
    """Changed versions of one node."""
    if isinstance(node, ast.Compare):
        for index, operator in enumerate(node.ops):
            changed = copy.deepcopy(node)
            changed.ops[index] = OPPOSITE[type(operator)]()
            yield changed
    elif isinstance(node, ast.BoolOp):
        changed_bool = copy.deepcopy(node)
        changed_bool.op = ast.Or() if isinstance(node.op, ast.And) else ast.And()
        yield changed_bool
    elif isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
        yield copy.deepcopy(node.operand)
    elif isinstance(node, ast.Constant) and isinstance(node.value, bool):
        yield ast.Constant(not node.value)
    elif isinstance(node, ast.Constant) and isinstance(node.value, int):
        yield ast.Constant(node.value + 1)
    elif isinstance(node, ast.Expr) and isinstance(node.value, ast.Call):
        yield ast.Pass()


def mutants_of(path: pathlib.Path) -> Iterator[Mutant]:
    """All mutants of one module."""
    content = path.read_text(encoding="utf-8")
    lines = content.splitlines()
    tree = ast.parse(content)
    for parent in ast.walk(tree):
        for name, value in ast.iter_fields(parent):
            children = value if isinstance(value, list) else [value]
            for index, child in enumerate(children):
                if not isinstance(child, ast.expr | ast.stmt):
                    continue
                for changed in changes(child):
                    if isinstance(value, list):
                        value[index] = changed
                    else:
                        setattr(parent, name, changed)
                    source = ast.unparse(tree)
                    text = lines[child.lineno - 1].strip()
                    yield Mutant(
                        path.name,
                        child.lineno,
                        text,
                        ast.unparse(child),
                        ast.unparse(changed),
                        source,
                    )
                    if isinstance(value, list):
                        value[index] = child
                    else:
                        setattr(parent, name, child)


def run_mutant(mutant: Mutant) -> str:
    """Run the tests with one mutant. Return "found", "no end" or "survived"."""
    with tempfile.TemporaryDirectory() as name:
        directory = pathlib.Path(name)
        shutil.copytree(
            ROOT / "src",
            directory / "src",
            ignore=shutil.ignore_patterns("*.egg-info", "__pycache__"),
        )
        shutil.copytree(
            ROOT / "tests", directory / "tests", ignore=shutil.ignore_patterns("__pycache__")
        )
        (directory / "src" / "evidence_graph" / mutant.module).write_text(
            mutant.source, encoding="utf-8"
        )
        command = [
            "prlimit",
            f"--as={MEMORY_LIMIT}",
            sys.executable,
            "-m",
            "pytest",
            "-x",
            "-q",
            "-p",
            "no:cacheprovider",
            f"--basetemp={directory}/t",
            "tests",
        ]
        environment = {
            **os.environ,
            "PYTHONPATH": str(directory / "src"),
            "PYTHONDONTWRITEBYTECODE": "1",
        }
        try:
            result = subprocess.run(
                command,
                cwd=directory,
                env=environment,
                capture_output=True,
                timeout=TIME_LIMIT,
                check=False,
            )
        except subprocess.TimeoutExpired:
            return "no end"
    return "survived" if result.returncode == 0 else "found"


def explanations() -> set[str]:
    """Survivors that docs/mutants.md lists below an explanation, one per line."""
    path = ROOT / "docs" / "mutants.md"
    text = path.read_text(encoding="utf-8") if path.exists() else ""
    return set(re.findall(r"^- (\S+\.py, `.*`: `.*` -> `.*`)$", text, re.MULTILINE))


def main() -> int:
    """Run all mutants and print the survivors."""
    parser = argparse.ArgumentParser(description="Mutation check of evidence-graph.")
    parser.add_argument("modules", nargs="*", help="file names, all modules by default")
    parser.add_argument("--jobs", type=int, default=os.cpu_count() or 1)
    parser.add_argument("--output", type=pathlib.Path, help="write all results as JSON")
    options = parser.parse_args()

    paths = [PACKAGE / name for name in options.modules] or sorted(PACKAGE.glob("*.py"))
    mutants = [mutant for path in paths for mutant in mutants_of(path)]
    results: dict[int, str] = {}
    with concurrent.futures.ThreadPoolExecutor(options.jobs) as pool:
        futures = {pool.submit(run_mutant, mutant): index for index, mutant in enumerate(mutants)}
        for done, future in enumerate(concurrent.futures.as_completed(futures), 1):
            results[futures[future]] = future.result()
            if done % 25 == 0:
                print(f"{done} of {len(mutants)}", file=sys.stderr, flush=True)

    known = explanations()
    survivors = [
        mutants[index] for index, result in sorted(results.items()) if result == "survived"
    ]
    unexplained = [mutant for mutant in survivors if mutant.key not in known]
    print(f"mutants: {len(mutants)}")
    print(f"found: {len(mutants) - len(survivors)}")
    print(f"without effect, explained in docs/mutants.md: {len(survivors) - len(unexplained)}")
    print(f"not found: {len(unexplained)}")
    for mutant in unexplained:
        print(f"- {mutant.key}   (line {mutant.line})")
    if options.output:
        content = {
            "tree": tree_digest(),
            "mutants": [
                {"file": m.module, "line": m.line, "key": m.key, "result": results[i]}
                for i, m in enumerate(mutants)
            ],
        }
        options.output.write_text(json.dumps(content, indent=1) + "\n", encoding="utf-8")
    return 0 if not unexplained else 1


if __name__ == "__main__":
    sys.exit(main())
