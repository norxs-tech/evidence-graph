# Reference

## 1. Project file `evidence.toml`

```toml
[project]
name = "Holding brake"
items = ["safety/*.toml"]        # files with items, patterns are allowed
lock = "safety/evidence.lock"    # accepted evidence

[kinds.requirement]
parents = ["hazard"]             # needs at least one parent of these kinds
children = ["design", "test"]    # needs at least one child of each of these kinds

[kinds.test]
parents = ["requirement"]
result = true                    # items of this kind are evidence
```

A kind without `parents` stands at the top. A kind may name itself as a parent, for example for
requirements that are refined.

## 2. Items

Each item is a table in a list with the name of its kind.

| Field | Meaning | Needed |
|---|---|---|
| `id` | Unique name: letters, digits, `.`, `_`, `-` | Yes |
| `title` | One line | Yes |
| `text` | Explanation | |
| `parents` | Items it is derived from | If the kind says so |
| `files` | Files that belong to it, patterns are allowed | |
| `packages` | Third-party packages it uses | |
| `result` | Name of the test case | For evidence, and only there |

An unknown field is an error. A misspelled field would otherwise mean a link that nobody misses.

Paths are relative to the project and must not leave it. They are written with `/` and with the
capital and small letters of the file names: Linux tells them apart, Windows and macOS usually do
not. `*` stands for any text within a directory, `**` for any number of directories.

`result` is the name of a test case or class name and name joined by a dot. `*` stands for any
text: `tests.test_brake.*` are all cases of a file. A group has passed if it has at least one case
and all of them have passed.

## 3. What a result depends on

A test depends on

- itself: definition and files,
- its parents and everything above them,
- everything that is derived from its parents, except other evidence.

If the requirement above it gets a new design item, the test has to be repeated. If a second test
is added next to it, it does not.

## 4. Rules

| Rule | Meaning |
|---|---|
| `unknown-parent` | A parent does not exist |
| `wrong-parent` | A parent has a kind that is not allowed |
| `missing-parent` | The item has no parent of an allowed kind |
| `missing-child` | Nothing of a required kind is derived from the item |
| `cycle` | The item is its own ancestor |
| `no-file` | A pattern matches no file |
| `shared-result` | Two items name the same test case |
| `missing-evidence` | No result was accepted |
| `stale-evidence` | Something the result depends on has changed, is new or is gone |
| `orphaned-evidence` | The lock holds a result for an item that does not exist |

The last three are not checked with `--links-only`.

## 5. Accepting results

`accept` replaces the lock with the results of the given files. It refuses

- everything, if the links have findings,
- everything, if a file of an item was modified after the oldest result file,
- each result that has failed, was skipped or does not exist. An older result of the same item is
  removed as well.

If a test case occurs in several files, it has to pass in each of them.

## 6. Lock file

JSON with sorted keys, so that a change is readable in a review. For each piece of evidence it
holds the fingerprint of every item it depends on.

A fingerprint is SHA-256 over a JSON object with the fields `files`, `id`, `kind`, `method`,
`packages`, `parents`, `result`, `text` and `title`, in this order, without spaces, in ASCII with
`\uXXXX` for all other characters. `files` maps each path to the SHA-256 value of its content,
`method` is `evidence-graph fingerprint 1`, and lists are sorted. A missing text is empty. Order and
place of the definitions do not matter. Line ends do: keep them the same on
all platforms, for example with `* text=auto eol=lf` in `.gitattributes`.

## 7. Impact

Changed files are assigned to items by the patterns in `files`. Files that belong to no item are
listed on their own, so that a gap in the model can be seen. A changed file with items counts for
all items in it.

`--since` uses `git diff` and includes files that are not committed or not tracked yet. Deleted
files count as well.

`impact` and `check` follow the same links. What `impact` names before a change is what `check`
finds after it.

## 8. Output

The output is UTF-8 on every system, also when it is redirected on Windows. Bytes of a file name
that are no text are shown as escape sequences.

## 9. Limits

XML with a document type is refused, because its entities can exhaust the memory. Result files are
otherwise read completely; do not feed files from an untrusted source without a limit for their
size.
