from __future__ import annotations

import json
import sys
from pathlib import Path

import click

from .config import load_config
from .updater import CHANGES_FILE, Updater


def _resolve(corpus_dir_opt: str | None, config_opt: str | None) -> tuple[Path, list]:
    config_path = Path(config_opt) if config_opt else Path("corpora.toml")

    if not config_path.exists():
        click.echo(f"Config file not found: {config_path}", err=True)
        sys.exit(1)

    cfg_corpus_dir, configs = load_config(config_path)
    corpus_dir = Path(corpus_dir_opt) if corpus_dir_opt else cfg_corpus_dir
    if corpus_dir is None:
        click.echo(
            "corpus_dir not set — pass --corpus-dir or set corpus_dir in corpora.toml",
            err=True,
        )
        sys.exit(1)

    corpus_dir.mkdir(parents=True, exist_ok=True)
    return corpus_dir, configs


@click.group()
def main() -> None:
    """Corpus update and change-tracking tool."""


@main.command()
@click.option("--corpus-dir", default=None, help="Override corpus directory.")
@click.option("--config", default=None, help="Path to corpora.toml (default: ./corpora.toml).")
@click.option("--corpus", multiple=True, help="Limit update to named corpus/corpora.")
def update(corpus_dir: str | None, config: str | None, corpus: tuple[str, ...]) -> None:
    """Fetch and diff corpora, writing change lists."""
    resolved_dir, configs = _resolve(corpus_dir, config)
    only = list(corpus) or None

    updater = Updater(resolved_dir, configs)
    result = updater.update_all(only=only)

    for name, cs in result.changes.items():
        if not cs.has_changes:
            click.echo(f"  {name}: no changes")
        else:
            click.echo(f"  {name}: +{len(cs.added)} modified={len(cs.modified)} -{len(cs.deleted)}")

    if result.any_changes():
        click.echo(f"\nChange list written to {resolved_dir / CHANGES_FILE}")
    else:
        click.echo("\nAll corpora up to date.")


@main.command()
@click.option("--corpus-dir", default=None, help="Override corpus directory.")
@click.option("--config", default=None, help="Path to corpora.toml.")
def status(corpus_dir: str | None, config: str | None) -> None:
    """Show last-run change summary without fetching."""
    resolved_dir, _ = _resolve(corpus_dir, config)
    changes_path = resolved_dir / CHANGES_FILE

    if not changes_path.exists():
        click.echo("No change list found. Run `corpus-updater update` first.")
        sys.exit(1)

    data = json.loads(changes_path.read_text())
    click.echo(f"Last run: {data.get('run_at', 'unknown')}")
    for key, val in data.items():
        if key == "run_at":
            continue
        click.echo(
            f"  {key}: +{len(val['added'])} modified={len(val['modified'])} -{len(val['deleted'])}"
        )


@main.command()
@click.option("--corpus-dir", default=None, help="Override corpus directory.")
@click.option("--config", default=None, help="Path to corpora.toml.")
@click.option("--json", "as_json", is_flag=True, help="Output raw JSON.")
def changes(corpus_dir: str | None, config: str | None, as_json: bool) -> None:
    """Print the last-run change list."""
    resolved_dir, _ = _resolve(corpus_dir, config)
    changes_path = resolved_dir / CHANGES_FILE

    if not changes_path.exists():
        click.echo("No change list found. Run `corpus-updater update` first.")
        sys.exit(1)

    text = changes_path.read_text()

    if as_json:
        click.echo(text)
        return

    data = json.loads(text)
    click.echo(f"Run at: {data.get('run_at', 'unknown')}\n")
    for key, val in data.items():
        if key == "run_at":
            continue
        click.echo(f"[{key}]")
        for label, files in (("added", val["added"]), ("modified", val["modified"]), ("deleted", val["deleted"])):
            for f in files:
                prefix = {"added": "+", "modified": "~", "deleted": "-"}[label]
                click.echo(f"  {prefix} {f}")
        if not (val["added"] or val["modified"] or val["deleted"]):
            click.echo("  (no changes)")
