# Contributing

Contributions are welcome. Open an issue for anything larger than a correction.

## Rules

| Subject | Rule |
|---|---|
| Dependencies | None at run time |
| Style | `ruff format` and `ruff check`, configuration in `pyproject.toml` |
| Types | `mypy` in strict mode, without errors |
| Comments | English. Say why, not what. Docstring for every public name |
| Input | Unknown or malformed input is an error that names the place, never a guess |
| Tests | Statements and branches of `src/` stay at 100 %. A corrected defect comes with a test |

After the tests have passed, accept the results for this repository:

```bash
pytest --junit-xml=build/results.xml
evidence-graph accept build/results.xml
```

## Pull request

- Describe the reason and the tests.
- Update `CHANGELOG.md` under `[Unreleased]`.
- Run `python3 tools/generate_sbom.py`.
- By submitting a change you agree that it is licensed under the Apache License 2.0 and that it is
  your own work.

Never report a vulnerability in an issue or a pull request. See [SECURITY.md](SECURITY.md).
