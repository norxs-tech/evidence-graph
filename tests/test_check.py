# SPDX-License-Identifier: Apache-2.0
# (c) 2026 norxs Technology LLC
"""Requirements EVG-R02 (links) and EVG-R03 (a change is never taken for valid evidence)."""

import hashlib
import json
import os
import stat
from pathlib import Path

import pytest
from conftest import ITEMS, SOURCES, Runner, touch_later, write_results

from evidence_graph.fingerprint import Files
from evidence_graph.lock import Lock
from evidence_graph.model import load_project
from evidence_graph.results import Outcome, Results, read_results


def edit(root: Path, old: str, new: str) -> None:
    path = root / "safety" / "items.toml"
    text = path.read_text(encoding="utf-8")
    assert old in text
    path.write_text(text.replace(old, new, 1), encoding="utf-8")


def test_complete_project(accepted: Path, run: Runner) -> None:
    assert run("check") == (0, "7 items, 2 of them evidence: 0 finding(s)\n")


def test_links_only(root: Path, run: Runner) -> None:
    assert run("check", "--links-only")[0] == 0
    code, output = run("check")
    assert code == 1
    assert output.count("missing-evidence") == 2


# The end of the definition of D-spring, where its parent is named.
SPRING = 'parents = ["R-1"]\nfiles = ["src'


@pytest.mark.parametrize(
    ("old", "new", "expected"),
    [
        (SPRING, SPRING.replace("R-1", "R-9"), "unknown-parent: D-spring:"),
        (SPRING, SPRING.replace("R-1", "R-9"), "missing-parent: D-spring:"),
        (SPRING, SPRING.replace("R-1", "R-9"), "missing-child: R-1:"),
        (SPRING, SPRING.replace("R-1", "H-1"), "wrong-parent: D-spring:"),
        (SPRING, 'files = ["src', "missing-parent: D-spring:"),
        ('"src/spring.c"', '"src/sprung.c"', "no-file: D-spring:"),
        ('result = "request"', 'result = "power"', "shared-result: T-request:"),
    ],
)
def test_wrong_links(root: Path, run: Runner, old: str, new: str, expected: str) -> None:
    edit(root, old, new)
    code, output = run("check", "--links-only")
    assert code == 1
    assert expected in output


def test_cycle(root: Path, run: Runner) -> None:
    text = (root / "evidence.toml").read_text(encoding="utf-8")
    text = text.replace('parents = ["hazard"]', 'parents = ["hazard", "requirement"]')
    (root / "evidence.toml").write_text(text, encoding="utf-8")
    edit(root, 'only"\nparents = ["H-1"]', 'only"\nparents = ["R-1"]')
    edit(root, 'power"\nparents = ["H-1"]', 'power"\nparents = ["H-1", "R-2"]')
    code, output = run("check", "--links-only")
    assert code == 1
    assert "cycle: R-1" in output
    assert "cycle: R-2" in output
    assert "cycle: H-1" not in output


@pytest.mark.parametrize("name", SOURCES)
def test_every_changed_file_makes_its_evidence_stale(
    accepted: Path, run: Runner, name: str
) -> None:
    (accepted / name).write_text("changed\n", encoding="utf-8")
    code, output = run("check")
    expected = "T-power" if name in {"src/spring.c", "tests/power.c"} else "T-request"
    assert code == 1
    assert output.count("stale-evidence") == 1
    assert f"stale-evidence: {expected}: has to be repeated" in output


def test_restored_file_is_valid_again(accepted: Path, run: Runner) -> None:
    path = accepted / "src" / "spring.c"
    old = path.read_bytes()
    path.write_bytes(b"other")
    assert run("check")[0] == 1
    path.write_bytes(old)
    assert run("check")[0] == 0


