from __future__ import annotations

import logging

import typer

from parcoblatta.flow.cli import app as flow_app
from parcoblatta.init.cli import app as init_app
from parcoblatta.lint.cli import app as lint_app
from parcoblatta.worker.cli import app as worker_app

app = typer.Typer(no_args_is_help=True)
app.add_typer(flow_app)
app.add_typer(init_app)
app.add_typer(lint_app)
app.add_typer(worker_app)


@app.callback()
def cli() -> None:
    """Parcoblatta command line interface."""


def main() -> None:
    """Run the Typer CLI adapter."""
    logging.basicConfig(level=logging.INFO)
    app()


if __name__ == "__main__":
    main()
