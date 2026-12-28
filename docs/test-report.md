# Test report: evidence-graph

| | |
|---|---|
| **Document** | EVG-TR-001 |
| **Version under test** | 0.1.2 |
| **SHA-256 over sources and tests** | `b15006d20502f519c6d59fa9cee082d1d461f8288e5930f690306af539882860` |
| **Date of the runs** | 2026-12-28 02:01 UTC |
| **Host** | Linux aarch64 |

This report is written by `tools/make_report.py` from the results of the runs. Section 6 gives its
scope.

## 1. Result

**Every check has passed.**

| Check | Result |
|---|---|
| Tests | 140 of 140 passed, with each of Python 3.11.18, Python 3.12.16, Python 3.13.18, Python 3.14.11 |
| Coverage of `src/` | 100 % of 735 statements, 100 % of 222 branches |
| Planted errors | 221 of 230 found, 9 without an effect, 0 not found |
| ruff, mypy in strict mode | 0 findings |
| The tool applied to itself | 16 items, 4 of them evidence: 0 finding(s) |

## 2. Tests

| Interpreter | Cases | Result |
|---|---:|---|
| Python 3.11.18 | 140 | passed |
| Python 3.12.16 | 140 | passed |
| Python 3.13.18 | 140 | passed |
| Python 3.14.11 | 140 | passed |

All tests were repeated 10 times with Python 3.13.18; 10 runs passed.

| Requirement | Verified by | Cases |
|---|---|---:|
| EVG-R01 Malformed input is refused with a message that names the place | `tests/test_model.py` | 41 |
| EVG-R01 Malformed input is refused with a message that names the place | `tests/test_check.py` | 67 |
| EVG-R02 A missing, wrong or circular link is found | `tests/test_check.py` | 67 |
| EVG-R03 A change of anything that a result depends on makes the result invalid | `tests/test_check.py` | 67 |
| EVG-R03 A change of anything that a result depends on makes the result invalid | `tests/test_impact.py` | 24 |
| EVG-R04 The impact analysis names exactly the evidence that a change invalidates | `tests/test_impact.py` | 24 |
| EVG-R05 Reports show every link and the state of the evidence | `tests/test_report.py` | 8 |

Two tests compare the tool with itself or with the system instead of with written expectations:

- In 60 random projects, each file is changed once. The impact analysis has to name exactly the
  tests whose fingerprints change.
- The comparison of names with patterns has to agree with the file search of Python.

## 3. Coverage

| Kind | Covered | Existing |
|---|---:|---:|
| Statements | 735 | 735 |
| Branches | 222 | 222 |

## 4. Static checks

| Check | Result |
|---|---|
| ruff check | no finding |
| ruff format | no finding |
| mypy, strict | no finding |

## 5. Planted errors

`tools/mutate.py` changes one place at a time: a comparison, `and` and `or`, `not`, a constant, or a
call that is left out. The tests have to notice each change.

| Module | Planted | Found | Without effect |
|---|---:|---:|---:|
| `__main__.py` | 1 | 1 | 0 |
| `accept.py` | 6 | 6 | 0 |
| `check.py` | 22 | 21 | 1 |
| `cli.py` | 39 | 39 | 0 |
| `fingerprint.py` | 3 | 3 | 0 |
| `graph.py` | 16 | 16 | 0 |
| `impact.py` | 28 | 25 | 3 |
| `lock.py` | 20 | 19 | 1 |
| `model.py` | 52 | 49 | 3 |
| `report.py` | 29 | 29 | 0 |
| `results.py` | 14 | 13 | 1 |

[mutants.md](mutants.md) explains each change that has no effect.

## 6. Scope

- **Systems.** The runs of this report were made on Linux. CI runs the tests with every change on
  Linux, Windows and macOS.
- **Size.** A generated project with 3,001 items is checked in 1.3 s.
- **Result files.** The tests read files in the form of CTest and pytest. Both are also read from
  real runs: CTest in safety-tracing-log, pytest in this repository.
- **Tool evaluation.** A project that relies on the tool carries it out, for example after ISO
  26262-8, clause 11.
