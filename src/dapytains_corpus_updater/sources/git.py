"""Git-based corpus source: clone on first use, pull on subsequent runs."""

from __future__ import annotations

import subprocess
from pathlib import Path


class GitSource:
    def __init__(self, url: str) -> None:
        self.url = url

    def fetch(self, dest: Path) -> str:
        """Clone or pull. Returns a human-readable status message."""
        if not dest.exists():
            return self._clone(dest)
        if (dest / ".git").exists():
            return self._pull(dest)
        raise RuntimeError(
            f"{dest} exists but is not a git repository; remove it manually."
        )

    def _clone(self, dest: Path) -> str:
        dest.parent.mkdir(parents=True, exist_ok=True)
        result = subprocess.run(
            ["git", "clone", "--", self.url, str(dest)],
            capture_output=True,
            text=True,
        )
        if result.returncode != 0:
            raise RuntimeError(f"git clone failed:\n{result.stderr}")
        return f"cloned from {self.url}"

    def _pull(self, dest: Path) -> str:
        result = subprocess.run(
            ["git", "-C", str(dest), "pull", "--ff-only"],
            capture_output=True,
            text=True,
        )
        if result.returncode != 0:
            raise RuntimeError(f"git pull failed:\n{result.stderr}")
        output = result.stdout.strip()
        return output if output else "already up to date"
