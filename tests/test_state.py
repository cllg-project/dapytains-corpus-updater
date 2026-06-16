import json
import tempfile
from pathlib import Path

import pytest

from dapytains_corpus_updater.state import HashState


@pytest.fixture
def tmp_corpus(tmp_path):
    return tmp_path / "corpus"


def make_state(tmp_path) -> HashState:
    tmp_path.mkdir(exist_ok=True)
    return HashState(tmp_path)


def test_diff_added():
    hs = HashState(Path("/tmp"))
    old = {}
    new = {"a.xml": "sha256:aaa", "b.xml": "sha256:bbb"}
    cs = hs.diff("test", old, new)
    assert sorted(cs.added) == ["a.xml", "b.xml"]
    assert cs.modified == []
    assert cs.deleted == []
    assert cs.has_changes


def test_diff_deleted():
    hs = HashState(Path("/tmp"))
    old = {"a.xml": "sha256:aaa"}
    new = {}
    cs = hs.diff("test", old, new)
    assert cs.added == []
    assert cs.modified == []
    assert cs.deleted == ["a.xml"]


def test_diff_modified():
    hs = HashState(Path("/tmp"))
    old = {"a.xml": "sha256:aaa"}
    new = {"a.xml": "sha256:bbb"}
    cs = hs.diff("test", old, new)
    assert cs.added == []
    assert cs.modified == ["a.xml"]
    assert cs.deleted == []


def test_diff_no_changes():
    hs = HashState(Path("/tmp"))
    snap = {"a.xml": "sha256:aaa", "b.xml": "sha256:bbb"}
    cs = hs.diff("test", snap, snap)
    assert not cs.has_changes


def test_hash_file_stable(tmp_path):
    hs = HashState(tmp_path)
    f = tmp_path / "file.txt"
    f.write_bytes(b"hello world")
    h1 = hs.hash_file(f)
    h2 = hs.hash_file(f)
    assert h1 == h2
    assert h1.startswith("sha256:")


def test_snapshot_dir(tmp_path):
    hs = HashState(tmp_path)
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    (corpus / "a.xml").write_text("content a")
    sub = corpus / "sub"
    sub.mkdir()
    (sub / "b.xml").write_text("content b")

    snap = hs.snapshot_dir(corpus)
    assert "a.xml" in snap
    assert "sub/b.xml" in snap
    assert all(v.startswith("sha256:") for v in snap.values())


def test_state_persist(tmp_path):
    hs = HashState(tmp_path)
    assert hs.load() == {}

    hs.save({"freed-corpus": {"files": {"a.xml": "sha256:abc"}}})
    loaded = hs.load()
    assert loaded["freed-corpus"]["files"]["a.xml"] == "sha256:abc"
