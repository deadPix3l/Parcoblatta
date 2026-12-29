import pytest

from parcoblatta.flow.base import Flow
from parcoblatta.flow.failures import FlowStopped
from parcoblatta.flow.nodes import StdoutNode, TextNode
from parcoblatta.flow.record import Record


def run(yaml):
    Flow.model_validate_yaml(yaml).run()


def test_text_to_stdout(capsys):
    run("source: {text: [hello, world]}\nsink: {stdout: }\n")
    assert capsys.readouterr().out == "hello\nworld\n"


def test_transforms_apply_in_order(capsys):
    run("source: {text: \"a\\nb\\nc\\nd\\ne\"}\ntransform:\n  - lines:\n  - batch: 2\nsink: {stdout: }\n")
    assert capsys.readouterr().out == '["a", "b"]\n["c", "d"]\n["e"]\n'


def test_batch_without_size(capsys):
    run("source: {text: [a, b, c]}\ntransform:\n  - batch:\nsink: {stdout: }\n")
    assert capsys.readouterr().out == '["a", "b", "c"]\n'


def test_every_sink_gets_every_record(capsys):
    run("source: {text: [x, y]}\nsink:\n  - stdout:\n  - stdout:\n")
    assert capsys.readouterr().out == "x\nx\ny\ny\n"


def test_one_record_at_a_time(monkeypatch):
    log = []

    def read(self):
        for x in self.content:
            log.append(f"read {x}")
            yield Record(x)

    monkeypatch.setattr(TextNode, "read", read)
    monkeypatch.setattr(StdoutNode, "write", lambda self, r: log.append(f"write {r}"))
    run("source: {text: [a, b]}\nsink: {stdout: }\n")
    assert log == ["read a", "write a", "read b", "write b"]


def test_sinks_closed_even_on_error(monkeypatch):
    events = []
    monkeypatch.setattr(StdoutNode, "__enter__", lambda self: events.append("open") or self)
    monkeypatch.setattr(StdoutNode, "__exit__", lambda self, *exc: events.append("close"))
    monkeypatch.setattr(StdoutNode, "write", lambda self, r: 1 / 0)
    with pytest.raises(FlowStopped):
        run("source: {text: [a]}\nsink: {stdout: }\nmax_consecutive_failures: 1\n")
    assert events == ["open", "close"]


