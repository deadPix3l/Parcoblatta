import pytest

from parcoblatta.flow.base import Flow
from parcoblatta.flow.nodes import SubprocessTransform
from parcoblatta.flow.record import Record


def run(command, content):
    return list(SubprocessTransform(command=command)(content))


@pytest.mark.parametrize("command, content, expected", [
    ("tr a-z A-Z", "hello", "HELLO"),
    ("grep a | sort -r | head -n 1", "a1\nb\na2\n", "a2"),
    ("cat", b"\xff", "\ufffd"),
    ("cat", {"text": "x"}, '{"text": "x"}'),
    ("cat", "a\n\nb\n\n", "a\n\nb"),
    ("cat", "é", "é"),
])
def test_stdin_to_stdout(command, content, expected):
    assert run(command, content) == [expected]


def test_content_is_not_shell_code(tmp_path):
    marker = tmp_path / "marker"
    assert run("cat", f"$(touch {marker}); `touch {marker}`") == [f"$(touch {marker}); `touch {marker}`"]
    assert not marker.exists()


def test_nonzero_exit_keeps_output_and_warns(caplog):
    assert run("echo found; exit 3", "x") == ["found"]
    assert "exited with 3" in caplog.text


def test_command_that_ignores_stdin():
    assert run("echo ok", "x" * 1_000_000) == ["ok"]


def test_keeps_meta():
    stream = SubprocessTransform(command="cat").stream([Record("a", {"file": "a.py"})])
    assert list(stream) == [Record("a", {"file": "a.py"})]


def test_yaml(capsys):
    Flow.model_validate_yaml(
        "source: {text: [b, a]}\ntransform:\n  - subprocess: cat | tr a-z A-Z\nsink: {stdout: }\n"
    ).run()
    assert capsys.readouterr().out == "B\nA\n"
