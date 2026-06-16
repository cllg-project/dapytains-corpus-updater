"""File-hash state: snapshot, persist, and diff corpus directories."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from .models import ChangeSet


class HashState:
    """Reads and writes .corpus-state.json, and computes per-file SHA-256 snapshots."""
    STATE_FILE = ".corpus-state.json"

    def __init__(self, corpus_dir: Path) -> None:
        self._path = corpus_dir / self.STATE_FILE

    def load(self) -> dict:
        if not self._path.exists():
            return {}
        with self._path.open() as f:
            return json.load(f)

    def save(self, state: dict) -> None:
        self._path.write_text(json.dumps(state, indent=2))

    def hash_file(self, path: Path) -> str:
        h = hashlib.sha256()
        with path.open("rb") as f:
            for chunk in iter(lambda: f.read(65536), b""):
                h.update(chunk)
        return f"sha256:{h.hexdigest()}"

    _SKIP_DIRS = {".git"}

    def snapshot_dir(self, root: Path) -> dict[str, str]:
        """Walk root and return {relative_posix_path: hash} for all files, skipping .git."""
        result: dict[str, str] = {}
        for p in root.rglob("*"):
            parts = p.relative_to(root).parts
            if any(part in self._SKIP_DIRS for part in parts):
                continue
            if p.is_file():
                rel = p.relative_to(root).as_posix()
                result[rel] = self.hash_file(p)
        return result

    def diff(
        self,
        corpus: str,
        old: dict[str, str],
        new: dict[str, str],
    ) -> ChangeSet:
        old_keys = set(old)
        new_keys = set(new)
        added = sorted(new_keys - old_keys)
        deleted = sorted(old_keys - new_keys)
        modified = sorted(k for k in old_keys & new_keys if old[k] != new[k])
        return ChangeSet(corpus=corpus, added=added, modified=modified, deleted=deleted)
