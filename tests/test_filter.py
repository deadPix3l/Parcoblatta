from pathlib import Path

import pytest
from jinja2 import UndefinedError
from pydantic import ValidationError

from parcoblatta.flow.base import Flow
from parcoblatta.flow.nodes import FilterNode
from parcoblatta.flow.record import Record

RECORDS = [
    Record({"line": 5, "name": "a"}, {"file": Path("src/a.py")}),
    Record({"line": 50}, {"file": Path("tests/b.py")}),
]


@pytest.mark.parametrize("condition, kept", [
    ("content.line > 10", [1]),
    ("'tests' not in meta.file | string", [0]),
    ("content.name is defined", [0]),
    ("content.line > 1 and content.line < 100", [0, 1]),
    ("false", []),
])
def test_keeps_matching_records_unchanged(condition, kept):
    assert list(FilterNode(condition=condition).stream(RECORDS)) == [RECORDS[i] for i in kept]


@pytest.mark.parametrize("condition", ["content.nope", "content.nope > 1"])
def test_undefined_raises(condition):
    with pytest.raises(UndefinedError):
        list(FilterNode(condition=condition).stream(RECORDS))


@pytest.mark.parametrize("condition", ["content.line >", "{{ content }}", ""])
def test_bad_condition_fails_at_load(condition):
    with pytest.raises(ValidationError):
        FilterNode(condition=condition)


def test_in_flow(capsys):
    Flow.model_validate_yaml(
        "source: {text: [a, bbb]}\ntransform:\n  - filter: content | length > 2\nsink: {stdout: }\n"
    ).run()
    assert capsys.readouterr().out == "bbb\n"
