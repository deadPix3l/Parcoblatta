from itertools import count

import pytest
from pydantic import ValidationError

from parcoblatta.flow.base import Flow
from parcoblatta.flow.nodes import RepeatNode
from parcoblatta.flow.record import Record


def stream(times, do, items):
    node = RepeatNode.model_validate({"times": times, "do": do})
    return (r.content for r in node.stream(Record(x) for x in items))


def run(times, do, items):
    return list(stream(times, do, items))


ADD = {"jq": ". + 1"}


@pytest.mark.parametrize("times, do, items, expected", [
    (1, ADD, [1, 2], [2, 3]),
    (3, ADD, [1, 2], [4, 5]),
    (2, [ADD, {"jq": ". * 10"}], [1], [210]),
    (3, {"jq": "., ."}, [0], [0] * 8),
    (2, {"batch": None}, [1, 2], [[[1, 2]]]),
    (2, {"limit": {"count": 9, "start": 1}}, [1, 2, 3], [3]),
    (3, [ADD, {"filter": "content < 5"}], [1, 2], [4]),
    (3, [], [1], [1]),
    (3, ADD, [], []),
    (2, {"repeat": {"times": 3, "do": ADD}}, [0], [6]),
    (3, {"if": {"condition": "content < 2", "then": ADD}}, [0, 5], [2, 5]),
])
def test_repeat(times, do, items, expected):
    assert run(times, do, items) == expected


def test_a_round_sees_the_meta_of_the_last():
    node = RepeatNode.model_validate({"times": 3, "do": [
        {"render": "{{ meta.last | default('') }}{{ content }}"}, {"keep": "last"}, {"render": "x"},
    ]})
    assert list(node.stream([Record("a", {"file": "f"})])) == [Record("x", {"file": "f", "last": "axx"})]


def test_reads_no_further_than_needed():
    read = []
    out = stream(3, ADD, (read.append(i) or i for i in count()))
    assert [next(out), next(out)] == [3, 4]
    assert read == [0, 1]


def test_a_failed_record_is_skipped_once(capsys):
    flow = Flow.model_validate_yaml("""
source: {text: ["1", "x", "2"]}
transform:
  - repeat:
      times: 3
      do: [jq: tonumber + 1]
sink: {stdout: }
""")
    assert flow.run() == 1
    assert capsys.readouterr().out == "4\n5\n"


@pytest.mark.parametrize("bad", [
    {"times": 0, "do": ADD},
    {"do": ADD},
    {"times": 2},
    {"times": 2, "do": {"stdout": None}},
    {"times": 2, "do": ADD, "until": "x"},
])
def test_rejects_bad_config(bad):
    with pytest.raises(ValidationError):
        RepeatNode.model_validate(bad)


@pytest.mark.parametrize("wrap", [
    lambda sink: sink,
    lambda sink: {"if": {"condition": "true", "then": sink}},
    lambda sink: {"if": {"condition": "false", "then": ADD, "else": sink}},
    lambda sink: {"match": {"value": "1", "cases": {1: sink}}},
])
@pytest.mark.parametrize("between, expected", [
    ([], [2, 3, 4, 12, 13, 14]),  # each record goes through every round before the next one
    ([{"batch": None}, {"jq": ".[]"}], [2, 12, 3, 13, 4, 14]),
])
def test_sink_gets_every_round(tmp_path, wrap, between, expected):
    out = tmp_path / "out.txt"
    assert run(3, [ADD, wrap({"sink": {"file": out}}), *between], [1, 11]) == [4, 14]
    assert [int(x) for x in out.read_text().split()] == expected


def test_sink_in_nested_repeat(tmp_path):
    out = tmp_path / "out.txt"
    inner = {"repeat": {"times": 2, "do": [ADD, {"sink": {"file": out}}]}}
    assert run(2, inner, [0]) == [4]
    assert out.read_text().split() == ["1", "2", "3", "4"]


def test_sink_is_complete_after_the_repeat_and_reopened_by_the_next_run(tmp_path):
    out = tmp_path / "out.txt"
    node = RepeatNode.model_validate({"times": 2, "do": [ADD, {"sink": {"file": out}}]})
    for start in (0, 10):
        assert [r.content for r in node.stream([Record(start)])] == [start + 2]
        assert out.read_text().split() == [str(start + 1), str(start + 2)]


def test_sink_is_flushed_when_a_later_limit_stops_early(tmp_path):
    out = tmp_path / "out.txt"
    Flow.model_validate({
        "source": {"text": ["a", "b"]},
        "transform": [
            {"repeat": {"times": 2, "do": [{"render": "{{ content }}!"}, {"sink": {"file": out}}]}},
            {"limit": 1},
        ],
        "sink": {"stdout": None},
    }).run()
    assert out.read_text() == "a!\na!!\n"
