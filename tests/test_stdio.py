import io

from parcoblatta.flow.base import Flow


def test_stdin_to_stdout(monkeypatch, capsys):
    monkeypatch.setattr("sys.stdin", io.StringIO("a\nb"))
    Flow.model_validate_yaml("source: {stdin: }\nsink: {stdout: }\n").run()
    assert capsys.readouterr().out == "a\nb\n"
