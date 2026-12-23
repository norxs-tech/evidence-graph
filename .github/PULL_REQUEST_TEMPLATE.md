## Summary

<!-- What does this change do, and why? -->

Closes #

## Checklist

- [ ] New or changed behaviour has a test that fails without the change
- [ ] `pytest --cov` passes with 100 % of statements and branches
- [ ] `ruff check .`, `ruff format --check .` and `mypy` report nothing
- [ ] `evidence-graph check` has no finding, the lock file is updated
- [ ] `CHANGELOG.md` is updated, and `docs/reference.md` if a field, rule or format changes
- [ ] The bill of materials is updated (`python3 tools/generate_sbom.py`)

Please report vulnerabilities in private, see `SECURITY.md`.
