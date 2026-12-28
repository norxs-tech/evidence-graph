# SPDX-License-Identifier: Apache-2.0
# (c) 2026 norxs Technology LLC
"""Requirement EVG-R05: reports show every link and the state of the evidence."""

import csv
import io
import os
import runpy
import subprocess
import sys
from pathlib import Path

import pytest
from conftest import Runner


def test_markdown(accepted: Path, run: Runner) -> None:
    code, output = run("report")
    assert code == 0
    assert output == (
        "# Traceability of Brake\n\nEvidence: 2 valid, 0 stale, 0 missing.\n\n"
        "## Hazard\n\n| id | title | requirement |\n|---|---|---|\n"
        "| H-1 | The brake opens by itself | R-1, R-2 |\n\n"
        "## Requirement\n\n| id | title | parents | design | test |\n|---|---|---|---|---|\n"
        "| R-1 | The brake stays closed without power | H-1 | D-spring | T-power (valid) |\n"
        "| R-2 | The brake opens on request only | H-1 | D-valve | T-request (valid) |\n"
    )


def test_states(accepted: Path, run: Runner) -> None:
    (accepted / "src" / "spring.c").write_text("x", encoding="utf-8")
    items = accepted / "safety" / "items.toml"
    text = items.read_text(encoding="utf-8").replace('"T-request"', '"T-new"')
    items.write_text(text.replace("by itself", "| by\\nitself"), encoding="utf-8")
    output = run("report")[1]
    assert "Evidence: 0 valid, 1 stale, 1 missing." in output
    assert "T-power (stale)" in output
    assert "T-new (missing)" in output
    assert "The brake opens \\| by itself" in output


def test_csv(accepted: Path, run: Runner, tmp_path: Path) -> None:
    target = tmp_path / "links.csv"
    assert run("report", "--format", "csv", "--output", str(target)) == (0, "")
    rows = list(csv.DictReader(io.StringIO(target.read_text(encoding="utf-8"))))
    assert len(rows) == 6
    assert rows[-1] == {
        "parent": "R-2", "parent kind": "requirement", "child": "T-request",
        "child kind": "test", "child title": "Forged request", "evidence": "valid",
    }  # fmt: skip
    assert run("report", "--output", str(tmp_path / "no" / "dir"))[0] == 2


def test_mermaid(accepted: Path, run: Runner) -> None:
    output = run("report", "--format", "mermaid")[1]
    assert output.startswith("flowchart LR\n")
    assert output.count(" --> ") == 6
    assert "broken" not in output
    (accepted / "src" / "spring.c").write_text("x", encoding="utf-8")
    assert '    n5["T-power<br/>Power off"]\n' in output
    assert run("report", "--format", "mermaid")[1].endswith(
        "    classDef broken stroke:#c00,stroke-width:3px\n    class n5 broken\n"
    )


def test_module_and_version(accepted: Path) -> None:
    command = [sys.executable, "-m", "evidence_graph"]
    assert subprocess.run([*command, "-C", str(accepted), "check"], check=False).returncode == 0
    result = subprocess.run([*command, "--version"], capture_output=True, text=True, check=False)
    assert result.stdout == "evidence-graph 0.1.2\n"


def test_entry_points(accepted: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "argv", ["evidence-graph", "-C", str(accepted), "check"])
    monkeypatch.setattr(sys, "stderr", io.StringIO())  # a stream without an encoding
    with pytest.raises(SystemExit) as end:
        runpy.run_module("evidence_graph", run_name="__main__")
    assert end.value.code == 0


def test_output_is_utf_8_on_every_system(accepted: Path) -> None:
    """Also with the code page of Windows, and with a file name that is no text."""
    items = accepted / "safety" / "items.toml"
    text = items.read_text(encoding="utf-8").replace("Spring", "Spr\u0119\u017cyna 4")
    items.write_text(text, encoding="utf-8")
    command = [sys.executable, "-m", "evidence_graph", "-C", str(accepted), "impact"]
    result = subprocess.run(
        [*command, "src/spring.c", "a\udcff.c"],
        env={**os.environ, "PYTHONIOENCODING": "cp1252:strict"},
        capture_output=True,
        check=False,
    )
    assert (result.returncode, result.stderr) == (0, b"")
    output = result.stdout.decode("utf-8")
    assert "D-spring  Spr\u0119\u017cyna 4" in output
    assert "a\\udcff.c" in output


def test_command_is_needed(run: Runner) -> None:
    with pytest.raises(SystemExit):
        run()
