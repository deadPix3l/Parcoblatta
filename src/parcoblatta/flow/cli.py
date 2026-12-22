from .base import Flow
from typing import Annotated
from pathlib import Path


import typer
app = typer.Typer()

@app.command()
def flow(
    config: Annotated[
        Path,
        typer.Argument(
            dir_okay=False,
            readable=True,
            help="YAML flow config file.",
        ),
    ] = None,
    dry_run: Annotated[
        bool,
        typer.Option("--dry-run", help="display parsed flow and exit")
    ] = False,
) -> None:
    """ run a flow """
    if dry_run:
        from sys import exit
        from rich import print

        print(f"------- [dry-run]: {config!s} ---------")
        try:
            print(Flow.from_yaml(config))
            exit(0)
        except Exception as e:
            print(e)
            exit(1)

    f = Flow.from_yaml(config)
    f.run()

