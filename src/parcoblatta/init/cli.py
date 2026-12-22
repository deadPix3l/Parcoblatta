from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer

app = typer.Typer()

STARTER_FLOW = """\
source:
  file: src/**/*.py

sink:
  stdout:
"""

@app.command()
def init(
    flow: Annotated[Path, typer.Argument(help="Starter flow file to write.")] = Path("flow.yml"),
    force: Annotated[bool, typer.Option("--force", help="Overwrite an existing flow file.")] = False,
) -> None:
    """Write a starter flow file."""
    if flow.exists() and not force:
        typer.echo(f"{flow} exists, skipping (use --force to overwrite)")
    else:
        flow.write_text(STARTER_FLOW, encoding="utf-8")
        typer.echo(f"wrote {flow}")

