from itertools import count

import pytest
from jinja2 import UndefinedError
from pydantic import ValidationError

from parcoblatta.flow.base import Flow
from parcoblatta.flow.nodes import MatchNode
from parcoblatta.flow.record import Record


def run(config, items):
    node = MatchNode.model_validate({"value": "content", **config})
    return [r.content for r in node.stream(Record(x) for x in items)]


A, B, C = ({"render": c + "{{ content }}"} for c in "abc")


@pytest.mark.parametrize("config, expected", [
    ({"cases": {1: A, 2: B}, "else": C}, ["a1", "b2", "c3", "a1"]),
    ({"cases": {1: A, 2: B}}, ["a1", "b2", 3, "a1"]),
    ({"cases": {1: [A, B], 2: None}, "else": C}, ["ba1", 2, "c3", "ba1"]),
    ({"value": "content % 2", "cases": {0: A}}, [1, "a2", 3, 1]),
])
def test_runs_the_equal_case(config, expected):
    assert run(config, [1, 2, 3, 1]) == expected


def test_each_case_is_one_stream():
    config = {"value": "content % 3", "cases": {0: {"batch": 2}, 1: {"limit": 1}}, "else": {"batch": None}}
    assert sorted(run(config, range(9)), key=str) == [1, [0, 3], [2, 5, 8], [6]]


def test_stops_reading_once_every_case_stops():
    one = {"limit": 1}
    assert sorted(run({"value": "content % 3", "cases": {0: one, 1: one}, "else": one}, count())) == [0, 1, 2]


def test_nested():
    inner = {"match": {"value": "content", "cases": {2: A}, "else": B}}
    assert run({"value": "content > 1", "cases": {True: inner}}, [1, 2, 3]) == [1, "a2", "b3"]


def test_undefined_raises():
    with pytest.raises(UndefinedError):
        run({"value": "content.nope", "cases": {1: A}}, [{}])


@pytest.mark.parametrize("bad", [
    {"cases": {1: A}},
    {"value": "content"},
    {"value": "x >", "cases": {1: A}},
    {"value": "content", "cases": {1: {"stdout": None}}},
])
def test_rejects_bad_config(bad):
    with pytest.raises(ValidationError):
        MatchNode.model_validate(bad)


def test_in_a_flow(tmp_path, capsys):
    for name in ("a.py", "b.md", "c.txt"):
        (tmp_path / name).write_text(name)
    Flow.model_validate_yaml(f"""
source: {{file: {tmp_path}/*}}
transform:
  match:
    value: meta.file.suffix
    cases:
      .py: {{render: python}}
      .md: {{render: markdown}}
    else: {{render: other}}
sink: {{stdout: }}
messages: {{}}
""").run()
    assert sorted(capsys.readouterr().out.split()) == ["markdown", "other", "python"]
