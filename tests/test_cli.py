from importlib.metadata import version

import pytest
from pydantic import ValidationError
from typer.testing import CliRunner

from parcoblatta.flow.base import Flow, Node
from parcoblatta.main import app


def test_list_nodes():
    result = CliRunner().invoke(app, ["flow", "--list-nodes"])
    assert result.exit_code == 0
    for name, node in Node.members.items():
        assert name in result.output
        assert node.__doc__, f"{name} has no description"


def test_nodes_are_grouped_by_role():
    source, transform, sink = ({n: c for n, c in Node.members.items() if c.can_be(r)} for r in ("source", "transform", "sink"))
    assert source.keys() & sink.keys() == {"file", "http", "kafka", "importlib"}
    assert transform.keys() & source.keys() == {"http", "importlib"}
    assert transform.keys() & sink.keys() == {"http", "importlib", "subprocess", "wasm"}
    assert source.keys() | transform.keys() | sink.keys() == Node.members.keys()


@pytest.mark.parametrize("flow", [
    "source: {grep: x}\nsink: {stdout: }",
    "source: {text: a}\ntransform: {file: x}\nsink: {stdout: }",
    "source: {text: a}\nsink: {stdin: }",
])
def test_node_in_wrong_role_fails_at_load(flow):
    with pytest.raises(ValidationError):
        Flow.model_validate_yaml(flow)


def test_config_still_required():
    assert CliRunner().invoke(app, ["flow"]).exit_code == 2


def test_version():
    result = CliRunner().invoke(app, ["--version"])
    assert result.exit_code == 0
    assert result.output.strip() == f"parcoblatta {version('parcoblatta')}"
