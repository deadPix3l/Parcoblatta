from itertools import count

import pytest
from pydantic import ValidationError

from parcoblatta.flow.base import Flow
from parcoblatta.flow.nodes import BatchTransform, LinesTransform, WindowTransform
from parcoblatta.flow.record import Record


def records(items):
    return (Record(x, {"i": i}) for i, x in enumerate(items))


def contents(stream):
    return [r.content for r in stream]


def test_batch():
    assert contents(BatchTransform(size=2).stream(records("abcde"))) == [["a", "b"], ["c", "d"], ["e"]]


def test_batch_empty_stream():
    assert list(BatchTransform(size=2).stream([])) == []


def test_batch_without_size_collects_everything():
    assert list(BatchTransform().stream(records("abc"))) == [
        Record(["a", "b", "c"], {"items": [{"i": 0}, {"i": 1}, {"i": 2}]}),
    ]


def test_batch_without_size_empty_stream():
    assert list(BatchTransform().stream([])) == []


def test_window_step_1():
    assert contents(WindowTransform(size=3).stream(records("abcde"))) == [list("abc"), list("bcd"), list("cde")]


def test_window_step_2():
    assert contents(WindowTransform(size=2, step=2).stream(records("abcde"))) == [list("ab"), list("cd")]


def test_window_step_larger_than_size():
    assert contents(WindowTransform(size=2, step=3).stream(records("abcdefgh"))) == [list("ab"), list("de"), list("gh")]


def test_window_shorter_than_size_emits_nothing():
    assert contents(WindowTransform(size=5).stream(records("abc"))) == []


def test_lazy_on_infinite_stream():
    assert next(BatchTransform(size=3).stream(records(count()))).content == [0, 1, 2]
    assert next(WindowTransform(size=3).stream(records(count()))).content == [0, 1, 2]


def test_batch_keeps_each_items_meta():
    assert list(BatchTransform(size=2).stream(records("abc"))) == [
        Record(["a", "b"], {"items": [{"i": 0}, {"i": 1}]}),
        Record(["c"], {"items": [{"i": 2}]}),
    ]


def test_window_keeps_each_items_meta():
    assert next(WindowTransform(size=2).stream(records("abc"))).meta == {"items": [{"i": 0}, {"i": 1}]}


@pytest.mark.parametrize("bad", [{"size": 0}, {"size": 2, "step": 0}])
def test_window_rejects_non_positive(bad):
    with pytest.raises(ValidationError):
        WindowTransform(**bad)


def test_batch_rejects_zero():
    with pytest.raises(ValidationError):
        BatchTransform(size=0)


def test_yaml_shorthand():
    f = Flow.model_validate_yaml(
        "source: {stdin: }\ntransform:\n  - batch: 10\n  - window: {size: 5, step: 2}\nsink: {stdout: }\n"
    )
    assert f.transform == [BatchTransform(size=10), WindowTransform(size=5, step=2)]


def test_lines_default_one_per_line():
    assert list(LinesTransform()("a\nb\r\nc\n")) == ["a", "b", "c"]


def test_lines_n():
    assert list(LinesTransform(n=2)("a\nb\nc")) == ["a\nb", "c"]


def test_lines_empty():
    assert list(LinesTransform()("")) == []


def test_lines_through_stream():
    assert list(LinesTransform(n=2).stream(records(["a\nb\nc", "d"]))) == [
        Record("a\nb", {"i": 0}),
        Record("c", {"i": 0}),
        Record("d", {"i": 1}),
    ]


def test_lines_rejects_zero():
    with pytest.raises(ValidationError):
        LinesTransform(n=0)


@pytest.mark.parametrize("yaml, n", [("lines:", 1), ("lines: 3", 3), ("lines: {n: 2}", 2)])
def test_lines_yaml(yaml, n):
    f = Flow.model_validate_yaml(f"source: {{stdin: }}\ntransform:\n  - {yaml}\nsink: {{stdout: }}\n")
    assert f.transform == [LinesTransform(n=n)]
