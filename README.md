# dapytains-corpus-updater

A library and CLI for keeping local research corpora up to date while avoiding unnecessary cache invalidation. Instead of treating every update as a full rebuild trigger, it tracks SHA-256 hashes per file and produces a structured change list — only the files that actually changed.

Corpora can be sourced from Git repositories or ZIP archives.

---

## Installation

```bash
pip install -e .
```

Requires Python 3.11+. No heavy dependencies — only `click` and the standard library (`subprocess`, `urllib`, `zipfile`, `hashlib`, `json`, `tomllib`).

---

## Configuration

Create a `corpora.toml` at your project root:

```toml
corpus_dir = "./corpus"

[corpora.freed-corpus]
type = "git"
url  = "https://gitlab.inria.fr/almanach/cllg/freed-corpus"

[corpora.first1k-greek]
type = "zip"
url  = "https://github.com/OpenGreekAndLatin/First1KGreek/archive/refs/heads/master.zip"
strip_prefix = "First1KGreek-master"
```

`corpus_dir` sets the parent directory where corpora are stored. Each corpus is placed in a subdirectory named after its key (e.g. `./corpus/freed-corpus`). You can override `corpus_dir` at the command line with `--corpus-dir`.

### Source types

**`git`** — clones the repository on first run, then runs `git pull --ff-only` on subsequent runs.

**`zip`** — downloads and extracts the archive. Uses HTTP `ETag` / `Last-Modified` headers to skip re-downloading when the remote file has not changed.

| Key | Required | Description |
|---|---|---|
| `type` | yes | `"git"` or `"zip"` |
| `url` | yes | Remote URL |
| `strip_prefix` | zip only | Subfolder inside the ZIP to use as the corpus root |

---

## CLI

### `corpus-updater update`

Fetch upstream changes and compute the diff for each corpus.

```
corpus-updater update [--corpus-dir PATH] [--config FILE] [--corpus NAME ...]
```

- `--corpus-dir` overrides the `corpus_dir` in `corpora.toml`
- `--config` points to an alternative config file (default: `./corpora.toml`)
- `--corpus` can be repeated to update only specific corpora

```
$ corpus-updater update
  freed-corpus: +12 modified=3 -1
  first1k-greek: no changes

Change list written to corpus/.corpus-changes.json
```

### `corpus-updater status`

Show the result of the last update run without fetching anything.

```
corpus-updater status [--corpus-dir PATH] [--config FILE]
```

### `corpus-updater changes`

Print the last change list in human-readable or JSON form.

```
corpus-updater changes [--corpus-dir PATH] [--config FILE] [--json]
```

```
$ corpus-updater changes
Run at: 2026-06-16T09:00:00+00:00

[freed-corpus]
  + data/tlg0032/tlg002/tlg0032.tlg002.cllg-grc1.xml
  ~ data/tlg0001/tlg001/tlg0001.tlg001.cllg-grc1.xml
  - data/tlg0099/tlg003/tlg0099.tlg003.cllg-grc1.xml
```

---

## Persistent files

All files are written inside `corpus_dir`:

| File | Purpose |
|---|---|
| `.corpus-state.json` | SHA-256 hashes for every tracked file, plus source metadata. Updated after each run. |
| `.corpus-changes.json` | Change list from the most recent run. Overwritten each time. |
| `.corpus-changes.log.json` | Append-only log of every run's change list, with timestamps. |

`.git/` directories are excluded from hashing.

---

## Library API

```python
from pathlib import Path
from dapytains_corpus_updater import Updater, load_config

_, configs = load_config(Path("corpora.toml"))
result = Updater(Path("./corpus"), configs).update_all()

for corpus_name, changes in result.changes.items():
    if changes.has_changes:
        for path in changes.changed_files():   # added + modified
            reindex(corpus_name, path)
        for path in changes.deleted:
            drop_from_index(corpus_name, path)
```

### `load_config(path) -> (corpus_dir | None, list[CorpusConfig])`

Parse a `corpora.toml` file. Returns the configured `corpus_dir` (or `None` if not set) and a list of `CorpusConfig` objects.

### `Updater(corpus_dir, configs)`

| Method | Returns | Description |
|---|---|---|
| `update_all(only=None)` | `UpdateResult` | Update all corpora (or just those named in `only`). Writes state and change files. |

### `UpdateResult`

| Attribute / method | Description |
|---|---|
| `changes` | `dict[str, ChangeSet]` keyed by corpus name |
| `any_changes()` | `True` if any corpus has changes |
| `changed_files(corpus)` | Added + modified paths for a named corpus |

### `ChangeSet`

| Attribute / property | Description |
|---|---|
| `corpus` | Corpus name |
| `added` | List of new file paths (relative to corpus root) |
| `modified` | List of changed file paths |
| `deleted` | List of removed file paths |
| `has_changes` | `True` if any list is non-empty |
| `changed_files()` | `added + modified` |
| `to_dict()` | Serialisable dict with `added`, `modified`, `deleted` keys |

### `CorpusConfig` / `CorpusSource`

```python
from dapytains_corpus_updater import CorpusConfig, CorpusSource

config = CorpusConfig(
    name="freed-corpus",
    source=CorpusSource(type="git", url="https://gitlab.inria.fr/almanach/cllg/freed-corpus"),
)
```

Construct these directly if you want to drive the updater programmatically without a TOML file.

---

## Change list JSON format

`.corpus-changes.json`:

```json
{
  "run_at": "2026-06-16T09:00:00+00:00",
  "freed-corpus": {
    "added":    ["data/tlg0032/tlg002/tlg0032.tlg002.cllg-grc1.xml"],
    "modified": ["data/tlg0001/tlg001/tlg0001.tlg001.cllg-grc1.xml"],
    "deleted":  []
  }
}
```

`.corpus-changes.log.json` is an array of the same objects, one per run.

---

## Development

```bash
pip install -e .
pip install pytest
pytest
```
