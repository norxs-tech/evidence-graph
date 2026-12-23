# Test report: evidence-graph

| | |
|---|---|
| **Document** | EVG-TR-001 |
| **Version under test** | 0.1.0 |
| **SHA-256 over sources and tests** | `98c3f301fd798d100d65f4e0f40fd299a67b3d09450c6d48679541ec265d69fb` |
| **Date of the runs** | 2026-12-23 18:11 UTC |
| **Host** | Linux x86_64 |

This report is written by `tools/make_report.py` from the results of the runs. Section 6 says what
was not tested, section 7 is for the review.

## 1. Result

**Every check has passed.**

| Check | Result |
|---|---|
| Tests | 137 of 137 passed, with each of Python 3.11.18, Python 3.12.3, Python 3.13.18, Python 3.14.6 |
| Coverage of `src/` | 100 % of 730 statements, 100 % of 218 branches |
| Planted errors | 219 of 228 found, 9 without an effect, 0 not found |
| ruff, mypy in strict mode | 0 findings |
| The tool applied to itself | 16 items, 4 of them evidence: 0 finding(s) |

## 2. Tests

| Interpreter | Cases | Result |
|---|---:|---|
| Python 3.11.18 | 137 | passed |
| Python 3.12.3 | 137 | passed |
| Python 3.13.18 | 137 | passed |
| Python 3.14.6 | 137 | passed |

All tests were repeated 10 times with Python 3.13.18; 10 runs passed.

| Requirement | Verified by | Cases |
|---|---|---:|
| EVG-R01 Malformed input is refused with a message that names the place | `tests/test_model.py` | 39 |
| EVG-R01 Malformed input is refused with a message that names the place | `tests/test_check.py` | 67 |
| EVG-R02 A missing, wrong or circular link is found | `tests/test_check.py` | 67 |
| EVG-R03 A change of anything that a result depends on makes the result invalid | `tests/test_check.py` | 67 |
| EVG-R03 A change of anything that a result depends on makes the result invalid | `tests/test_impact.py` | 24 |
| EVG-R04 The impact analysis names exactly the evidence that a change invalidates | `tests/test_impact.py` | 24 |
| EVG-R05 Reports show every link and the state of the evidence | `tests/test_report.py` | 7 |

Two tests compare the tool with itself or with the system instead of with written expectations:

- In 60 random projects, each file is changed once. The impact analysis has to name exactly the
  tests whose fingerprints change.
- The comparison of names with patterns has to agree with the file search of Python.

## 3. Coverage

| Kind | Covered | Existing |
|---|---:|---:|
| Statements | 730 | 730 |
| Branches | 218 | 218 |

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
| `cli.py` | 38 | 38 | 0 |
| `fingerprint.py` | 3 | 3 | 0 |
| `graph.py` | 16 | 16 | 0 |
| `impact.py` | 28 | 25 | 3 |
| `lock.py` | 20 | 19 | 1 |
| `model.py` | 51 | 48 | 3 |
| `report.py` | 29 | 29 | 0 |
| `results.py` | 14 | 13 | 1 |

[mutants.md](mutants.md) explains each change that has no effect.

## 6. What was not tested

- The tests ran on Linux. Windows and macOS were not tried.
- The largest project was generated: 3,001 items, checked in 0.2 s. No real project of
  this size was tried.
- Result files were written by the tests in the form of CTest and pytest. Both were also read from
  real runs: CTest from safety-tracing-log, pytest from this repository. Other programs were not
  tried.
- The tool is not qualified for a safety project.

## 7. Review

The fields are empty until a person has done the work.

| Step | Name | Qualification | Date | Result |
|---|---|---|---|---|
| Review of the source code | | | | |
| Review of requirements and tests | | | | |
| Release of this report | | | | |
