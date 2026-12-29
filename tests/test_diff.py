import subprocess
from pathlib import Path

import pytest
from pydantic import ValidationError

from parcoblatta.flow.base import Flow
from parcoblatta.flow.nodes import DiffNode

PLUGIN = Path(__file__).parent / "plugin.wat"


@pytest.fixture
def repo(tmp_path, monkeypatch):
    """ working directory that is a git repo; the patch goes next to it """
    path = tmp_path / "repo"
    path.mkdir()
    monkeypatch.chdir(path)
    subprocess.run(["git", "init", "-q"], check=True)
    return path


def diff(repo, *records, **config):
    out = repo.parent / "changes.patch"
    with DiffNode(path=out, **config) as sink:
        for record in records:
            sink.write(record)
    return out.read_bytes().decode()


def apply(repo):
    subprocess.run(["git", "apply", str(repo.parent / "changes.patch")], check=True)


def run(repo, transform, **config):
    Flow.model_validate({
        "source": {"file": "**/*.py"},
        "transform": transform,
        "sink": {"diff": {"path": str(repo.parent / "changes.patch"), **config}},
    }).run()
    apply(repo)


def test_whole_file(repo):
    (repo / "a.py").write_text("x\ny\n")
    assert diff(repo, {"file": "a.py", "content": "x\nz\n"}) == (
        "--- a/a.py\n+++ b/a.py\n@@ -1,2 +1,2 @@\n x\n-y\n+z\n"
    )


def test_unchanged_file_is_left_out(repo):
    (repo / "a.py").write_text("x\n")
    assert diff(repo, {"file": "a.py", "content": "x\n"}) == ""


@pytest.mark.parametrize("name, old, new", [
    ("my dir/é.py", "é\n", "è\n"),
    ("a.py", "no\nnewline", "no\nnew line"),
    ("a.py", "x\x0c\u2028\r\ny\r\n", "x\x0c\u2028\r\nz\r\n"),
    ("a.py", "x\n", ""),
    ("a.py", "x", "x\n"),
])
@pytest.mark.parametrize("absolute", [True, False])
def test_applies_with_git(repo, name, old, new, absolute):
    file = repo / name
    file.parent.mkdir(exist_ok=True)
    file.write_bytes(old.encode())
    diff(repo, {"file": file if absolute else name, "content": new})
    apply(repo)
    assert file.exists() and file.read_bytes() == new.encode()


def test_edits_to_one_file_are_one_patch(repo):
    (repo / "a.py").write_text("a\nb\nc\n")
    patch = diff(
        repo,
        {"file": "a.py", "old": "c", "content": "C1\nC2"},
        {"file": "a.py", "old": "a", "content": "A"},
        match="old",
    )
    assert patch.count("+++") == 1
    apply(repo)
    assert (repo / "a.py").read_text() == "A\nb\nC1\nC2\n"


@pytest.mark.parametrize("match, expected", [
    ({"text": "é", "line": 2, "column": 3}, "é é\né X é\n"),
    ({"text": "é é é", "line": 2}, "é é\nX\n"),
    ("é\né", "é X é é\n"),
    ("é", None),
    ("nope", None),
    ("", None),
    ({"text": "é", "line": 2}, None),
    ({"text": "é", "line": 9}, None),
    ({"text": "é", "line": 1, "column": 2}, None),
])
def test_match_position(repo, caplog, match, expected):
    source = "é é\né é é\n"
    (repo / "a.py").write_text(source)
    patch = diff(repo, {"file": "a.py", "old": match, "content": "X"}, match="old")
    if expected is None:
        assert patch == ""
        assert "can't tell where" in caplog.text
    else:
        apply(repo)
        assert (repo / "a.py").read_text() == expected


def test_overlapping_change_is_skipped(repo, caplog):
    (repo / "a.py").write_text("f(f(1))\n")
    diff(repo, {"file": "a.py", "old": "f(f(1))", "content": "g"}, {"file": "a.py", "old": "f(1)", "content": "h"}, match="old")
    apply(repo)
    assert (repo / "a.py").read_text() == "g\n"
    assert "overlaps" in caplog.text


