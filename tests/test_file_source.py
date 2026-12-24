from pathlib import Path

import pytest

from parcoblatta.flow.base import Flow
from parcoblatta.flow.nodes import FileSource
from parcoblatta.flow.base_models.textfile import expand_paths
from parcoblatta.flow.record import Record


@pytest.fixture
def tree(tmp_path, monkeypatch):
    for name in ["a.py", "b.txt", "pkg/c.py", "pkg/deep/d.py", ".hidden.py", ".git/objects/x", "pkg/.cache/e.py"]:
        p = tmp_path / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(name)
    monkeypatch.chdir(tmp_path)
    return tmp_path


def names(paths):
    return [str(p) for p in paths]


def test_single_file(tree):
    assert names(expand_paths([Path("a.py")])) == ["a.py"]


def test_absolute_file(tree):
    assert expand_paths([tree / "a.py"]) == [tree / "a.py"]


def test_dir_is_recursive_and_skips_hidden(tree):
    assert names(expand_paths([Path("pkg/")])) == ["pkg/c.py", "pkg/deep/d.py"]


def test_dir_root_skips_dot_git(tree):
    assert names(expand_paths([Path(".")])) == ["a.py", "b.txt", "pkg/c.py", "pkg/deep/d.py"]


def test_glob_recursive(tree):
    assert names(expand_paths([Path("**/*.py")])) == ["a.py", "pkg/c.py", "pkg/deep/d.py"]


def test_glob_excludes_directories(tree):
    assert names(expand_paths([Path("pkg/*")])) == ["pkg/c.py"]


def test_absolute_glob(tree):
    assert expand_paths([tree / "pkg" / "*.py"]) == [tree / "pkg" / "c.py"]


def test_overlap_deduplicated_in_order(tree):
    assert names(expand_paths([Path("pkg/"), Path("**/*.py")])) == ["pkg/c.py", "pkg/deep/d.py", "a.py"]


@pytest.mark.parametrize("missing", ["nope.py", "nope/", "**/*.rs"])
def test_nothing_found_is_an_error(tree, missing):
    with pytest.raises(FileNotFoundError, match="no files found"):
        expand_paths([Path(missing)])


def read(yaml):
    return list(Flow.model_validate_yaml(yaml).source[0].read())


def test_read_yields_file_and_content(tree):
    assert read("source: {file: pkg/}\nsink: {stdout: }") == [
        Record("pkg/c.py", {"file": Path("pkg/c.py")}),
        Record("pkg/deep/d.py", {"file": Path("pkg/deep/d.py")}),
    ]


def test_read_is_lazy(tree):
    records = FileSource(path=["a.py", "b.txt"]).read()
    (tree / "b.txt").write_text("changed")
    assert [r.content for r in records] == ["a.py", "changed"]


def test_binary_skipped_by_default(tree, caplog):
    (tree / "blob.bin").write_bytes(b"\xff\xfe\x00")
    with caplog.at_level("DEBUG"):
        records = list(FileSource(path=["a.py", "blob.bin"]).read())
    assert [r.meta["file"] for r in records] == [Path("a.py")]
    assert "skipping binary file blob.bin" in caplog.text


def test_binary_included_as_bytes(tree):
    (tree / "blob.bin").write_bytes(b"\xff\xfe\x00")
    records = list(FileSource(path=["a.py", "blob.bin"], binary=True).read())
    assert [r.content for r in records] == ["a.py", b"\xff\xfe\x00"]


def test_run_file_to_stdout(tree, capsys):
    Flow.model_validate_yaml("source: {file: '**/*.py'}\nsink: {stdout: }").run()
    assert capsys.readouterr().out.splitlines() == ["a.py", "pkg/c.py", "pkg/deep/d.py"]


def test_run_file_to_stdout_with_meta(tree, capsys):
    Flow.model_validate_yaml("source: {file: '**/*.py'}\nsink: {stdout: {meta: true}}").run()
    out = capsys.readouterr().out.splitlines()
    assert out[0] == '{"file": "a.py", "content": "a.py"}'
    assert len(out) == 3
