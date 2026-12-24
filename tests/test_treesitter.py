import pytest
from pydantic import ValidationError

from parcoblatta.flow.base import Flow
from parcoblatta.flow.nodes import TreeSitterTransform
from parcoblatta.flow.record import Record

FUNCS = "(function_definition name: (identifier) @name) @function"
SOURCE = "x = 1\n\ndef foo(a):\n    return a\n\nclass C:\n    def bar(self): pass\n"


def test_each_match_is_a_record():
    assert list(TreeSitterTransform(query=FUNCS)(SOURCE)) == [
        {"query": "inline:0", "pattern": 0, "text": "def foo(a):\n    return a", "line": 3,
         "captures": {"function": "def foo(a):\n    return a", "name": "foo"}},
        {"query": "inline:0", "pattern": 0, "text": "def bar(self): pass", "line": 7,
         "captures": {"function": "def bar(self): pass", "name": "bar"}},
    ]


def test_bytes_content():
    assert [m["captures"]["name"] for m in TreeSitterTransform(query=FUNCS)(SOURCE.encode())] == ["foo", "bar"]


def test_multi_node_capture_is_a_list():
    t = TreeSitterTransform(query="(parameters (identifier) @p (identifier) @p)")
    assert [m["captures"]["p"] for m in t("def f(a, b): pass\ndef g(c): pass\n")] == [["a", "b"]]


def test_keeps_meta():
    out = list(TreeSitterTransform(query=FUNCS).stream([Record(SOURCE, {"file": "x.py"})]))
    assert [r.meta for r in out] == [{"file": "x.py"}] * 2


@pytest.mark.parametrize("content", [None, ["def f(): pass"], {"a": 1}])
def test_non_text_gives_no_matches(content):
    assert list(TreeSitterTransform(query=FUNCS)(content)) == []


def test_query_files_named_by_stem(tmp_path):
    (tmp_path / "funcs.scm").write_text(FUNCS)
    (tmp_path / "ids.scm").write_text("(class_definition name: (identifier) @cls)")
    out = list(TreeSitterTransform(query={"file": tmp_path})(SOURCE))
    assert [(m["query"], m["text"]) for m in out] == [
        ("funcs", "def foo(a):\n    return a"), ("funcs", "def bar(self): pass"), ("ids", "C"),
    ]


@pytest.mark.parametrize("bad", [
    {},
    {"query": "(nope"},
    {"query": "(identifier) @i", "language": "notalanguage"},
    {"query": {"file": "does/not/exist.scm"}},
])
def test_rejects_bad_config(bad):
    with pytest.raises(ValidationError):
        TreeSitterTransform(**bad)


@pytest.mark.parametrize("yaml, expected", [
    ("treesitter: '(identifier) @i'", TreeSitterTransform(query="(identifier) @i")),
    ("treesitter: {query: '(identifier) @i', language: python}", TreeSitterTransform(query="(identifier) @i")),
])
def test_yaml(yaml, expected):
    flow = Flow.model_validate_yaml(f"source: {{text: x}}\ntransform:\n  - {yaml}\nsink: {{stdout: }}\n")
    assert flow.transform == [expected]
