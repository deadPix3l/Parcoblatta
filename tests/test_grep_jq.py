from itertools import count
from pathlib import Path

import pytest
from pydantic import ValidationError

from parcoblatta.flow.base import Flow
from parcoblatta.flow.nodes import GrepTransform, JqTransform, LinesTransform
from parcoblatta.flow.record import Record


def records(items):
    return (Record(x, {"i": i}) for i, x in enumerate(items))


def transforms(yaml):
    return Flow.model_validate_yaml(f"source: {{text: x}}\ntransform:\n  - {yaml}\nsink: {{stdout: }}\n").transform


# grep

def test_grep_keeps_matches_with_meta():
    assert list(GrepTransform(pattern="b").stream(records(["abc", "xyz", "b"]))) == [
        Record("abc", {"i": 0}),
        Record("b", {"i": 2}),
    ]


def test_grep_searches_not_matches_from_start():
    assert list(GrepTransform(pattern="c$")("abc")) == ["abc"]


def test_grep_flags():
    assert list(GrepTransform(pattern="ABC")("abc")) == []
    assert list(GrepTransform(pattern="ABC", flags="i")("abc")) == ["abc"]
    assert list(GrepTransform(pattern="^b$", flags="m")("a\nb")) == ["a\nb"]


def test_grep_after_lines_is_line_grep():
    stream = GrepTransform(pattern="TODO").stream(LinesTransform().stream(records(["a\n# TODO x\nb"])))
    assert [r.content for r in stream] == ["# TODO x"]


@pytest.mark.parametrize("content", [b"abc", ["abc"], {"a": "abc"}, None])
def test_grep_non_str_never_matches(content):
    assert list(GrepTransform(pattern="abc")(content)) == []


def test_grep_lazy_on_infinite_stream():
    assert next(GrepTransform(pattern="7").stream(records(map(str, count())))).content == "7"


@pytest.mark.parametrize("bad", [{"pattern": "("}, {"pattern": "a", "flags": "q"}, {"pattern": "a", "flags": ")|("}])
def test_grep_rejects_bad_regex_or_flags(bad):
    with pytest.raises(ValidationError):
        GrepTransform(**bad)


@pytest.mark.parametrize("yaml, expected", [
    ("grep: TODO", GrepTransform(pattern="TODO")),
    ("grep: {pattern: todo, flags: i}", GrepTransform(pattern="todo", flags="i")),
])
def test_grep_yaml(yaml, expected):
    assert transforms(yaml) == [expected]


# jq

def test_jq_str_is_parsed_as_json():
    assert list(JqTransform(filter=".a")('{"a": 1}')) == [1]


def test_jq_value_passed_as_is():
    assert list(JqTransform(filter=".[1]")(["x", "y"])) == ["y"]


def test_jq_each_output_is_a_record_with_meta():
    assert list(JqTransform(filter=".[]").stream(records(["[1, 2]", "[3]"]))) == [
        Record(1, {"i": 0}),
        Record(2, {"i": 0}),
        Record(3, {"i": 1}),
    ]


def test_jq_json_lines():
    assert list(JqTransform(filter=".a")('{"a": 1}\n{"a": 2}\n')) == [1, 2]


def test_jq_empty_output_drops_record():
    assert list(JqTransform(filter="select(.a > 1)").stream(records(['{"a": 1}', '{"a": 2}']))) == [
        Record({"a": 2}, {"i": 1}),
    ]


def test_jq_lazy_on_infinite_output():
    assert next(JqTransform(filter="range(1e9)").stream(records(["null"]))).content == 0


def test_jq_rejects_bad_filter():
    with pytest.raises(ValidationError):
        JqTransform(filter=".[")


@pytest.mark.parametrize("filter, content", [(".a", "not json"), (".a", "[1]")])
def test_jq_runtime_errors_raise(filter, content):
    with pytest.raises(ValueError):
        list(JqTransform(filter=filter)(content))


@pytest.mark.parametrize("yaml, expected", [
    ("jq: .a", ".a"),
    ("jq: {filter: '.[]'}", ".[]"),
])
def test_jq_yaml(yaml, expected):
    [t] = transforms(yaml)
    assert isinstance(t, JqTransform)
    assert t.filter.program_string == expected


@pytest.mark.parametrize("content, expected", [
    ({"a": 1}, [["x.py", 1]]),
    ('{"a": 1}\n{"a": 2}', [["x.py", 1], ["x.py", 2]]),
])
def test_jq_meta(content, expected):
    meta = {"file": Path("x.py")}
    t = JqTransform(filter="[$meta.file, .a] # comment", meta=True)
    assert list(t.stream([Record(content, meta)])) == [Record(out, meta) for out in expected]


def test_jq_meta_differs_per_record():
    assert [r.content for r in JqTransform(filter="$meta.i", meta=True).stream(records(["0", "0"]))] == [0, 1]


def test_jq_meta_is_opt_in():
    with pytest.raises(ValidationError):
        JqTransform(filter="$meta.file")
    [t] = transforms("jq: {filter: $meta.file, meta: true}")
    assert t.filter.program_string == "$meta.file"
