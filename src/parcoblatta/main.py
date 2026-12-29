from __future__ import annotations

import logging
import sys
from importlib.metadata import version
from typing import Annotated

import typer
from rich.console import Console
from rich.logging import RichHandler

from parcoblatta.flow.cli import app as flow_app
from parcoblatta.init.cli import app as init_app

app = typer.Typer(no_args_is_help=True)
app.add_typer(flow_app)
app.add_typer(init_app)

def _version(value: bool) -> None:
    if value:
        typer.echo(f"parcoblatta {version('parcoblatta')}")
        raise typer.Exit()

@app.callback()
def _root(
    _: Annotated[
        bool,
        typer.Option("--version", help="show version and exit", callback=_version, is_eager=True)
    ] = False,
) -> None:
    pass

def main() -> None:
    """Run the Typer CLI adapter."""
    if sys.stderr.isatty():
        handler = RichHandler(console=Console(stderr=True), show_path=False)
        logging.basicConfig(
            level=logging.INFO,
            format="%(name)s: %(message)s",
            handlers=[handler]
        )
    else:
        logging.basicConfig(level=logging.INFO)

    app()


if __name__ == "__main__":
    main()