def test_new_and_removed_files(accepted: Path, run: Runner) -> None:
    (accepted / "src" / "valve" / "new.c").write_text("", encoding="utf-8")
    assert "T-request: has to be repeated (changed: D-valve)" in run("check")[1]
    (accepted / "src" / "valve" / "new.c").unlink()
    (accepted / "src" / "valve" / "crypto.c").unlink()
    assert "T-request: has to be repeated (changed: D-valve)" in run("check")[1]


def test_renamed_file(accepted: Path, run: Runner) -> None:
    (accepted / "src" / "valve" / "crypto.c").rename(accepted / "src" / "valve" / "cipher.c")
    assert run("check")[0] == 1


@pytest.mark.parametrize(
    ("old", "new", "stale"),
    [
        ("The brake stays closed", "The brake closes", {"T-power"}),
        ("The brake opens by itself", "The brake fails", {"T-power", "T-request"}),
        ('title = "Forged request"', 'title = "Request"', {"T-request"}),
        ('packages = ["mbedtls"]', 'packages = ["wolfssl"]', {"T-request"}),
        ('title = "Spring"', 'title = "Spring"\ntext = "Two of them"', {"T-power"}),
    ],
)
def test_changed_definition(
    accepted: Path, run: Runner, old: str, new: str, stale: set[str]
) -> None:
    edit(accepted, old, new)
    output = run("check")[1]
    assert {t for t in ("T-power", "T-request") if f"stale-evidence: {t}" in output} == stale


def test_order_and_place_of_items_do_not_matter(accepted: Path, run: Runner) -> None:
    blocks = [f"[[{block}" for block in ITEMS.split("[[")[1:]]
    (accepted / "safety" / "items.toml").write_text("".join(reversed(blocks[:4])), encoding="utf-8")
    (accepted / "safety" / "more.toml").write_text("".join(blocks[4:]), encoding="utf-8")
    assert run("check")[0] == 0


def test_new_design_and_removed_design(accepted: Path, run: Runner) -> None:
    more = accepted / "safety" / "more.toml"
    more.write_text('[[design]]\nid = "D-2"\ntitle = "Second spring"\nparents = ["R-1"]\n', "utf-8")
    assert "T-power: has to be repeated (new: D-2)" in run("check")[1]
    more.unlink()
    edit(accepted, 'parents = ["R-1"]\nfiles = ["src', 'parents = ["R-2"]\nfiles = ["src')
    output = run("check")[1]
    assert "removed: D-spring" in output


def test_evidence_of_a_removed_item(accepted: Path, run: Runner) -> None:
    edit(accepted, 'id = "T-power"', 'id = "T-new"')
    output = run("check")[1]
    assert "missing-evidence: T-new" in output
    assert "safety/evidence.lock: orphaned-evidence: T-power" in output


def test_one_test_does_not_depend_on_another(accepted: Path, run: Runner) -> None:
    more = accepted / "safety" / "more.toml"
    more.write_text(
        '[[test]]\nid = "T-2"\ntitle = "Second"\nparents = ["R-1"]\nresult = "second"\n', "utf-8"
    )
    output = run("check")[1]
    assert "missing-evidence: T-2" in output
    assert "stale-evidence" not in output


def test_sarif(accepted: Path, run: Runner, tmp_path: Path) -> None:
    target = tmp_path / "out.sarif"
    assert run("check", "--sarif", str(target))[0] == 0
    assert json.loads(target.read_text(encoding="utf-8"))["runs"][0]["results"] == []
    assert target.read_text(encoding="utf-8").startswith('{\n  "$schema": "https://')
    (accepted / "src" / "spring.c").write_text("x", encoding="utf-8")
    assert run("check", "--sarif", str(target))[0] == 1
    content = json.loads(target.read_text(encoding="utf-8"))
    assert content["version"] == "2.1.0"
    driver = content["runs"][0]["tool"]["driver"]
    result = content["runs"][0]["results"][0]
    assert driver["rules"][result["ruleIndex"]]["id"] == result["ruleId"] == "stale-evidence"
    location = result["locations"][0]["physicalLocation"]["artifactLocation"]["uri"]
    assert location == "safety/items.toml"


