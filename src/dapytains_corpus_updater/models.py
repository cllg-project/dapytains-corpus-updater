"""Data models shared across the library."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal


@dataclass
class CorpusSource:
    """Remote source definition for a single corpus."""

    type: Literal["git", "zip"]
    url: str
    strip_prefix: str = ""  # zip only: subfolder inside the archive to use as root


@dataclass
class CorpusConfig:
    """Named corpus with its source."""

    name: str
    source: CorpusSource


@dataclass
class ChangeSet:
    """File-level diff for one corpus between two consecutive runs."""

    corpus: str
    added: list[str] = field(default_factory=list)
    modified: list[str] = field(default_factory=list)
    deleted: list[str] = field(default_factory=list)

    @property
    def has_changes(self) -> bool:
        return bool(self.added or self.modified or self.deleted)

    def changed_files(self) -> list[str]:
        """Paths that exist in the new state (added + modified)."""
        return self.added + self.modified

    def to_dict(self) -> dict:
        return {
            "added": self.added,
            "modified": self.modified,
            "deleted": self.deleted,
        }


@dataclass
class UpdateResult:
    """Aggregated result of an update_all() call."""

    changes: dict[str, ChangeSet] = field(default_factory=dict)

    def any_changes(self) -> bool:
        return any(cs.has_changes for cs in self.changes.values())

    def changed_files(self, corpus: str) -> list[str]:
        """Added + modified paths for the named corpus."""
        cs = self.changes.get(corpus)
        return cs.changed_files() if cs else []
