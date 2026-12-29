import pytest
from pydantic import ValidationError

from parcoblatta.flow.nodes import Node


def run(config, content):
    transform = Node.members["importlib"].model_validate({"importlib": config})
    return list(transform(content))


@pytest.mark.parametrize("config, content, expected", [
    ("builtins:len", "abc", [3]),
    ("builtins:int", "42", [42]),
    ("builtins:sorted", [2, 1], [[1, 2]]),
    ("builtins:reversed", [1, 2], [2, 1]),
    ("builtins:iter", [], []),
    ({"func": "builtins:sorted", "kwargs": {"reverse": True}}, [1, 2], [[2, 1]]),
    ({"func": "builtins:pow", "unpack": "args"}, [2, 5], [32]),
    ({"func": "builtins:dict", "unpack": "kwargs", "kwargs": {"a": 1, "b": 1}}, {"b": 2}, [{"a": 1, "b": 2}]),
    ({"func": "builtins:sorted", "unpack": "both"}, {"args": [[1, 2]], "kwargs": {"reverse": True}}, [[2, 1]]),
    ({"func": "operator:itemgetter", "init": {"args": ["a"]}}, {"a": 1}, [1]),
    ({"func": "textwrap:TextWrapper", "init": {"kwargs": {"width": 5}}, "method": "wrap"}, "hello world", [["hello", "world"]]),
    ({"func": "builtins:pow", "args": [2]}, 5, [25]),
    ({"func": "builtins:pow", "args": [2], "args_before": True}, 5, [32]),
])
def test_call(config, content, expected):
    assert run(config, content) == expected


def test_read():
    source = Node.members["importlib"].model_validate({"func": "builtins:iter", "args": [["a", "b"]]})
    assert [record.content for record in source.read()] == ["a", "b"]


def test_write(capsys):
    sink = Node.members["importlib"].model_validate({"func": "builtins:print", "unpack": "args"})
    sink.write(["a", "b"])
    assert capsys.readouterr().out == "a b\n"


def test_init_runs_once():
    transform = Node.members["importlib"].model_validate(
        {"func": "itertools:count", "init": {}, "method": "__next__", "unpack": "args"}
    )
    assert [out for _ in range(3) for out in transform([])] == [0, 1, 2]


@pytest.mark.parametrize("func", ["json", "json:nope", "no_such_module:x"])
def test_bad_func_fails_at_load(func):
    with pytest.raises(ValidationError):
        Node.members["importlib"].model_validate({"importlib": func})


def test_unpack_both_rejects_other_keys():
    with pytest.raises(ValidationError):
        run({"func": "builtins:sorted", "unpack": "both"}, {"arg": [1]})
