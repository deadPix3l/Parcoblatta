import pytest
from pydantic import ValidationError

from parcoblatta.flow.base import Flow
from parcoblatta.flow.nodes import AstGrepNode
from parcoblatta.flow.record import Record

pytest.importorskip("ast_grep_py")

FUNCS = "def $NAME($$$ARGS): $$$BODY"
SOURCE = "x = 'é'\n\ndef foo(a, b):\n    return a\n\nclass C:\n    def bar(self): pass\n"


def names(matches):
    return [m["captures"]["NAME"] for m in matches]


@pytest.mark.parametrize("content", [SOURCE, SOURCE.encode()])
def test_each_match_is_a_record(content):
    assert list(AstGrepNode(pattern=FUNCS)(content)) == [
        {"text": "def foo(a, b):\n    return a", "line": 3, "column": 1,
         "captures": {"NAME": "foo", "ARGS": ["a", "b"], "BODY": ["return a"]}},
        {"text": "def bar(self): pass", "line": 7, "column": 5,
         "captures": {"NAME": "bar", "ARGS": ["self"], "BODY": ["pass"]}},
    ]


def test_constraints():
    assert names(AstGrepNode(pattern=FUNCS, constraints={"NAME": {"regex": "^b"}})(SOURCE)) == ["bar"]


def test_rule():
    rule = {"pattern": FUNCS, "inside": {"kind": "class_definition", "stopBy": "end"}}
    assert names(AstGrepNode(rule=rule)(SOURCE)) == ["bar"]


def test_capture_missing_from_match_is_left_out():
    node = AstGrepNode(rule={"any": [{"pattern": "f($A)"}, {"pattern": "g($B)"}]})
    assert [m["captures"] for m in node("f(1)\ng(2)")] == [{"A": "1"}, {"B": "2"}]


def test_other_language():
    node = AstGrepNode(pattern="console.log($A)", language="javascript")
    assert [m["captures"] for m in node("console.log(x)")] == [{"A": "x"}]


def test_keeps_meta():
    out = AstGrepNode(pattern=FUNCS).stream([Record(SOURCE, {"file": "x.py"})])
    assert [r.meta for r in out] == [{"file": "x.py"}] * 2


@pytest.mark.parametrize("content", [None, ["def f(): pass"], {"a": 1}])
def test_non_text_gives_no_matches(content):
    assert list(AstGrepNode(pattern=FUNCS)(content)) == []


@pytest.mark.parametrize("bad", [
    {},
    {"pattern": "$A", "rule": {"pattern": "$A"}},
    {"pattern": ""},
    {"pattern": "$A", "language": "notalanguage"},
    {"pattern": "$A", "constraints": {"B": {"regex": "x"}}},
    {"rule": {"kind": "notakind"}},
    {"rule": {"notakey": "x"}},
    {"pattern": "f($A)", "rewrite": {"new": "g($B)"}},
    {"pattern": "f($A)", "rewrite": {"new": "g($$$A)"}},
    {"pattern": "f($A)", "rewrite": {"content": "g($A)"}},
])
def test_rejects_bad_config(bad):
    with pytest.raises(ValidationError):
        AstGrepNode(**bad)


def rewrite(content, template, **config):
    node = AstGrepNode(rewrite={"new": template}, **config)
    return [(r.content["text"], r.meta) for r in node.transform_record(Record(content, {"file": "x.py"}))]


@pytest.mark.parametrize("pattern, template, content, expected", [
    ("print($A)", "log($A, $A)", "print('é')", "log('é', 'é')"),
    ("f($$$A)", "g(0, $$$A)", "f(a,  b)", "g(0, a,  b)"),
    ("f($$$A)", "g($$$A)", "f()", "g()"),
    ("f($A)", r"g($A, '\1')", r"f('\n')", r"g('\n', '\1')"),
])
def test_rewrite(pattern, template, content, expected):
    assert rewrite(content, template, pattern=pattern) == [(content, {"file": "x.py", "new": expected})]


def test_rewrite_missing_capture_is_empty():
    rule = {"any": [{"pattern": "f($A)"}, {"pattern": "g($B)"}]}
    assert [meta["new"] for _, meta in rewrite("f(1)\ng(2)", "h($A$B)", rule=rule)] == ["h(1)", "h(2)"]


def test_rewrite_can_take_the_place_of_text():
    source = "class C:\n    def f(self):\n        if a:\n            b()\n\n        return a\n"
    [(text, meta)] = rewrite(source, "def $N(self):\n    with lock:\n        $$$B", pattern="def $N(self): $$$B")
    assert source.replace(text, meta["new"]) == (
        "class C:\n    def f(self):\n        with lock:\n            if a:\n                b()\n\n"
        "            return a\n"
    )


def test_rewrite_several_keys():
    [record] = AstGrepNode(pattern="f($A)", rewrite={"x": "g($A)", "y": "h($A)"}).transform_record(Record("f(1)"))
    assert record.meta == {"x": "g(1)", "y": "h(1)"}


def test_yaml():
    flow = Flow.model_validate_yaml("source: {text: x}\ntransform:\n  - astgrep: print($A)\nsink: {stdout: }\n")
    assert flow.transform == [AstGrepNode(pattern="print($A)")]
