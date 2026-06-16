"""ZIP-based corpus source: download and extract, with ETag/Last-Modified caching."""

from __future__ import annotations

import shutil
import tempfile
import urllib.request
import zipfile
from pathlib import Path


class ZipSource:
    def __init__(self, url: str, strip_prefix: str = "") -> None:
        self.url = url
        self.strip_prefix = strip_prefix

    def fetch(self, dest: Path, cached_meta: dict | None = None) -> tuple[str, dict]:
        """Download and extract if content has changed.

        cached_meta: dict with optional "etag" and "last_modified" from prior run.
        Returns (status_message, new_meta) where new_meta should be stored in state.
        """
        cached_meta = cached_meta or {}
        etag, last_modified, skip = self._check_freshness(cached_meta)

        if skip:
            return "unchanged (ETag/Last-Modified match)", cached_meta

        new_meta = {}
        if etag:
            new_meta["etag"] = etag
        if last_modified:
            new_meta["last_modified"] = last_modified

        self._download_and_extract(dest)
        return f"downloaded from {self.url}", new_meta

    def _check_freshness(self, cached_meta: dict) -> tuple[str | None, str | None, bool]:
        """HEAD request to get ETag/Last-Modified. Returns (etag, last_modified, skip)."""
        req = urllib.request.Request(self.url, method="HEAD")
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                etag = resp.headers.get("ETag")
                last_modified = resp.headers.get("Last-Modified")
        except Exception:
            # If HEAD fails, proceed with download
            return None, None, False

        if etag and etag == cached_meta.get("etag"):
            return etag, last_modified, True
        if (
            not etag
            and last_modified
            and last_modified == cached_meta.get("last_modified")
        ):
            return etag, last_modified, True

        return etag, last_modified, False

    def _download_and_extract(self, dest: Path) -> None:
        dest.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            zip_path = tmp_path / "archive.zip"
            extract_dir = tmp_path / "extracted"

            urllib.request.urlretrieve(self.url, zip_path)

            with zipfile.ZipFile(zip_path) as zf:
                zf.extractall(extract_dir)

            source = extract_dir
            if self.strip_prefix:
                source = extract_dir / self.strip_prefix
                if not source.is_dir():
                    raise RuntimeError(
                        f"strip_prefix '{self.strip_prefix}' not found in ZIP."
                    )

            # Atomic-ish swap: move old aside, move new in, delete old
            old_backup = dest.parent / (dest.name + ".__old__")
            if dest.exists():
                shutil.move(str(dest), str(old_backup))
            try:
                shutil.copytree(str(source), str(dest))
            except Exception:
                if old_backup.exists():
                    shutil.move(str(old_backup), str(dest))
                raise
            else:
                if old_backup.exists():
                    shutil.rmtree(str(old_backup))
