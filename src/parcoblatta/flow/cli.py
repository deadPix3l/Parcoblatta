from .base import Flow
from typing import Annotated
from pathlib import Path


import logging
import typer
logger = logging.getLogger(__name__)
app = typer.Typer()

@app.command()
def flow(
    config: Annotated[
        Path | None,
        typer.Argument(
            dir_okay=False,
            readable=True,
            help="YAML flow config file.",
        ),
    ] = None,
    log_level: Annotated[
        str | None,
        typer.Option("--log-level", help="Python logging level for flow execution."),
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

    #raise NotImplementedError("flow: live run not available yet!")
    f = Flow.from_yaml(config)
    f.run()

