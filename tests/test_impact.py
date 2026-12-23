# SPDX-License-Identifier: Apache-2.0
# (c) 2026 norxs Technology LLC
"""Requirement EVG-R04: the impact analysis names everything that a change invalidates."""

import json
import random
import subprocess
from pathlib import Path

import pytest
from conftest import SOURCES, Runner

from evidence_graph.fingerprint import Files
from evidence_graph.graph import Graph
from evidence_graph.impact import _matches, analyse
from evidence_graph.model import load_project


def impact(run: Runner, *arguments: str) -> dict[str, list[object]]:
    code, output = run("impact", "--json", *arguments)
    assert code == 0, output
    result: dict[str, list[object]] = json.loads(output)
    return result


def test_file(root: Path, run: Runner) -> None:
    assert impact(run, "src/valve/crypto.c") == {
        "touched": ["D-valve"],
        "derived_from": ["H-1", "R-2"],
        "repeat": [
            {"id": "T-request", "result": "request", "path": ["D-valve", "R-2", "T-request"]}
        ],
        "unassigned": [],
    }


def test_json_is_readable(root: Path, run: Runner) -> None:
    assert run("impact", "--json", "README.md")[1].startswith('{\n  "touched": []')


def test_package(root: Path, run: Runner) -> None:
    assert impact(run, "--package", "mbedtls")["touched"] == ["D-valve"]
    code, output = run("impact", "--package", "openssl")
    assert code == 2
    assert "no item uses the package openssl" in output


def test_definition(root: Path, run: Runner) -> None:
    result = impact(run, "safety/items.toml")
    assert len(result["touched"]) == 7
    assert len(result["repeat"]) == 2


def test_file_without_item(root: Path, run: Runner) -> None:
    result = impact(run, "README.md")
    assert result["unassigned"] == ["README.md"]
    assert result["repeat"] == []
    assert "No evidence is affected." in run("impact", "README.md")[1]


def test_text(root: Path, run: Runner) -> None:
    code, output = run("impact", "src/spring.c", "README.md")
    assert code == 0
    assert output == (
        "Touched:\n  D-spring  Spring\n\n"
        "Derived from:\n  H-1  The brake opens by itself\n"
        "  R-1  The brake stays closed without power\n\n"
        "To be repeated:\n  T-power  Power off\n      D-spring - R-1 - T-power\n\n"
        "Files that belong to no item:\n  README.md\n"
    )


def test_nothing_named(root: Path, run: Runner) -> None:
    assert run("impact")[0] == 2


def git(root: Path, *arguments: str) -> None:
    subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *arguments],
        cwd=root, check=True, capture_output=True,
    )  # fmt: skip


def test_git(root: Path, run: Runner) -> None:
    code, output = run("impact", "--since", "HEAD")
    assert code == 2
    assert "not a git repository" in output.lower()
    git(root, "init", "-q")
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "first")
    assert impact(run, "--since", "HEAD")["touched"] == []
    (root / "src" / "spring.c").write_text("changed", encoding="utf-8")
    (root / "src" / "valve" / "crypto.c").unlink()
    (root / "notes.txt").write_text("new", encoding="utf-8")
    result = impact(run, "--since", "HEAD")
    assert result["touched"] == ["D-spring", "D-valve"]
    assert result["unassigned"] == ["notes.txt"]
    assert run("impact", "--since", "nothing")[0] == 2
    assert run("impact", "--since=--output=x")[0] == 2
    assert not (root / "x").exists()


