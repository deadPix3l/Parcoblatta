import pytest
from pydantic import ValidationError

from parcoblatta.flow.nodes import Transform
from parcoblatta.flow.record import Record


def load(code):
    return Transform.members["python"].model_validate({"python": code})


@pytest.mark.parametrize("code, content, expected", [
    ("yield content + 1", 1, [2]),
    ("yield from content", [1, 2], [1, 2]),
    ("if content > 1:\n    yield content", 1, []),
    ("if content > 1:\n    return\nyield content", 2, []),
    ("yield meta['file']", None, ["x.py"]),
    ("import math\nyield math.floor(content)", 1.5, [1]),
    ('yield """a\n  b\nc"""', None, ["a\n  b\nc"]),
])
def test_yields_become_records(code, content, expected):
    meta = {"file": "x.py"}
    assert list(load(code).stream([Record(content, meta)])) == [Record(out, meta) for out in expected]


def test_assigning_meta_does_not_leak():
    record = Record(1, {"a": 1})
    assert list(load("meta['a'] = 2\nyield meta['a']").stream([record])) == [Record(2, {"a": 1})]
    assert record.meta == {"a": 1}


@pytest.mark.parametrize("code, message", [
    ("yield (", "bad python code"),
    ("yield 1\nbreak", "bad python code"),
    ("", "bad python code"),
    ("content + 1", "must `yield`"),
])
def test_bad_code_fails_at_load(code, message):
    with pytest.raises(ValidationError, match=message):
        load(code)


def test_error_points_at_the_line():
    with pytest.raises(ZeroDivisionError) as e:
        list(load("x = 0\nyield 1 / x").stream([Record(None)]))
    tb = e.tb
    while tb.tb_next:
        tb = tb.tb_next
    assert tb.tb_lineno == 2
