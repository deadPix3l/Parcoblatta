import json

import pytest

from parcoblatta.flow.base import Flow
from parcoblatta.flow.nodes import FileSink


def write(records, **kwargs):
    with FileSink(**kwargs) as sink:
        for r in records:
            sink.write(r)


def test_default_is_jsonl(tmp_path):
    out = tmp_path / "out.jsonl"
    write([{"a": 1}, {"a": 2}], path=out)
    assert [json.loads(line) for line in out.read_text().splitlines()] == [{"a": 1}, {"a": 2}]


@pytest.mark.parametrize("separator, expected", [("", "a\nb"), ("\n---\n", "a\n\n---\nb\n---\n")])
def test_separator(tmp_path, separator, expected):
    out = tmp_path / "out.txt"
    write(["a\n", "b"], path=out, separator=separator)
    assert out.read_text() == expected


def test_every_path_gets_every_record(tmp_path):
    paths = [tmp_path / "a", tmp_path / "b"]
    write(["x", "y"], path=paths)
    assert [p.read_text() for p in paths] == ["x\ny\n"] * 2


def test_yaml(tmp_path):
    out = tmp_path / "out.txt"
    Flow.model_validate_yaml(f"source: {{text: [a, b]}}\nsink: {{file: {out}}}\n").run()
    assert out.read_text() == "a\nb\n"
