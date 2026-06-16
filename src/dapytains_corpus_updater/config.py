"""Parse corpora.toml into CorpusConfig objects."""

from __future__ import annotations

import tomllib
from pathlib import Path

from .models import CorpusConfig, CorpusSource


def load_config(config_path: Path) -> tuple[Path | None, list[CorpusConfig]]:
    """Parse corpora.toml. Returns (corpus_dir or None, list of CorpusConfig)."""
    with config_path.open("rb") as f:
        data = tomllib.load(f)

    corpus_dir_raw = data.get("corpus_dir")
    corpus_dir = Path(corpus_dir_raw) if corpus_dir_raw else None
    if corpus_dir and not corpus_dir.is_absolute():
        corpus_dir = config_path.parent / corpus_dir

    configs: list[CorpusConfig] = []
    for name, entry in data.get("corpora", {}).items():
        source = CorpusSource(
            type=entry["type"],
            url=entry["url"],
            strip_prefix=entry.get("strip_prefix", ""),
        )
        configs.append(CorpusConfig(name=name, source=source))

    return corpus_dir, configs
