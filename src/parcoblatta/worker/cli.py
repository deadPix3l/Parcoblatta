import logging
import typer
logger = logging.getLogger(__name__)
app = typer.Typer()

@app.command()
def worker():
    raise NotImplementedError("Worker - Coming Soon")
