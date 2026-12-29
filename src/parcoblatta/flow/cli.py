import logging
from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console
from rich.table import Table
from rich.text import Text

from .base import Flow, Node
from .failures import FlowStopped

logger = logging.getLogger(__name__)
app = typer.Typer()

def _list_nodes(value: bool) -> None:
    """ print a table of every node: the roles it can take and the first line of its docstring """
    if not value:
        return
    roles = ("source", "transform", "sink")
    table = Table(border_style="dim", row_styles=["", "dim"])
    table.add_column("name", style="bold cyan", no_wrap=True)
    for role in roles:
        table.add_column(role, justify="center", no_wrap=True)
    table.add_column("description")
    for name, node in Node.members.items():
        # Text: descriptions may contain `[...]`, which rich would read as markup
        description = Text((node.__doc__ or "").strip().partition("\n")[0])
        table.add_row(name, *("✓" if node.can_be(role) else "" for role in roles), description)
    Console().print(table)
    raise typer.Exit()

@app.command()
def flow(
    config: Annotated[
        Path,
        typer.Argument(
            dir_okay=False,
            readable=True,
            help="YAML flow config file.",
        ),
    ],
    log_level: Annotated[
        str | None,
        typer.Option("--log-level", help="Python logging level for flow execution."),
    ] = None,
    dry_run: Annotated[
        bool,
        typer.Option("--dry-run", help="display parsed flow and exit")
    ] = False,
    list_nodes: Annotated[
        bool,
        # eager: runs before the missing `config` argument is an error
        typer.Option("--list-nodes", help="list available nodes and exit", callback=_list_nodes, is_eager=True)
    ] = False,
) -> None:
    """ run a flow """
    if log_level:
        try:
            logging.getLogger("parcoblatta").setLevel(log_level.upper())
        except ValueError as e:
            raise typer.BadParameter(str(e), param_hint="--log-level") from e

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

    logger.info("loading flow %s", config)
    f = Flow.from_yaml(config)
    try:
        failed = f.run()
    except FlowStopped as e:
        logger.error("stopped: %s", e)
        raise typer.Exit(1) from e
    if failed:
        raise typer.Exit(1)