def test_failed_and_skipped_results(root: Path, tmp_path: Path, run: Runner) -> None:
    results = write_results(tmp_path / "r.xml", power="failure", request="skipped")
    code, output = run("accept", str(results))
    assert code == 1
    assert "T-power: the test case power has failed" in output
    assert "T-request: the test case request has skipped" in output
    assert run("check")[1].count("missing-evidence") == 2


def test_a_failed_test_loses_its_old_evidence(accepted: Path, tmp_path: Path, run: Runner) -> None:
    results = write_results(tmp_path / "r.xml", power="error", request="passed")
    assert run("accept", str(results))[0] == 1
    output = run("check")[1]
    assert "missing-evidence: T-power" in output
    assert "T-request" not in output


def test_missing_result(root: Path, tmp_path: Path, run: Runner) -> None:
    code, output = run("accept", str(write_results(tmp_path / "r.xml", power="passed")))
    assert code == 1
    assert "T-request: the results have no test case request" in output


def test_results_older_than_the_code(root: Path, tmp_path: Path, run: Runner) -> None:
    results = write_results(tmp_path / "r.xml", power="passed", request="passed")
    touch_later(root / "src" / "spring.c", results)
    touch_later(root / "safety" / "items.toml", results)
    code, output = run("accept", str(results))
    assert code == 1
    assert output == "nothing accepted: modified after the tests: safety/items.toml, src/spring.c\n"
    assert not (root / "safety" / "evidence.lock").exists()


def test_results_as_old_as_the_code(root: Path, tmp_path: Path, run: Runner) -> None:
    results = write_results(tmp_path / "r.xml", power="passed", request="passed")
    moment = (root / "src" / "spring.c").stat().st_mtime_ns + 1_000_000_000
    for path in (results, root / "src" / "spring.c", root / "safety" / "items.toml"):
        os.utime(path, ns=(moment, moment))
    assert run("accept", str(results))[0] == 0


def test_nothing_is_accepted_with_wrong_links(root: Path, tmp_path: Path, run: Runner) -> None:
    edit(root, 'parents = ["R-2"]\nfiles = ["tests', 'parents = ["R-9"]\nfiles = ["tests')
    results = write_results(tmp_path / "r.xml", power="passed", request="passed")
    code, output = run("accept", str(results))
    assert code == 1
    assert "safety/items.toml: unknown-parent: T-request: " in output
    assert output.endswith("nothing accepted: the links have to be corrected first\n")


def test_several_result_files(root: Path, tmp_path: Path, run: Runner) -> None:
    first = write_results(tmp_path / "a.xml", power="passed", request="passed")
    second = write_results(tmp_path / "b.xml", request="failure")
    code, output = run("accept", str(first), str(second))
    assert code == 1
    assert "1 result(s) accepted, 1 missing" in output


@pytest.mark.parametrize(
    ("content", "message"),
    [
        ("<testsuite></testsuite>", "no test case found"),
        ("<testsuite><testcase/></testsuite>", "a test case has no name"),
        ("<testsuite>", "no element found"),
        ('<!DOCTYPE x [<!ENTITY a "b">]><testsuite/>', "a document type is not accepted"),
    ],
)
def test_wrong_result_files(
    root: Path, tmp_path: Path, run: Runner, content: str, message: str
) -> None:
    path = tmp_path / "r.xml"
    path.write_text(content, encoding="utf-8")
    code, output = run("accept", str(path))
    assert code == 2
    assert message in output
    path.unlink()
    assert run("accept", str(path))[0] == 2


def test_results_of_ctest(root: Path, tmp_path: Path, run: Runner) -> None:
    path = tmp_path / "r.xml"
    path.write_text(
        '<testsuite name="x"><testcase name="power" status="run"/>'
        '<testcase name="request" status="notrun"/></testsuite>',
        encoding="utf-8",
    )
    assert "T-request: the test case request has skipped" in run("accept", str(path))[1]
    path.write_text(
        '<testsuite><testcase name="power" status="fail"/><testcase name="request" status="run"/>'
        "</testsuite>",
        encoding="utf-8",
    )
    assert "T-power: the test case power has failed" in run("accept", str(path))[1]


