import json

import pytest
from pydantic import ValidationError
from typer.testing import CliRunner

from parcoblatta.flow.base import Flow
from parcoblatta.flow.failures import FlowStopped
from parcoblatta.flow.nodes import FileNode, StdoutNode
from parcoblatta.main import app


def flow(texts, transform, **config):
    return Flow.model_validate({"source": {"text": texts}, "transform": transform, "sink": {"stdout": None}, **config})


@pytest.mark.parametrize("transform, bad", [
    ({"json": "decode"}, "x"),
    ({"jq": "."}, "x"),
    ({"python": "yield int(content)"}, "x"),
    ({"filter": "content | int > 0 or content.nope > 1"}, "0"),
    ({"if": {"condition": "content | int > 0 or content.nope > 1", "then": []}}, "0"),
])
def test_a_failed_record_is_skipped(capsys, caplog, transform, bad):
    assert flow(["1", bad, "3"], transform).run() == 1
    assert capsys.readouterr().out == "1\n3\n"
    assert f"{next(iter(transform))} failed" in caplog.text


def test_failures_go_to_errors(tmp_path, capsys):
    out = tmp_path / "failed.jsonl"
    failed = flow(["1", "x", "3"], [{"keep": "k"}, {"json": "decode"}], errors={"file": str(out)}).run()
    assert failed == 1
    [failure] = map(json.loads, out.read_text().splitlines())
    assert failure.pop("error").startswith("JSONDecodeError: ")
    assert failure == {"node": "json", "content": "x", "meta": {"k": "x"}}


def test_no_failures(tmp_path, capsys):
    out = tmp_path / "failed.jsonl"
    assert flow(["1"], [], errors={"file": str(out)}).run() == 0
    assert out.read_text() == ""


BAD = ["x"] * 9


@pytest.mark.parametrize("texts, config, stops", [
    (BAD, {}, False),
    ([*BAD, "x"], {}, True),
    ([*BAD, "1", *BAD], {}, False),
    (["1", "x"], {"max_consecutive_failures": 1}, True),
    (BAD * 5, {"max_consecutive_failures": None}, False),
])
def test_stops_after_failures_in_a_row(capsys, texts, config, stops):
    f = flow(texts, {"json": "decode"}, **config)
    if stops:
        with pytest.raises(FlowStopped, match="json failed .* in a row"):
            f.run()
    else:
        assert f.run() == texts.count("x")


def test_steps_are_counted_separately(capsys):
    """ a step that works does not hide that a later one always fails """
    with pytest.raises(FlowStopped, match="python failed"):
        flow(["1"] * 10, [{"json": "decode"}, {"python": "yield 1 / 0"}]).run()


def test_failing_sink_does_not_affect_others(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(StdoutNode, "write", lambda self, r: 1 / 0)
    out = tmp_path / "out"
    f = Flow.model_validate({"source": {"text": ["a", "b"]}, "sink": [{"stdout": None}, {"file": str(out)}]})
    assert f.run() == 2
    assert out.read_text() == "a\nb\n"


def test_failing_sink_transform_passes_the_record_on(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(FileNode, "write", lambda self, r: 1 / 0)
    assert flow(["a"], {"sink": {"file": str(tmp_path / "out")}}).run() == 1
    assert capsys.readouterr().out == "a\n"


def test_stops_if_a_failure_cannot_be_written(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(FileNode, "write", lambda self, r: 1 / 0)
    with pytest.raises(FlowStopped, match="could not write a failure"):
        flow(["x"], {"json": "decode"}, errors={"file": str(tmp_path / "out")}).run()


def test_source_and_startup_errors_are_raised(tmp_path):
    with pytest.raises(FileNotFoundError):
        Flow.model_validate({"source": {"file": str(tmp_path / "no")}, "sink": {"stdout": None}}).run()
    with pytest.raises(FileNotFoundError):
        Flow.model_validate({"source": {"text": "a"}, "sink": {"file": str(tmp_path / "no" / "out")}}).run()


def test_limit_must_be_positive():
    with pytest.raises(ValidationError):
        flow(["a"], [], max_consecutive_failures=0)


@pytest.mark.parametrize("text, limit, code", [("1", 10, 0), ("x", 10, 1), ("x", 1, 1)])
def test_exit_code(tmp_path, text, limit, code):
    config = tmp_path / "flow.yml"
    config.write_text(
        f"source: {{text: '{text}'}}\ntransform: {{json: decode}}\nsink: {{stdout: }}\nmax_consecutive_failures: {limit}\n"
    )
    result = CliRunner().invoke(app, ["flow", str(config)])
    assert (result.exit_code, isinstance(result.exception, SystemExit | None)) == (code, True)
