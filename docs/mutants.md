# Planted errors without an effect

`tools/mutate.py` changes one place of the program at a time and runs the tests. This page lists
the changes that no test can notice. The mutation check reads the list and fails if a change
survives that is not on it.

The first complete run found 25 surviving changes in 228. They led to tests for the exact text of
the lock file, for a fixed fingerprint, for titles with characters outside ASCII and for graphs with
very many paths.

## Protection against changes by our own code

`frozen=True` makes an assignment to a finished object an error. The program has no such assignment,
so nothing happens without the protection either. `mypy` would report one.

- check.py, `@dataclass(frozen=True)`: `True` -> `False`
- impact.py, `@dataclass(frozen=True)`: `True` -> `False`
- model.py, `@dataclass(frozen=True)`: `True` -> `False`

## Same result with more work

One more round compares an empty rest a second time.

- impact.py, `return any(_match_parts(name[i:], pattern[1:]) for i in range(len(name) + 1))`: `1` -> `2`

## Only the order of the numbers counts

- results.py, `_RANK = {Outcome.PASSED: 0, Outcome.SKIPPED: 1, Outcome.FAILED: 2}`: `2` -> `3`

## A case that needs a second program

The temporary file could only be missing if another program deleted it between two lines.

- lock.py, `Path(name).unlink(missing_ok=True)`: `True` -> `False`
