# SPDX-License-Identifier: Apache-2.0
# (c) 2026 norxs Technology LLC
"""Requirement EVG-R01: malformed input is refused with a message that names the place."""

from pathlib import Path

import pytest
from conftest import ITEMS, PROJECT, Runner

from evidence_graph.errors import InputError
from evidence_graph.model import load_project


def test_project_is_read(root: Path) -> None:
    project = load_project(root)
    assert project.name == "Brake"
    assert list(project.items) == [
        "H-1", "R-1", "R-2", "D-spring", "D-valve", "T-power", "T-request",
    ]  # fmt: skip
    valve = project.items["D-valve"]
    assert valve.packages == ("mbedtls",)
    assert valve.source == "safety/items.toml"
    assert project.is_evidence(project.items["T-power"])
    assert not project.is_evidence(valve)


@pytest.mark.parametrize(
    ("old", "new", "message"),
    [
        ("[project]", "[projekt]", "unknown key projekt"),
        ('name = "Brake"', "", "name is missing"),
        ('name = "Brake"', "name = 3", "name has to be a string"),
        ('name = "Brake"', 'nmae = "Brake"', "unknown key nmae"),
        ('items = ["safety/*.toml"]', "", "items is missing"),
        ('items = ["safety/*.toml"]', 'items = "safety"', "items has to be a list of strings"),
        ('items = ["safety/*.toml"]', 'items = [""]', "items has to be a list of strings"),
        ('items = ["safety/*.toml"]', 'items = ["other/*.toml"]', "no file matches other/*.toml"),
        ('items = ["safety/*.toml"]', 'items = ["../*.toml"]', "below the project directory"),
        ('lock = "safety/evidence.lock"', "", "lock is missing"),
        ('lock = "safety/evidence.lock"', 'lock = "/tmp/lock"', "below the project directory"),
        ("[kinds.hazard]\n", "[kinds.hazard]\nparent = []\n", "unknown key parent"),
        ("result = true", 'result = "yes"', "result has to be true or false"),
        ('children = ["requirement"]', 'children = ["requirment"]', "no kind requirment"),
        ("[kinds.hazard]\n", "[kinds]\nx = 1\n[kinds.hazard]\n", "a table is needed"),
        ("[project]", "[project", "evidence.toml"),
    ],
)
def test_wrong_project_file(root: Path, old: str, new: str, message: str) -> None:
    assert old in PROJECT
    (root / "evidence.toml").write_text(PROJECT.replace(old, new, 1), encoding="utf-8")
    with pytest.raises(InputError, match=message.replace("*", r"\*")):
        load_project(root)


@pytest.mark.parametrize(
    "text", ['project = "x"\n', "kinds = 1\n[project]\n", "[project]\n[kinds]\n"]
)
def test_missing_tables(root: Path, text: str) -> None:
    (root / "evidence.toml").write_text(text, encoding="utf-8")
    with pytest.raises(InputError):
        load_project(root)


@pytest.mark.parametrize(
    ("old", "new", "message"),
    [
        ('id = "H-1"', "", "id is missing"),
        ('id = "H-1"', 'id = "H 1"', "an id has letters"),
        ('id = "R-2"', 'id = "R-1"', "R-1 exists already in safety/items.toml"),
        ('title = "Spring"', "", "title is missing"),
        ('title = "Spring"', 'title = "Spring"\nowner = "me"', "unknown key owner"),
        ("[[hazard]]", "[[danger]]", "there is no kind danger"),
        ("[[hazard]]", "[hazard]", "has to be a list of tables"),
        ('result = "power"', "", "result is missing"),
        ('title = "Spring"', 'title = "Spring"\nresult = "x"', "a design has no result"),
        ('files = ["src/spring.c"]', 'files = ["src/a.c", "src/a.c"]', "names something twice"),
        ('files = ["src/spring.c"]', 'files = ["../a.c"]', "below the project directory"),
        ('files = ["src/spring.c"]', 'files = ["/etc/passwd"]', "below the project directory"),
        ('files = ["src/spring.c"]', 'files = ["C:/a.c"]', "below the project directory"),
        ('files = ["src/spring.c"]', "files = ['src\\a.c']", "below the project directory"),
        ('files = ["src/spring.c"]', 'files = ["src/**"]', "the name of a file"),
        ('files = ["src/spring.c"]', 'files = ["src/"]', "the name of a file"),
        ('files = ["src/spring.c"]', 'files = ["./src/a.c"]', "the name of a file"),
    ],
)
def test_wrong_item(root: Path, old: str, new: str, message: str) -> None:
    assert old in ITEMS
    (root / "safety" / "items.toml").write_text(ITEMS.replace(old, new, 1), encoding="utf-8")
    with pytest.raises(InputError, match=message):
        load_project(root)


def test_items_that_are_not_tables(root: Path) -> None:
    (root / "safety" / "items.toml").write_text("hazard = [1]\n", encoding="utf-8")
    with pytest.raises(InputError, match="list of tables"):
        load_project(root)


def test_a_file_named_by_two_patterns_is_read_once(root: Path) -> None:
    text = PROJECT.replace('"safety/*.toml"', '"safety/*.toml", "safety/items.toml"')
    (root / "evidence.toml").write_text(text, encoding="utf-8")
    assert len(load_project(root).items) == 7


def test_items_have_the_same_order_on_every_system(root: Path) -> None:
    """By the names of the files, capital letters first, also where a system ignores the case."""
    (root / "safety" / "items.toml").unlink()
    for name in ("b", "a", "C"):
        text = f'[[hazard]]\nid = "H-{name}"\ntitle = "Hazard {name}"\n'
        (root / "safety" / f"{name}.toml").write_text(text, encoding="utf-8")
    assert list(load_project(root).items) == ["H-C", "H-a", "H-b"]


def test_exit_code_and_message(tmp_path: Path, run: Runner, root: Path) -> None:
    (root / "evidence.toml").unlink()
    code, output = run("check")
    assert code == 2
    assert output.startswith("evidence-graph: ")
    assert "evidence.toml" in output
