"""Main orchestration: fetch corpora, diff hashes, write change files."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from .models import ChangeSet, CorpusConfig, UpdateResult
from .sources import GitSource, ZipSource
from .state import HashState


CHANGES_FILE = ".corpus-changes.json"
CHANGES_LOG_FILE = ".corpus-changes.log.json"


class Updater:
    """Fetch corpora from upstream and produce per-file change sets.

    Usage::

        updater = Updater(Path("./corpus"), configs)
        result = updater.update_all()
        for name, cs in result.changes.items():
            for path in cs.changed_files():
                reindex(name, path)
    """
    def __init__(self, corpus_dir: Path, configs: list[CorpusConfig]) -> None:
        self.corpus_dir = corpus_dir
        self.configs = configs
        self._state = HashState(corpus_dir)

    def update_all(self, only: list[str] | None = None) -> UpdateResult:
        result = UpdateResult()
        state = self._state.load()

        for config in self.configs:
            if only and config.name not in only:
                continue
            changeset = self._update_one(config, state)
            result.changes[config.name] = changeset

        self._state.save(state)
        self._write_change_files(result)
        return result

    def _update_one(self, config: CorpusConfig, state: dict) -> ChangeSet:
        dest = self.corpus_dir / config.name
        corpus_state = state.setdefault(config.name, {})
        old_files: dict[str, str] = corpus_state.get("files", {})

        if config.source.type == "git":
            source = GitSource(config.source.url)
            source.fetch(dest)
        elif config.source.type == "zip":
            source = ZipSource(config.source.url, config.source.strip_prefix)
            cached_meta = {
                k: corpus_state[k]
                for k in ("etag", "last_modified")
                if k in corpus_state
            }
            _, new_meta = source.fetch(dest, cached_meta)
            corpus_state.update(new_meta)
        else:
            raise ValueError(f"Unknown source type: {config.source.type!r}")

        new_files = self._state.snapshot_dir(dest) if dest.exists() else {}
        changeset = self._state.diff(config.name, old_files, new_files)

        corpus_state["source"] = {"type": config.source.type, "url": config.source.url}
        corpus_state["last_updated"] = datetime.now(timezone.utc).isoformat()
        corpus_state["files"] = new_files

        return changeset

    def _write_change_files(self, result: UpdateResult) -> None:
        run_at = datetime.now(timezone.utc).isoformat()
        payload: dict = {"run_at": run_at}
        for name, cs in result.changes.items():
            payload[name] = cs.to_dict()

        changes_path = self.corpus_dir / CHANGES_FILE
        changes_path.write_text(json.dumps(payload, indent=2))

        log_path = self.corpus_dir / CHANGES_LOG_FILE
        log: list = []
        if log_path.exists():
            try:
                log = json.loads(log_path.read_text())
            except json.JSONDecodeError:
                log = []
        log.append(payload)
        log_path.write_text(json.dumps(log, indent=2))
