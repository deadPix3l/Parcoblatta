from itertools import count

import pytest
from pydantic import ValidationError

from parcoblatta.flow.base import Flow
from parcoblatta.flow.nodes import BatchTransform, LinesTransform, WindowTransform


def test_batch():
    assert list(BatchTransform(size=2).stream("abcde")) == [["a", "b"], ["c", "d"], ["e"]]


def test_batch_empty_stream():
    assert list(BatchTransform(size=2).stream([])) == []


def test_window_step_1():
    assert list(WindowTransform(size=3).stream("abcde")) == [list("abc"), list("bcd"), list("cde")]


def test_window_step_2():
    assert list(WindowTransform(size=2, step=2).stream("abcde")) == [list("ab"), list("cd")]


def test_window_step_larger_than_size():
    assert list(WindowTransform(size=2, step=3).stream("abcdefgh")) == [list("ab"), list("de"), list("gh")]


def test_window_shorter_than_size_emits_nothing():
    assert list(WindowTransform(size=5).stream("abc")) == []


def test_lazy_on_infinite_stream():
    assert next(BatchTransform(size=3).stream(count())) == [0, 1, 2]
    assert next(WindowTransform(size=3).stream(count())) == [0, 1, 2]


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
    assert list(LinesTransform(n=2).stream(["a\nb\nc", "d"])) == ["a\nb", "c", "d"]


def test_lines_rejects_zero():
    with pytest.raises(ValidationError):
        LinesTransform(n=0)


@pytest.mark.parametrize("yaml, n", [("lines:", 1), ("lines: 3", 3), ("lines: {n: 2}", 2)])
def test_lines_yaml(yaml, n):
    f = Flow.model_validate_yaml(f"source: {{stdin: }}\ntransform:\n  - {yaml}\nsink: {{stdout: }}\n")
    assert f.transform == [LinesTransform(n=n)]