@pytest.mark.parametrize(
    "content",
    [
        "",
        "[]",
        '{"version": 2, "evidence": {}}',
        '{"version": 1}',
        '{"version": 1, "evidence": {"T": 1}}',
        '{"version": 1, "evidence": {"T": {"a": 1}}}',
    ],
)
def test_damaged_lock(accepted: Path, run: Runner, content: str) -> None:
    (accepted / "safety" / "evidence.lock").write_text(content, encoding="utf-8")
    assert run("check")[0] == 2


def test_lock_is_repeatable(accepted: Path, tmp_path: Path, run: Runner) -> None:
    lock = accepted / "safety" / "evidence.lock"
    first = lock.read_bytes()
    results = write_results(tmp_path / "r.xml", request="passed", power="passed")
    assert run("accept", str(results))[0] == 0
    assert lock.read_bytes() == first
    assert [p.name for p in lock.parent.iterdir() if p.name.endswith(".tmp")] == []


def test_lock_in_a_new_directory(root: Path, tmp_path: Path, run: Runner) -> None:
    project = root / "evidence.toml"
    text = project.read_text(encoding="utf-8").replace("safety/evidence.lock", "a/b/evidence.lock")
    project.write_text(text, encoding="utf-8")
    results = write_results(tmp_path / "r.xml", power="passed", request="passed")
    assert run("accept", str(results))[0] == 0
    assert run("check")[0] == 0
    mode = stat.S_IMODE((root / "a" / "b" / "evidence.lock").stat().st_mode)
    # Windows knows only one of these bits: the file can be written.
    assert mode == (0o666 if os.name == "nt" else 0o644)


def test_text_of_the_lock(tmp_path: Path) -> None:
    """The file is reviewed by people. Its layout does not depend on the order of the items."""
    path = tmp_path / "lock"
    Lock({"T-2": {"b": "1", "a": "2"}, "T-1": {"c": "3"}}).write(path)
    assert path.read_text(encoding="utf-8") == (
        '{\n "evidence": {\n  "T-1": {\n   "c": "3"\n  },\n'
        '  "T-2": {\n   "a": "2",\n   "b": "1"\n  }\n },\n "version": 1\n}\n'
    )


def test_fingerprints_stay_the_same(root: Path, run: Runner) -> None:
    """Another way of calculation would make all accepted evidence of all projects invalid.

    The value was calculated outside this program, from the description in docs/reference.md.
    """
    items = root / "safety" / "items.toml"
    items.write_text(
        items.read_text(encoding="utf-8").replace("Spring", "Druckfeder \u00f8 4"), "utf-8"
    )
    project = load_project(root)
    digest = hashlib.sha256(b"/* src/spring.c */\n").hexdigest()
    text = (
        f'{{"files":{{"src/spring.c":"{digest}"}},"id":"D-spring","kind":"design",'
        '"method":"evidence-graph fingerprint 1","packages":[],"parents":["R-1"],"result":"",'
        '"text":"","title":"Druckfeder \\u00f8 4"}'
    )
    expected = hashlib.sha256(text.encode("ascii")).hexdigest()
    assert Files(project).fingerprint(project.items["D-spring"]) == expected


def test_a_forged_fingerprint_is_not_valid(accepted: Path, run: Runner) -> None:
    lock = accepted / "safety" / "evidence.lock"
    content = json.loads(lock.read_text(encoding="utf-8"))
    for evidence, inputs in content["evidence"].items():
        for name in inputs:
            changed = json.loads(json.dumps(content))
            changed["evidence"][evidence][name] = "0" * 64
            lock.write_text(json.dumps(changed), encoding="utf-8")
            assert f"stale-evidence: {evidence}" in run("check")[1]


