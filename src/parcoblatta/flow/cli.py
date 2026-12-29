import logging
from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from .base import Flow, Node

logger = logging.getLogger(__name__)
app = typer.Typer()

def _list_nodes(value: bool) -> None:
    """ print every node with the first line of its docstring, in panels like `--help` """
    if not value:
        return
    console = Console()
    width = max(len(name) for name in Node.members)
    for title, role in (("Sources", "source"), ("Transforms", "transform"), ("Sinks", "sink")):
        table = Table(box=None, show_header=False, expand=True)
        table.add_column(style="bold cyan", no_wrap=True, width=width)
        table.add_column(ratio=1)
        for name, node in Node.members.items():
            if not node.can_be(role):
                continue
            # Text: descriptions may contain `[...]`, which rich would read as markup
            table.add_row(name, Text((node.__doc__ or "").strip().partition("\n")[0]))
        console.print(Panel(table, title=title, title_align="left", border_style="dim"))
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
    f.run()

