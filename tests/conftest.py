# SPDX-License-Identifier: Apache-2.0
# (c) 2026 norxs Technology LLC
"""A small project that all tests start from."""

from __future__ import annotations

import os
from collections.abc import Callable
from pathlib import Path

import pytest

from evidence_graph.cli import main

PROJECT = """\
[project]
name = "Brake"
items = ["safety/*.toml"]
lock = "safety/evidence.lock"

[kinds.hazard]
children = ["requirement"]

[kinds.requirement]
parents = ["hazard"]
children = ["design", "test"]

[kinds.design]
parents = ["requirement"]

[kinds.test]
parents = ["requirement"]
result = true
"""

ITEMS = """\
[[hazard]]
id = "H-1"
title = "The brake opens by itself"

[[requirement]]
id = "R-1"
title = "The brake stays closed without power"
parents = ["H-1"]

[[requirement]]
id = "R-2"
title = "The brake opens on request only"
parents = ["H-1"]

[[design]]
id = "D-spring"
title = "Spring"
parents = ["R-1"]
files = ["src/spring.c"]

[[design]]
id = "D-valve"
title = "Valve driver"
parents = ["R-2"]
files = ["src/valve/*.c"]
packages = ["mbedtls"]

[[test]]
id = "T-power"
title = "Power off"
parents = ["R-1"]
files = ["tests/power.c"]
result = "power"

[[test]]
id = "T-request"
title = "Forged request"
parents = ["R-2"]
files = ["tests/request.c"]
result = "request"
"""

SOURCES = (
    "src/spring.c",
    "src/valve/valve.c",
    "src/valve/crypto.c",
    "tests/power.c",
    "tests/request.c",
)

Runner = Callable[..., tuple[int, str]]


def write_results(path: Path, **outcomes: str) -> Path:
    """Write a result file. The outcome is "passed" or the name of the element to add."""
    cases = "".join(
        f'<testcase name="{name}"/>'
        if outcome == "passed"
        else f'<testcase name="{name}"><{outcome}/></testcase>'
        for name, outcome in outcomes.items()
    )
    path.write_text(f"<testsuite>{cases}</testsuite>", encoding="utf-8")
    return path


@pytest.fixture
def root(tmp_path: Path) -> Path:
    """Project directory with all files, nothing accepted yet."""
    directory = tmp_path / "project"
    for name in SOURCES:
        path = directory / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"/* {name} */\n", encoding="utf-8", newline="\n")
    (directory / "safety").mkdir()
    (directory / "evidence.toml").write_text(PROJECT, encoding="utf-8")
    (directory / "safety" / "items.toml").write_text(ITEMS, encoding="utf-8")
    return directory


@pytest.fixture
def run(root: Path, capsys: pytest.CaptureFixture[str]) -> Runner:
    """Run the program in the project directory. Returns exit code and output."""

    def runner(*arguments: str) -> tuple[int, str]:
        capsys.readouterr()
        code = main(["-C", str(root), *arguments])
        captured = capsys.readouterr()
        return code, captured.out + captured.err

    return runner


@pytest.fixture
def accepted(root: Path, tmp_path: Path, run: Runner) -> Path:
    """Project directory after both tests have passed and were accepted."""
    results = write_results(tmp_path / "results.xml", power="passed", request="passed")
    code, output = run("accept", str(results))
    assert (code, output) == (0, "2 result(s) accepted, 0 missing\n")
    return root


def touch_later(path: Path, other: Path) -> None:
    """Set the time of a file one second after that of another one."""
    moment = other.stat().st_mtime_ns + 1_000_000_000
    os.utime(path, ns=(moment, moment))