def test_interrupted_write_keeps_the_old_lock(
    accepted: Path, tmp_path: Path, run: Runner, monkeypatch: pytest.MonkeyPatch
) -> None:
    lock = accepted / "safety" / "evidence.lock"
    before = lock.read_bytes()

    def fail(*_: object) -> None:
        raise KeyboardInterrupt

    results = write_results(tmp_path / "r.xml", power="failure", request="passed")
    monkeypatch.setattr(Path, "replace", fail)
    with pytest.raises(KeyboardInterrupt):
        run("accept", str(results))
    assert lock.read_bytes() == before
    assert sorted(p.name for p in lock.parent.iterdir()) == ["evidence.lock", "items.toml"]


def test_unreadable_files(
    accepted: Path, tmp_path: Path, run: Runner, monkeypatch: pytest.MonkeyPatch
) -> None:
    results = write_results(tmp_path / "r.xml", power="passed", request="passed")
    original_stat, original_read = Path.stat, Path.read_bytes

    def failing_stat(path: Path, *, follow_symlinks: bool = True) -> os.stat_result:
        if path == results:
            raise PermissionError(13, "Permission denied")
        return original_stat(path, follow_symlinks=follow_symlinks)

    def read_bytes(path: Path) -> bytes:
        if path.suffix == ".c":
            raise PermissionError(13, "Permission denied")
        return original_read(path)

    monkeypatch.setattr(Path, "stat", failing_stat)
    assert run("accept", str(results))[0] == 2
    monkeypatch.undo()
    monkeypatch.setattr(Path, "read_bytes", read_bytes)
    code, output = run("check")
    assert code == 2
    assert "Permission denied" in output


@pytest.mark.parametrize(
    ("wanted", "outcome"),
    [
        ("fast", Outcome.PASSED),
        ("a.test_one.fast", Outcome.PASSED),
        ("a.test_one.*", Outcome.SKIPPED),
        ("a.*", Outcome.FAILED),
        ("*", Outcome.FAILED),
        ("a.test_two.broken[*]", Outcome.FAILED),
        ("a.test_two.broken[x-1]", Outcome.PASSED),
        ("a.test_two.broken[x-?]", None),
        ("a.test_one", None),
        ("A.test_one.*", None),
        ("", None),
    ],
)
def test_groups_of_cases(tmp_path: Path, wanted: str, outcome: Outcome | None) -> None:
    path = tmp_path / "r.xml"
    path.write_text(
        """<testsuites><testsuite>
        <testcase classname="a.test_one" name="fast"/>
        <testcase classname="a.test_one" name="slow"><skipped/></testcase>
        <testcase classname="a.test_two" name="broken[x-1]"/>
        <testcase classname="a.test_two" name="broken[x-2]"><failure/></testcase>
        </testsuite></testsuites>""",
        encoding="utf-8",
    )
    assert read_results([path]).outcome(wanted) is outcome


def test_a_repeated_case_has_to_pass_each_time() -> None:
    for order in ((Outcome.PASSED, Outcome.FAILED), (Outcome.FAILED, Outcome.PASSED)):
        results = Results()
        for outcome in order:
            results.add("", "case", outcome)
        assert results.outcome("case") is Outcome.FAILED


@pytest.mark.parametrize("encoding", ["utf-8", "utf-16"])
def test_entities_are_never_expanded(
    root: Path, tmp_path: Path, run: Runner, encoding: str
) -> None:
    entities = "".join(f'<!ENTITY e{i} "{f"&e{i - 1};" * 10 if i else "x"}">' for i in range(12))
    path = tmp_path / "r.xml"
    text = f'<?xml version="1.0"?><!DOCTYPE x [{entities}]><x><testcase name="&e11;"/></x>'
    path.write_text(text, encoding=encoding)
    code, output = run("accept", str(path))
    assert code == 2
    assert "a document type is not accepted" in output
