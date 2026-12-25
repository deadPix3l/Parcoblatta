from typer.testing import CliRunner

from parcoblatta.flow.base import Sink, Source, Transform
from parcoblatta.main import app


def test_list_nodes():
    result = CliRunner().invoke(app, ["flow", "--list-nodes"])
    assert result.exit_code == 0
    for root in (Source, Transform, Sink):
        for name, node in root.members.items():
            assert name in result.output
            assert node.__doc__, f"{name} has no description"


def test_config_still_required():
    assert CliRunner().invoke(app, ["flow"]).exit_code == 2
