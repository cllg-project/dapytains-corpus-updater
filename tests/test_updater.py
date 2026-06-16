import json
import zipfile
import tempfile
from pathlib import Path
from unittest.mock import patch

import pytest

from dapytains_corpus_updater.models import CorpusConfig, CorpusSource
from dapytains_corpus_updater.updater import Updater, CHANGES_FILE, CHANGES_LOG_FILE


def make_config(name: str, type_: str, url: str, strip_prefix: str = "") -> CorpusConfig:
    return CorpusConfig(name=name, source=CorpusSource(type=type_, url=url, strip_prefix=strip_prefix))


def fake_git_fetch(dest: Path, url: str, files: dict[str, str]) -> None:
    """Simulate a git clone by writing files to dest."""
    dest.mkdir(parents=True, exist_ok=True)
    (dest / ".git").mkdir()
    for rel, content in files.items():
        p = dest / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content)


def test_git_corpus_first_run(tmp_path):
    corpus_dir = tmp_path / "corpus"
    corpus_dir.mkdir()
    cfg = make_config("my-corpus", "git", "https://example.com/repo.git")

    def mock_fetch(self, dest):
        fake_git_fetch(dest, cfg.source.url, {"data/a.xml": "content a"})
        return "cloned"

    with patch("dapytains_corpus_updater.sources.git.GitSource.fetch", mock_fetch):
        updater = Updater(corpus_dir, [cfg])
        result = updater.update_all()

    cs = result.changes["my-corpus"]
    assert "data/a.xml" in cs.added
    assert cs.modified == []
    assert cs.deleted == []

    state = json.loads((corpus_dir / ".corpus-state.json").read_text())
    assert "my-corpus" in state
    assert "data/a.xml" in state["my-corpus"]["files"]

    changes = json.loads((corpus_dir / CHANGES_FILE).read_text())
    assert "data/a.xml" in changes["my-corpus"]["added"]

    log = json.loads((corpus_dir / CHANGES_LOG_FILE).read_text())
    assert len(log) == 1


def test_git_corpus_second_run_detects_modification(tmp_path):
    corpus_dir = tmp_path / "corpus"
    corpus_dir.mkdir()
    cfg = make_config("my-corpus", "git", "https://example.com/repo.git")
    dest = corpus_dir / "my-corpus"

    call_count = 0

    def mock_fetch(self, dest_):
        nonlocal call_count
        call_count += 1
        if call_count == 1:
            fake_git_fetch(dest_, cfg.source.url, {"data/a.xml": "original"})
        else:
            (dest_ / "data/a.xml").write_text("modified")
            (dest_ / "data/b.xml").write_text("new file")
        return "ok"

    with patch("dapytains_corpus_updater.sources.git.GitSource.fetch", mock_fetch):
        updater = Updater(corpus_dir, [cfg])
        updater.update_all()
        result = updater.update_all()

    cs = result.changes["my-corpus"]
    assert "data/a.xml" in cs.modified
    assert "data/b.xml" in cs.added

    log = json.loads((corpus_dir / CHANGES_LOG_FILE).read_text())
    assert len(log) == 2


def test_zip_corpus(tmp_path):
    corpus_dir = tmp_path / "corpus"
    corpus_dir.mkdir()
    cfg = make_config("zipped", "zip", "https://example.com/archive.zip", strip_prefix="archive-main")

    zip_path = tmp_path / "test.zip"
    with zipfile.ZipFile(zip_path, "w") as zf:
        zf.writestr("archive-main/data/file.xml", "<root/>")

    def mock_fetch(self, dest, cached_meta=None):
        import shutil
        src = tmp_path / "src"
        (src / "data").mkdir(parents=True, exist_ok=True)
        (src / "data/file.xml").write_text("<root/>")
        shutil.copytree(str(src), str(dest))
        return "downloaded", {}

    with patch("dapytains_corpus_updater.sources.zip.ZipSource.fetch", mock_fetch):
        updater = Updater(corpus_dir, [cfg])
        result = updater.update_all()

    cs = result.changes["zipped"]
    assert "data/file.xml" in cs.added


def test_only_filter(tmp_path):
    corpus_dir = tmp_path / "corpus"
    corpus_dir.mkdir()
    cfgs = [
        make_config("a", "git", "https://example.com/a.git"),
        make_config("b", "git", "https://example.com/b.git"),
    ]

    fetched = []

    def mock_fetch(self, dest):
        fetched.append(dest.name)
        dest.mkdir(parents=True, exist_ok=True)
        (dest / ".git").mkdir(exist_ok=True)
        return "ok"

    with patch("dapytains_corpus_updater.sources.git.GitSource.fetch", mock_fetch):
        updater = Updater(corpus_dir, cfgs)
        result = updater.update_all(only=["a"])

    assert "a" in fetched
    assert "b" not in fetched
    assert "a" in result.changes
    assert "b" not in result.changes