def test_git_is_missing(root: Path, run: Runner, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PATH", "")
    code, output = run("impact", "--since", "HEAD")
    assert code == 2
    assert "git: " in output


def test_no_path_without_a_link(root: Path) -> None:
    project = load_project(root)
    with pytest.raises(ValueError, match="D-spring is not an input of T-request"):
        Graph(project).path("D-spring", project.items["T-request"])


def test_path_through_a_wide_graph(tmp_path: Path) -> None:
    """Thirty layers of two items have a billion paths. The search must not try them all."""
    lines = ["[[need]]\nid = 'N0a'\ntitle = 't'\n[[need]]\nid = 'N0b'\ntitle = 't'\n"]
    for layer in range(1, 31):
        parents = f"['N{layer - 1}a', 'N{layer - 1}b']"
        lines += [
            f"[[need]]\nid = 'N{layer}{side}'\ntitle = 't'\nparents = {parents}\n" for side in "ab"
        ]
    lines.append("[[proof]]\nid = 'P'\ntitle = 't'\nparents = ['N30a']\nresult = 'p'\n")
    (tmp_path / "items.toml").write_text("".join(lines), encoding="utf-8")
    (tmp_path / "evidence.toml").write_text(
        "[project]\nname = 'x'\nitems = ['items.toml']\nlock = 'lock'\n"
        "[kinds.need]\nparents = ['need']\n[kinds.proof]\nparents = ['need']\nresult = true\n",
        encoding="utf-8",
    )
    project = load_project(tmp_path)
    assert len(Graph(project).path("N0b", project.items["P"])) == 32


def test_same_answer_as_the_check(accepted: Path, run: Runner) -> None:
    """What the impact analysis predicts is what the check finds after the change."""
    for name in SOURCES:
        path = accepted / name
        old = path.read_bytes()
        predicted = {entry["id"] for entry in impact(run, name)["repeat"]}  # type: ignore[index]
        path.write_bytes(old + b"x")
        output = run("check")[1]
        found = {t for t in ("T-power", "T-request") if f"stale-evidence: {t}" in output}
        assert predicted == found
        path.write_bytes(old)


def test_random_projects(tmp_path: Path) -> None:
    """Random graphs: impact and fingerprints agree for each file."""
    choice = random.Random(20261223)  # noqa: S311  (repeatable on purpose)
    kinds = (
        "[kinds.need]\nparents = ['need']\n[kinds.part]\nparents = ['need', 'part']\n"
        "[kinds.proof]\nparents = ['need']\nresult = true\n"
    )
    compared = 0
    for number in range(60):
        root = tmp_path / str(number)
        root.mkdir()
        (root / "evidence.toml").write_text(
            f"[project]\nname = 'x'\nitems = ['items.toml']\nlock = 'lock'\n{kinds}", "utf-8"
        )
        names: list[tuple[str, str]] = []
        lines = []
        for index in range(choice.randint(5, 25)):
            kind = choice.choice(["need", "need", "part", "part", "proof"]) if index else "need"
            fitting = [n for n, k in names if k == "need" or (kind == "part" and k == "part")]
            parents = choice.sample(fitting, min(len(fitting), choice.randint(1, 3)))
            identifier = f"I{index}"
            names.append((identifier, kind))
            (root / f"{identifier}.txt").write_text(identifier, encoding="utf-8")
            lines.append(
                f"[[{kind}]]\nid = '{identifier}'\ntitle = 't'\nparents = {parents}\n"
                f"files = ['{identifier}.txt']\n"
                + (f"result = 'r{index}'\n" if kind == "proof" else "")
            )
        (root / "items.toml").write_text("".join(lines), encoding="utf-8")
        project = load_project(root)
        graph = Graph(project)
        proofs = [item for item in project.items.values() if project.is_evidence(item)]

        def state() -> dict[str, dict[str, str]]:
            files = Files(project)  # noqa: B023  (called within the same iteration)
            return {
                p.id: {i: files.fingerprint(project.items[i]) for i in graph.inputs(p)}  # noqa: B023
                for p in proofs  # noqa: B023
            }

        before = state()
        for identifier, _ in names:
            path = root / f"{identifier}.txt"
            path.write_text("changed", encoding="utf-8")
            after = state()
            path.write_text(identifier, encoding="utf-8")
            result = analyse(project, graph, Files(project), [f"{identifier}.txt"])
            assert {r.item.id for r in result.repeat} == {
                p for p in before if before[p] != after[p]
            }
            for repeat in result.repeat:
                assert repeat.path[0] == identifier
                assert repeat.path[-1] == repeat.item.id
                for left, right in zip(repeat.path, repeat.path[1:], strict=False):
                    assert left in graph.parents[right] or right in graph.parents[left]
            compared += 1
    assert compared > 500


@pytest.mark.parametrize(
    "pattern",
    [
        "a.c",
        "*.c",
        "?.c",
        "x/*.c",
        "*/*.c",
        "**/*.c",
        "x/**/*.c",
        "**/y/*",
        "**/x/**/*.h",
        "[ab].c",
        ".*",
    ],
)
def test_patterns_match_like_the_file_system(tmp_path: Path, pattern: str) -> None:
    """Deleted files are compared with patterns by our own code. It has to agree with glob()."""
    names = [
        "a.c", "b.c", "ab.c", "a.h", ".hidden", "x/a.c", "x/b.h", "x/y/a.c", "x/y/z/a.c", "y/a.c",
        "y/x/a.h", "x/y/x/b.h", "z/y/file",
    ]  # fmt: skip
    for name in names:
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("", encoding="utf-8")
    expected = {p.relative_to(tmp_path).as_posix() for p in tmp_path.glob(pattern) if p.is_file()}
    assert {name for name in names if _matches(name, pattern)} == expected
