from __future__ import annotations

import tomllib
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

STARTER_LINT = """
[tool.parcoblatta.lint]
code_dir = "src"
# select = []
# ignore = []
"""


@app.command()
def init(
    flow: Annotated[Path, typer.Argument(help="Starter flow file to write.")] = Path("flow.yml"),
    pyproject: Annotated[
        Path, typer.Option("--pyproject", help="pyproject.toml to add lint settings to.")
    ] = Path("pyproject.toml"),
    force: Annotated[bool, typer.Option("--force", help="Overwrite an existing flow file.")] = False,
) -> None:
    """Write a starter flow file and add lint settings to pyproject.toml."""
    if flow.exists() and not force:
        typer.echo(f"{flow} exists, skipping (use --force to overwrite)")
    else:
        flow.write_text(STARTER_FLOW, encoding="utf-8")
        typer.echo(f"wrote {flow}")

    if not pyproject.exists():
        typer.echo(f"{pyproject} not found, skipping lint settings")
        return
    tool = tomllib.loads(pyproject.read_text(encoding="utf-8")).get("tool", {})
    if "lint" in tool.get("parcoblatta", {}):
        typer.echo(f"{pyproject} already has [tool.parcoblatta.lint], skipping")
        return
    with pyproject.open("a", encoding="utf-8") as f:
        f.write(STARTER_LINT)
    typer.echo(f"added [tool.parcoblatta.lint] to {pyproject}")
