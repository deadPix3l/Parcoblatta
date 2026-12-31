import pytest
from pydantic import ValidationError

from parcoblatta.flow.base import Flow
from parcoblatta.flow.nodes import TreeSitterNode
from parcoblatta.flow.record import Record

FUNCS = "(function_definition name: (identifier) @name) @function"
SOURCE = "x = 1\n\ndef foo(a):\n    return a\n\nclass C:\n    def bar(self): pass\n"


def test_each_match_is_a_record():
    foo = {"text": "def foo(a):\n    return a",
           "start": {"row": 3, "col": 1, "byte": 7}, "end": {"row": 4, "col": 13, "byte": 31}}
    bar = {"text": "def bar(self): pass",
           "start": {"row": 7, "col": 5, "byte": 46}, "end": {"row": 7, "col": 24, "byte": 65}}
    assert list(TreeSitterNode(query=FUNCS)(SOURCE)) == [
        {"query": "inline:0", "pattern": 0, **foo, "captures": {
            "function": {**foo, "tree": "(function_definition name: (identifier) parameters: (parameters (identifier)) "
                                        "body: (block (return_statement (identifier))))"},
            "name": {"text": "foo", "tree": "(identifier)",
                     "start": {"row": 3, "col": 5, "byte": 11}, "end": {"row": 3, "col": 8, "byte": 14}},
        }},
        {"query": "inline:0", "pattern": 0, **bar, "captures": {
            "function": {**bar, "tree": "(function_definition name: (identifier) parameters: (parameters (identifier)) "
                                        "body: (block (pass_statement)))"},
            "name": {"text": "bar", "tree": "(identifier)",
                     "start": {"row": 7, "col": 9, "byte": 50}, "end": {"row": 7, "col": 12, "byte": 53}},
        }},
    ]


def test_bytes_content():
    assert [m["captures"]["name"]["text"] for m in TreeSitterNode(query=FUNCS)(SOURCE.encode())] == ["foo", "bar"]


def test_multi_node_capture_is_a_list():
    t = TreeSitterNode(query="(parameters (identifier) @p (identifier) @p)")
    assert [[p["text"] for p in m["captures"]["p"]] for m in t("def f(a, b): pass\ndef g(c): pass\n")] == [["a", "b"]]


def test_empty_capture_text_is_a_string():
    t = TreeSitterNode(query="(function_definition body: (block) @body)")
    assert [m["captures"]["body"]["text"] for m in t("def f():\n")] == [""]


def test_keeps_meta():
    out = list(TreeSitterNode(query=FUNCS).stream([Record(SOURCE, {"file": "x.py"})]))
    assert [r.meta for r in out] == [{"file": "x.py"}] * 2


@pytest.mark.parametrize("content", [None, ["def f(): pass"], {"a": 1}])
def test_non_text_gives_no_matches(content):
    assert list(TreeSitterNode(query=FUNCS)(content)) == []


def test_query_files_named_by_stem(tmp_path):
    (tmp_path / "funcs.scm").write_text(FUNCS)
    (tmp_path / "ids.scm").write_text("(class_definition name: (identifier) @cls)")
    out = list(TreeSitterNode(query={"file": tmp_path})(SOURCE))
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
        TreeSitterNode(**bad)


@pytest.mark.parametrize("yaml, expected", [
    ("treesitter: '(identifier) @i'", TreeSitterNode(query="(identifier) @i")),
    ("treesitter: {query: '(identifier) @i', language: python}", TreeSitterNode(query="(identifier) @i")),
])
def test_yaml(yaml, expected):
    flow = Flow.model_validate_yaml(f"source: {{text: x}}\ntransform:\n  - {yaml}\nsink: {{stdout: }}\n")
    assert flow.transform == [expected]
