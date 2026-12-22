import pytest
from pydantic import ValidationError

from parcoblatta.flow.base import Flow
from parcoblatta.flow.nodes import RenderTransform
from parcoblatta.flow.record import Record


def render(t, *records):
    return [(r.content, r.meta) for r in t.stream(records)]


def test_renders_content_and_meta():
    t = RenderTransform(text="{{ meta.file }}:{{ content.line }} {{ content.name }}")
    assert render(t, Record({"line": 3, "name": "foo"}, {"file": "x.py"})) == [("x.py:3 foo", {"file": "x.py"})]


def test_fans_out_text_then_files(tmp_path):
    (tmp_path / "a.j2").write_text("file a {{ content }}")
    (tmp_path / "b.j2").write_text("file b {{ content }}")
    t = RenderTransform(text=["one {{ content }}", "two {{ content }}"], file=tmp_path)
    assert [c for c, _ in render(t, Record("x"), Record("y"))] == [
        "one x", "two x", "file a x", "file b x",
        "one y", "two y", "file a y", "file b y",
    ]


def test_file_include_is_relative_to_file(tmp_path):
    (tmp_path / "part.j2").write_text("[{{ content }}]")
    (tmp_path / "main.j2").write_text("<{% include 'part.j2' %}>")
    assert [c for c, _ in render(RenderTransform(file=tmp_path / "main.j2"), Record("x"))] == ["<[x]>"]


def test_undefined_raises():
    with pytest.raises(Exception, match="nope"):
        render(RenderTransform(text="{{ nope }}"), Record("x"))


@pytest.mark.parametrize("bad", [{}, {"text": "{{ unclosed"}, {"file": "does/not/exist.j2"}])
def test_rejects_bad_config(bad):
    with pytest.raises(ValidationError):
        RenderTransform(**bad)


@pytest.mark.parametrize("yaml, expected", [
    ("render: '{{ content }}'", RenderTransform(text="{{ content }}")),
    ("render: {text: [a, b]}", RenderTransform(text=["a", "b"])),
])
def test_yaml(yaml, expected):
    flow = Flow.model_validate_yaml(f"source: {{text: x}}\ntransform:\n  - {yaml}\nsink: {{stdout: }}\n")
    assert flow.transform == [expected]
