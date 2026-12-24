# evidence-graph

Finds out which safety evidence a change invalidates. Goals, requirements, design, tests and test
results are linked in plain text files next to the code. When a file changes, the tool names the
tests that have to be repeated, and the build fails until that has happened.
A reference implementation by [norxs Technology LLC](https://www.norxs.com/).

[![CI](https://github.com/norxs-tech/evidence-graph/actions/workflows/ci.yml/badge.svg)](https://github.com/norxs-tech/evidence-graph/actions/workflows/ci.yml)
[![CodeQL](https://github.com/norxs-tech/evidence-graph/actions/workflows/codeql.yml/badge.svg)](https://github.com/norxs-tech/evidence-graph/actions/workflows/codeql.yml)

| | |
|---|---|
| **Version** | 0.1.0 · [Releases](https://github.com/norxs-tech/evidence-graph/releases) · [Changes](CHANGELOG.md) |
| **Language** | Python 3.11 or later, no other packages at run time |
| **Reads** | TOML, JUnit XML from CTest, pytest, GoogleTest and others |
| **Writes** | Markdown, CSV, Mermaid, SARIF 2.1.0, JSON |
| **Evidence** | [Test report](docs/test-report.md) · [Traceability of this tool](docs/traceability.md) |
| **Compliance** | [ISO/IEC 5230 and ISO/IEC 18974](docs/openchain.md) |
| **Bill of materials** | [SPDX 2.3](sbom/evidence-graph-0.1.0.spdx.json) |
| **License** | [Apache-2.0](LICENSE) |

## Why

A safety project has a traceability matrix. It says that a test exists for each requirement. It
does not say whether that test ran against the code of today. After a security patch in a
library, somebody has to decide which safety evidence still counts, and that work is often done
by hand in a spreadsheet.

evidence-graph answers three questions from the command line and in CI:

1. **Is anything missing?** A requirement without a test, a test without a requirement, a link
   into nowhere.
2. **What is out of date?** Each accepted result is bound to the content of the files and the
   wording of the requirements it was made for.
3. **What does this change cost?** For a file, a Git revision or a third-party package: which
   items it touches, what they are derived from, and which tests have to run again.

## Example

`examples/brake` holds a small project. Two tests, both accepted:

```console
$ evidence-graph check
7 items, 2 of them evidence: 0 finding(s)
```

Somebody changes `src/request.c`:

```console
$ evidence-graph check
safety/tests.toml: stale-evidence: T-forged: has to be repeated (changed: D-request)
7 items, 2 of them evidence: 1 finding(s)
```

A new version of a library arrives. What does it reach?

```console
$ evidence-graph impact --package mbedtls
Touched:
  D-request  Check of the request

Derived from:
  H-01  The load drops because the brake opens by itself
  SR-01  The brake stays closed without a valid request

To be repeated:
  T-forged  Forged, old and repeated requests
      D-request - SR-01 - T-forged
```

The other test does not appear, because nothing connects it with the library. The last line shows
the way from the change to the test, so that a reviewer can follow it.

## How it works

```toml
# safety/requirements.toml
[[requirement]]
id = "SR-01"
title = "The brake stays closed without a valid request"
parents = ["H-01"]

# safety/design.toml
[[design]]
id = "D-request"
title = "Check of the request"
parents = ["SR-01"]
files = ["src/request.c"]
packages = ["mbedtls"]

# safety/tests.toml
[[test]]
id = "T-forged"
title = "Forged, old and repeated requests"
parents = ["SR-01"]
files = ["tests/test_request.c"]
result = "request"
```

A test depends on the requirements it verifies, on everything those are derived from, and on the
design that implements them. When its result is accepted, the fingerprints of all these items go
into a lock file. The check calculates them again and compares.

The kinds are yours. `evidence.toml` says which exist, which links they need, and which of them
have a result. "Hazard, requirement, design, test" is one choice; "claim, argument, evidence" or
"threat, measure, test" work as well. The [reference](docs/reference.md) has all fields and rules.

## Installation

```bash
pip install git+https://github.com/norxs-tech/evidence-graph@v0.1.0
```

## In CI

```yaml
- run: ctest --test-dir build --output-junit results.xml
- run: evidence-graph accept build/results.xml     # for the state that was just tested
- run: evidence-graph check --sarif evidence.sarif
```

To keep the evidence of a release in the repository, commit the lock file. `evidence-graph check`
then fails on every branch that changes something without repeating its tests.

| Command | Purpose | Exit code 1 |
|---|---|---|
| `check` | Links and evidence, optionally as SARIF | At least one finding |
| `check --links-only` | Links only | At least one finding |
| `accept FILE...` | Take over passed results | A result is missing or has failed |
| `impact FILE...` | Effect of changed files | |
| `impact --since REVISION` | Effect of all changes since a Git revision | |
| `impact --package NAME` | Effect of a changed third-party package | |
| `report --format FORMAT` | Matrix as `markdown`, `csv` or `mermaid` | |

Exit code 2 means that the input cannot be used, for example a misspelled field.

## Verification

<!-- results: written by tools/make_report.py -->

| Check | Result |
|---|---|
| Tests | 137 of 137 passed, with each of Python 3.11.18, Python 3.12.3, Python 3.13.18, Python 3.14.6 |
| Coverage of `src/` | 100 % of 730 statements, 100 % of 218 branches |
| Planted errors | 219 of 228 found, 9 without an effect, 0 not found |
| ruff, mypy in strict mode | 0 findings |
| The tool applied to itself | 16 items, 4 of them evidence: 0 finding(s) |

<!-- end of results -->

The [test report](docs/test-report.md) is written by the program that runs the tests. The tool
also checks itself: `evidence.toml` in this repository links its own requirements with its tests.

[safety-tracing-log](https://github.com/norxs-tech/safety-tracing-log) uses evidence-graph for a C
library with 19 requirements.

## Status and limitations

- The tool knows the links that somebody has written down. It does not read code, and it does not
  notice a link that is missing in the design.
- A changed comment counts as a change. The tool compares bytes, not meaning.
- Package names are entered by hand. Reading them from a bill of materials is planned.
- The lock file is not signed. Somebody who can commit can also edit it. Review it like code.
- Accepted is what the result file says. Whether a test is good enough is a question for a
  review, or for a mutation check.
- There is no exchange with requirement tools such as ReqIF yet.
- The tool is not qualified. A project that relies on it needs a tool evaluation, for example after
  ISO 26262-8, clause 11, or IEC 61508-3, 7.4.4.

## Build and test

```bash
pip install -e . pytest pytest-cov ruff mypy
ruff check . && mypy
pytest --cov
```

## Support and security

| Subject | Contact |
|---|---|
| Question, defect, proposal | [Issues](https://github.com/norxs-tech/evidence-graph/issues) |
| Vulnerability | security@norxs.com, in private. See [SECURITY.md](SECURITY.md) |
| Integration, safety and security work products | contact@norxs.com |

[CONTRIBUTING.md](CONTRIBUTING.md) describes the rules for changes.

## License

[Apache License 2.0](LICENSE).

(c) 2026 norxs Technology LLC
