from itertools import count

import pytest
from jinja2 import UndefinedError
from pydantic import ValidationError

from parcoblatta.flow.base import Flow
from parcoblatta.flow.nodes import IfNode
from parcoblatta.flow.record import Record


def stream(config, items):
    node = IfNode.model_validate({"condition": "content is number and content >= 10", **config})
    return (r.content for r in node.stream(Record(x) for x in items))


def run(config, items):
    return list(stream(config, items))


A, B = {"render": "a{{ content }}"}, {"render": "b{{ content }}"}
MIXED = [1, 10, 2, 3, 11, 4]


@pytest.mark.parametrize("config, expected", [
    ({"then": A}, [1, "a10", 2, 3, "a11", 4]),
    ({"then": A, "else": B}, ["b1", "a10", "b2", "b3", "a11", "b4"]),
    ({"then": [A, B]}, [1, "ba10", 2, 3, "ba11", 4]),
    ({"then": [], "else": B}, ["b1", 10, "b2", "b3", 11, "b4"]),
])
def test_order_is_kept_for_one_to_one_transforms(config, expected):
    assert run(config, MIXED) == expected


def test_condition_is_checked_once():
    assert run({"then": {"jq": "0"}, "else": {"jq": "99"}}, [10, 1]) == [0, 99]


@pytest.mark.parametrize("config, then, rest", [
    ({"then": {"batch": 2}}, [[10, 11], [12]], [1, 2]),
    ({"then": {"batch": None}}, [[10, 11, 12]], [1, 2]),
    ({"then": {"limit": 1}}, [10], [1, 2]),
    ({"then": {"limit": {"count": 1, "drain": True}}}, [10], [1, 2]),
    ({"then": {"limit": 0}}, [], [1, 2]),
    ({"then": {"filter": "content > 10"}}, [11, 12], [1, 2]),
    ({"then": {"jq": "., ."}}, [10, 10, 11, 11, 12, 12], [1, 2]),
    ({"then": [], "else": {"batch": 2}}, [10, 11, 12], [[1, 2]]),
])
def test_each_branch_is_one_stream(config, then, rest):
    out = run(config, [1, 10, 11, 2, 12])
    assert [x for x in out if x not in rest] == then
    assert [x for x in out if x in rest] == rest


@pytest.mark.parametrize("items, expected", [([], []), ([1, 2], [1, 2]), ([10], ["a10"])])
def test_empty_branches(items, expected):
    assert run({"then": A}, items) == expected
    assert run({"then": [A, {"ratelimit": {"seconds": 0}}]}, items) == expected


def test_reads_no_further_than_needed():
    read = []
    out = stream({"then": A}, (read.append(i) or i for i in count()))
    assert [next(out) for _ in range(11)] == [*range(10), "a10"]
    assert read == list(range(11))


def test_stops_reading_once_both_branches_stop():
    out = run({"condition": "content % 2 == 0", "then": {"limit": 2}, "else": {"limit": 1}}, count())
    assert sorted(out) == [0, 1, 2]


def test_nested():
    inner = {"if": {"condition": "content > 10", "then": A, "else": B}}
    assert run({"then": inner}, MIXED) == [1, "b10", 2, 3, "a11", 4]


def test_keeps_meta():
    node = IfNode.model_validate({"condition": "meta.repo is defined", "then": A})
    records = [Record("x", {"repo": "r"}), Record("y", {"file": "f"})]
    assert list(node.stream(records)) == [Record("ax", {"repo": "r"}), records[1]]


def test_undefined_raises():
    with pytest.raises(UndefinedError):
        run({"condition": "content.nope", "then": A}, [{}])


@pytest.mark.parametrize("bad", [
    {"condition": "x >", "then": A},
    {"then": A},
    {"condition": "true"},
    {"condition": "true", "then": {"stdout": None}},
    {"condition": "true", "then": A, "elif": B},
])
def test_rejects_bad_config(bad):
    with pytest.raises(ValidationError):
        IfNode.model_validate(bad)


def test_sink_inside_is_flushed_when_a_later_limit_stops_early(tmp_path, capsys):
    out = tmp_path / "mid.txt"
    Flow.model_validate_yaml(f"""
source: {{text: [a, b, c]}}
transform:
  - if:
      condition: content == "a"
      then: {{sink: {{file: {out}}}}}
      else:
        - render: "{{{{ content }}}}!"
  - limit: 2
sink: {{stdout: }}
""").run()
    assert out.read_text() == "a\n"
    assert capsys.readouterr().out == "a\nb!\n"