@pytest.mark.parametrize("old, content, config, expected", [
    ("x\n", "y", {}, "y\n"),
    ("x\n", "y\n", {"match": "old"}, "y\n"),
])
def test_final_newline_is_kept(repo, old, content, config, expected):
    (repo / "a.py").write_text(old)
    diff(repo, {"file": "a.py", "old": "x", "content": content}, **config)
    apply(repo)
    assert (repo / "a.py").read_text() == expected


def test_source_from_meta(repo):
    assert "-x\n+y\n" in diff(repo, {"file": "not/on/disk.py", "src": "x\n", "content": "y\n"}, source="src")


def test_changes_before_an_error_are_written(repo):
    (repo / "a.py").write_text("x\n")
    with pytest.raises(ValueError):
        diff(repo, {"file": "a.py", "content": "y\n"}, {"content": "no file"})
    apply(repo)
    assert (repo / "a.py").read_text() == "y\n"


@pytest.mark.parametrize("record, config", [
    ({"content": "x"}, {}),
    ({"file": "../a.py", "content": "x"}, {}),
    ({"file": "a.py", "content": {"a": 1}}, {}),
    ({"file": "a.py", "content": "x"}, {"match": "old"}),
    ({"file": "a.py", "content": "x"}, {"source": "src"}),
])
def test_bad_record_raises(repo, record, config):
    (repo / "a.py").write_text("x\n")
    with pytest.raises((ValueError, TypeError)):
        diff(repo, record, **config)


def test_meta_cannot_be_turned_off():
    with pytest.raises(ValidationError):
        DiffNode(path="x", meta=False)


SOURCE = "é = 1; f(1); f(1)\n\nclass C:\n    def a(self):\n        return 1\n\n    def b(self):\n        return 1\n"


def test_treesitter(repo):
    (repo / "a.py").write_text(SOURCE)
    run(repo, [
        {"treesitter": "(return_statement) @r"},
        {"keep": "old"},
        {"render": "return 2  # was: {{ content.text }}"},
    ], match="old")
    assert (repo / "a.py").read_text() == SOURCE.replace("return 1", "return 2  # was: return 1")


def test_astgrep(repo):
    pytest.importorskip("ast_grep_py")
    (repo / "a.py").write_text(SOURCE)
    run(repo, [
        {"astgrep": {"pattern": "f($A)", "rewrite": {"new": "g($A)"}}},
        {"keep": "old"},
        {"restore": {"name": "new"}},
    ], match="old")
    assert (repo / "a.py").read_text() == SOURCE.replace("f(1)", "g(1)")


def test_subprocess_on_whole_files(repo):
    (repo / "a.py").write_text(SOURCE)
    (repo / "b.py").write_text("return 1\n")
    run(repo, [{"subprocess": "sed 's/return 1/return 2/'"}])
    assert (repo / "a.py").read_text() == SOURCE.replace("return 1", "return 2")
    assert (repo / "b.py").read_text() == "return 2\n"


def test_wasm(repo):
    pytest.importorskip("extism")
    (repo / "a.py").write_text("key")
    run(repo, [{"wasm": {"path": PLUGIN, "function": "config", "config": {"key": "value"}}}])
    assert (repo / "a.py").read_text() == "value"


def test_llm(repo):
    from pydantic_ai.models.test import TestModel

    from parcoblatta.flow.nodes import LlmNode
    (repo / "a.py").write_text(SOURCE)
    flow = Flow.model_validate({
        "source": {"file": "a.py"},
        "transform": [{"treesitter": "(class_definition) @c"}, {"keep": "old"}, {"llm": {}}],
        "sink": {"diff": {"path": str(repo.parent / "changes.patch"), "match": "old"}},
    })
    [llm] = [t for t in flow.transform if isinstance(t, LlmNode)]
    with llm._agent.override(model=TestModel(custom_output_text="class D: pass\n")):
        flow.run()
    apply(repo)
    assert (repo / "a.py").read_text() == "é = 1; f(1); f(1)\n\nclass D: pass\n"
